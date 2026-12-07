"""Add the answer-leak covariate (leanforks.leak) to existing Core B source.json files.

    uv run python scripts/leak_backfill.py /Volumes/Data/lean-forks/core-b-pilot2 [...]
"""
import json
import sys
from pathlib import Path

from leanforks import datasets
from leanforks.leak import leak_features

stmts = {p["name"]: p["formal_statement"] for p in datasets.load("minif2f-v2c")}
for root in sys.argv[1:]:
    for f in sorted(Path(root).glob("*/source.json")):
        src = json.loads(f.read_text())
        src["leak"] = {arm: leak_features(h, stmts[src["problem"]]) for arm, h in src["hints"].items()}
        f.write_text(json.dumps(src, indent=1))
        print(src["problem"], {a: (v["leak"], v["new_numbers"]) for a, v in src["leak"].items() if v["leak"]})
