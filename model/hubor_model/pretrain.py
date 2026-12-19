"""Pretraining of HUBOR for days: token budget, checkpoints, resume and a progress log (phase 8).

    uv run python -I -m hubor_model.pretrain encode                      # corpus-v1 to token streams, once
    uv run python -I -m hubor_model.pretrain run --out <dir> --shape 336m --tokens 6.7e9 --lr 6e-4
    uv run python -I -m hubor_model.pretrain run --out <dir> --resume    # after a stop, from the last checkpoint
    uv run python -I -m hubor_model.pretrain status --out <dir>
    uv run python -I -m hubor_model.pretrain stop --out <dir>           # saves a checkpoint, then exits

`encode` turns the corpus-v1 train and validation splits into token streams with the hubor-v1
tokenizer, one per source. `run` trains on them:

- **Data:** every epoch visits every window of context + 1 tokens of every source in a new random
  order, Wikipedia windows twice (its weight in corpus-v1). Each epoch shifts the window borders, so a
  second pass does not cut the text at the same places.
- **Learning rate:** warmup-stable-decay. Linear warmup, the peak held, then a linear decay to zero
  over the last part of the budget. A checkpoint is kept at the start of the decay, so a run can later
  be lengthened from there.
- **Checkpoints** every few hours (float32 weights, optimizer state, data position); the last two are
  kept. `--resume` continues from the newest exactly where it stopped.
- **Snapshots** every billion tokens: bfloat16 weights with `config.json` (for `generate`) and a full
  sliding-window evaluation on the validation split.
- **Progress:** `progress.jsonl` gets a line every 100 steps and a quick evaluation every half hour;
  `status` prints where the run stands and when it should end.
- **Stopping on request:** `stop` (or SIGTERM, or Ctrl-C) lets the current step finish, saves a
  checkpoint and exits, so nothing is lost; `--resume` goes on from there. A second Ctrl-C stops at once.
- **Stops by itself** if the loss becomes NaN or stays far above its recent average; the newest
  checkpoint is then the last good one, and nothing restarts on its own.

Training is as in `train.py`: float32 master weights with bfloat16 passes, AdamW, gradient clipping
and gradient accumulation, with one compiled pass per micro-batch.
"""

from __future__ import annotations

import argparse
import bisect
import datetime
import hashlib
import json
import math
import os
import platform
import shutil
import signal
import subprocess
import sys
import time
from functools import partial
from pathlib import Path

import mlx.core as mx
import mlx.nn as nn
import mlx.optimizers as optim
import pyarrow.parquet as pq
from mlx.utils import tree_flatten, tree_map, tree_unflatten
from tokenizers import Tokenizer

from .data import encode_stream, load_stream, save_stream
from .evaluate import score
from .model import SHAPES, Model, ModelArgs, count_params
from .train import init_weights

REPO = Path(__file__).resolve().parents[2]
CORPUS = Path.home() / "data/hubor/corpus/v1"
TOKENIZER = REPO / "tokenizer/hubor-v1/tokenizer.json"
STREAMS = Path.home() / "data/hubor/work/streams/corpus-v1-hubor-v1"
SOURCES = ("fineweb2_hq", "wikipedia", "parlamint")
WEIGHTS = {"fineweb2_hq": 1, "wikipedia": 2, "parlamint": 1}
PART = 1_000_000_000  # tokens per saved part: MLX arrays hold at most 2**31 - 1 elements
SHIFT = 389  # how far the window borders move each epoch (a prime, so they rarely line up again)
SPIKE_NATS, SPIKE_STEPS = 1.0, 50  # stop when the loss stays this far above its average this long


# ---------------------------------------------------------------- data

