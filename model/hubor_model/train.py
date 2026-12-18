"""Trains a HUBOR model on a token stream for a fixed time and measures it (phase 5, later phases 7 and 8).

    uv run python -I -m hubor_model.train --stream <dir> --shape 125m --minutes 60 --seed 0 --out <dir>

`--stream` is a folder from `tokenizer.py prepare`: `train.npy` and one validation stream per source.
Training uses float32 master weights with the forward and backward pass in bfloat16 (as measured in
experiments/compute-budget), AdamW, gradient clipping and gradient accumulation. The learning rate
warms up, then follows a cosine to a tenth of its peak at the last step; the last step is set from the
measured speed so the schedule ends when the time budget does. Evaluation time is not counted.

Writes `run.json`, `progress.jsonl` and `eval.json` to `--out`, and the final weights (bfloat16
safetensors, Hugging Face names) with `config.json` to `--weights` if given.
"""

from __future__ import annotations

import argparse
import datetime
import json
import math
import platform
import sys
import time
from functools import partial
from pathlib import Path

import mlx.core as mx
import mlx.nn as nn
import mlx.optimizers as optim
from mlx.utils import tree_flatten, tree_map

from .data import Batches, load_stream
from .evaluate import score
from .model import SHAPES, Model, ModelArgs, count_params

SOURCES = ("fineweb2_hq", "wikipedia", "parlamint")


def init_weights(model: Model, std: float = 0.02) -> None:
    """Normal(0, std) for every matrix, with the projections that write into the residual stream scaled
    by 1/sqrt(2 × layers), as in GPT-2; norms stay at one."""
    layers = model.args.num_hidden_layers
    keys = mx.random.split(mx.random.key(int(mx.random.randint(0, 2**31 - 1).item())), len(tree_flatten(model.parameters())))
    new = {}
    for i, (name, p) in enumerate(tree_flatten(model.parameters())):
        if p.ndim == 1:
            continue
        s = std / math.sqrt(2 * layers) if name.endswith(("o_proj.weight", "down_proj.weight")) else std
        new[name] = mx.random.normal(p.shape, key=keys[i]) * s
    model.load_weights(list(new.items()), strict=False)


