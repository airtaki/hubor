"""
Measures how fast this machine trains Llama-style models of several sizes, to fix HUBOR's compute budget.

Each model is a small but real Llama-style transformer (RMSNorm, RoPE, SwiGLU, grouped-query attention,
untied output layer) in bfloat16, trained with AdamW on random tokens: speed does not depend on what the
tokens mean, and there is no tokenizer yet. For every size the script tries growing batch sizes, each in
its own process so that running out of GPU memory cannot take the whole benchmark down, and keeps the
fastest batch that fits. From the speed it works out how long a training budget would take.

This is a measuring tool, not the HUBOR model: that is written properly in phase 7 of PLAN.md.

From the repo root:

    uv run experiments/compute-budget/bench.py
    uv run experiments/compute-budget/bench.py --sizes 50m,125m --steps 20 --out /tmp/bench
"""

import argparse
import json
import math
import platform
import subprocess
import sys
import time
from dataclasses import asdict, dataclass
from datetime import datetime
from functools import partial
from pathlib import Path

import mlx.core as mx
import mlx.nn as nn
import mlx.optimizers as optim
from mlx.utils import tree_flatten

HERE = Path(__file__).resolve().parent
DEFAULT_OUT = HERE / "results"
SECONDS_PER_DAY = 86_400
TOKENS_PER_PARAM = 20  # the usual compute-optimal rule of thumb
BUDGET_DAYS = 14


@dataclass
class Config:
    name: str
    dim: int
    layers: int
    heads: int
    kv_heads: int
    vocab: int = 32_000
    context: int = 1024

    @property
    def head_dim(self) -> int:
        return self.dim // self.heads

    @property
    def hidden(self) -> int:
        """SwiGLU hidden size: 8/3 of the model width, rounded up to a multiple of 256, as in Llama."""
        return 256 * math.ceil(self.dim * 8 / 3 / 256)


# Rough sizes, named by their parameter count with the 32k vocabulary.
SIZES = {
    "50m": Config("50m", dim=512, layers=8, heads=8, kv_heads=2),
    "125m": Config("125m", dim=768, layers=12, heads=12, kv_heads=4),
    "350m": Config("350m", dim=1024, layers=24, heads=16, kv_heads=4),
    "750m": Config("750m", dim=1536, layers=24, heads=12, kv_heads=4),
    "1300m": Config("1300m", dim=2048, layers=24, heads=16, kv_heads=4),
}


class Attention(nn.Module):
    def __init__(self, c: Config):
        super().__init__()
        self.heads, self.kv_heads, self.head_dim = c.heads, c.kv_heads, c.head_dim
        self.wq = nn.Linear(c.dim, c.heads * c.head_dim, bias=False)
        self.wk = nn.Linear(c.dim, c.kv_heads * c.head_dim, bias=False)
        self.wv = nn.Linear(c.dim, c.kv_heads * c.head_dim, bias=False)
        self.wo = nn.Linear(c.heads * c.head_dim, c.dim, bias=False)
        self.rope = nn.RoPE(c.head_dim, traditional=False, base=10_000)

    def __call__(self, x: mx.array) -> mx.array:
        b, length, _ = x.shape
        q = self.wq(x).reshape(b, length, self.heads, self.head_dim).transpose(0, 2, 1, 3)
        k = self.wk(x).reshape(b, length, self.kv_heads, self.head_dim).transpose(0, 2, 1, 3)
        v = self.wv(x).reshape(b, length, self.kv_heads, self.head_dim).transpose(0, 2, 1, 3)
        q, k = self.rope(q), self.rope(k)
        # The fused kernel handles fewer key/value heads than query heads (grouped-query attention).
        out = mx.fast.scaled_dot_product_attention(q, k, v, scale=self.head_dim**-0.5, mask="causal")
        return self.wo(out.transpose(0, 2, 1, 3).reshape(b, length, -1))


class FeedForward(nn.Module):
    def __init__(self, c: Config):
        super().__init__()
        self.w1 = nn.Linear(c.dim, c.hidden, bias=False)  # gate
        self.w3 = nn.Linear(c.dim, c.hidden, bias=False)  # up
        self.w2 = nn.Linear(c.hidden, c.dim, bias=False)  # down

    def __call__(self, x: mx.array) -> mx.array:
        return self.w2(nn.silu(self.w1(x)) * self.w3(x))


class Block(nn.Module):
    def __init__(self, c: Config):
        super().__init__()
        self.attention_norm = nn.RMSNorm(c.dim)
        self.attention = Attention(c)
        self.ffn_norm = nn.RMSNorm(c.dim)
        self.feed_forward = FeedForward(c)

    def __call__(self, x: mx.array) -> mx.array:
        x = x + self.attention(self.attention_norm(x))
        return x + self.feed_forward(self.ffn_norm(x))


