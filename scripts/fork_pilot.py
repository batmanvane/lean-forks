"""Phase 3: 8B fork pilot. Re-roll parent proofs from chosen sites with the same token or an alternative.

    uv run python scripts/fork_pilot.py [--problems 5] [--n-same 8] [--n-alt 4]

Problems: seeded draw from the screening's problems with pass rate 25-75 %. Parents per problem: one valid and
one failed proof (failed = Lean error or a `sorry` inside an attempt; bare-`sorry` give-ups and memouts excluded),
at least 20 tokens before the closing fence. Sites per parent (positions inside the proof, before the fence):
the 5 highest-entropy positions with H >= 2 bits (spaced >= 3 tokens; topped up with the next-highest H if fewer)
plus 2 uniformly random other positions. At each site: the chosen token and the 3 most probable alternatives.

Arms per site and token: sampling (T = 0.7; n_same continuations for the chosen token, n_alt per alternative) and
greedy (T = 0, one continuation per token). The parent's prefix goes into the prompt; only the site token is forced.

Writes /Volumes/Data/lean-forks/pilot-8b/<problem>/<parent>/<site pos>/<arm>-<tok>-<i:02d>/ with tokens.parquet
(from the site token on), meta.json, proof.lean; resumable. Lean checks: scripts/check.py pilot-8b.
"""
import argparse
import hashlib
import json
import random
import subprocess
import time
from pathlib import Path

import pandas as pd

from entropytrail.model import tokenizer_io
from entropytrail.storage import is_done, write_run

from leanforks import prover
from leanforks.generate import generate
from leanforks.model import load

ROOT = Path("/Volumes/Data/lean-forks")
SCREEN = ROOT / "Goedel-Prover-V2-8B-noncot-t0p7"
OUT = ROOT / "pilot-8b"
DS = ROOT / "vendor/Goedel-Prover-V2/dataset/minif2f.jsonl"
MODEL = "Goedel-LM/Goedel-Prover-V2-8B"
T, MAX_TOKENS = 0.7, 1536


def seed_of(*parts) -> int:
    return int(hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()[:8], 16)


def fence_pos(tok: pd.DataFrame) -> int:
    """Index of the token that completes the closing ``` (proof positions are those before it)."""
    text = ""
    for i, t in enumerate(tok["text"]):
        text += t
        if "```" in text:
            return i
    return len(tok)


def pick_parents(problem: str) -> list[str]:
    ok, bad = [], []
    for d in sorted((SCREEN / problem).glob("[0-9][0-9][0-9]")):
        c = json.loads((d / "check.json").read_text())
        out = (d / "output.txt").read_text()
        n = fence_pos(pd.read_parquet(d / "tokens.parquet", columns=["text"]))
        if n < 20 or out.strip().startswith("sorry") or c.get("memout") or c.get("timeout"):
            continue
        (ok if c["ok"] else bad).append(d.name)
    rng = random.Random(f"parents:{problem}")
    return [rng.choice(ok), rng.choice(bad)] if ok and bad else []


