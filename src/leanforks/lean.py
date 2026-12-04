"""Check Lean 4 proofs with the Lean REPL of the Goedel-Prover-V2 Mathlib workspace (batch mode).

The REPL is run non-interactively: one process gets the shared header (Mathlib, Aesop, options) and a batch of
proofs on stdin, each checked in the header's environment, and its JSON answers are read when it exits (Lean
buffers its output on a pipe, so interactive use would block). A batch that exceeds its time limit is split and
re-run, down to single proofs; a single proof that still exceeds the limit counts as a timeout.

Memory: a REPL process tree is killed as soon as its resident memory exceeds ``MAX_RSS_GB`` (some tactics, e.g.
``decide`` or ``norm_num`` on huge numerals, grow without bound and are not limited by maxHeartbeats; on
2026-12-04 one such proof took > 120 GB and crashed the machine). A killed batch is split like a timed-out one; a
single proof over the limit counts as "memout".

A proof passes if the REPL reports no message of severity "error" and no "sorry".
"""
from __future__ import annotations

import json
import os
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

WORKSPACE = Path(os.environ.get("LEANFORKS_LEAN_WORKSPACE",
                                "/Volumes/Data/lean-forks/vendor/Goedel-Prover-V2/mathlib4"))
LAKE = os.environ.get("LEANFORKS_LAKE", "/opt/homebrew/bin/lake")
MAX_RSS_GB = float(os.environ.get("LEANFORKS_MAX_RSS_GB", "12"))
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


def _tree_rss(proc) -> int:
    import psutil
    try:
        p = psutil.Process(proc.pid)
        procs = [p] + p.children(recursive=True)
    except psutil.NoSuchProcess:
        return 0
    total = 0
    for q in procs:
        try:
            total += q.memory_info().rss
        except psutil.NoSuchProcess:
            pass
    return total


def _kill_tree(proc) -> None:
    import psutil
    try:
        p = psutil.Process(proc.pid)
        for q in p.children(recursive=True) + [p]:
            try:
                q.kill()
            except psutil.NoSuchProcess:
                pass
    except psutil.NoSuchProcess:
        pass


def _run_batch(bodies: list[str], timeout: float) -> tuple[str, list[dict] | None]:
    """("ok", verdicts) or ("timeout" | "memout" | "crash", None)."""
    cmds = [json.dumps({"cmd": HEADER})] + [json.dumps({"cmd": b, "env": 0}, ensure_ascii=False) for b in bodies]
    import tempfile
    with tempfile.TemporaryFile("w+") as fin, tempfile.TemporaryFile("w+") as fout:
        fin.write("\n\n".join(cmds) + "\n\n")
        fin.seek(0)
        proc = subprocess.Popen([LAKE, "exe", "repl"], cwd=str(WORKSPACE), stdin=fin, stdout=fout,
                                stderr=subprocess.DEVNULL, text=True)
        t0, status = time.monotonic(), None
        while proc.poll() is None:
            if time.monotonic() - t0 > timeout:
                status = "timeout"
            elif _tree_rss(proc) > MAX_RSS_GB * 2**30:
                status = "memout"
            if status:
                _kill_tree(proc)
                proc.wait()
                return status, None
            time.sleep(0.25)
        fout.seek(0)
        stdout = fout.read()
    try:
        res = _parse(stdout)
    except json.JSONDecodeError:
        return "crash", None
    if len(res) != len(bodies) + 1 or "env" not in res[0]:
        return "crash", None
    return "ok", [_verdict(r) for r in res[1:]]


def check_batch(codes: list[str], timeout_per_proof: float = 120.0) -> list[dict]:
    """Verdict per Lean file, in order."""
    bodies = [split_header(c)[1] for c in codes]

    def run(chunk: list[str]) -> list[dict]:
        status, r = _run_batch(chunk, 30.0 + timeout_per_proof * len(chunk))
        if status == "ok":
            return r
        if len(chunk) == 1:
            return [{"ok": False, "errors": [status], "sorry": False, "timeout": status == "timeout",
                     "memout": status == "memout"}]
        mid = len(chunk) // 2
        return run(chunk[:mid]) + run(chunk[mid:])

    return run(bodies) if bodies else []


def check_many(codes: list[str], workers: int = 8, batch: int = 16, timeout_per_proof: float = 120.0) -> list[dict]:
    """Check many Lean files with ``workers`` REPL processes in parallel."""
    chunks = [codes[i:i + batch] for i in range(0, len(codes), batch)]
    with ThreadPoolExecutor(workers) as ex:
        parts = list(ex.map(lambda c: check_batch(c, timeout_per_proof), chunks))
    return [v for part in parts for v in part]
