"""Problem sets. Every problem is {"name", "split", "formal_statement"} with the statement *including* its Lean header
(imports, options, opens) and ending in ":= by", the shape of Goedel-Prover-V2's miniF2F file."""
from __future__ import annotations

import json
from pathlib import Path

VENDOR = Path("/Volumes/Data/lean-forks/vendor")


def _goedel(file: str) -> list[dict]:
    rows = [json.loads(l) for l in (VENDOR / "Goedel-Prover-V2/dataset" / file).read_text().splitlines() if l.strip()]
    return [{"name": r["name"], "split": r.get("split", "test"), "formal_statement": r["formal_statement"]} for r in rows]


# Statements that do not elaborate in our Lean 4.9.0-rc1 / Mathlib 2f65ba7 (checked 2026-12-05 with a `sorry` proof).
V2_EXCLUDED = {
    "mathd_numbertheory_198": "parse error: unexpected token; expected ')'",
    "imo_1966_p4": "ambiguous π (Nat.totient notation vs Real.pi) under the dataset's opens",
}


def _v2(file: str) -> list[dict]:
    rows = [json.loads(l) for l in (VENDOR / "miniF2F_v2/datasets" / file).read_text().splitlines() if l.strip()]
    return [{"name": r["name"], "split": r["split"],
             "formal_statement": r["header"].rstrip() + "\n\n" + r["formal_statement"].strip()}
            for r in rows if r["name"] not in V2_EXCLUDED]


DATASETS = {
    "minif2f": lambda: _goedel("minif2f.jsonl"),          # Goedel's miniF2F test (v1 statements)
    "mobench": lambda: _goedel("MOBench.jsonl"),
    "minif2f-v2c": lambda: _v2("miniF2F_v2c.jsonl"),     # corrected statements, test + valid (arXiv 2511.03108)
}


def load(name: str) -> list[dict]:
    return DATASETS[name]()