def pick_sites(tok: pd.DataFrame, key: str) -> list[tuple[int, str]]:
    n = fence_pos(tok)
    cand = sorted(range(1, n), key=lambda i: -tok["H"].iloc[i])
    high: list[int] = []
    for i in cand:
        if all(abs(i - j) >= 3 for j in high):
            high.append(i)
        if len(high) == 5:
            break
    rest = [i for i in range(1, n) if i not in high]
    rnd = random.Random(f"sites:{key}").sample(rest, min(2, len(rest)))
    return [(i, "high") for i in sorted(high)] + [(i, "random") for i in sorted(rnd)]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--problems", type=int, default=5)
    ap.add_argument("--n-same", type=int, default=8)
    ap.add_argument("--n-alt", type=int, default=4)
    a = ap.parse_args()

    stmts = {p["name"]: p["formal_statement"] for p in map(json.loads, DS.read_text().splitlines())}
    rates = json.loads((Path(__file__).parent.parent / "results" / SCREEN.name / "rates.json").read_text())
    pool = sorted(p for p, r in rates.items() if 0.25 <= r <= 0.75)
    random.Random("pilot-problems").shuffle(pool)
    commit = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True,
                            cwd=Path(__file__).parent).stdout.strip()
    model, tok = load(MODEL)
    eos, tt = tokenizer_io(tok)

    chosen = []
    for p in pool:
        parents = pick_parents(p)
        if parents:
            chosen.append((p, parents))
        if len(chosen) == a.problems:
            break
    plan = []
    for p, parents in chosen:
        for parent in parents:
            ptok = pd.read_parquet(SCREEN / p / parent / "tokens.parquet")
            pok = json.loads((SCREEN / p / parent / "check.json").read_text())["ok"]
            for pos, kind in pick_sites(ptok, f"{p}/{parent}"):
                row = ptok.iloc[pos]
                ids_k, lp_k = list(row["topk_ids"]), list(row["topk_logp2"])
                alts = [int(t) for t in ids_k if int(t) != int(row["token_id"])][:3]
                plan.append(dict(problem=p, parent=parent, parent_ok=pok, pos=pos, kind=kind, H=float(row["H"]),
                                 chosen=int(row["token_id"]), alts=alts,
                                 alt_logp2={int(t): float(l) for t, l in zip(ids_k, lp_k)}))
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "plan.json").write_text(json.dumps(plan, indent=1))
    print(f"pilot: {len(chosen)} problems, {len(plan)} sites", flush=True)

    for s in plan:
        p, parent, pos = s["problem"], s["parent"], s["pos"]
        ptok = pd.read_parquet(SCREEN / p / parent / "tokens.parquet", columns=["token_id"])
        prefix = [int(t) for t in ptok["token_id"].iloc[:pos]]
        base_ids = prover.prompt_ids(tok, stmts[p], "noncot")
        jobs = [("sample", s["chosen"], "same", i) for i in range(a.n_same)]
        jobs += [("sample", t, f"alt{j}", i) for j, t in enumerate(s["alts"]) for i in range(a.n_alt)]
        jobs += [("greedy", s["chosen"], "same", 0)] + [("greedy", t, f"alt{j}", 0) for j, t in enumerate(s["alts"])]
        for arm, token, role, i in jobs:
            d = OUT / p / parent / f"{pos:04d}" / f"{arm}-{role}-{i:02d}"
            if is_done(d):
                continue
            temp = T if arm == "sample" else 0.0
            seed = seed_of("pilot-8b", p, parent, pos, arm, role, i)
            rec = generate(model, tok, base_ids + prefix, seed=seed, temperature=temp,
                           max_tokens=MAX_TOKENS - pos, eos_ids=eos, token_texts=tt, stop="```", forced=[token])
            out_ids = prefix + [r.token_id for r in rec.tokens if r.token_id not in eos]
            text = tok.decode(out_ids)
            code, why = prover.assemble(stmts[p], text, "noncot")
            meta = {"run": "pilot-8b", "model": MODEL, "problem": p, "parent": parent, "parent_ok": s["parent_ok"],
                    "pos": pos, "site_kind": s["kind"], "site_H": s["H"], "arm": arm, "role": role,
                    "token": token, "token_logp2": s["alt_logp2"].get(token), "rep": i, "temperature": temp,
                    "seed": seed, "git_commit": commit, "assembled": why,
                    "created_at": time.strftime("%Y-%m-%dT%H:%M:%S")}
            write_run(d, rec, meta)
            (d / "output.txt").write_text(text, encoding="utf-8")
            if code is not None:
                (d / "proof.lean").write_text(code, encoding="utf-8")
            print(f"{p}/{parent}/{pos} {arm}-{role}-{i:02d} n={len(rec.tokens)} {rec.finish_reason} {why}", flush=True)
    print("pilot complete", flush=True)


if __name__ == "__main__":
    main()