class Model(nn.Module):
    def __init__(self, c: Config):
        super().__init__()
        self.embed = nn.Embedding(c.vocab, c.dim)
        self.layers = [Block(c) for _ in range(c.layers)]
        self.norm = nn.RMSNorm(c.dim)
        self.output = nn.Linear(c.dim, c.vocab, bias=False)

    def __call__(self, tokens: mx.array) -> mx.array:
        x = self.embed(tokens)
        for layer in self.layers:
            x = layer(x)
        return self.output(self.norm(x))


def count_params(model: nn.Module) -> tuple[int, int]:
    """Returns all parameters and those outside the input embedding, which costs no matrix multiply."""
    total = sum(p.size for _, p in tree_flatten(model.parameters()))
    return total, total - model.embed.weight.size


def flops_per_token(c: Config, non_embedding: int) -> float:
    """Training FLOPs per token: 6 per weight (forward and backward), plus the attention scores."""
    return 6 * non_embedding + 12 * c.layers * c.context * c.dim


def run_trial(c: Config, batch: int, warmup: int, steps: int) -> dict:
    """Trains one size at one batch size and returns its speed and memory. Runs in its own process."""
    mx.random.seed(0)
    model = Model(c)
    model.set_dtype(mx.bfloat16)
    mx.eval(model.parameters())
    total, non_embedding = count_params(model)
    optimizer = optim.AdamW(learning_rate=3e-4, weight_decay=0.1)

    def loss_fn(m: Model, x: mx.array, y: mx.array) -> mx.array:
        logits = m(x).astype(mx.float32)
        return nn.losses.cross_entropy(logits, y, reduction="mean")

    loss_and_grad = nn.value_and_grad(model, loss_fn)
    state = [model.state, optimizer.state]

    @partial(mx.compile, inputs=state, outputs=state)
    def step(x: mx.array, y: mx.array) -> mx.array:
        loss, grads = loss_and_grad(model, x, y)
        optimizer.update(model, grads)
        return loss

    def batch_of_tokens() -> tuple[mx.array, mx.array]:
        tokens = mx.random.randint(0, c.vocab, (batch, c.context + 1))
        return tokens[:, :-1], tokens[:, 1:]

    first_loss = None
    for _ in range(warmup):  # includes compiling the step
        loss = step(*batch_of_tokens())
        mx.eval(state, loss)
        first_loss = first_loss if first_loss is not None else loss.item()

    mx.reset_peak_memory()
    started = time.perf_counter()
    for _ in range(steps):
        loss = step(*batch_of_tokens())
        mx.eval(state, loss)
    seconds = time.perf_counter() - started

    tokens_per_second = batch * c.context * steps / seconds
    return {
        "size": c.name,
        "context": c.context,
        "batch": batch,
        "params": total,
        "nonEmbeddingParams": non_embedding,
        "secondsPerStep": seconds / steps,
        "tokensPerSecond": tokens_per_second,
        "tflops": tokens_per_second * flops_per_token(c, non_embedding) / 1e12,
        "peakMemoryGB": mx.get_peak_memory() / 1e9,
        "firstLoss": first_loss,
        "lastLoss": loss.item(),
    }


def trial_in_subprocess(size: str, context: int, batch: int, warmup: int, steps: int) -> dict:
    """Runs one trial in a fresh process; a crash or out-of-memory error becomes a failed result."""
    command = [sys.executable, __file__, "--trial", size, "--context", str(context),
               "--batch", str(batch), "--warmup", str(warmup), "--steps", str(steps)]
    done = subprocess.run(command, capture_output=True, text=True)
    for line in done.stdout.splitlines():
        if line.startswith("RESULT "):
            return json.loads(line.removeprefix("RESULT "))
    error = (done.stderr.strip().splitlines() or ["no output"])[-1]
    return {"size": size, "context": context, "batch": batch, "failed": error[:300]}


def environment() -> dict:
    info = mx.device_info() if hasattr(mx, "device_info") else mx.metal.device_info()
    macos = subprocess.run(["sw_vers", "-productVersion"], capture_output=True, text=True).stdout.strip()
    return {
        "device": info.get("device_name"),
        "memoryGB": info.get("memory_size", 0) / 1e9,
        "recommendedWorkingSetGB": info.get("max_recommended_working_set_size", 0) / 1e9,
        "mlx": mx.__version__,
        "python": platform.python_version(),
        "macos": macos,
    }


