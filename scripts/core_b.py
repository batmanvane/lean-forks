"""Core B (plan v2): can taste be handed over? Hint arms on low-success problems.

    uv run python scripts/core_b.py --tag pilot2 --problems 5 [--samples 32] [--min-len 12] [--cap 24] [--controls ""]
        [--placement in_proof] [--arms none,placebo,cause,entropy,random,opening] [--n 8] [--n-confirm 32] [--skip 0]
    uv run python scripts/core_b.py --tag main --problems 40 --skip 5     (frozen plan v2, main run; pilot 2 used
        --placement before_theorem,in_proof --arms none,placebo,cause,entropy,random --n 16)

Problems: seeded draw from the T = 1 screening's problems at 2-30 % with a valid proof (``--pool b_only`` excludes the
15-30 % band shared with core A until the freeze assigns it). Per problem one valid proof (seeded) is the source.

Hint = a Lean comment line ``-- Hint: <text>``, placed either directly before ``theorem`` (``before_theorem``, pilot 1)
or as the first line of the proof after ``:= by`` (``in_proof``; the model writes such comments itself), in the non-CoT
prompt. The statement always comes from the dataset; for ``in_proof`` the hint line is part of the checked file
(a comment).

Hint length per problem: L = the token length of the whole cause line, clamped to [min_len, cap] (pilot 1 had no
minimum and produced 4-token hints).
The other proof arms are windows of exactly L proof tokens starting at the beginning of their tactic line (line
breaks become " ; "); generic and placebo are cut/repeated to L tokens. All arms thus leak the same amount of text;
L is a covariate in the analysis. Length controls (pilot): cause and random as fixed windows of each length in
``controls`` (arms ``cause@12`` etc.), to see how much length alone moves success.

    cause    line containing the largest taste contribution log2[v(i+1)/v(i)] (Jeffreys) on the source proof,
             located with ValueTracer.trace (n continuations per point, bisection) and confirmed steps (n_confirm)
    entropy  line containing the highest-entropy proof token
    random   line containing a seeded random proof token
    opening  the first line
    generic  a strategy skeleton from GENERIC (seeded), cut/padded to the same token count
    placebo  an irrelevant comment from PLACEBO, same token count
    none     no hint

Writes /Volumes/Data/lean-forks/core-b-<tag>/<problem>/ with source.json (trace, hint positions and texts) and
<placement>/<arm>.jsonl ("none" once, at top level as none.jsonl) (one row per sample: ids, valid_file, ok); a finished arm file is not redone.
source.json also holds ``leak`` per arm (leanforks.leak: numbers new relative to the statement, witness tactics),
the answer-leak covariate: a decisive line often contains the answer itself.
"""
import argparse
import json
import math
import random
import subprocess
from pathlib import Path

import pandas as pd

from entropytrail.model import tokenizer_io

from leanforks import datasets, prover
from leanforks.leak import leak_features
from leanforks.model import load
from leanforks.rollout import lean_assemble, lean_check, mlx_sampler
from leanforks.tokens import tactic_boundaries
from leanforks.value import ValueTracer, seed_of

ROOT = Path("/Volumes/Data/lean-forks")
RUN = "Goedel-Prover-V2-8B-noncot-t1p0-minif2f-v2c"
MODEL = "Goedel-LM/Goedel-Prover-V2-8B"
REPO = Path(__file__).parent.parent
ARMS = ["none", "placebo", "generic", "opening", "random", "entropy", "cause"]
GENERIC = [
    "reduce to a polynomial inequality, then nlinarith with squares of differences",
    "case split on the parity, then omega in each case",
    "substitute the hypotheses, simplify with norm_num, then close with linarith",
    "induction on n; the step follows from ring_nf and the hypothesis",
    "rewrite with the given equations, then field_simp and ring",
    "bound each term with positivity, then combine with nlinarith",
    "use modular arithmetic: reduce mod a small number and decide",
    "prove an auxiliary claim with have, then finish with simp",
]
PLACEBO = [
    "this file was formatted with the default settings of the editor and checked on a laptop",
    "the weather in the north will be cloudy with a chance of light rain later in the week",
    "remember to keep the line length below one hundred characters in the source files",
]


