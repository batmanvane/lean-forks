"""Hand check of the token-class tagger (plan v2: 200 main-run positions, before the analysis).

    uv run python scripts/tagger_check.py sample     # writes items.json (no tagger labels) and key.json
    uv run python scripts/tagger_check.py score      # compares labels.json with key.json -> agreement.json

Positions: seeded draw of 200 proof tokens (before the closing fence, non-blank text) from the 120 Core A main
parents. Each item shows the token's line with the token marked as [[…]] plus the two lines before it.
"""
import json
import random
import sys
from collections import Counter
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
import core_a  # noqa: E402

from leanforks.tokens import token_classes  # noqa: E402

OUT = core_a.REPO / "results" / "core-a-main" / "tagger-check"
CLASSES = ["tactic", "lemma", "naming", "term", "structure", "format"]


def sample() -> None:
    plan = json.loads((core_a.ROOT / "core-a-main" / "plan.json").read_text())
    pool = []
    for p, parents in plan:
        for parent, _ in parents:
            t = pd.read_parquet(core_a.ROOT / core_a.RUN / p / parent / "tokens.parquet", columns=["text"])
            texts = list(t["text"])
            fence = core_a.fence_pos(texts)
            cls = token_classes(texts)
            for i in range(fence):
                if texts[i].strip():
                    pool.append((p, parent, i))
    picks = random.Random("tagger-check-200").sample(pool, 200)
    items, key = [], {}
    cache = {}
    for n, (p, parent, i) in enumerate(picks):
        if (p, parent) not in cache:
            texts = list(pd.read_parquet(core_a.ROOT / core_a.RUN / p / parent / "tokens.parquet",
                                         columns=["text"])["text"])
            cache[(p, parent)] = (texts, token_classes(texts))
        texts, cls = cache[(p, parent)]
        before, after = "".join(texts[:i]), "".join(texts[i + 1:])
        line_start = before.rfind("\n") + 1
        ctx_start = line_start
        for _ in range(2):
            ctx_start = before.rfind("\n", 0, max(ctx_start - 1, 0)) + 1 if ctx_start > 0 else 0
        line_end = after.find("\n")
        shown = before[ctx_start:] + "[[" + texts[i] + "]]" + (after[:line_end] if line_end >= 0 else after)
        iid = f"{n:03d}"
        items.append({"id": iid, "token": texts[i], "context": shown})
        key[iid] = {"problem": p, "parent": parent, "pos": i, "tagger": cls[i]}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "items.json").write_text(json.dumps(items, indent=1, ensure_ascii=False))
    (OUT / "key.json").write_text(json.dumps(key, indent=1))
    print(len(items), "items;", Counter(v["tagger"] for v in key.values()))


def score() -> None:
    key = json.loads((OUT / "key.json").read_text())
    lab = json.loads((OUT / "labels.json").read_text())
    assert set(lab) == set(key), "labels must cover all ids"
    pairs = [(key[i]["tagger"], lab[i]) for i in sorted(key)]
    agree = sum(a == b for a, b in pairs) / len(pairs)
    po = agree
    ca, cb = Counter(a for a, _ in pairs), Counter(b for _, b in pairs)
    pe = sum(ca[c] * cb[c] for c in CLASSES) / len(pairs) ** 2
    conf = Counter(f"{a}->{b}" for a, b in pairs if a != b)
    per = {c: {"n_tagger": ca[c], "n_hand": cb[c],
               "agree": sum(1 for a, b in pairs if a == b == c)} for c in CLASSES}
    res = {"n": len(pairs), "agreement": agree, "kappa": (po - pe) / (1 - pe), "per_class": per,
           "confusions": dict(conf.most_common())}
    (OUT / "agreement.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    {"sample": sample, "score": score}[sys.argv[1]]()
