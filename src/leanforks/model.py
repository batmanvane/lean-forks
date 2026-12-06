"""Load a prover model with MLX for recorded generation (Entropy Trail recorder)."""
from __future__ import annotations

import mlx.core as mx
import mlx.nn as nn


def use_float32_head(model) -> None:
    """Make logits and log-softmax float32 (as in Entropy Trail D-020), for Qwen3-style models."""
    inner = getattr(model, "language_model", model)
    head = getattr(inner, "lm_head", None)
    if head is None or not isinstance(head, nn.Linear):
        raise ValueError("model has no separate lm_head; float32 head not applied")
    w = head.weight.astype(mx.float32)
    new = nn.Linear(w.shape[1], w.shape[0], bias=False)
    new.weight = w
    inner.lm_head = new
    mx.eval(new.weight)


def load(repo: str, *, float32_head: bool = True):
    from mlx_lm import load as mlx_load

    import mlx.core as mx

    mx.set_cache_limit(8 * 1024 ** 3)   # cap MLX's buffer cache (pilot 2: footprint grew to 106 GB without a cap)
    model, tokenizer = mlx_load(repo)
    if float32_head:
        use_float32_head(model)
    return model, tokenizer
