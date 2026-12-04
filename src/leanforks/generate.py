"""Recorded generation with an optional stop string (the Entropy Trail recorder plus a stop on closing ```).

The per-token statistics are those of entropytrail.stats.token_stats; the loop mirrors
entropytrail.model.generate_recorded and adds ``stop``: generation ends after the token that completes the stop
string (finish reason "stop"). Used for the non-CoT mode, where the model would otherwise keep writing prose
after the Lean code block.
"""
from __future__ import annotations

import time

import mlx.core as mx

from entropytrail.pause import wait_if_paused
from entropytrail.stats import token_stats
from entropytrail.storage import Recording, TokenRecord


def generate(model, tokenizer, prompt_ids: list[int], *, seed: int, temperature: float, max_tokens: int,
             eos_ids: set[int], token_texts, stop: str | None = None, forced: list[int] | None = None) -> Recording:
    """Sample a continuation of ``prompt_ids``. ``forced`` tokens (if given) are fed first instead of sampled;
    their statistics are recorded like sampled ones (used for fork rollouts)."""
    from mlx_lm.generate import generate_step
    from mlx_lm.sample_utils import make_sampler

    mx.random.seed(seed)
    t0, paused = time.monotonic(), 0.0
    ids: list[int] = []
    stats = []
    finish = "max_tokens"
    forced = list(forced or [])
    base = make_sampler(temp=temperature)

    calls = [0]  # generate_step samples token n+1 before it yields token n, so count sampler calls

    def sampler(logprobs):
        i = calls[0]
        calls[0] += 1
        if i < len(forced):
            return mx.array([forced[i]])
        return base(logprobs)

    tail = ""
    for token, logprobs in generate_step(mx.array(prompt_ids), model, max_tokens=max_tokens, sampler=sampler):
        token = int(token)
        ids.append(token)
        stats.append(token_stats(logprobs, token))
        paused += wait_if_paused()
        if token in eos_ids:
            finish = "eos"
            break
        if stop is not None:
            tail = (tail + tokenizer.decode([token]))[-64:]
            if stop in tail:
                finish = "stop"
                break

    n_text = len(ids) - 1 if finish == "eos" else len(ids)
    texts = token_texts(ids[:n_text]) + [""] * (len(ids) - n_text)
    records, off = [], 0
    for pos, (tid, txt, st) in enumerate(zip(ids, texts, stats)):
        records.append(TokenRecord(pos=pos, token_id=tid, text=txt, char_offset=off, stats=st))
        off += len(txt)
    return Recording(prompt_ids=list(prompt_ids), tokens=records, text="".join(texts),
                     finish_reason=finish, seconds=time.monotonic() - t0 - paused)