def fence_pos(texts: list[str]) -> int:
    text = ""
    for i, t in enumerate(texts):
        text += t
        if "```" in text:
            return i
    return len(texts)


def hint_line(hint: str | None, placement: str) -> str:
    """Text appended after ``:= by`` in the prompt (and prepended to the output when assembling)."""
    return f"\n  -- Hint: {hint}\n" if hint is not None and placement == "in_proof" else ""


def hinted_prompt(stmt: str, hint: str | None, placement: str = "before_theorem") -> str:
    code = stmt.split(":= by")[0] + ":= by"
    if hint is not None and placement == "before_theorem":
        i = code.find("theorem")
        code = code[:i] + f"-- Hint: {hint}\n" + code[i:]
    return "Complete the following Lean 4 code:\n\n```lean4\n" + code + hint_line(hint, placement)


def window(tok, ids: list[int], start: int, L: int) -> str:
    return " ; ".join(s.strip() for s in tok.decode(ids[start:start + L]).split("\n") if s.strip())


def fit(tok, text: str, L: int) -> str:
    """Exactly L tokens of ``text`` (repeated if too short)."""
    ids = tok.encode(" " + text, add_special_tokens=False)
    while len(ids) < L:
        ids = ids + ids
    return tok.decode(ids[:L]).strip()


def line_start(bounds: list[int], pos: int) -> int:
    return max(b for b in bounds if b <= pos)


