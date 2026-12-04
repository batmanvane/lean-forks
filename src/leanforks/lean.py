"""Check Lean 4 proofs with the Lean REPL of the Goedel-Prover-V2 Mathlib workspace (batch mode).

The REPL is run non-interactively: one process gets the shared header (Mathlib, Aesop, options) and a batch of
proofs on stdin, each checked in the header's environment, and its JSON answers are read when it exits (Lean
buffers its output on a pipe, so interactive use would block). A batch that exceeds its time limit is split and
re-run, down to single proofs; a single proof that still exceeds the limit counts as a timeout.

A proof passes if the REPL reports no message of severity "error" and no "sorry".
"""
from __future__ import annotations

import json
import os
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

WORKSPACE = Path(os.environ.get("LEANFORKS_LEAN_WORKSPACE",
                                "/Volumes/Data/lean-forks/vendor/Goedel-Prover-V2/mathlib4"))
LAKE = os.environ.get("LEANFORKS_LAKE", "/opt/homebrew/bin/lake")
HEADER = "import Mathlib\nimport Aesop\n\nset_option maxHeartbeats 400000\n\nopen BigOperators Real Nat Topology Rat"


def split_header(code: str) -> tuple[str, str]:
    """Split a Lean file into its import/option/open header and the rest."""
    lines, body_start = code.splitlines(), 0
    for i, line in enumerate(lines):
        s = line.strip()
        if s == "" or s.startswith(("import ", "set_option ", "open ")):
            body_start = i + 1
            continue
        break
    return "\n".join(lines[:body_start]), "\n".join(lines[body_start:])


def _parse(stdout: str) -> list[dict]:
    out, buf = [], []
    for line in stdout.splitlines():
        if line.strip():
            buf.append(line)
        elif buf:
            out.append(json.loads("\n".join(buf)))
            buf = []
    if buf:
        out.append(json.loads("\n".join(buf)))
    return out


def _verdict(r: dict) -> dict:
    msgs = r.get("messages", [])
    errors = [m.get("data", "") for m in msgs if m.get("severity") == "error"]
    sorry = bool(r.get("sorries")) or any("declaration uses 'sorry'" in m.get("data", "") for m in msgs)
    return {"ok": not errors and not sorry, "errors": errors[:5], "sorry": sorry, "timeout": False}


def _run_batch(bodies: list[str], timeout: float) -> list[dict] | None:
    cmds = [json.dumps({"cmd": HEADER})] + [json.dumps({"cmd": b, "env": 0}, ensure_ascii=False) for b in bodies]
    try:
        p = subprocess.run([LAKE, "exe", "repl"], cwd=str(WORKSPACE), input="\n\n".join(cmds) + "\n\n",
                           capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return None
    res = _parse(p.stdout)
    if len(res) != len(bodies) + 1 or "env" not in res[0]:
        raise RuntimeError(f"unexpected REPL output ({len(res)} answers for {len(bodies)} proofs): {p.stdout[-500:]}")
    return [_verdict(r) for r in res[1:]]


def check_batch(codes: list[str], timeout_per_proof: float = 120.0) -> list[dict]:
    """Verdict per Lean file, in order."""
    bodies = [split_header(c)[1] for c in codes]

    def run(chunk: list[str]) -> list[dict]:
        r = _run_batch(chunk, 30.0 + timeout_per_proof * len(chunk))
        if r is not None:
            return r
        if len(chunk) == 1:
            return [{"ok": False, "errors": ["timeout"], "sorry": False, "timeout": True}]
        mid = len(chunk) // 2
        return run(chunk[:mid]) + run(chunk[mid:])

    return run(bodies) if bodies else []


def check_many(codes: list[str], workers: int = 8, batch: int = 16, timeout_per_proof: float = 120.0) -> list[dict]:
    """Check many Lean files with ``workers`` REPL processes in parallel."""
    chunks = [codes[i:i + batch] for i in range(0, len(codes), batch)]
    with ThreadPoolExecutor(workers) as ex:
        parts = list(ex.map(lambda c: check_batch(c, timeout_per_proof), chunks))
    return [v for part in parts for v in part]
