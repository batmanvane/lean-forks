"""Check Lean 4 proofs with the Lean REPL of the Goedel-Prover-V2 Mathlib workspace.

One REPL process loads Mathlib once (the header command); every proof is then checked in that environment.
A proof passes if the REPL reports no message of severity "error", no "sorry", and finishes within the timeout.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import pexpect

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


class LeanChecker:
    def __init__(self, timeout: float = 300.0, startup_timeout: float = 900.0):
        self.timeout = timeout
        self.child = pexpect.spawn(LAKE, ["exe", "repl"], cwd=str(WORKSPACE), encoding="utf-8",
                                   echo=False, timeout=startup_timeout, maxread=1_000_000)
        r = self._send({"cmd": HEADER}, startup_timeout)
        if "env" not in r:
            raise RuntimeError(f"Lean REPL did not load the header: {r}")
        self.env = r["env"]

    def _send(self, obj: dict, timeout: float) -> dict:
        self.child.sendline(json.dumps(obj, ensure_ascii=False))
        self.child.sendline("")  # the REPL reads one command per blank-line-terminated block
        buf = ""
        while True:
            line = self.child.readline() if timeout is None else self._readline(timeout)
            buf += line
            try:
                return json.loads(buf)
            except json.JSONDecodeError:
                continue

    def _readline(self, timeout: float) -> str:
        self.child.expect("\n", timeout=timeout)
        return (self.child.before or "") + "\n"

    def check(self, code: str) -> dict:
        """{'ok': bool, 'errors': [...], 'sorry': bool, 'timeout': bool}. Uses the shared Mathlib environment;
        the file's own header lines are dropped (all problems use the same imports)."""
        _, body = split_header(code)
        try:
            r = self._send({"cmd": body, "env": self.env}, self.timeout)
        except pexpect.TIMEOUT:
            self.restart()
            return {"ok": False, "errors": ["timeout"], "sorry": False, "timeout": True}
        msgs = r.get("messages", [])
        errors = [m.get("data", "") for m in msgs if m.get("severity") == "error"]
        sorry = bool(r.get("sorries")) or any("declaration uses 'sorry'" in m.get("data", "") for m in msgs)
        return {"ok": not errors and not sorry, "errors": errors, "sorry": sorry, "timeout": False}

    def restart(self) -> None:
        self.close()
        self.__init__(self.timeout)

    def close(self) -> None:
        try:
            self.child.terminate(force=True)
        except Exception:  # noqa: BLE001
            pass
