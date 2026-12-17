"""
Trains one benchmark model for a fixed time, to see the speed over a long run and what float32 master
weights and learning-rate warmup cost.

With --master float32 the optimizer keeps float32 weights and the forward and backward pass run on a
bfloat16 copy of them (mixed precision); with --master bfloat16 everything stays in bfloat16, as in
bench.py. The learning rate rises linearly over --warmup-steps, then stays. The data are random tokens,
so the loss cannot fall below ln(vocab); a stable run stays near it, an unstable one climbs.

Every --log-every steps the run appends one line to progress.jsonl, as the real trainer will at each
checkpoint (PLAN.md, phase 8): share of the planned time done, steps, tokens, speed, estimated finish,
loss, memory.

From the repo root:

    uv run experiments/compute-budget/sustained.py --size 350m --minutes 60 --master float32
"""

import argparse
import json
import math
import time
from dataclasses import asdict
from datetime import datetime, timedelta
from functools import partial
from pathlib import Path

import mlx.core as mx
import mlx.nn as nn
import mlx.optimizers as optim
from mlx.utils import tree_map

from bench import SIZES, Config, Model, count_params, environment, flops_per_token

HERE = Path(__file__).resolve().parent
DEFAULT_OUT = HERE / "results"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--size", default="350m", choices=list(SIZES))
    parser.add_argument("--context", type=int, default=1024)
    parser.add_argument("--batch", type=int, default=4)
    parser.add_argument("--minutes", type=float, default=60)
    parser.add_argument("--master", choices=["float32", "bfloat16"], default="float32")
    parser.add_argument("--lr", type=float, default=3e-4)
    parser.add_argument("--warmup-steps", type=int, default=1000)
    parser.add_argument("--log-every", type=int, default=250)
    parser.add_argument("--label", default="")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()

    c = Config(**{**asdict(SIZES[args.size]), "context": args.context})
    mx.random.seed(0)

    # The model the forward and backward pass run on, always in bfloat16.
    model = Model(c)
    model.set_dtype(mx.bfloat16)
    if args.master == "float32":
        master = Model(c)  # float32 weights the optimizer updates
        master.update(tree_map(lambda p: p.astype(mx.float32), model.parameters()))
    else:
        master = model
    mx.eval(model.parameters(), master.parameters())
    total, non_embedding = count_params(model)

    schedule = optim.join_schedules(
        [optim.linear_schedule(1e-7, args.lr, args.warmup_steps), lambda _: mx.array(args.lr)],
        [args.warmup_steps],
    )
    optimizer = optim.AdamW(learning_rate=schedule, weight_decay=0.1)

    def loss_fn(params: dict, x: mx.array, y: mx.array) -> mx.array:
        # Cast the master weights to bfloat16 for the pass; gradients flow back to the master as float32.
        model.update(tree_map(lambda p: p.astype(mx.bfloat16), params))
        logits = model(x).astype(mx.float32)
        return nn.losses.cross_entropy(logits, y, reduction="mean")

    grad_fn = mx.value_and_grad(loss_fn)
    state = [master.state, model.state, optimizer.state]

    @partial(mx.compile, inputs=state, outputs=state)
    def step(x: mx.array, y: mx.array) -> mx.array:
        loss, grads = grad_fn(master.trainable_parameters(), x, y)
        optimizer.update(master, grads)
        return loss

    def batch_of_tokens() -> tuple[mx.array, mx.array]:
        tokens = mx.random.randint(0, c.vocab, (args.batch, c.context + 1))
        return tokens[:, :-1], tokens[:, 1:]

    started = datetime.now()
    run_dir = args.out / started.strftime("%Y-%m-%d-%H%M%S")
    run_dir.mkdir(parents=True, exist_ok=True)
    progress_file = run_dir / "progress.jsonl"
    tokens_per_step = args.batch * c.context
    planned = args.minutes * 60
    record = {
        "id": run_dir.name,
        "kind": "sustained",
        "label": args.label,
        "startedAt": started.isoformat(timespec="seconds"),
        "environment": environment(),
        "config": {**asdict(c), "hidden": c.hidden},
        "params": total,
        "settings": {k: v for k, v in vars(args).items() if k != "out"},
        "floor": math.log(c.vocab),
    }
    (run_dir / "run.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    print(f"{args.size} ({total / 1e6:.0f}M), master {args.master}, {args.minutes} min -> {run_dir}", flush=True)

    t0 = time.perf_counter()
    window_start, window_loss, window_steps, steps = t0, 0.0, 0, 0
    lines = []
    while True:
        loss = step(*batch_of_tokens())
        mx.eval(state, loss)
        steps += 1
        window_loss += loss.item()
        window_steps += 1
        now = time.perf_counter()
        done = now - t0 >= planned
        if steps % args.log_every == 0 or done:
            elapsed = now - t0
            speed = window_steps * tokens_per_step / (now - window_start)
            average = steps * tokens_per_step / elapsed
            share = min(elapsed / planned, 1.0)
            line = {
                "time": datetime.now().isoformat(timespec="seconds"),
                "percent": round(100 * share, 1),
                "step": steps,
                "tokens": steps * tokens_per_step,
                "elapsedMinutes": round(elapsed / 60, 2),
                "tokensPerSecond": round(speed),
                "averageTokensPerSecond": round(average),
                "tflops": round(speed * flops_per_token(c, non_embedding) / 1e12, 1),
                "eta": (datetime.now() + timedelta(seconds=planned - elapsed)).isoformat(timespec="seconds"),
                "learningRate": float(schedule(steps)),
                "loss": round(window_loss / window_steps, 4),
                "peakMemoryGB": round(mx.get_peak_memory() / 1e9, 2),
            }
            lines.append(line)
            with progress_file.open("a", encoding="utf-8") as f:
                f.write(json.dumps(line) + "\n")
            print(f"{line['percent']:5.1f}%  step {steps:6d}  {speed:8,.0f} tok/s  loss {line['loss']:.3f}  "
                  f"lr {line['learningRate']:.1e}  {line['peakMemoryGB']:.1f} GB  ETA {line['eta'][11:]}", flush=True)
            window_start, window_loss, window_steps = now, 0.0, 0
        if done:
            break

    record["finishedAt"] = datetime.now().isoformat(timespec="seconds")
    record["steps"] = steps
    record["averageTokensPerSecond"] = lines[-1]["averageTokensPerSecond"]
    record["peakMemoryGB"] = lines[-1]["peakMemoryGB"]
    (run_dir / "run.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
