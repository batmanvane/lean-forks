"""Pass rates per problem of a screening run and the phase-2 gate (>= 25 problems with 10-90 % pass rate).

    uv run python scripts/screen_summary.py <run>     # writes results/<run>/rates.json and summary.json
"""
import collections
import json
import sys
from pathlib import Path

ROOT = Path("/Volumes/Data/lean-forks")


def main() -> None:
    run = sys.argv[1]
    by, why = collections.defaultdict(list), collections.Counter()
    for f in sorted((ROOT / run).glob("*/[0-9][0-9][0-9]/check.json")):
        c, m = json.loads(f.read_text()), json.loads((f.parent / "meta.json").read_text())
        by[f.parent.parent.name].append(c["ok"])
        why["ok" if c["ok"] else "memout" if c.get("memout") else "timeout" if c.get("timeout")
            else f"no proof ({m['assembled']})" if c.get("no_proof") else "lean error"] += 1
    rates = {p: sum(v) / len(v) for p, v in sorted(by.items())}
    k = collections.Counter(len(v) for v in by.values()).most_common(1)[0][0]
    mid = sorted(p for p, r in rates.items() if 0.1 <= r <= 0.9)
    summary = {"run": run, "problems": len(rates), "samples": sum(map(len, by.values())),
               "pass_at_1": sum(rates.values()) / len(rates),
               f"pass_at_{k}": sum(r > 0 for r in rates.values()) / len(rates),
               "solved_k_of_n": dict(sorted(collections.Counter(sum(v) for v in by.values()).items())),
               "outcomes": dict(why.most_common()), "gate_problems_10_90": len(mid), "gate_passed": len(mid) >= 25,
               "gate_list": mid}
    out = Path(__file__).parent.parent / "results" / run
    out.mkdir(parents=True, exist_ok=True)
    (out / "rates.json").write_text(json.dumps(rates, indent=1))
    (out / "summary.json").write_text(json.dumps(summary, indent=1))
    print(json.dumps({k: v for k, v in summary.items() if k != "gate_list"}, indent=1))


if __name__ == "__main__":
    main()
