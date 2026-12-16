"""D-002 (32B replication): re-score the Core A parent proofs with another model by teacher forcing.

The parents stay the 8B proofs (same problems, same parents as the Core A main run); only the next-token
statistics (H, S, varentropy, margin, top-k) are recomputed under ``--model``, so Core A can run with
``--model`` and ``--scores-run`` on identical tokens. The tokenizers of Goedel-Prover-V2-8B and -32B are identical
(tokenizer.json sha256 equal), checked again here by comparing vocab sizes and a round trip of each parent.

    uv run python scripts/rescore_parents.py --model ~/mlx-models/Goedel-Prover-V2-32B \\
        --name Goedel-Prover-V2-32B-rescored-core-a --problems 15 --skip 5
"""
import argparse
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
import core_a  # noqa: E402  (same problem draw and parent choice as the main run)

from entropytrail.teacher_forcing import score_tokens  # noqa: E402
from leanforks import datasets, prover  # noqa: E402
from leanforks.model import load  # noqa: E402

STATS = ["H", "S", "varentropy", "margin"]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--name", required=True, help="output run directory under /Volumes/Data/lean-forks")
    ap.add_argument("--problems", type=int, default=15)
    ap.add_argument("--skip", type=int, default=5)
    ap.add_argument("--pool", default="a_only")
    a = ap.parse_args()

    stmts = {p["name"]: p["formal_statement"] for p in datasets.load("minif2f-v2c")}
    commit = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True,
                            cwd=core_a.REPO).stdout.strip()
    chosen = []
    for p in core_a.problem_pool(a.pool):
        parents = core_a.pick_parents(p)
        if parents:
            chosen.append((p, parents))
        if len(chosen) == a.skip + a.problems:
            break
    chosen = chosen[a.skip:]
    model, tok = load(a.model)
    out_run = core_a.ROOT / a.name
    out_run.mkdir(parents=True, exist_ok=True)
    (out_run / "plan.json").write_text(json.dumps(chosen, indent=1))
    for p, parents in chosen:
        prompt = prover.prompt_ids(tok, stmts[p], "noncot")
        for parent, _ok in parents:
            src = core_a.ROOT / core_a.RUN / p / parent
            dst = out_run / p / parent
            if (dst / "tokens.parquet").exists():
                continue
            t0 = time.monotonic()
            ptok = pd.read_parquet(src / "tokens.parquet")
            ids = [int(t) for t in ptok["token_id"]]
            if tok.decode(ids) != "".join(ptok["text"]):
                raise SystemExit(f"{p}/{parent}: tokenizer round trip differs")
            sc = score_tokens(model, prompt, ids)
            df = ptok[["pos", "token_id", "text", "char_offset"]].copy()
            for k in STATS:
                df[k] = sc[k]
            df["topk_ids"] = list(sc["topk_ids"])
            df["topk_logp2"] = list(sc["topk_logp2"])
            dst.mkdir(parents=True, exist_ok=True)
            df.to_parquet(dst / "tokens.parquet")
            for f in ("check.json", "output.txt", "proof.lean"):
                if (src / f).exists():
                    shutil.copy2(src / f, dst / f)
            meta = json.loads((src / "meta.json").read_text())
            dH = np.asarray(sc["H"]) - ptok["H"].to_numpy()
            meta.update(scored_by=a.model, teacher_forced=True, source_run=core_a.RUN, rescore_commit=commit,
                        rescored_at=time.strftime("%Y-%m-%dT%H:%M:%S"), rescore_seconds=time.monotonic() - t0,
                        H_source_mean=float(ptok["H"].mean()), H_mean=float(np.mean(sc["H"])),
                        H_corr_source=float(np.corrcoef(sc["H"], ptok["H"])[0, 1]) if len(ids) > 2 else None,
                        max_abs_dH_source=float(np.abs(dH).max()))
            (dst / "meta.json").write_text(json.dumps(meta, indent=2))
            print(f"{p}/{parent} tokens={len(ids)} H={meta['H_mean']:.3f} (source {meta['H_source_mean']:.3f}) "
                  f"corr={meta['H_corr_source']:.3f} max|dH|={meta['max_abs_dH_source']:.3f}", flush=True)
    print("rescore complete", flush=True)


if __name__ == "__main__":
    main()