def encode(args: argparse.Namespace) -> None:
    tok = Tokenizer.from_file(str(TOKENIZER))
    manifest = json.loads((CORPUS / "MANIFEST.json").read_text())
    info = {"tokenizer": str(TOKENIZER), "tokenizer_sha256": hashlib.sha256(TOKENIZER.read_bytes()).hexdigest(),
            "vocab_size": tok.get_vocab_size(), "corpus": str(CORPUS), "corpus_name": manifest["name"], "weights": WEIGHTS,
            "streams": {}}
    for split in ("train", "validation"):
        for source in SOURCES:
            t0 = time.time()
            shards = sorted((CORPUS / split / source).glob("shard-*.parquet"))
            texts = (pq.read_table(p, columns=["text"])["text"].to_pylist() for p in shards)
            tokens, meta = encode_stream(tok, texts)
            name = f"{split}-{source}"
            if len(tokens) <= PART:
                save_stream(args.streams / name, tokens, meta)
            else:  # parts cut anywhere: a window never crosses a part border, which loses one window per part
                meta["parts"] = []
                for i, a in enumerate(range(0, len(tokens), PART)):
                    part = tokens[a:a + PART]
                    save_stream(args.streams / f"{name}.part-{i:02d}", part, {"tokens": len(part)})
                    meta["parts"].append(f"{name}.part-{i:02d}")
            del tokens
            info["streams"][name] = meta
            print(f"[{datetime.datetime.now():%H:%M:%S}] {split}-{source}: {meta['docs']:,} documents, "
                  f"{meta['tokens']:,} tokens in {time.time() - t0:.0f} s", flush=True)
    (args.streams / "stream.json").write_text(json.dumps(info, indent=2) + "\n", encoding="utf-8")


def train_streams(streams_dir: Path, info: dict) -> list[tuple[mx.array, int]]:
    """Every train stream or stream part with its source's weight."""
    out = []
    for s in SOURCES:
        meta = info["streams"][f"train-{s}"]
        for name in meta.get("parts", [f"train-{s}"]):
            out.append((load_stream(streams_dir / name)[0], WEIGHTS[s]))
    return out


