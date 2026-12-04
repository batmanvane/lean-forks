"""Screening (plan phase 2/5): k recorded samples per problem, resumable; Lean checks run separately (check.py).

    uv run python scripts/screen.py --model Goedel-LM/Goedel-Prover-V2-8B --mode noncot --k 8 [--dataset minif2f]

Writes /Volumes/Data/lean-forks/<run>/<problem>/<sample:03d>/ (tokens.parquet, output.txt, meta.json) with
<run> = <model>-<mode>-t<temperature>. Problems are visited in a seeded random order, all samples of a
problem before the next, so a partial screening is a random subset of problems.
"""
import argparse
import hashlib
import json
import random
import subprocess
import time
from pathlib import Path

from entropytrail.model import tokenizer_io
from entropytrail.storage import is_done, write_run

from leanforks import datasets, prover
from leanforks.generate import generate, generate_batch
from leanforks.model import load

ROOT = Path("/Volumes/Data/lean-forks")
MAX_TOKENS = {"noncot": 1536, "cot": 16384}


def seed_of(*parts) -> int:
    return int(hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()[:8], 16)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--mode", choices=["noncot", "cot"], required=True)
    ap.add_argument("--k", type=int, default=8)
    ap.add_argument("--temperature", type=float, default=0.7)
    ap.add_argument("--dataset", default="minif2f")
    ap.add_argument("--max-tokens", type=int)
    ap.add_argument("--batch", action="store_true", help="all missing samples of a problem in one batch")
    a = ap.parse_args()

    run = f"{a.model.split('/')[-1]}-{a.mode}-t{str(a.temperature).replace('.', 'p')}"
    if a.dataset != "minif2f":
        run += f"-{a.dataset}"
    out = ROOT / run
    probs = datasets.load(a.dataset)
    random.Random(f"order:{a.dataset}").shuffle(probs)
    commit = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True,
                            cwd=Path(__file__).parent).stdout.strip()
    model, tok = load(a.model)
    eos, tt = tokenizer_io(tok)
    max_tokens = a.max_tokens or MAX_TOKENS[a.mode]
    stop = "```" if a.mode == "noncot" else None
    done = 0
    for p in probs:
        ids = prover.prompt_ids(tok, p["formal_statement"], a.mode)
        missing = [s for s in range(a.k) if not is_done(out / p["name"] / f"{s:03d}")]
        if not missing:
            continue
        if a.batch:
            bseed = seed_of(run, p["name"], "batch", *missing)
            recs = generate_batch(model, tok, ids, len(missing), seed=bseed, temperature=a.temperature,
                                  max_tokens=max_tokens, eos_ids=eos, token_texts=tt, stop=stop)
            jobs = [(s, r, {"generator": "batch", "batch_seed": bseed, "row": i, "seed": None})
                    for i, (s, r) in enumerate(zip(missing, recs))]
        else:
            jobs = []
            for s in missing:
                seed = seed_of(run, p["name"], s)
                rec = generate(model, tok, ids, seed=seed, temperature=a.temperature, max_tokens=max_tokens,
                               eos_ids=eos, token_texts=tt, stop=stop)
                jobs.append((s, rec, {"generator": "single", "seed": seed}))
        for s, rec, gen in jobs:
            d = out / p["name"] / f"{s:03d}"
            code, why = prover.assemble(p["formal_statement"], rec.text, a.mode)
            meta = {"run": run, "model": a.model, "mode": a.mode, "temperature": a.temperature,
                    "dataset": a.dataset, "problem": p["name"], "split": p.get("split"), "sample": s, **gen,
                    "max_tokens": max_tokens, "git_commit": commit, "assembled": why,
                    "created_at": time.strftime("%Y-%m-%dT%H:%M:%S")}
            write_run(d, rec, meta)
            if code is not None:
                (d / "proof.lean").write_text(code, encoding="utf-8")
            done += 1
            print(f"{p['name']}/{s:03d} n={len(rec.tokens)} {rec.finish_reason} {why}", flush=True)
    print(f"screening complete: {done} new samples in {run}", flush=True)


if __name__ == "__main__":
    main()