def problem_pool(kind: str) -> list[str]:
    rates = json.loads((REPO / "results" / RUN / "rates.json").read_text())
    a = {p for p, r in rates.items() if 0.15 <= r <= 0.85}
    b = {p for p, r in rates.items() if 0 < r <= 0.30}
    pool = sorted(b - a if kind == "b_only" else b)
    random.Random("core-b-problems").shuffle(pool)
    return pool


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", required=True)
    ap.add_argument("--problems", type=int, default=5)
    ap.add_argument("--pool", choices=["b_only", "b"], default="b_only")
    ap.add_argument("--samples", type=int, default=32)
    ap.add_argument("--min-len", type=int, default=12)
    ap.add_argument("--cap", type=int, default=24)
    ap.add_argument("--controls", default="", help="fixed window lengths for cause/random, e.g. 12,24")
    ap.add_argument("--placement", default="in_proof")
    ap.add_argument("--arms", default="none,placebo,cause,entropy,random,opening")
    ap.add_argument("--n-confirm", type=int, default=32)
    ap.add_argument("--n", type=int, default=8)
    ap.add_argument("--skip", type=int, default=0, help="skip the first problems of the seeded order (main run: 5 = the pilots)")
    ap.add_argument("--jump", type=float, default=0.25)
    a = ap.parse_args()

    stmts = {p["name"]: p["formal_statement"] for p in datasets.load("minif2f-v2c")}
    commit = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=REPO).stdout.strip()
    probs = problem_pool(a.pool)[a.skip:a.skip + a.problems]
    base = ROOT / f"core-b-{a.tag}"
    base.mkdir(parents=True, exist_ok=True)
    (base / "plan.json").write_text(json.dumps(probs, indent=1))
    model, tok = load(MODEL)
    eos, tt = tokenizer_io(tok)
    check = lean_check()
    controls = [int(x) for x in a.controls.split(",") if x]
    for p in probs:
        out = base / p
        out.mkdir(exist_ok=True)
        stmt = stmts[p]
        src_file = out / "source.json"
        if src_file.exists():
            src = json.loads(src_file.read_text())
        else:
            valid = sorted(d.name for d in (ROOT / RUN / p).glob("[0-9][0-9][0-9]")
                           if json.loads((d / "check.json").read_text())["ok"])
            parent = random.Random(f"core-b-source:{p}").choice(valid)
            ptok = pd.read_parquet(ROOT / RUN / p / parent / "tokens.parquet")
            texts = list(ptok["text"])
            fence = fence_pos(texts)
            ids = [int(t) for t in ptok["token_id"].iloc[:fence + 1]]
            bounds = tactic_boundaries(texts[:fence])
            vt = ValueTracer(sample=mlx_sampler(model, tok, prover.prompt_ids(tok, stmt, "noncot"), eos_ids=eos,
                                                token_texts=tt),
                             check=check, assemble=lean_assemble(tok, stmt), parent_ids=ids,
                             key=f"core-b-{a.tag}|{p}|{parent}", n=a.n, jump=a.jump)
            vt.trace(bounds, True)
            confirmed = set(vt.confirm(a.n_confirm))
            est = [vt.cache[q] for q in sorted(vt.cache)]
            steps = [(e1.pos in confirmed, math.log2(e2.v_jeffreys / e1.v_jeffreys), e1.pos)
                     for e1, e2 in zip(est, est[1:]) if e2.pos - e1.pos == 1]
            cause = max(steps)[2] if steps else bounds[0]
            H = [float(h) for h in ptok["H"].iloc[:fence]]
            ent = max(range(fence), key=lambda i: H[i])
            rnd = random.Random(seed_of(a.tag, p, "random")).randrange(fence)
            pos = {"cause": cause, "entropy": ent, "random": rnd, "opening": 0}
            c0 = line_start(bounds, cause)
            L = max(a.min_len, min(min([b for b in bounds if b > c0] + [fence]) - c0, a.cap))
            hints: dict[str, str | None] = {arm: window(tok, ids, line_start(bounds, q), L) for arm, q in pos.items()}
            for n_tok in controls:
                for arm in ("cause", "random"):
                    hints[f"{arm}@{n_tok}"] = window(tok, ids, line_start(bounds, pos[arm]), n_tok)
            hints["generic"] = fit(tok, random.Random(seed_of(a.tag, p, "generic")).choice(GENERIC), L)
            hints["placebo"] = fit(tok, random.Random(seed_of(a.tag, p, "placebo")).choice(PLACEBO), L)
            hints["none"] = None
            src = {"problem": p, "parent": parent, "fence": fence, "boundaries": bounds, "positions": pos,
                   "H_at": {k: H[v] for k, v in pos.items()}, "cause_found": bool(steps), "cause_confirmed": cause in confirmed, "hints": hints,
                   "estimates": [{"pos": e.pos, "n": e.n, "k": e.k} for e in est],
                   "trace_rollouts": len(vt.rollouts), "samples": a.samples, "hint_tokens": L,
                   "cause_line_tokens": min([b for b in bounds if b > c0] + [fence]) - c0, "cap": a.cap, "min_len": a.min_len,
                   "git_commit": commit}
            src_file.write_text(json.dumps(src, indent=1))
        if "leak" not in src:  # answer-leak covariate per arm (also backfills sources written before it existed)
            src["leak"] = {arm: leak_features(h, stmt) for arm, h in src["hints"].items()}
            src_file.write_text(json.dumps(src, indent=1))
        arms = [x for x in a.arms.split(",") if x] + [k for k in src["hints"] if "@" in k]
        jobs = [("", "none")] if "none" in arms else []
        jobs += [(pl, arm) for pl in a.placement.split(",") for arm in arms if arm != "none"]
        for pl, arm in jobs:
            f = out / pl / f"{arm}.jsonl" if pl else out / "none.jsonl"
            if f.exists():
                continue
            f.parent.mkdir(exist_ok=True)
            hint = src["hints"][arm]
            head = hint_line(hint, pl)
            prompt = list(tok.encode(hinted_prompt(stmt, hint, pl or "before_theorem")))
            sample = mlx_sampler(model, tok, prompt, eos_ids=eos, token_texts=tt)
            rows = sample([], [None] * a.samples, seed_of("core-b", a.tag, p, pl, arm))
            files = [prover.assemble(stmt, head + tok.decode(r), "noncot")[0] for r in rows]
            idx = [i for i, c in enumerate(files) if c is not None]
            verdicts = check([files[i] for i in idx]) if idx else []
            ok = [False] * len(rows)
            for i, v in zip(idx, verdicts):
                ok[i] = v
            f.write_text("".join(json.dumps({"row": i, "ids": r, "valid_file": c is not None, "ok": o}) + "\n"
                                 for i, (r, c, o) in enumerate(zip(rows, files, ok))))
            print(f"{p} {pl or '-':14s} {arm:9s} {sum(ok)}/{len(ok)}  hint={hint!r}", flush=True)
    print("core B complete", flush=True)


if __name__ == "__main__":
    main()
