"""Value of proof prefixes and forking values (plan v2, core A).

v(i) = P(G | k, x<i): success probability of the proof prefix made of the parent's first i tokens, estimated from
n continuations sampled from the model (T = 1) and checked by the Lean kernel. Along a parent proof:

- ``trace``: v at every tactic-line boundary, then bisection inside every segment whose ends differ by more than
  ``jump``, down to single tokens. The token at index i moves v from v(i) to v(i+1); its taste contribution is
  log2(v(i+1) / v(i)) (valid parent) or the drop v(i) − v(i+1) (failed parent: a cliff).
- ``branch``: at position i, alternatives covering ``mass`` of the next-token distribution (from the parent's
  recorded top-k) plus ``tail`` draws from the rest of the top-k; ``j`` continuations each, the alternative forced as
  first token. Gives per-alternative success rates for ν = Var_a[v(i, a)] = C · κ.

The model side is a batched ``Sampler`` (prefix ids, one forced first token or None per row, seed -> full output ids
per row; P-001: all continuations of a prefix in one batch); the kernel side is ``check``
(list of Lean files -> verdicts). Both are injected so the logic is testable without a model or Lean.
"""
from __future__ import annotations

import hashlib
import math
import random
from dataclasses import dataclass, field
from typing import Callable, Protocol


class Sampler(Protocol):
    def __call__(self, prefix_ids: list[int], forced: list[int | None], seed: int) -> list[list[int]]:
        """One row per entry of ``forced``: the prefix, the forced token (if not None), then the sampled
        continuation (full output token ids)."""
        ...


def seed_of(*parts) -> int:
    return int(hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()[:8], 16)


@dataclass
class Estimate:
    pos: int
    n: int
    k: int                       # successes

    @property
    def v(self) -> float:
        return self.k / self.n

    @property
    def v_jeffreys(self) -> float:
        return (self.k + 0.5) / (self.n + 1)


