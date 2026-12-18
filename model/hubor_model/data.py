"""Token streams for training and evaluation.

A stream is one flat array of token ids: every document starts with `<|endoftext|>` (id 0) followed by
its tokens. Text that happens to contain a special token's spelling (`<|im_start|>` in a web page) is
encoded as plain text, never as the special token. Streams are saved as `.npy` (uint16, so vocabularies
up to 65,536) with a `.json` beside them giving their documents, characters and tokens.
"""

from __future__ import annotations

import array
import json
from collections.abc import Iterable
from pathlib import Path

import mlx.core as mx
from tokenizers import Tokenizer

EOT = 0
BATCH_DOCS = 2000


def encode_stream(tok: Tokenizer, batches: Iterable[list[str]]) -> tuple[array.array, dict]:
    if tok.get_vocab_size() > 65_536:
        raise ValueError("streams are uint16: the vocabulary must be at most 65,536 tokens")
    tok.encode_special_tokens = True
    out, docs, chars = array.array("H"), 0, 0
    for texts in batches:
        for i in range(0, len(texts), BATCH_DOCS):
            part = texts[i:i + BATCH_DOCS]
            for e in tok.encode_batch_fast(part):
                out.append(EOT)
                out.extend(e.ids)
            docs += len(part)
            chars += sum(len(t) for t in part)
    tok.encode_special_tokens = False
    return out, {"docs": docs, "chars": chars, "tokens": len(out)}


def save_stream(path: Path, tokens: array.array, meta: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    mx.save(str(path.with_suffix(".npy")), mx.array(memoryview(tokens)))
    path.with_suffix(".json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")


def load_stream(path: Path) -> tuple[mx.array, dict]:
    return mx.load(str(path.with_suffix(".npy"))), json.loads(path.with_suffix(".json").read_text())


class Batches:
    """Training batches from a stream cut into windows of context + 1 tokens, visited in a fixed random
    order (seeded), so no window repeats before all have been seen."""

    def __init__(self, tokens: mx.array, context: int, rows: int, seed: int):
        self.tokens, self.context, self.rows = tokens, context, rows
        self.windows = (tokens.size - 1) // context
        self.order = mx.random.permutation(self.windows, key=mx.random.key(seed))
        self.offsets = mx.arange(context + 1)
        self.next = 0
        self.epoch = 0

    def __call__(self) -> tuple[mx.array, mx.array]:
        if self.next + self.rows > self.windows:
            self.next, self.epoch = 0, self.epoch + 1
        starts = self.order[self.next:self.next + self.rows] * self.context
        self.next += self.rows
        w = self.tokens[starts[:, None] + self.offsets[None, :]].astype(mx.int32)
        return w[:, :-1], w[:, 1:]
