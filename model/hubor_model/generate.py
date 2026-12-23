"""Continues a Hungarian text with a trained HUBOR model, to try a model by hand.

    uv run python -I -m hubor_model.generate "Tegnap este, amikor hazaértem,"
    uv run python -I -m hubor_model.generate            # interactive: one beginning per line

The model is a base model: it continues text, it does not answer questions. `--weights` is a folder with
`model.safetensors` and `config.json` as `train.py` writes them; the default is the best model so far.
The tokenizer is the `tokenizer.json` in or next to the weights folder if there is one, else `hubor-v1`.

Sampling: temperature, then nucleus (top-p) sampling; temperature 0 always takes the most likely token.
Generation stops at `<|endoftext|>` or after `--tokens` tokens. There is no key/value cache: every step
runs the whole text again, which is fast enough for short tries with the small models.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Callable, Iterator
from pathlib import Path

import mlx.core as mx
from tokenizers import Tokenizer

from .chat import UNUSED
from .data import EOT
from .model import Model, ModelArgs

REPO = Path(__file__).resolve().parents[2]
DEFAULT_WEIGHTS = Path.home() / "data/hubor/work/tokenizer/2026-12-17-211637/bpe-32768/weights-4h-seed0"
DEFAULT_TOKENIZER = REPO / "tokenizer/hubor-v1/tokenizer.json"


def load_model(weights: Path) -> Model:
    cfg = json.loads((weights / "config.json").read_text(encoding="utf-8"))
    fields = set(ModelArgs.__dataclass_fields__)
    model = Model(ModelArgs(**{k: v for k, v in cfg.items() if k in fields}))
    model.load_weights(str(weights / "model.safetensors"))
    model.set_dtype(mx.bfloat16)
    model.eval()
    return model


def load_tokenizer(weights: Path, given: Path | None) -> Tokenizer:
    nearby = [p for p in (weights / "tokenizer.json", weights.parent / "tokenizer.json") if p.exists()]
    path = given or (nearby[0] if nearby else DEFAULT_TOKENIZER)
    tok = Tokenizer.from_file(str(path))
    tok.encode_special_tokens = True  # a special token's spelling in the prompt stays text, as in training
    return tok


def sample_next(logits: mx.array, temperature: float, top_p: float, banned: tuple[int, ...] = ()) -> int:
    """One token id from the logits of the last position, never one of `banned`."""
    logits = logits.astype(mx.float32)
    if banned:
        logits[mx.array(banned)] = -mx.inf
    if temperature <= 0:
        return int(mx.argmax(logits).item())
    probs = mx.softmax(logits / temperature)
    if top_p < 1:
        order = mx.argsort(-probs)
        sorted_probs = probs[order]
        before = mx.cumsum(sorted_probs) - sorted_probs  # probability mass of the more likely tokens
        kept = mx.where(before < top_p, sorted_probs, 0)
        choice = int(mx.random.categorical(mx.log(kept)).item())
        return int(order[choice].item())
    return int(mx.random.categorical(mx.log(probs)).item())


def generate(model: Callable[[mx.array], mx.array], prompt_ids: list[int], max_tokens: int,
             temperature: float, top_p: float, context: int, banned: tuple[int, ...] = UNUSED) -> Iterator[int]:
    """New token ids one by one, until the end-of-text token or `max_tokens`; never one of `banned`."""
    ids = [EOT] + prompt_ids
    for _ in range(max_tokens):
        logits = model(mx.array([ids[-context:]]))[0, -1]
        nxt = sample_next(logits, temperature, top_p, banned)
        if nxt == EOT:
            return
        ids.append(nxt)
        yield nxt


def text_pieces(tok: Tokenizer, ids: Iterator[int]) -> Iterator[str]:
    """The new text after each token. A character split across tokens waits for its last byte."""
    done, so_far = "", []
    for i in ids:
        so_far.append(i)
        text = tok.decode(so_far)
        if text.endswith("\ufffd"):
            continue
        yield text[len(done):]
        done = text


def run(model: Model, tok: Tokenizer, prompt: str, args: argparse.Namespace) -> None:
    print(prompt, end="", flush=True)
    ids = tok.encode(prompt).ids
    for piece in text_pieces(tok, generate(model, ids, args.tokens, args.temperature, args.top_p, model.args.max_position_embeddings)):
        print(piece, end="", flush=True)
    print("\n", flush=True)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("prompt", nargs="?", help="the beginning of the text; without it, read beginnings line by line")
    ap.add_argument("--weights", type=Path, default=DEFAULT_WEIGHTS)
    ap.add_argument("--tokenizer", type=Path, help="default: tokenizer.json in or next to the weights folder, else hubor-v1")
    ap.add_argument("--tokens", type=int, default=200, help="at most this many new tokens")
    ap.add_argument("--temperature", type=float, default=0.8)
    ap.add_argument("--top-p", type=float, default=0.95)
    ap.add_argument("--seed", type=int, help="for repeatable samples")
    args = ap.parse_args()
    if args.seed is not None:
        mx.random.seed(args.seed)
    model = load_model(args.weights)
    tok = load_tokenizer(args.weights, args.tokenizer)
    if tok.get_vocab_size() != model.args.vocab_size:
        sys.exit(f"tokenizer has {tok.get_vocab_size():,} tokens, the model {model.args.vocab_size:,}")
    if args.prompt is not None:
        run(model, tok, args.prompt, args)
        return
    print(f"{args.weights}\nType the beginning of a text and press Enter; an empty line or Ctrl-D ends.\n", flush=True)
    for line in sys.stdin:
        if not line.strip():
            break
        run(model, tok, line.rstrip("\n"), args)


if __name__ == "__main__":
    main()
