"""Hubi's chat format in tokens: ChatML with Qwen-style tool calls (sources/FORMAT.md).

A dialogue is a list of messages (`role`, `content`) as `dialogues/convert.ts` writes them. It becomes

    <|endoftext|><|im_start|>system\\n{content}<|im_end|>\\n<|im_start|>user\\n{content}<|im_end|>\\n ...

- `<|endoftext|>` first, as every document started in pretraining.
- `<|im_start|>`, `<|im_end|>` and `<|endoftext|>` go in as ids. A message's text is encoded with
  `encode_special_tokens`, so the spelling `<|im_end|>` inside it stays text; the tool tags of
  hubor-v1.1 (`<tool_call>` and the rest) are not special and always become their one token.
- The mask marks the tokens the model learns to write: the content of every assistant message and the
  `<|im_end|>` after it, which teaches it where to stop. The system message, user turns, tool results
  and the role headers are context only.
- `prompt` gives the same text up to an open assistant turn, for generation.
- `NEW_TOKENS` are the ids pretraining never saw but fine-tuning uses (`<|im_start|>`, `<|im_end|>` and
  the tool tags); `UNUSED` are the ids nothing uses (padding and the reserved ids), which generation
  never writes.
"""

from __future__ import annotations

from pathlib import Path

from tokenizers import Tokenizer

REPO = Path(__file__).resolve().parents[2]
TOKENIZER = REPO / "tokenizer/hubor-v1.1/tokenizer.json"
PLAIN_TOKENIZER = REPO / "tokenizer/hubor-v1/tokenizer.json"  # spells the new tokens as ordinary text
EOT, PAD, IM_START, IM_END = 0, 1, 2, 3
NEW_TOKENS = tuple(range(2, 8))
UNUSED = (PAD, *range(8, 64))
ROLES = ("system", "user", "assistant")


def load_tokenizer(path: Path = TOKENIZER) -> Tokenizer:
    tok = Tokenizer.from_file(str(path))
    tok.encode_special_tokens = True
    if tok.token_to_id("<tool_call>") != 4:
        raise ValueError(f"{path} has no tool tags: use hubor-v1.1")
    return tok


def _text(tok: Tokenizer, text: str) -> list[int]:
    return tok.encode(text).ids if text else []


def render(tok: Tokenizer, messages: list[dict]) -> tuple[list[int], list[bool]]:
    """Token ids of a whole dialogue, and for each id whether the model learns to write it."""
    ids, mask = [EOT], [False]
    newline = _text(tok, "\n")
    for m in messages:
        if m["role"] not in ROLES:
            raise ValueError(f"unknown role {m['role']!r}")
        head = [IM_START] + _text(tok, m["role"] + "\n")
        body = _text(tok, m["content"]) + [IM_END]
        learn = m["role"] == "assistant"
        ids += head + body + newline
        mask += [False] * len(head) + [learn] * len(body) + [False] * len(newline)
    return ids, mask


def prompt(tok: Tokenizer, messages: list[dict]) -> list[int]:
    """Token ids of the messages so far and an open assistant turn, for the model to go on from."""
    ids, _ = render(tok, messages)
    return ids + [IM_START] + _text(tok, "assistant\n")
