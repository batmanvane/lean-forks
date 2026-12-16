"""Core A (plan v2): prefix values along parent proofs, bisection to the deciding tokens, branching at causes/cliffs
and at H-stratified positions.

    uv run python scripts/core_a.py --tag pilot2 --problems 5 [--n 16] [--n-confirm 32] [--jump 0.25] [--j 16] [--skip 0]
    uv run python scripts/core_a.py --tag main --problems 60 --skip 5     (frozen plan v2, main run)
    uv run python scripts/core_a.py --tag 32b --problems 15 --skip 5 --model ~/mlx-models/Goedel-Prover-V2-32B \
        --scores-run Goedel-Prover-V2-32B-rescored-core-a          (D-002, 32B replication on the same parents)

Problems: seeded draw from the T = 1 screening's problems at 15-85 % (``--pool a_only`` excludes the 15-30 % band
shared with core B until the freeze assigns it). Parents per problem: one valid and one failed proof (failed = Lean
error or a `sorry` inside an attempt; bare-`sorry` give-ups, memouts and timeouts excluded), >= 20 tokens.

Per parent: v at every tactic-line boundary (n continuations), bisection where v jumps by more than ``jump``; every
single-token step above ``jump`` is confirmed by topping both ends up to ``n_confirm`` continuations (pilot 1: n = 8
without confirmation chased noise). Branching (mass 0.9 + 2 tail draws, j continuations each) at the ``n_cause``
largest confirmed steps and at ``per_bin`` seeded random positions per H bin (< 0.1, 0.1-0.5, 0.5-1, 1-2, >= 2 bit)
among the *open* positions: the latest estimate before the position has 0.1 <= v <= 0.9 (pilot 1: where v is already
0 or 1, ν = 0 trivially). Writes
/Volumes/Data/lean-forks/core-a-<tag>/<problem>/<parent>/ with trace.json, branches.json, rollouts.jsonl and done;
a parent is the unit of resumption.
"""
import argparse
import json
import random
import subprocess
import time
from pathlib import Path

import pandas as pd

from entropytrail.model import tokenizer_io

from leanforks import datasets, prover
from leanforks.model import load
from leanforks.rollout import lean_assemble, lean_check, mlx_sampler
from leanforks.tokens import tactic_boundaries, token_classes
from leanforks.value import ValueTracer, forking_value, seed_of

ROOT = Path("/Volumes/Data/lean-forks")
RUN = "Goedel-Prover-V2-8B-noncot-t1p0-minif2f-v2c"
MODEL = "Goedel-LM/Goedel-Prover-V2-8B"
BINS = [(0.0, 0.1), (0.1, 0.5), (0.5, 1.0), (1.0, 2.0), (2.0, 99.0)]
REPO = Path(__file__).parent.parent


def fence_pos(texts: list[str]) -> int:
    """Index of the token that completes the closing ``` (proof positions are those before it)."""
    text = ""
    for i, t in enumerate(texts):
        text += t
        if "```" in text:
            return i
    return len(texts)


MAX_FAILED_LEN = 768  # D-001 (2026-12-07)


def pick_parents(problem: str) -> list[tuple[str, bool]]:
    ok, bad = [], []
    for d in sorted((ROOT / RUN / problem).glob("[0-9][0-9][0-9]")):
        c = json.loads((d / "check.json").read_text())
        out = (d / "output.txt").read_text()
        n = fence_pos(list(pd.read_parquet(d / "tokens.parquet", columns=["text"])["text"]))
        if n < 20 or out.strip().startswith("sorry") or c.get("memout") or c.get("timeout"):
            continue
        if not c["ok"] and (n > MAX_FAILED_LEN
                             or json.loads((d / "meta.json").read_text()).get("finish_reason") == "length"):
            continue  # D-001: long or cut-off failed parents (cost; a cut-off proof has no cliff, it just stops)
        (ok if c["ok"] else bad).append(d.name)
    rng = random.Random(f"core-a-parents:{problem}")
    return [(rng.choice(ok), True), (rng.choice(bad), False)] if ok and bad else []


def problem_pool(kind: str) -> list[str]:
    rates = json.loads((REPO / "results" / RUN / "rates.json").read_text())
    a = {p for p, r in rates.items() if 0.15 <= r <= 0.85}
    b = {p for p, r in rates.items() if 0 < r <= 0.30}
    pool = sorted(a - b if kind == "a_only" else a)
    random.Random("core-a-problems").shuffle(pool)
    return pool


def causes(est: list[dict], confirmed: list[int], k: int) -> list[int]:
    """The ``k`` confirmed single-token steps with the largest |v(i+1) - v(i)| (ties by position)."""
    v = {e["pos"]: e["v"] for e in est}
    return sorted(confirmed, key=lambda p: (-abs(v[p + 1] - v[p]), p))[:k]


def open_positions(est: list[dict], end: int, lo: float = 0.1, hi: float = 0.9) -> set[int]:
    """Token indices i whose latest estimated prefix value v(j), j <= i, lies in [lo, hi]."""
    pts = sorted((e["pos"], e["v"]) for e in est)
    out, j = set(), 0
    for i in range(end):
        while j + 1 < len(pts) and pts[j + 1][0] <= i:
            j += 1
        if lo <= pts[j][1] <= hi:
            out.add(i)
    return out