def lr_at(step: int, peak: float, warmup: int, last: int) -> float:
    if step < warmup:
        return peak * (step + 1) / warmup
    t = min(1.0, (step - warmup) / max(1, last - warmup))
    return peak * (0.1 + 0.9 * 0.5 * (1 + math.cos(math.pi * t)))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--stream", type=Path, required=True)
    ap.add_argument("--shape", choices=sorted(SHAPES), default="125m")
    ap.add_argument("--minutes", type=float, required=True)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--context", type=int, default=1024)
    ap.add_argument("--micro", type=int, default=4, help="rows per forward pass")
    ap.add_argument("--accum", type=int, default=4, help="forward passes per step")
    ap.add_argument("--lr", type=float, default=6e-4)
    ap.add_argument("--warmup", type=int, default=300)
    ap.add_argument("--eval-every", type=float, default=10, help="minutes between quick evaluations")
    ap.add_argument("--quick-chars", type=int, default=1_000_000, help="web validation characters in a quick evaluation")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--weights", type=Path)
    ap.add_argument("--label", default="")
    args = ap.parse_args()

    stream_meta = json.loads((args.stream / "stream.json").read_text())
    vocab = stream_meta["vocab_size"]
    a = ModelArgs(vocab_size=vocab, max_position_embeddings=args.context, **SHAPES[args.shape])
    mx.random.seed(args.seed)
    model = Model(a)  # bfloat16 copy for the passes
    init_weights(model)
    master = Model(a)  # float32 weights the optimizer updates
    master.update(tree_map(lambda p: p.astype(mx.float32), model.parameters()))
    model.set_dtype(mx.bfloat16)
    mx.eval(model.parameters(), master.parameters())
    total, non_embedding = count_params(model)

    optimizer = optim.AdamW(learning_rate=args.lr, betas=[0.9, 0.95], weight_decay=0.1)

    def loss_fn(params: dict, x: mx.array, y: mx.array) -> mx.array:
        model.update(tree_map(lambda p: p.astype(mx.bfloat16), params))
        return nn.losses.cross_entropy(model(x).astype(mx.float32), y, reduction="mean")

    grad_fn = mx.value_and_grad(loss_fn)
    state = [master.state, model.state, optimizer.state]

    @partial(mx.compile, inputs=state, outputs=state)
    def step(x: mx.array, y: mx.array) -> tuple[mx.array, mx.array]:
        loss_sum, grads = None, None
        for i in range(args.accum):
            loss, g = grad_fn(master.trainable_parameters(), x[i], y[i])
            grads = g if grads is None else tree_map(mx.add, grads, g)
            loss_sum = loss if loss_sum is None else loss_sum + loss
        grads, norm = optim.clip_grad_norm(tree_map(lambda g: g / args.accum, grads), 1.0)
        optimizer.update(master, grads)
        return loss_sum / args.accum, norm

    train_tokens, _ = load_stream(args.stream / "train")
    batches = Batches(train_tokens, args.context, args.micro * args.accum, args.seed)
    quick_tokens, quick_meta = load_stream(args.stream / "validation-fineweb2_hq")
    quick_n = min(quick_tokens.size, round(args.quick_chars / quick_meta["chars"] * quick_tokens.size))
    quick = quick_tokens[:quick_n]
    quick_chars = round(quick_meta["chars"] * quick_n / quick_tokens.size)  # approximate, same for every quick eval

    def quick_eval() -> float:
        model.update(tree_map(lambda p: p.astype(mx.bfloat16), master.parameters()))
        return score(model, quick, quick_chars, args.context, args.context // 2)["bits_per_char"]

    args.out.mkdir(parents=True, exist_ok=True)
    started = datetime.datetime.now()
    record = {"label": args.label, "startedAt": started.isoformat(timespec="seconds"), "stream": str(args.stream),
              "stream_meta": stream_meta, "model": a.hf_config(), "params": total, "non_embedding_params": non_embedding,
              "settings": {k: (str(v) if isinstance(v, Path) else v) for k, v in vars(args).items()},
              "tokens_per_step": args.micro * args.accum * args.context,
              "versions": {"python": sys.version.split()[0], "mlx": mx.__version__, "platform": platform.platform()}}
    (args.out / "run.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    progress = (args.out / "progress.jsonl").open("w", encoding="utf-8")
    print(f"{args.shape} with {vocab:,} tokens: {total / 1e6:.1f}M parameters, {args.minutes} min", flush=True)

    budget = args.minutes * 60
    trained, last_step, s = 0.0, None, 0
    next_eval = args.eval_every * 60
    window_started, window_steps = None, 0
    while True:
        optimizer.learning_rate = lr_at(s, args.lr, args.warmup, last_step or 10**9)
        x, y = batches()
        shape = (args.accum, args.micro, args.context)
        t0 = time.perf_counter()
        loss, norm = step(x.reshape(shape), y.reshape(shape))
        mx.eval(state, loss, norm)
        trained += time.perf_counter() - t0
        s += 1
        if s == 100:
            window_started, window_steps = trained, 0
        elif window_started is not None:
            window_steps += 1
        if s == args.warmup and window_steps:
            per_step = (trained - window_started) / window_steps
            last_step = s + int((budget - trained) / per_step)
            print(f"step {s}: {per_step * 1000:.0f} ms per step, last step set to {last_step:,}", flush=True)
        line = None
        if s % 100 == 0 or s == last_step or trained >= budget or trained >= next_eval:
            line = {"step": s, "loss": round(loss.item(), 4), "grad_norm": round(norm.item(), 3),
                    "lr": float(optimizer.learning_rate.item()), "train_seconds": round(trained, 1),
                    "tokens": s * record["tokens_per_step"], "epoch": batches.epoch}
        if trained >= next_eval:
            line["quick_bits_per_char"] = round(quick_eval(), 4)
            next_eval += args.eval_every * 60
        if line:
            progress.write(json.dumps(line) + "\n")
            progress.flush()
            if "quick_bits_per_char" in line or s % 1000 == 0:
                print(f"step {s:,}  loss {line.get('loss', float('nan')):.3f}  "
                      f"{line['train_seconds'] / 60:.1f} min" +
                      (f"  quick {line['quick_bits_per_char']:.4f} bpc" if "quick_bits_per_char" in line else ""), flush=True)
        if (last_step and s >= last_step) or trained >= budget:
            break
    progress.close()

    model.update(tree_map(lambda p: p.astype(mx.bfloat16), master.parameters()))
    results = {"steps": s, "last_step_planned": last_step, "train_seconds": round(trained, 1),
               "tokens_seen": s * record["tokens_per_step"], "tokens_per_second": round(s * record["tokens_per_step"] / trained),
               "train_epochs_started": batches.epoch, "validation": {}}
    for source in SOURCES:
        tokens, meta = load_stream(args.stream / f"validation-{source}")
        r = score(model, tokens, meta["chars"], args.context, args.context // 2)
        results["validation"][source] = r
        print(f"{source}: {r['bits_per_char']:.4f} bits per character", flush=True)
    all_bits = sum(r["bits"] for r in results["validation"].values())
    all_chars = sum(r["chars"] for r in results["validation"].values())
    results["validation_bits_per_char"] = all_bits / all_chars
    results["finishedAt"] = datetime.datetime.now().isoformat(timespec="seconds")
    (args.out / "eval.json").write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    if args.weights:
        args.weights.mkdir(parents=True, exist_ok=True)
        model.save_weights(str(args.weights / "model.safetensors"))
        (args.weights / "config.json").write_text(json.dumps(a.hf_config(), indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