class WeightedBatches:
    """Batches of windows from several streams. An epoch is every window of every stream, each repeated
    `weight` times, in a random order fixed by the seed and the epoch. The window borders move by SHIFT
    tokens each epoch. The state is (epoch, next), so a resumed run gets the same batches."""

    def __init__(self, streams: list[tuple[mx.array, int]], context: int, rows: int, seed: int):
        self.context, self.rows, self.seed = context, rows, seed
        self.streams = [t for t, _ in streams]
        self.sizes = [t.size for t in self.streams]
        self.weights = [w for _, w in streams]
        self.epoch, self.next = 0, 0
        self._start_epoch()

    def _start_epoch(self) -> None:
        shift = (self.epoch * SHIFT) % self.context
        self.counts = [(n - 1 - shift) // self.context for n in self.sizes]  # windows per stream this epoch
        self.ends, total = [], 0
        for c, w in zip(self.counts, self.weights):
            total += c * w
            self.ends.append(total)
        self.shift, self.units = shift, total
        self.order = mx.random.permutation(total, key=mx.random.key(self.seed * 1_000_003 + self.epoch))

    def starts(self, units: list[int]) -> list[tuple[int, int]]:
        """(stream, token position) of the windows behind these units."""
        out = []
        for u in units:
            i = bisect.bisect_right(self.ends, u)
            first = self.ends[i - 1] if i else 0
            window = (u - first) % self.counts[i]
            out.append((i, self.shift + window * self.context))
        return out

    def __call__(self) -> tuple[mx.array, mx.array]:
        if self.next + self.rows > self.units:
            self.epoch, self.next = self.epoch + 1, 0
            self._start_epoch()
        units = self.order[self.next:self.next + self.rows].tolist()
        self.next += self.rows
        w = mx.stack([self.streams[i][p:p + self.context + 1] for i, p in self.starts(units)]).astype(mx.int32)
        return w[:, :-1], w[:, 1:]

    def state(self) -> dict:
        return {"epoch": self.epoch, "next": self.next}

    def restore(self, state: dict) -> None:
        self.epoch, self.next = state["epoch"], state["next"]
        self._start_epoch()


# ---------------------------------------------------------------- schedule

def wsd_lr(step: int, peak: float, warmup: int, total: int, decay: float) -> float:
    """Warmup-stable-decay: linear up over `warmup` steps, flat, then linear to zero over the last
    `decay` part of the `total` steps."""
    if step < warmup:
        return peak * (step + 1) / warmup
    decay_start = decay_start_step(total, decay)
    if step < decay_start:
        return peak
    return peak * max(0.0, (total - step) / max(1, total - decay_start))


def decay_start_step(total: int, decay: float) -> int:
    return total - round(total * decay)


# ---------------------------------------------------------------- checkpoints

def save_checkpoint(path: Path, master: Model, optimizer: optim.Optimizer, info: dict) -> None:
    tmp = path.with_name(path.name + ".tmp")
    if tmp.exists():
        shutil.rmtree(tmp)
    tmp.mkdir(parents=True)
    mx.save_safetensors(str(tmp / "master.safetensors"), dict(tree_flatten(master.parameters())))
    mx.save_safetensors(str(tmp / "optimizer.safetensors"), dict(tree_flatten(optimizer.state)))
    (tmp / "state.json").write_text(json.dumps(info, indent=2) + "\n", encoding="utf-8")
    if path.exists():
        shutil.rmtree(path)
    tmp.rename(path)  # a checkpoint is either whole or absent


def load_checkpoint(path: Path, master: Model, optimizer: optim.Optimizer) -> dict:
    master.load_weights(str(path / "master.safetensors"))
    optimizer.state = tree_unflatten(list(mx.load(str(path / "optimizer.safetensors")).items()))
    return json.loads((path / "state.json").read_text())


def checkpoints(out: Path) -> list[Path]:
    return sorted((out / "checkpoints").glob("step-*[0-9]"), key=lambda p: int(p.name.split("-")[1]))


# ---------------------------------------------------------------- training

class StopRequest:
    """Remembers a SIGTERM or SIGINT, so the loop can stop between steps after a checkpoint. A second
    signal gets the default behaviour back: a second Ctrl-C stops at once."""

    def __init__(self) -> None:
        self.name: str | None = None
        self.previous: dict = {}

    def install(self) -> None:
        for sig in (signal.SIGTERM, signal.SIGINT):
            self.previous[sig] = signal.signal(sig, self.handle)

    def uninstall(self) -> None:
        for sig, handler in self.previous.items():
            signal.signal(sig, handler)
        self.previous = {}

    def handle(self, signum: int, frame) -> None:
        self.name = signal.Signals(signum).name
        self.uninstall()
        print(f"{self.name}: stopping after this step, with a checkpoint", flush=True)

    def __bool__(self) -> bool:
        return self.name is not None


def running_pid(out: Path) -> int | None:
    """The process id in out/run.pid if that process is alive and is a pretraining run, else None."""
    pid_file = out / "run.pid"
    if not pid_file.exists():
        return None
    pid = int(pid_file.read_text().strip())
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return None
    command = subprocess.run(["ps", "-o", "command=", "-p", str(pid)], capture_output=True, text=True).stdout
    return pid if "hubor_model.pretrain" in command else None


def run(args: argparse.Namespace) -> None:
    out: Path = args.out
    if args.resume:
        saved = json.loads((out / "run.json").read_text())["settings"]
        for k, v in saved.items():
            if k not in ("resume", "func"):
                setattr(args, k, Path(v) if k in ("out", "streams") else v)
        args.resume = True
    elif (out / "run.json").exists():
        sys.exit(f"{out} has a run already: use --resume, or another --out")
    if running_pid(out):
        sys.exit(f"{out} is being trained already (process {running_pid(out)})")

    info = json.loads((args.streams / "stream.json").read_text())
    a = ModelArgs(vocab_size=info["vocab_size"], max_position_embeddings=args.context, **SHAPES[args.shape])
    rows = args.micro * args.accum
    tokens_per_step = rows * args.context
    total_steps = math.ceil(args.tokens / tokens_per_step)
    decay_start = decay_start_step(total_steps, args.decay)

    mx.random.seed(args.seed)
    model = Model(a)
    init_weights(model)
    master = Model(a)
    master.update(tree_map(lambda p: p.astype(mx.float32), model.parameters()))
    model.set_dtype(mx.bfloat16)
    optimizer = optim.AdamW(learning_rate=args.lr, betas=[0.9, 0.95], weight_decay=0.1)

    batches = WeightedBatches(train_streams(args.streams, info), args.context, rows, args.seed)

    step_n, tokens_seen, trained, elapsed_before = 0, 0, 0.0, 0.0
    snapshots_done: list[int] = []
    if args.resume:
        last = checkpoints(out)[-1]
        st = load_checkpoint(last, master, optimizer)
        step_n, tokens_seen, trained = st["step"], st["tokens"], st["train_seconds"]
        elapsed_before, snapshots_done = st["elapsed_seconds"], st["snapshots"]
        batches.restore(st["batches"])
        print(f"resumed from {last.name}: step {step_n:,}, {tokens_seen / 1e9:.3f}B tokens", flush=True)
    optimizer.init(master.trainable_parameters())  # keeps a loaded state
    model.update(tree_map(lambda p: p.astype(mx.bfloat16), master.parameters()))
    mx.eval(model.parameters(), master.parameters(), optimizer.state)
    total, non_embedding = count_params(model)

    def loss_fn(params: dict, x: mx.array, y: mx.array) -> mx.array:
        model.update(tree_map(lambda p: p.astype(mx.bfloat16), params))
        return nn.losses.cross_entropy(model(x).astype(mx.float32), y, reduction="mean")

    grad_fn = mx.value_and_grad(loss_fn)
    state = [master.state, model.state, optimizer.state]

    # One compiled pass per micro-batch, evaluated before the next: unrolling all passes into one graph
    # would keep every micro-batch's activations in memory at once.
    @partial(mx.compile, inputs=[master.state, model.state], outputs=[model.state])
    def micro_step(x: mx.array, y: mx.array) -> tuple[mx.array, dict]:
        return grad_fn(master.trainable_parameters(), x, y)

    @partial(mx.compile, inputs=state, outputs=state)
    def apply_step(grads: dict) -> mx.array:
        grads, norm = optim.clip_grad_norm(tree_map(lambda g: g / args.accum, grads), 1.0)
        optimizer.update(master, grads)
        return norm

    def train_step(x: mx.array, y: mx.array) -> tuple[mx.array, mx.array]:
        loss_sum, grads = None, None
        for i in range(args.accum):
            loss, g = micro_step(x[i], y[i])
            grads = g if grads is None else tree_map(mx.add, grads, g)
            loss_sum = loss if loss_sum is None else loss_sum + loss
            mx.eval(loss_sum, grads)
        return loss_sum / args.accum, apply_step(grads)

    quick_tokens, quick_meta = load_stream(args.streams / "validation-fineweb2_hq")
    quick_n = min(quick_tokens.size, round(args.quick_chars / quick_meta["chars"] * quick_tokens.size))
    quick, quick_chars = quick_tokens[:quick_n], round(quick_meta["chars"] * quick_n / quick_tokens.size)

    def bf16_model() -> Model:
        model.update(tree_map(lambda p: p.astype(mx.bfloat16), master.parameters()))
        return model

    def full_eval() -> dict:
        res = {"validation": {}}
        for source in SOURCES:
            t, meta = load_stream(args.streams / f"validation-{source}")
            res["validation"][source] = score(bf16_model(), t, meta["chars"], args.context, args.context // 2)
        res["validation_bits_per_char"] = (sum(r["bits"] for r in res["validation"].values())
                                           / sum(r["chars"] for r in res["validation"].values()))
        return res

    def checkpoint_info() -> dict:
        return {"step": step_n, "tokens": tokens_seen, "train_seconds": trained,
                "elapsed_seconds": elapsed_before + (time.time() - started), "batches": batches.state(),
                "snapshots": snapshots_done, "savedAt": datetime.datetime.now().isoformat(timespec="seconds")}

    def checkpoint(name: str | None = None) -> None:
        path = out / "checkpoints" / (name or f"step-{step_n}")
        save_checkpoint(path, master, optimizer, checkpoint_info())
        for old in checkpoints(out)[:-args.keep]:
            shutil.rmtree(old)

    out.mkdir(parents=True, exist_ok=True)
    if not args.resume:
        record = {"label": args.label, "startedAt": datetime.datetime.now().isoformat(timespec="seconds"),
                  "streams_info": info, "model": a.hf_config(), "params": total, "non_embedding_params": non_embedding,
                  "settings": {k: (str(v) if isinstance(v, Path) else v) for k, v in vars(args).items() if k != "func"},
                  "tokens_per_step": tokens_per_step, "total_steps": total_steps, "decay_start_step": decay_start,
                  "train_windows_per_epoch": batches.units,
                  "versions": {"python": sys.version.split()[0], "mlx": mx.__version__, "platform": platform.platform()}}
        (out / "run.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    progress = (out / "progress.jsonl").open("a", encoding="utf-8")
    pid_file = out / "run.pid"
    pid_file.write_text(f"{os.getpid()}\n")
    stop_request = StopRequest()
    stop_request.install()

    def log(line: dict) -> None:
        progress.write(json.dumps(line) + "\n")
        progress.flush()

    log({"event": "resume" if args.resume else "start", "step": step_n, "tokens": tokens_seen,
         "at": datetime.datetime.now().isoformat(timespec="seconds")})
    print(f"{args.shape}: {total / 1e6:.1f}M parameters, {total_steps:,} steps of {tokens_per_step:,} tokens "
          f"({args.tokens / 1e9:.2f}B), decay from step {decay_start:,}", flush=True)

    started = time.time()
    next_checkpoint = time.time() + args.checkpoint_hours * 3600
    next_quick = trained + args.quick_minutes * 60
    ema, high = None, 0
    window_t, window_tokens = trained, tokens_seen
    stopped = None
    while step_n < total_steps:
        if step_n == decay_start and not (out / "checkpoints" / "decay-start").exists():
            save_checkpoint(out / "checkpoints" / "decay-start", master, optimizer, checkpoint_info())
            print(f"step {step_n:,}: decay starts, checkpoint kept", flush=True)
        optimizer.learning_rate = wsd_lr(step_n, args.lr, args.warmup, total_steps, args.decay)
        x, y = batches()
        shape = (args.accum, args.micro, args.context)
        t0 = time.perf_counter()
        loss, norm = train_step(x.reshape(shape), y.reshape(shape))
        mx.eval(state, loss, norm)
        trained += time.perf_counter() - t0
        step_n += 1
        tokens_seen += tokens_per_step
        loss_v = loss.item()

        if not math.isfinite(loss_v):
            stopped = f"loss is {loss_v} at step {step_n}"
        else:
            ema = loss_v if ema is None else 0.99 * ema + 0.01 * loss_v
            high = high + 1 if step_n > args.warmup and loss_v > ema + SPIKE_NATS else 0
            if high >= SPIKE_STEPS:
                stopped = f"loss above its average by {SPIKE_NATS} nats for {SPIKE_STEPS} steps at step {step_n}"
        if stopped:
            log({"event": "stopped", "reason": stopped, "step": step_n})
            print(f"STOPPED: {stopped}; newest good checkpoint: {checkpoints(out)[-1].name if checkpoints(out) else 'none'}",
                  flush=True)
            pid_file.unlink(missing_ok=True)
            sys.exit(2)

        line = None
        if step_n % 100 == 0 or step_n == total_steps or trained >= next_quick:
            speed = (tokens_seen - window_tokens) / max(1e-9, trained - window_t)
            window_t, window_tokens = trained, tokens_seen
            elapsed = elapsed_before + (time.time() - started)
            left = (total_steps - step_n) * tokens_per_step / speed
            line = {"step": step_n, "tokens": tokens_seen, "percent": round(100 * step_n / total_steps, 2),
                    "loss": round(loss_v, 4), "loss_avg": round(ema, 4), "grad_norm": round(norm.item(), 3),
                    "lr": float(optimizer.learning_rate.item()), "epoch": batches.epoch,
                    "tokens_per_second": round(speed), "train_seconds": round(trained), "elapsed_seconds": round(elapsed),
                    "eta": (datetime.datetime.now() + datetime.timedelta(seconds=left)).isoformat(timespec="minutes")}
        if trained >= next_quick:
            line["quick_bits_per_char"] = round(score(bf16_model(), quick, quick_chars, args.context, args.context // 2)["bits_per_char"], 4)
            next_quick = trained + args.quick_minutes * 60
            print(f"step {step_n:,} ({line['percent']}%)  loss {ema:.3f}  {line['tokens_per_second']:,} tok/s  "
                  f"quick {line['quick_bits_per_char']:.4f} bpc  eta {line['eta']}", flush=True)
        if line:
            log(line)

        billions = int(tokens_seen // args.snapshot_tokens)
        if billions > (snapshots_done[-1] if snapshots_done else 0) or step_n == total_steps:
            name = "final" if step_n == total_steps else f"tokens-{billions * args.snapshot_tokens / 1e9:g}B"
            snapshot(out / "snapshots" / name, bf16_model(), a, full_eval(), step_n, tokens_seen, log)
            if step_n != total_steps:
                snapshots_done.append(billions)
        if time.time() >= next_checkpoint or step_n == total_steps:
            checkpoint()
            next_checkpoint = time.time() + args.checkpoint_hours * 3600
        elif stop_request:
            checkpoint()
        if stop_request and step_n < total_steps:
            log({"event": "paused", "reason": f"asked to stop ({stop_request.name})", "step": step_n,
                 "tokens": tokens_seen, "at": datetime.datetime.now().isoformat(timespec="seconds")})
            progress.close()
            pid_file.unlink(missing_ok=True)
            print(f"paused at step {step_n:,} with checkpoint step-{step_n}; go on with: "
                  f"pretrain run --out {out} --resume", flush=True)
            return
    pid_file.unlink(missing_ok=True)
    log({"event": "finished", "step": step_n, "tokens": tokens_seen, "at": datetime.datetime.now().isoformat(timespec="seconds")})
    progress.close()
    print("finished", flush=True)


def snapshot(path: Path, model: Model, a: ModelArgs, evaluation: dict, step_n: int, tokens: int, log) -> None:
    path.mkdir(parents=True, exist_ok=True)
    model.save_weights(str(path / "model.safetensors"))
    (path / "config.json").write_text(json.dumps(a.hf_config(), indent=2) + "\n", encoding="utf-8")
    shutil.copy(TOKENIZER, path / "tokenizer.json")
    evaluation = {"step": step_n, "tokens": tokens, **evaluation}
    (path / "eval.json").write_text(json.dumps(evaluation, indent=2) + "\n", encoding="utf-8")
    log({"event": "snapshot", "name": path.name, "step": step_n, "tokens": tokens,
         "validation_bits_per_char": round(evaluation["validation_bits_per_char"], 4),
         **{f"{s}_bits_per_char": round(r["bits_per_char"], 4) for s, r in evaluation["validation"].items()}})
    print(f"snapshot {path.name}: {evaluation['validation_bits_per_char']:.4f} bits per character", flush=True)


# ---------------------------------------------------------------- status

def status(args: argparse.Namespace) -> None:
    out: Path = args.out
    rec = json.loads((out / "run.json").read_text())
    lines = [json.loads(l) for l in (out / "progress.jsonl").read_text().splitlines() if l.strip()]
    steps = [l for l in lines if "percent" in l]
    pid = running_pid(out)
    print(f"{out.name}: {rec['label']}" + (f"  [running, process {pid}]" if pid else "  [not running]"))
    print(f"  {rec['params'] / 1e6:.1f}M parameters, {rec['settings']['tokens'] / 1e9:.2f}B tokens planned, "
          f"peak learning rate {rec['settings']['lr']:g}")
    if steps:
        s = steps[-1]
        print(f"  step {s['step']:,} of {rec['total_steps']:,} ({s['percent']}%), {s['tokens'] / 1e9:.3f}B tokens, epoch {s['epoch'] + 1}")
        print(f"  {s['tokens_per_second']:,} tokens/s, {s['elapsed_seconds'] / 3600:.1f} h so far, expected end {s['eta']}")
        print(f"  loss {s['loss_avg']:.3f} (average), learning rate {s['lr']:.2e}")
    quick = [l for l in lines if "quick_bits_per_char" in l]
    if quick:
        print(f"  quick evaluation: {quick[-1]['quick_bits_per_char']:.4f} bits per character at step {quick[-1]['step']:,}")
    for l in lines:
        if l.get("event") == "snapshot":
            print(f"  snapshot {l['name']}: {l['validation_bits_per_char']:.4f} bits per character")
        elif l.get("event") in ("stopped", "paused", "resume", "finished"):
            print(f"  {l['event']} at step {l['step']:,}" + (f": {l['reason']}" if "reason" in l else ""))
    cps = checkpoints(out)
    print(f"  checkpoints: {', '.join(p.name for p in cps) or 'none'}"
          + (", decay-start" if (out / "checkpoints" / "decay-start").exists() else ""))


def stop(args: argparse.Namespace) -> None:
    out: Path = args.out
    pid = running_pid(out)
    if not pid:
        sys.exit(f"{out}: no run is going")
    os.kill(pid, signal.SIGTERM)
    print(f"asked process {pid} to stop: it finishes the current step (or evaluation), saves a checkpoint and exits",
          flush=True)
    waited = 0
    while running_pid(out) and waited < args.wait:
        time.sleep(2)
        waited += 2
    if running_pid(out):
        print(f"still saving after {args.wait} s; `status` shows when it is done")
    else:
        print(f"stopped. Go on with: uv run python -I -m hubor_model.pretrain run --out {out} --resume")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(required=True)
    e = sub.add_parser("encode", help="corpus-v1 train and validation to token streams")
    e.add_argument("--streams", type=Path, default=STREAMS)
    e.set_defaults(func=encode)
    r = sub.add_parser("run", help="start a run, or resume one")
    r.add_argument("--out", type=Path, required=True)
    r.add_argument("--resume", action="store_true", help="continue the run in --out from its newest checkpoint")
    r.add_argument("--streams", type=Path, default=STREAMS)
    r.add_argument("--shape", choices=sorted(SHAPES), default="336m")
    r.add_argument("--tokens", type=float, default=6.7e9, help="training budget in tokens")
    r.add_argument("--lr", type=float, default=6e-4, help="peak learning rate")
    r.add_argument("--warmup", type=int, default=500, help="warmup steps")
    r.add_argument("--decay", type=float, default=0.15, help="part of the steps for the decay to zero")
    r.add_argument("--seed", type=int, default=0)
    r.add_argument("--context", type=int, default=1024)
    r.add_argument("--micro", type=int, default=4, help="rows per forward pass")
    r.add_argument("--accum", type=int, default=16, help="forward passes per step")
    r.add_argument("--checkpoint-hours", type=float, default=2)
    r.add_argument("--keep", type=int, default=2, help="checkpoints kept besides decay-start")
    r.add_argument("--snapshot-tokens", type=float, default=1e9)
    r.add_argument("--quick-minutes", type=float, default=30)
    r.add_argument("--quick-chars", type=int, default=1_000_000)
    r.add_argument("--label", default="")
    r.set_defaults(func=run)
    s = sub.add_parser("status", help="where a run stands")
    s.add_argument("--out", type=Path, required=True)
    s.set_defaults(func=status)
    t = sub.add_parser("stop", help="stop a run after a checkpoint, to resume later")
    t.add_argument("--out", type=Path, required=True)
    t.add_argument("--wait", type=int, default=600, help="seconds to wait for it to exit")
    t.set_defaults(func=stop)
    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
