"""Model and kernel adapters for ``value.ValueTracer`` (plan v2, core A/B; P-001 batched generation).

``mlx_sampler`` turns ``generate_batch`` into a batched ``Sampler``: the prompt is the problem's non-CoT prompt plus
the parent's prefix, row i gets ``forced[i]`` as its first generated token, sampling at T = 1 until the closing fence.
``lean_check`` and ``lean_assemble`` connect the batch checker and the statement-from-the-dataset assembly.
"""
from __future__ import annotations

from typing import Callable

from leanforks import prover
from leanforks.generate import generate_batch


def mlx_sampler(model, tokenizer, prompt_ids: list[int], *, eos_ids: set[int], token_texts, temperature: float = 1.0,
                max_tokens: int = 1536, max_batch: int = 40, stop: str = "```") -> Callable:
    """Rows beyond ``max_batch`` are split into several batches (seeds seed, seed + 1, ...)."""
    def sample(prefix_ids: list[int], forced: list[int | None], seed: int) -> list[list[int]]:
        rows: list[list[int]] = []
        budget = max(max_tokens - len(prefix_ids), 1)
        for c, start in enumerate(range(0, len(forced), max_batch)):
            part = forced[start:start + max_batch]
            recs = generate_batch(model, tokenizer, list(prompt_ids) + list(prefix_ids), len(part), seed=seed + c,
                                  temperature=temperature, max_tokens=budget, eos_ids=eos_ids,
                                  token_texts=token_texts, stop=stop, forced_first=part)
            rows += [list(prefix_ids) + [t.token_id for t in r.tokens if t.token_id not in eos_ids] for r in recs]
        return rows
    return sample


def lean_assemble(tokenizer, formal_statement: str) -> Callable[[list[int]], str | None]:
    def assemble(ids: list[int]) -> str | None:
        return prover.assemble(formal_statement, tokenizer.decode(ids), "noncot")[0]
    return assemble


def lean_check(workers: int = 4, timeout_per_proof: float = 120.0) -> Callable[[list[str]], list[bool]]:
    from leanforks.lean import check_many

    def check(files: list[str]) -> list[bool]:
        return [bool(v["ok"]) for v in check_many(files, workers=workers, timeout_per_proof=timeout_per_proof)]
    return check