@dataclass
class ValueTracer:
    sample: Sampler
    check: Callable[[list[str]], list[bool]]           # Lean files -> ok
    assemble: Callable[[list[int]], str | None]          # full output token ids -> Lean file (None = invalid)
    parent_ids: list[int]
    key: str                                             # for seeds
    n: int = 8
    jump: float = 0.25
    cache: dict[int, Estimate] = field(default_factory=dict)
    rollouts: list[dict] = field(default_factory=list)   # every continuation, for storage

    def _run(self, prefix_len: int, forced: list[int | None], tag: str) -> list[bool]:
        """One batch of continuations of the parent's first ``prefix_len`` tokens; per row ok."""
        prefix = self.parent_ids[:prefix_len]
        seed = seed_of(self.key, tag, prefix_len, *forced)
        rows = self.sample(prefix, forced, seed)
        files = [self.assemble(ids) for ids in rows]
        idx = [i for i, c in enumerate(files) if c is not None]
        verdicts = self.check([files[i] for i in idx]) if idx else []
        ok = [False] * len(rows)
        for i, v in zip(idx, verdicts):
            ok[i] = bool(v)
        for r, (ids, code, o, f) in enumerate(zip(rows, files, ok, forced)):
            self.rollouts.append({"tag": tag, "pos": prefix_len, "forced": f, "row": r, "seed": seed,
                                  "ids": ids[prefix_len:], "valid_file": code is not None, "ok": o})
        return ok

    def value(self, pos: int) -> Estimate:
        """v at prefix length ``pos`` (0 <= pos <= len(parent_ids))."""
        if pos not in self.cache:
            self.cache[pos] = Estimate(pos, self.n, sum(self._run(pos, [None] * self.n, "v")))
        return self.cache[pos]

    def top_up(self, pos: int, n_total: int) -> Estimate:
        """Add continuations at ``pos`` until it has ``n_total`` (exact points, n = 1 at the end, are left alone)."""
        e = self.value(pos)
        if e.n < n_total and pos != len(self.parent_ids):
            extra = n_total - e.n
            k = sum(self._run(pos, [None] * extra, f"v+{e.n}"))
            self.cache[pos] = Estimate(pos, e.n + extra, e.k + k)
        return self.cache[pos]

    def confirm(self, n_confirm: int) -> list[int]:
        """Top up both ends of every single-token step with |Δv| > jump to ``n_confirm`` continuations; returns the
        token indices whose step still exceeds ``jump`` afterwards (confirmed deciding tokens)."""
        out = []
        pts = sorted(self.cache)
        for lo, hi in zip(pts, pts[1:]):
            if hi - lo == 1 and abs(self.cache[hi].v - self.cache[lo].v) > self.jump:
                a, b = self.top_up(lo, n_confirm), self.top_up(hi, n_confirm)
                if abs(b.v - a.v) > self.jump:
                    out.append(lo)
        return out

    def trace(self, boundaries: list[int], outcome_ok: bool) -> list[Estimate]:
        """v at the boundaries, refined by bisection where it jumps; returns all estimates sorted by position.
        The end of the parent (its own outcome) counts as an exact point with v = 1 or 0."""
        end = len(self.parent_ids)
        self.cache[end] = Estimate(end, 1, int(outcome_ok))
        pts = sorted(set(b for b in boundaries if 0 <= b < end) | {end})
        for p in pts:
            self.value(p)
        stack = list(zip(pts[:-1], pts[1:]))
        while stack:
            lo, hi = stack.pop()
            if hi - lo <= 1 or abs(self.cache[hi].v - self.cache[lo].v) <= self.jump:
                continue
            mid = (lo + hi) // 2
            self.value(mid)
            stack += [(lo, mid), (mid, hi)]
        return [self.cache[p] for p in sorted(self.cache)]

    def branch(self, pos: int, topk_ids: list[int], topk_p: list[float], *, mass: float = 0.9, tail: int = 2,
               j: int = 8, max_head: int = 8) -> dict:
        """Success rate per alternative at ``pos`` (the token index whose choice is varied)."""
        order = sorted(range(len(topk_ids)), key=lambda i: -topk_p[i])
        head, cum = [], 0.0
        for i in order:
            if cum >= mass or len(head) >= max_head:
                break
            head.append(i)
            cum += topk_p[i]
        rest = [i for i in order if i not in head]
        rng = random.Random(seed_of(self.key, "tail", pos))
        tails = []
        if rest and tail:
            w = [topk_p[i] for i in rest]
            for _ in range(min(tail, len(rest))):
                pick = rng.choices(range(len(rest)), weights=w)[0]
                tails.append(rest.pop(pick))
                w.pop(pick)
        chosen = [("head", i) for i in head] + [("tail", i) for i in tails]
        forced = [int(topk_ids[i]) for _, i in chosen for _ in range(j)]
        ok = self._run(pos, forced, "branch") if forced else []
        alts = [{"token": int(topk_ids[i]), "p": float(topk_p[i]), "kind": kind, "n": j,
                 "k": sum(ok[a * j:(a + 1) * j])} for a, (kind, i) in enumerate(chosen)]
        return {"pos": pos, "covered_mass": cum, "alts": alts}


def forking_value(alts: list[dict]) -> dict:
    """ν, C, κ from head alternatives (probability-weighted, renormalised to the covered mass), with the binomial
    noise of each rate removed: E[(p̂−p)²] = p(1−p)/n."""
    head = [a for a in alts if a["kind"] == "head"]
    m = sum(a["p"] for a in head)
    if m <= 0:
        return {"nu": math.nan, "C": math.nan, "kappa": math.nan}
    w = [a["p"] / m for a in head]
    r = [a["k"] / a["n"] for a in head]
    mean = sum(wi * ri for wi, ri in zip(w, r))
    noise = sum(wi * ri * (1 - ri) / max(a["n"] - 1, 1) for wi, ri, a in zip(w, r, head))
    nu = max(sum(wi * (ri - mean) ** 2 for wi, ri in zip(w, r)) - noise, 0.0)
    C = 1 - sum(wi ** 2 for wi in w)
    return {"nu": nu, "C": C, "kappa": nu / C if C > 0 else math.nan, "v_mean": mean}
