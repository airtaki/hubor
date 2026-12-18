"""Bits per character with a sliding window.

The stream is read in windows of `context` tokens that overlap by `context - stride`. The first window
scores all its targets; every later one scores only its last `stride` targets, which have at least
`context - stride` tokens before them. So every token is scored exactly once, almost always with a long
history, and models with different tokenizers are compared on the same text (Gaspar, phase 8b: a
non-overlapping evaluation rewards the tokenizer that packs more characters into the window).

Targets that are `<|endoftext|>` are not scored: the measure is the cost of the text itself, divided by
its characters.
"""

from __future__ import annotations

import math

import mlx.core as mx
import mlx.nn as nn

from .data import EOT


def windows(n: int, context: int, stride: int) -> int:
    """How many windows cover the n - 1 targets of a stream of n tokens."""
    return 1 if n - 1 <= context else math.ceil((n - 1 - context) / stride) + 1


def score(model: nn.Module, tokens: mx.array, chars: int, context: int = 1024, stride: int = 512,
          rows: int = 8) -> dict:
    n = tokens.size
    count = windows(n, context, stride)
    padded = mx.concatenate([tokens.astype(mx.int32), mx.zeros(context + 1, mx.int32)])
    offsets = mx.arange(context + 1)
    local = mx.arange(context)
    nats, scored = 0.0, 0
    for first in range(0, count, rows):
        w = mx.arange(first, min(first + rows, count))
        starts = w * stride
        x = padded[starts[:, None] + offsets[None, :]]
        inputs, targets = x[:, :-1], x[:, 1:]
        from_index = mx.where(w == 0, 0, context - stride)[:, None]
        absolute = starts[:, None] + 1 + local[None, :]
        mask = (local[None, :] >= from_index) & (absolute <= n - 1) & (targets != EOT)
        logits = model(inputs).astype(mx.float32)
        loss = nn.losses.cross_entropy(logits, targets, reduction="none")
        s, k = (loss * mask).sum(), mask.sum()
        mx.eval(s, k)
        nats += s.item()
        scored += k.item()
    bits = nats / math.log(2)
    return {"tokens": n, "scored_tokens": scored, "chars": chars, "bits": bits,
            "bits_per_char": bits / chars, "nats_per_token": nats / scored}
