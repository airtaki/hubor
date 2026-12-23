"""Fine-tunes a pretrained HUBOR model on Hubi's dialogues (phase 9 of PLAN.md).

    uv run python -I -m hubor_model.finetune --data ~/data/hubor/work/sft/<run> --base <checkpoint> \\
        --out ~/data/hubor/work/finetune/<name> --label "..."

`--data` is a folder `dialogues/convert.ts` wrote (`train.jsonl`, `valid.jsonl`, `manifest.json`).
`--base` is a pretraining checkpoint (`master.safetensors`, float32; the model settings come from the
run's `run.json`) or a snapshot (`model.safetensors` with `config.json`).

- **Format:** every dialogue is rendered with `chat.render` (ChatML, tokenizer hubor-v1.1). The loss is
  on Hubi's turns only: the content of every assistant message and the `<|im_end|>` after it.
- **Whole model:** every weight is trained, as float32 master weights with bfloat16 passes, as in
  pretraining. AdamW with gradient clipping; the optimizer starts fresh.
- **New tokens:** pretraining never saw `<|im_start|>`, `<|im_end|>` and the tool tags (ids 2 to 7),
  so their input rows are near zero (weight decay) and their output rows all alike. Before training,
  each gets the mean of the rows of the tokens that spell it as plain text (hubor-v1), in both the
  embedding and the output layer (`--new-tokens spelling`, the default; `keep` leaves them). An opening
  and a closing tag spell nearly alike, so `spelling-noise` adds to each row a random part as long as an
  ordinary row, which sets them apart.
- **Learning rate:** linear warmup, then a cosine decay to zero at the end of the last epoch.
- **Batches:** `--batch` dialogues per step, in a new random order every epoch, each batch padded to
  its longest dialogue (rounded up to a multiple of 64 tokens). A dialogue longer than the context
  stops the run before training.
- **Evaluation:** before training and after every epoch, the loss on the held-out dialogues (`valid`),
  in nats per learned token. Every epoch is saved as a snapshot `epoch-<n>` that `generate` loads
  (bfloat16 weights, `config.json`, `tokenizer.json`); `summary.json` names the epoch with the lowest
  held-out loss.
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import math
import platform
import random
import shutil
import subprocess
import sys
import time
from pathlib import Path

import mlx.core as mx
import mlx.nn as nn
import mlx.optimizers as optim
from mlx.utils import tree_map
from tokenizers import Tokenizer

from .chat import NEW_TOKENS, PAD, PLAIN_TOKENIZER, TOKENIZER, load_tokenizer, render
from .model import Model, ModelArgs, count_params

REPO = Path(__file__).resolve().parents[2]
PAD_TO = 64


# ---------------------------------------------------------------- base model
def model_args(config: dict) -> ModelArgs:
    fields = set(ModelArgs.__dataclass_fields__)
    return ModelArgs(**{k: v for k, v in config.items() if k in fields})


def load_base(path: Path) -> tuple[Model, dict]:
    """The model to start from, in float32, and what is known about it."""
    if (path / "master.safetensors").exists():
        run = json.loads((path.parent.parent / "run.json").read_text(encoding="utf-8"))
        weights, config = path / "master.safetensors", run["model"]
        about = {"kind": "checkpoint", **json.loads((path / "state.json").read_text(encoding="utf-8"))}
        about.pop("batches", None)
    elif (path / "model.safetensors").exists():
        weights, config = path / "model.safetensors", json.loads((path / "config.json").read_text(encoding="utf-8"))
        about = {"kind": "snapshot"}
    else:
        raise SystemExit(f"{path} has neither master.safetensors nor model.safetensors")
    model = Model(model_args(config))
    model.load_weights(str(weights))
    model.set_dtype(mx.float32)
    return model, {"path": str(path), **about}


def max_cosine(rows: mx.array) -> float:
    """The highest cosine similarity between two different rows."""
    n = rows / mx.maximum(mx.linalg.norm(rows, axis=1, keepdims=True), 1e-12)
    cos = n @ n.T - 2 * mx.eye(rows.shape[0])
    return round(mx.max(cos).item(), 4)


def init_new_tokens(model: Model, tok: Tokenizer, plain: Tokenizer, noise: bool = False) -> dict:
    """Gives each of `NEW_TOKENS` the mean of the rows of its spelling's tokens, in the embedding and the
    output layer, with `noise` plus a random part as long as an ordinary row of that layer (the random
    state is `mx.random`'s), and says what was done."""
    idx = mx.array(NEW_TOKENS)
    emb, out = mx.array(model.model.embed_tokens.weight), mx.array(model.lm_head.weight)
    before = {"embedding_norms": [round(x, 4) for x in mx.linalg.norm(emb[idx], axis=1).tolist()],
              "output_max_cosine": max_cosine(out[idx])}
    spelling = {}
    for i in NEW_TOKENS:
        name = tok.id_to_token(i)
        pieces = plain.encode(name).ids
        if not pieces or min(pieces) < 64:
            raise ValueError(f"{name} does not spell as ordinary tokens: {pieces}")
        spelling[name] = pieces
        emb[i] = emb[mx.array(pieces)].mean(axis=0)
        out[i] = out[mx.array(pieces)].mean(axis=0)
    if noise:
        for m in (emb, out):
            length = mx.linalg.norm(m[64:], axis=1).mean()
            r = mx.random.normal((len(NEW_TOKENS), m.shape[1]))
            m[idx] = m[idx] + r / mx.linalg.norm(r, axis=1, keepdims=True) * length
    model.model.embed_tokens.weight, model.lm_head.weight = emb, out
    after = {"embedding_norms": [round(x, 4) for x in mx.linalg.norm(emb[idx], axis=1).tolist()],
             "output_max_cosine": max_cosine(out[idx])}
    return {"spelling": spelling, "before": before, "after": after}


# ---------------------------------------------------------------- data
def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def encode(tok, dialogues: list[dict], context: int) -> list[tuple[str, list[int], list[bool]]]:
    out, too_long = [], []
    for d in dialogues:
        ids, mask = render(tok, d["messages"])
        if len(ids) - 1 > context:
            too_long.append(f"{d['id']} ({len(ids)} tokens)")
        out.append((d["id"], ids, mask))
    if too_long:
        raise SystemExit(f"longer than the context of {context} tokens: {', '.join(too_long)}")
    return out


def make_batch(items: list[tuple[str, list[int], list[bool]]], context: int) -> tuple[mx.array, mx.array, mx.array]:
    """Inputs, targets and target weights (1 where the model learns the token), padded."""
    longest = max(len(ids) for _, ids, _ in items) - 1
    n = min(context, PAD_TO * math.ceil(longest / PAD_TO))
    x, y, w = [], [], []
    for _, ids, mask in items:
        k = len(ids) - 1
        x.append(ids[:-1] + [PAD] * (n - k))
        y.append(ids[1:] + [PAD] * (n - k))
        w.append([1.0 if m else 0.0 for m in mask[1:]] + [0.0] * (n - k))
    return mx.array(x, dtype=mx.int32), mx.array(y, dtype=mx.int32), mx.array(w, dtype=mx.float32)


def batches(items: list, size: int, rng: random.Random | None) -> list[list]:
    order = list(items)
    if rng is not None:
        rng.shuffle(order)
    return [order[i:i + size] for i in range(0, len(order), size)]


# ---------------------------------------------------------------- training
def lr_at(step: int, peak: float, warmup: int, total: int) -> float:
    """Learning rate of step `step` (counted from 0): linear warmup, then cosine to zero at `total`."""
    if step < warmup:
        return peak * (step + 1) / warmup
    progress = (step - warmup) / max(1, total - warmup)
    return peak * 0.5 * (1 + math.cos(math.pi * min(1.0, progress)))


def token_losses(model: Model, x: mx.array, y: mx.array, w: mx.array) -> tuple[mx.array, mx.array]:
    """Sum of the losses of the learned tokens, and their count."""
    ce = nn.losses.cross_entropy(model(x).astype(mx.float32), y, reduction="none")
    return (ce * w).sum(), w.sum()


def evaluate(model: Model, items: list, size: int, context: int) -> dict:
    total, count = 0.0, 0.0
    for batch in batches(items, size, None):
        s, c = token_losses(model, *make_batch(batch, context))
        total, count = total + s.item(), count + c.item()
    return {"loss": total / count, "tokens": int(count)}


class Trainer:
    """Float32 master weights, a bfloat16 copy for the passes, AdamW, gradient clipping."""

    def __init__(self, master: Model, lr: float, weight_decay: float, clip: float = 1.0):
        self.master, self.clip = master, clip
        self.model = Model(master.args)
        self.model.set_dtype(mx.bfloat16)
        self.sync()
        self.optimizer = optim.AdamW(learning_rate=lr, betas=[0.9, 0.95], weight_decay=weight_decay)

        def loss_fn(params: dict, x: mx.array, y: mx.array, w: mx.array) -> mx.array:
            self.model.update(tree_map(lambda p: p.astype(mx.bfloat16), params))
            s, c = token_losses(self.model, x, y, w)
            return s / mx.maximum(c, 1)

        self.grad_fn = mx.value_and_grad(loss_fn)

    def sync(self) -> Model:
        self.model.update(tree_map(lambda p: p.astype(mx.bfloat16), self.master.parameters()))
        return self.model

    def step(self, x: mx.array, y: mx.array, w: mx.array, lr: float) -> tuple[float, float]:
        self.optimizer.learning_rate = lr
        loss, grads = self.grad_fn(self.master.trainable_parameters(), x, y, w)
        grads, norm = optim.clip_grad_norm(grads, self.clip)
        self.optimizer.update(self.master, grads)
        mx.eval(self.master.parameters(), self.optimizer.state, loss, norm)
        return loss.item(), norm.item()


def save_snapshot(path: Path, model: Model, tokenizer: Path, evaluation: dict) -> None:
    path.mkdir(parents=True, exist_ok=True)
    model.save_weights(str(path / "model.safetensors"))
    (path / "config.json").write_text(json.dumps(model.args.hf_config(), indent=2) + "\n", encoding="utf-8")
    shutil.copy(tokenizer, path / "tokenizer.json")
    (path / "eval.json").write_text(json.dumps(evaluation, indent=2) + "\n", encoding="utf-8")


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def git_commit() -> str:
    r = subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True)
    dirty = subprocess.run(["git", "-C", str(REPO), "status", "--porcelain"], capture_output=True, text=True).stdout
    return r.stdout.strip() + ("-dirty" if dirty.strip() else "")


