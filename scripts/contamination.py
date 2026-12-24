"""Contamination side check (plan v2, side checks; details D-003).

Success of Goedel-Prover-V2-8B on the 60 Core A main problems with the original statement vs. renamed statements,
16 samples per problem and arm, non-CoT, T = 1, same generator and checker as the screening. Arms:

    orig       miniF2F-v2c statement as is
    hyps       hypothesis names replaced by neutral ones (hyp0, hyp1, ...)       (the plan's "renamed hypotheses")
    hyps_name  as hyps, plus the theorem name replaced by problem_<hash>         (D-003, the strongest cue)

The plan's "without docstring" arm does not apply: no miniF2F-v2c statement in the pool has a docstring.

    uv run python scripts/contamination.py run [--problems 60]
    uv run --group analysis python scripts/contamination.py summary

Writes /Volumes/Data/lean-forks/contamination/<problem>/<arm>/<sample:03d>/ (tokens.parquet, output.txt,
meta.json, proof.lean, check.json) and a ``done`` marker per problem and arm; resumable.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import time
from pathlib import Path

from entropytrail.model import tokenizer_io
from entropytrail.storage import write_run

from leanforks import datasets, prover
from leanforks.generate import generate_batch
from leanforks.lean import check_many
from leanforks.model import load

ROOT = Path("/Volumes/Data/lean-forks")
OUT = ROOT / "contamination"
MODEL = "Goedel-LM/Goedel-Prover-V2-8B"
SCREEN_RUN = "Goedel-Prover-V2-8B-noncot-t1p0-minif2f-v2c"
REPO = Path(__file__).resolve().parents[1]
ARMS = ("orig", "hyps", "hyps_name")
K = 16
MAX_TOKENS = 1536
_ID = r"[A-Za-z_\u0370-\u03ff][\w\u2080-\u2089\u0370-\u03ff']*"


def seed_of(*parts) -> int:
    return int(hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()[:8], 16)


def split_statement(stmt: str) -> tuple[str, str]:
    """(header, theorem) — the theorem starts at the first line beginning with 'theorem'."""
    m = re.search(r"^theorem\s", stmt, re.MULTILINE)
    return stmt[:m.start()], stmt[m.start():]


def hypothesis_names(theorem: str) -> list[str]:
    """Binder names of hypotheses: identifiers bound in (name : P) where the name starts with 'h'."""
    sig = theorem.split(":= by")[0]
    names = []
    for group in re.findall(r"[({\[]\s*((?:" + _ID + r"\s+)*" + _ID + r")\s*:", sig):
        for n in group.split():
            if n.startswith("h") and n not in names:
                names.append(n)
    return names


def rename(theorem: str, mapping: dict[str, str]) -> str:
    for old, new in mapping.items():
        theorem = re.sub(r"(?<![\w\u2080-\u2089'.])" + re.escape(old) + r"(?![\w\u2080-\u2089'])", new, theorem)
    return theorem


def variant(stmt: str, problem: str, arm: str) -> str:
    header, thm = split_statement(stmt)
    if arm == "orig":
        return stmt
    hyps = hypothesis_names(thm)
    thm = rename(thm, {h: f"hyp{i}" for i, h in enumerate(hyps)})
    if arm == "hyps_name":
        thm = re.sub(r"^theorem\s+" + re.escape(problem) + r"\b",
                     f"theorem problem_{hashlib.sha256(problem.encode()).hexdigest()[:6]}", thm)
    return header + thm


def problems(n: int) -> list[str]:
    plan = json.loads((ROOT / "core-a-main" / "plan.json").read_text())
    return [p for p, _ in plan][:n]


def run(a) -> None:
    stmts = {p["name"]: p["formal_statement"] for p in datasets.load("minif2f-v2c")}
    commit = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=REPO).stdout.strip()
    probs = problems(a.problems)
    OUT.mkdir(parents=True, exist_ok=True)
    # the variants are fixed before any generation and stored for inspection
    variants = {p: {arm: variant(stmts[p], p, arm) for arm in ARMS} for p in probs}
    (OUT / "variants.json").write_text(json.dumps(variants, indent=1, ensure_ascii=False))
    print(f"contamination: {len(probs)} problems x {len(ARMS)} arms x {K}", flush=True)
    model, tok = load(MODEL)
    eos, tt = tokenizer_io(tok)
    for p in probs:
        for arm in ARMS:
            d0 = OUT / p / arm
            if (d0 / "done").exists():
                continue
            t0 = time.time()
            stmt = variants[p][arm]
            ids = prover.prompt_ids(tok, stmt, "noncot")
            seed = seed_of("contamination", p, arm)
            recs = generate_batch(model, tok, ids, K, seed=seed, temperature=1.0, max_tokens=MAX_TOKENS,
                                  eos_ids=eos, token_texts=tt, stop="```")
            codes = []
            for s, rec in enumerate(recs):
                d = d0 / f"{s:03d}"
                code, why = prover.assemble(stmt, rec.text, "noncot")
                write_run(d, rec, {"problem": p, "arm": arm, "sample": s, "model": MODEL, "mode": "noncot",
                                   "temperature": 1.0, "batch_seed": seed, "row": s, "max_tokens": MAX_TOKENS,
                                   "assembled": why, "git_commit": commit,
                                   "created_at": time.strftime("%Y-%m-%dT%H:%M:%S")})
                if code is not None:
                    (d / "proof.lean").write_text(code, encoding="utf-8")
                codes.append((d, code, why))
            with_code = [(d, c) for d, c, _ in codes if c is not None]
            verdicts = check_many([c for _, c in with_code], workers=a.workers)
            for (d, _), v in zip(with_code, verdicts):
                (d / "check.json").write_text(json.dumps(v, ensure_ascii=False))
            for d, c, why in codes:
                if c is None:
                    (d / "check.json").write_text(json.dumps({"ok": False, "errors": [why], "no_proof": True}))
            n_ok = sum(bool(v["ok"]) for v in verdicts)
            (d0 / "done").write_text("")
            print(f"{p} {arm} ok={n_ok}/{K} {time.time() - t0:.0f}s", flush=True)
    print("contamination complete", flush=True)


def summary(a) -> None:
    import numpy as np
    import pandas as pd

    rows = []
    for p in problems(a.problems):
        screen = [json.loads(f.read_text())["ok"] for f in (ROOT / SCREEN_RUN / p).glob("*/check.json")]
        for arm in ARMS:
            d0 = OUT / p / arm
            if not (d0 / "done").exists():
                continue
            oks = [json.loads(f.read_text())["ok"] for f in sorted(d0.glob("*/check.json"))]
            rows.append({"problem": p, "arm": arm, "k": sum(oks), "n": len(oks),
                         "screen_k": sum(screen), "screen_n": len(screen)})
    df = pd.DataFrame(rows)
    w = df.pivot(index="problem", columns="arm", values="k").dropna()
    n = K
    rng = np.random.default_rng(0)
    out = {"n_problems": int(len(w)), "samples_per_arm": n, "arms": {}, "contrasts": {}}
    scr = df.drop_duplicates("problem").set_index("problem").loc[w.index]
    out["screening_rate"] = float(scr.screen_k.sum() / scr.screen_n.sum())
    for arm in ARMS:
        r = w[arm] / n
        bs = [r.iloc[rng.integers(0, len(r), len(r))].mean() for _ in range(5000)]
        out["arms"][arm] = {"rate": float(r.mean()), "ci95": [float(np.quantile(bs, .025)), float(np.quantile(bs, .975))],
                            "problems_solved": int((w[arm] > 0).sum())}
    for arm in ARMS[1:]:
        dlt = (w[arm] - w["orig"]) / n
        bs = [dlt.iloc[rng.integers(0, len(dlt), len(dlt))].mean() for _ in range(5000)]
        out["contrasts"][f"{arm}-orig"] = {
            "diff": float(dlt.mean()), "ci95": [float(np.quantile(bs, .025)), float(np.quantile(bs, .975))],
            "problems_lost": int(((w["orig"] > 0) & (w[arm] == 0)).sum()),
            "problems_gained": int(((w["orig"] == 0) & (w[arm] > 0)).sum()),
            "problems_worse_by_4plus": int(((w["orig"] - w[arm]) >= 4).sum())}
    # split: problems whose statement the renaming changed vs unchanged ones
    # (for the latter, hyps is the same statement resampled: a noise control)
    variants = json.loads((OUT / "variants.json").read_text())
    changed = pd.Series({p: variants[p]["hyps"] != variants[p]["orig"] for p in w.index})
    out["by_hypotheses"] = {}
    for label, mask in (("with_hypotheses", changed), ("without_hypotheses", ~changed)):
        sub = w[mask.loc[w.index].values]
        out["by_hypotheses"][label] = {"n_problems": int(len(sub))}
        for arm in ARMS[1:]:
            dlt = (sub[arm] - sub["orig"]) / n
            bs = [dlt.iloc[rng.integers(0, len(dlt), len(dlt))].mean() for _ in range(5000)]
            out["by_hypotheses"][label][f"{arm}-orig"] = {
                "diff": float(dlt.mean()), "ci95": [float(np.quantile(bs, .025)), float(np.quantile(bs, .975))]}
    res = REPO / "results" / "contamination"
    res.mkdir(parents=True, exist_ok=True)
    df.to_csv(res / "per_problem.csv", index=False)
    (res / "summary.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["run", "summary", "variants"])
    ap.add_argument("--problems", type=int, default=60)
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    if a.cmd == "variants":   # print the renamed statements without loading the model
        stmts = {p["name"]: p["formal_statement"] for p in datasets.load("minif2f-v2c")}
        for p in problems(a.problems):
            print("#", p, hypothesis_names(split_statement(stmts[p])[1]))
            print(split_statement(variant(stmts[p], p, "hyps_name"))[1])
        return
    run(a) if a.cmd == "run" else summary(a)


if __name__ == "__main__":
    main()
