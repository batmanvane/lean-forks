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


def generate_batch(model, tokenizer, prompt_ids: list[int], n: int, *, seed: int, temperature: float,
                   max_tokens: int, eos_ids: set[int], token_texts, stop: str | None = None,
                   forced_first: list[int | None] | None = None) -> list[Recording]:
    """``n`` continuations of the same prompt in one batch (decoding is memory-bound, so a batch of n costs little
    more than one sequence). Row i optionally gets ``forced_first[i]`` as its first token instead of a sample.
    Rows stop independently (eos / stop string / max_tokens); the batch runs until all rows stopped. Statistics per
    token as in ``generate`` (from the untempered log-probs). Randomness: one seed for the batch."""
    from mlx_lm.models.cache import make_prompt_cache
    from mlx_lm.sample_utils import make_sampler

    from entropytrail.stats import TokenStats, token_stats_batch

    mx.random.seed(seed)
    t0, paused = time.monotonic(), 0.0
    sampler = make_sampler(temp=temperature)
    cache = make_prompt_cache(model)
    logits = model(mx.array([prompt_ids] * n), cache=cache)[:, -1, :]
    ids: list[list[int]] = [[] for _ in range(n)]
    stats: list[list] = [[] for _ in range(n)]
    finish = ["max_tokens"] * n
    alive = [True] * n
    tails = [""] * n
    forced_first = forced_first or [None] * n
    for step in range(max_tokens):
        logprobs = logits - mx.logsumexp(logits, axis=-1, keepdims=True)
        y = sampler(logprobs)
        if step == 0 and any(f is not None for f in forced_first):
            y = mx.array([int(f) if f is not None else int(t) for f, t in zip(forced_first, y.tolist())])
        b = token_stats_batch(logprobs, y)
        ys = y.tolist()
        for i in range(n):
            if not alive[i]:
                continue
            tok = int(ys[i])
            ids[i].append(tok)
            stats[i].append(TokenStats(H=float(b["H"][i]), S=float(b["S"][i]), varentropy=float(b["varentropy"][i]),
                                       margin=float(b["margin"][i]), topk_ids=b["topk_ids"][i],
                                       topk_logp2=b["topk_logp2"][i]))
            if tok in eos_ids:
                finish[i], alive[i] = "eos", False
            elif stop is not None:
                tails[i] = (tails[i] + tokenizer.decode([tok]))[-64:]
                if stop in tails[i]:
                    finish[i], alive[i] = "stop", False
        if not any(alive):
            break
        paused += wait_if_paused()
        logits = model(y[:, None], cache=cache)[:, -1, :]
    seconds = time.monotonic() - t0 - paused
    out = []
    for i in range(n):
        n_text = len(ids[i]) - 1 if finish[i] == "eos" else len(ids[i])
        texts = token_texts(ids[i][:n_text]) + [""] * (len(ids[i]) - n_text)
        records, off = [], 0
        for pos, (tid, txt, st) in enumerate(zip(ids[i], texts, stats[i])):
            records.append(TokenRecord(pos=pos, token_id=tid, text=txt, char_offset=off, stats=st))
            off += len(txt)
        out.append(Recording(prompt_ids=list(prompt_ids), tokens=records, text="".join(texts),
                             finish_reason=finish[i], seconds=seconds))
    # free the batch's KV cache: MLX keeps freed buffers in its cache, which grew to 106 GB in pilot 2
    del cache, logits
    mx.clear_cache()
    return out