def run(args: argparse.Namespace) -> dict:
    out: Path = args.out
    if (out / "run.json").exists():
        sys.exit(f"{out} has a run already: use another --out")
    mx.random.seed(args.seed)
    rng = random.Random(args.seed)
    tok = load_tokenizer(args.tokenizer)
    master, base = load_base(args.base)
    a = master.args
    if tok.get_vocab_size() != a.vocab_size:
        sys.exit(f"tokenizer has {tok.get_vocab_size():,} tokens, the model {a.vocab_size:,}")
    new_tokens = None
    if args.new_tokens in ("spelling", "spelling-noise"):
        plain = Tokenizer.from_file(str(PLAIN_TOKENIZER))
        plain.encode_special_tokens = True
        new_tokens = init_new_tokens(master, tok, plain, noise=args.new_tokens == "spelling-noise")
    context = a.max_position_embeddings
    train = encode(tok, read_jsonl(args.data / "train.jsonl"), context)
    valid = encode(tok, read_jsonl(args.data / "valid.jsonl"), context)
    steps_per_epoch = math.ceil(len(train) / args.batch)
    total = steps_per_epoch * args.epochs
    warmup = max(1, round(args.warmup * total))
    trainer = Trainer(master, args.lr, args.weight_decay)

    out.mkdir(parents=True, exist_ok=True)
    manifest = args.data / "manifest.json"
    record = {"label": args.label, "startedAt": datetime.datetime.now().isoformat(timespec="seconds"),
              "base": base, "model": a.hf_config(), "params": count_params(master)[0],
              "settings": {k: (str(v) if isinstance(v, Path) else v) for k, v in vars(args).items() if k != "func"},
              "data": {"folder": str(args.data),
                       "manifest": json.loads(manifest.read_text(encoding="utf-8")) if manifest.exists() else None,
                       "train_dialogues": len(train), "valid_dialogues": len(valid),
                       "train_tokens": sum(len(ids) for _, ids, _ in train),
                       "train_learned_tokens": sum(sum(m) for _, _, m in train),
                       "longest": max(len(ids) for _, ids, _ in train + valid)},
              "tokenizer": {"path": str(args.tokenizer), "sha256": sha256(args.tokenizer)},
              "new_tokens": new_tokens,
              "steps_per_epoch": steps_per_epoch, "total_steps": total, "warmup_steps": warmup,
              "git": git_commit(),
              "versions": {"python": sys.version.split()[0], "mlx": mx.__version__, "platform": platform.platform()}}
    (out / "run.json").write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    progress = (out / "progress.jsonl").open("a", encoding="utf-8")

    def log(line: dict) -> None:
        progress.write(json.dumps(line) + "\n")
        progress.flush()

    def held_out(epoch: int, train_loss: float | None) -> dict:
        ev = evaluate(trainer.sync(), valid, args.batch, context)
        line = {"event": "eval", "epoch": epoch, "step": step_n, "valid_loss": round(ev["loss"], 4),
                "valid_tokens": ev["tokens"], "train_loss": None if train_loss is None else round(train_loss, 4)}
        log(line)
        print(f"epoch {epoch}: held-out loss {ev['loss']:.4f}"
              + ("" if train_loss is None else f", training loss {train_loss:.4f}"), flush=True)
        return line

    print(f"{len(train)} training and {len(valid)} held-out dialogues, {args.epochs} epochs of {steps_per_epoch} steps, "
          f"peak learning rate {args.lr:g}", flush=True)
    step_n, started = 0, time.time()
    epochs = [held_out(0, None)]
    for epoch in range(1, args.epochs + 1):
        losses = []
        for batch in batches(train, args.batch, rng):
            lr = lr_at(step_n, args.lr, warmup, total)
            loss, norm = trainer.step(*make_batch(batch, context), lr)
            step_n += 1
            losses.append(loss)
            log({"step": step_n, "epoch": epoch, "loss": round(loss, 4), "grad_norm": round(norm, 3), "lr": lr,
                 "seconds": round(time.time() - started, 1)})
        line = held_out(epoch, sum(losses) / len(losses))
        epochs.append(line)
        save_snapshot(out / f"epoch-{epoch}", trainer.model, args.tokenizer,
                      {"epoch": epoch, "step": step_n, "valid_loss": line["valid_loss"], "train_loss": line["train_loss"]})
    best = min(epochs[1:], key=lambda e: e["valid_loss"])
    summary = {"epochs": epochs, "best_epoch": best["epoch"], "best_valid_loss": best["valid_loss"],
               "seconds": round(time.time() - started), "finishedAt": datetime.datetime.now().isoformat(timespec="seconds")}
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    progress.close()
    print(f"best: epoch {best['epoch']} (held-out loss {best['valid_loss']:.4f}), in {out / ('epoch-' + str(best['epoch']))}",
          flush=True)
    return summary


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", type=Path, required=True, help="a folder of dialogues/convert.ts")
    ap.add_argument("--base", type=Path, required=True, help="a pretraining checkpoint or snapshot folder")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--tokenizer", type=Path, default=TOKENIZER)
    ap.add_argument("--epochs", type=int, default=4)
    ap.add_argument("--lr", type=float, default=3e-5, help="peak learning rate")
    ap.add_argument("--warmup", type=float, default=0.1, help="share of the steps spent warming up")
    ap.add_argument("--batch", type=int, default=8, help="dialogues per step")
    ap.add_argument("--weight-decay", type=float, default=0.0)
    ap.add_argument("--new-tokens", choices=("spelling", "spelling-noise", "keep"), default="spelling",
                    help="start the rows of ids 2 to 7 from their spelling (with a random part), or keep them")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--label", default="")
    run(ap.parse_args())


if __name__ == "__main__":
    main()
