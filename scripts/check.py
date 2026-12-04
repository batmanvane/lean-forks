"""Check every generated proof of a run with the Lean kernel; writes check.json next to each sample.

    uv run python scripts/check.py <run> [--watch]      # --watch: keep checking new samples until stopped
"""
import argparse
import json
import time
from pathlib import Path

from leanforks.lean import check_many

ROOT = Path("/Volumes/Data/lean-forks")


def pending(run_dir: Path) -> list[Path]:
    return sorted(d for d in run_dir.glob("*/[0-9][0-9][0-9]") if (d / "meta.json").exists()
                  and not (d / "check.json").exists())


def check_dirs(dirs: list[Path], workers: int) -> None:
    with_proof = [d for d in dirs if (d / "proof.lean").exists()]
    verdicts = check_many([(d / "proof.lean").read_text() for d in with_proof], workers=workers)
    for d, v in zip(with_proof, verdicts):
        (d / "check.json").write_text(json.dumps(v, ensure_ascii=False))
    for d in dirs:
        if not (d / "proof.lean").exists():
            why = json.loads((d / "meta.json").read_text()).get("assembled", "no proof")
            (d / "check.json").write_text(json.dumps({"ok": False, "errors": [why], "sorry": False,
                                                      "timeout": False, "no_proof": True}))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("run")
    ap.add_argument("--watch", action="store_true")
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    run_dir = ROOT / a.run
    while True:
        dirs = pending(run_dir)
        if dirs:
            check_dirs(dirs, a.workers)
            print(f"checked {len(dirs)}", flush=True)
        if not a.watch:
            break
        time.sleep(60)


if __name__ == "__main__":
    main()
