# Compute budget: results

Phase 3 of `PLAN.md`. How many tokens per second the Mac Studio trains at for Llama-style models of
several sizes, and so how large a model fits into about two weeks of training.

The runner is `bench.py`: a Llama-style model (RMSNorm, RoPE, SwiGLU, grouped-query attention, untied
output layer, 32k vocabulary) in bfloat16 with AdamW, trained on random tokens. Each size tries growing
batch sizes in separate processes and keeps the fastest that fits. Each run has a folder under
`results/` with `run.json` (every trial, settings and versions) and `summary.md`.

## Expectations, written before the first run

- Training costs about 6 × parameters × tokens FLOPs. The M5 Max's real bfloat16 throughput in MLX is
  not known; these are rough guesses:
  - 125M: about 40,000 to 80,000 tokens per second.
  - 350M: about 15,000 to 30,000 tokens per second, so the 7B-token budget (20 tokens per parameter)
    takes 3 to 6 days.
  - 1.3B: about 4,000 to 8,000 tokens per second, so its 26B-token budget would take months.
- Guess: a model of **300M to 500M parameters** fits into two weeks.
- The corpus may limit size more than compute does: 6 to 10 billion tokens of clean, licensed
  Hungarian text is a lot.
- A smoke test before writing this (50M model, batch 2, five steps) gave about 91,000 tokens per second
  and 27 TFLOPS. That is faster than the guesses above suggest for the small sizes; the guesses are
  left as they were.

## Run 2026-12-16-232616: all sizes, context 1024, plus 350M at 2048

- Settings: bfloat16 weights and optimizer state, AdamW (learning rate 3e-4, no warmup), random tokens,
  10 warmup steps then 50 measured steps per trial, batches 1, 2, 4, 8 until a bigger batch stopped
  paying off. MLX 0.32.5, Python 3.15.2, Apple M5 Max 64 GB (55.7 GB recommended GPU working set).
  Nothing else ran on the GPU (Ollama had no model loaded).
- Files: `results/2026-12-16-232616/` (`run.json`, `summary.md`).
- Best batch per size:

  | Size | Context | Params | Batch | Tokens/s | TFLOPS | Peak GB | 20 tok/param | Days for it | Tokens in 14 days | Tok/param in 14 days |
  |---|---|---|---|---|---|---|---|---|---|---|
  | 50m | 1024 | 57M | 4 | 95,427 | 28.0 | 3.5 | 1.1B | 0.1 | 115.4B | 2029 |
  | 125m | 1024 | 125M | 4 | 45,217 | 32.3 | 5.1 | 2.5B | 0.6 | 54.7B | 439 |
  | 350m | 1024 | 336M | 4 | 16,991 | 36.1 | 9.2 | 6.7B | 4.6 | 20.6B | 61 |
  | 750m | 1024 | 702M | 4 | 10,365 | 45.3 | 12.9 | 14.0B | 15.7 | 12.5B | 18 |
  | 1300m | 1024 | 1213M | 4 | 6,448 | 48.3 | 18.3 | 24.3B | 43.6 | 7.8B | 6 |
  | 350m | 2048 | 336M | 1 | 14,613 | 35.4 | 5.7 | 6.7B | 5.3 | 17.7B | 53 |

- Findings:
  - **Speed peaks at 4,096 tokens per step** (batch 4 at context 1024) for every size; batch 8 is a few
    percent slower. A real run uses a larger batch by accumulating gradients, at the same speed.
  - **Memory is not the limit.** The 1.2B model needs 18 GB at its best batch, a third of what the GPU
    may use. Compute time is the limit.
  - **Larger models use the GPU better:** 28 TFLOPS at 57M, 48 TFLOPS at 1.2B.
  - **Context 2048 costs 14%** at 350M (14,600 against 17,000 tokens per second).
  - **The loss rose** on the random tokens in the larger models (1.2B: 10.54 to 11.77 in 60 steps at
    batch 1). On random tokens the loss cannot fall below ln 32,000 = 10.37, but it should not climb:
    bfloat16 weights without warmup are not stable. This does not change the speeds, but the real
    trainer needs learning-rate warmup and probably float32 master weights, which may cost speed and
    memory. To be measured before phase 8.
- Against the expectations: the speed guesses held (125M 45,000 in 40,000 to 80,000; 350M 17,000 in
  15,000 to 30,000 and 4.6 days in 3 to 6; 1.2B 6,400 in 4,000 to 8,000 and 44 days, "months" too
  pessimistic). The guess that 300M to 500M fits into two weeks was too careful: compute-optimal
  training fits up to about 700M in 16 days.
- What it means for HUBOR (to be settled with the corpus, phase 4):
  - **About 700M** would need 14B tokens in about 16 days, plus overhead for checkpoints and
    evaluation: more than two weeks, and 14B tokens of clean Hungarian text may not exist.
  - **About 350M** reaches its compute-optimal 6.7B tokens in under 5 days, and in two weeks could see
    about 20B tokens (60 per parameter). Small models trained past the optimum answer better for their
    size; the corpus then decides whether those tokens are new text or repeated epochs.
  - **125M** trains on its budget in under a day: the right size for trial runs before the long one.
- Caveats: 50 measured steps, not two weeks: the speed over a long run (heat, background load) is not
  measured. Random tokens and bfloat16 weights, as said above.