def budget_row(best: dict) -> dict:
    """How long the compute-optimal budget takes at this speed, and what fits in BUDGET_DAYS."""
    speed, params = best["tokensPerSecond"], best["params"]
    in_budget = speed * BUDGET_DAYS * SECONDS_PER_DAY
    return {
        "optimalTokensB": TOKENS_PER_PARAM * params / 1e9,
        "daysForOptimal": TOKENS_PER_PARAM * params / speed / SECONDS_PER_DAY,
        "tokensInBudgetB": in_budget / 1e9,
        "tokensPerParamInBudget": in_budget / params,
    }


def summary_table(bests: list[dict]) -> str:
    lines = [
        f"| Size | Context | Params | Batch | Tokens/s | TFLOPS | Peak GB | {TOKENS_PER_PARAM} tok/param "
        f"| Days for it | Tokens in {BUDGET_DAYS} days | Tok/param in {BUDGET_DAYS} days |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for b in bests:
        r = budget_row(b)
        lines.append(
            f"| {b['size']} | {b['context']} | {b['params'] / 1e6:.0f}M | {b['batch']} "
            f"| {b['tokensPerSecond']:,.0f} | {b['tflops']:.1f} | {b['peakMemoryGB']:.1f} "
            f"| {r['optimalTokensB']:.1f}B | {r['daysForOptimal']:.1f} | {r['tokensInBudgetB']:.1f}B "
            f"| {r['tokensPerParamInBudget']:.0f} |"
        )
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--sizes", default=",".join(SIZES), help="comma-separated sizes")
    parser.add_argument("--context", type=int, default=1024)
    parser.add_argument("--extra", default="350m:2048", help="extra size:context pairs, comma-separated")
    parser.add_argument("--batches", default="1,2,4,8,16,32,64", help="batch sizes to try, in order")
    parser.add_argument("--warmup", type=int, default=10)
    parser.add_argument("--steps", type=int, default=50)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--trial", help=argparse.SUPPRESS)  # internal: run one trial in this process
    parser.add_argument("--batch", type=int, help=argparse.SUPPRESS)
    args = parser.parse_args()

    if args.trial:
        c = Config(**{**asdict(SIZES[args.trial]), "context": args.context})
        print("RESULT " + json.dumps(run_trial(c, args.batch, args.warmup, args.steps)), flush=True)
        return

    runs = [(s, args.context) for s in args.sizes.split(",") if s]
    runs += [(p.split(":")[0], int(p.split(":")[1])) for p in args.extra.split(",") if p]
    for size, _ in runs:
        if size not in SIZES:
            sys.exit(f"Unknown size {size}; known: {', '.join(SIZES)}")
    batches = [int(b) for b in args.batches.split(",")]

    env = environment()
    limit_gb = 0.9 * env["recommendedWorkingSetGB"]
    started = datetime.now()
    run_dir = args.out / started.strftime("%Y-%m-%d-%H%M%S")
    run_dir.mkdir(parents=True, exist_ok=True)

    trials, bests = [], []
    for size, context in runs:
        best = None
        for batch in batches:
            print(f"{size} context {context} batch {batch} ... ", end="", flush=True)
            result = trial_in_subprocess(size, context, batch, args.warmup, args.steps)
            trials.append(result)
            if "failed" in result:
                print(f"failed: {result['failed']}")
                break
            print(f"{result['tokensPerSecond']:,.0f} tok/s, {result['peakMemoryGB']:.1f} GB, "
                  f"loss {result['firstLoss']:.2f} -> {result['lastLoss']:.2f}")
            gain = best is None or result["tokensPerSecond"] > 1.03 * best["tokensPerSecond"]
            if best is None or result["tokensPerSecond"] > best["tokensPerSecond"]:
                best = result
            # Stop when a bigger batch no longer pays off, or the next one would not fit.
            if not gain or 2 * result["peakMemoryGB"] > limit_gb:
                break
        if best:
            bests.append(best)
        # Saved after every size, so a stopped benchmark keeps what it measured.
        record = {
            "id": run_dir.name,
            "startedAt": started.isoformat(timespec="seconds"),
            "environment": env,
            "settings": {"warmup": args.warmup, "steps": args.steps, "batches": batches, "dtype": "bfloat16",
                         "optimizer": "AdamW", "data": "random tokens", "tokensPerParam": TOKENS_PER_PARAM,
                         "budgetDays": BUDGET_DAYS},
            "configs": {s: {**asdict(SIZES[s]), "hidden": SIZES[s].hidden} for s, _ in runs},
            "trials": trials,
            "best": [{**b, **budget_row(b)} for b in bests],
        }
        (run_dir / "run.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")

    table = summary_table(bests)
    (run_dir / "summary.md").write_text(f"# Compute budget, run {run_dir.name}\n\n{table}\n", encoding="utf-8")
    print(f"\n{table}\n\nRun folder: {run_dir}")


if __name__ == "__main__":
    main()