def run_parent(model, tok, eos, tt, stmt, problem, parent, outcome_ok, out: Path, a, commit) -> None:
    ptok = pd.read_parquet(ROOT / (a.scores_run or RUN) / problem / parent / "tokens.parquet")
    texts = list(ptok["text"])
    fence = fence_pos(texts)
    ids = [int(t) for t in ptok["token_id"].iloc[:fence + 1]]
    key = f"core-a-{a.tag}|{problem}|{parent}"
    vt = ValueTracer(sample=mlx_sampler(model, tok, prover.prompt_ids(tok, stmt, "noncot"), eos_ids=eos,
                                        token_texts=tt, max_batch=a.max_batch),
                     check=lean_check(), assemble=lean_assemble(tok, stmt), parent_ids=ids, key=key, n=a.n,
                     jump=a.jump)
    t0 = time.monotonic()
    bounds = tactic_boundaries(texts[:fence])
    vt.trace(bounds, outcome_ok)
    confirmed = vt.confirm(a.n_confirm)
    est = [{"pos": e.pos, "n": e.n, "k": e.k, "v": e.v} for e in (vt.cache[p] for p in sorted(vt.cache))]
    opened = open_positions(est, fence)
    cls = token_classes(texts)
    H = [float(h) for h in ptok["H"]]
    sites = [(p, "cause" if outcome_ok else "cliff") for p in causes(est, confirmed, a.n_cause)]
    rng = random.Random(seed_of(key, "bins"))
    for lo, hi in BINS:
        cand = [i for i in sorted(opened) if lo <= H[i] < hi and i not in {s for s, _ in sites}]
        sites += [(i, f"H{lo:g}-{hi:g}") for i in rng.sample(cand, min(a.per_bin, len(cand)))]
    branches = []
    for pos, kind in sites:
        row = ptok.iloc[pos]
        p = [2.0 ** float(x) for x in row["topk_logp2"]]
        b = vt.branch(pos, [int(t) for t in row["topk_ids"]], p, mass=0.9, tail=2, j=a.j)
        b.update(kind=kind, H=H[pos], S=float(row["S"]), margin=float(row["margin"]), cls=cls[pos],
                 token=int(row["token_id"]), text=texts[pos], rel_pos=pos / max(fence, 1),
                 tactic_index=sum(1 for x in bounds if x <= pos) - 1,
                 alt_texts=[tok.decode([x["token"]]) for x in b["alts"]], **forking_value(b["alts"]))
        branches.append(b)
    out.mkdir(parents=True, exist_ok=True)
    meta = {"problem": problem, "parent": parent, "parent_ok": outcome_ok, "fence": fence, "boundaries": bounds,
            "confirmed": confirmed, "open_positions": len(opened), "n_confirm": a.n_confirm, "n": a.n, "jump": a.jump, "j": a.j, "temperature": 1.0, "model": a.model, "screening_run": RUN,
            "scores_run": a.scores_run or RUN,
            "git_commit": commit, "seconds": time.monotonic() - t0, "rollouts": len(vt.rollouts),
            "created_at": time.strftime("%Y-%m-%dT%H:%M:%S")}
    (out / "trace.json").write_text(json.dumps({"meta": meta, "estimates": est}, indent=1))
    (out / "branches.json").write_text(json.dumps(branches, indent=1))
    with open(out / "rollouts.jsonl", "w") as f:
        for r in vt.rollouts:
            f.write(json.dumps(r) + "\n")
    (out / "done").write_text("")
    print(f"{problem}/{parent} ok={outcome_ok} fence={fence} points={len(est)} sites={len(sites)} "
          f"rollouts={len(vt.rollouts)} {meta['seconds']:.0f}s", flush=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", required=True)
    ap.add_argument("--problems", type=int, default=5)
    ap.add_argument("--pool", choices=["a_only", "a"], default="a_only")
    ap.add_argument("--n", type=int, default=16)
    ap.add_argument("--n-confirm", type=int, default=32)
    ap.add_argument("--jump", type=float, default=0.25)
    ap.add_argument("--j", type=int, default=16)
    ap.add_argument("--n-cause", type=int, default=3)
    ap.add_argument("--per-bin", type=int, default=1)
    ap.add_argument("--max-batch", type=int, default=40)
    ap.add_argument("--skip", type=int, default=0, help="skip the first eligible problems (main run: 5 = the pilots)")
    ap.add_argument("--model", default=MODEL, help="model for continuations (D-002: 32B replication)")
    ap.add_argument("--scores-run", default=None,
                    help="read H/top-k of the parents from this run (D-002: parents re-scored by --model, "
                         "scripts/rescore_parents.py); default: the screening recordings")
    a = ap.parse_args()

    stmts = {p["name"]: p["formal_statement"] for p in datasets.load("minif2f-v2c")}
    commit = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=REPO).stdout.strip()
    chosen = []
    for p in problem_pool(a.pool):
        parents = pick_parents(p)
        if parents:
            chosen.append((p, parents))
        if len(chosen) == a.skip + a.problems:
            break
    chosen = chosen[a.skip:]
    base = ROOT / f"core-a-{a.tag}"
    base.mkdir(parents=True, exist_ok=True)
    (base / "plan.json").write_text(json.dumps(chosen, indent=1))
    print(f"core A {a.tag}: {len(chosen)} problems", flush=True)
    model, tok = load(a.model)
    eos, tt = tokenizer_io(tok)
    for p, parents in chosen:
        for parent, ok in parents:
            out = base / p / parent
            if (out / "done").exists():
                continue
            run_parent(model, tok, eos, tt, stmts[p], p, parent, ok, out, a, commit)
    print("core A complete", flush=True)


if __name__ == "__main__":
    main()
