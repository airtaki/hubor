# Pretraining the 336M model on corpus-v1

Phase 8 of `PLAN.md`. Runner: `model/hubor_model/pretrain.py`. Each run works in
`~/data/hubor/work/pretrain/<run>/` (checkpoints and snapshots are large); its `run.json`,
`progress.jsonl` and the snapshots' `eval.json` are copied to `results/<run>/` here.

## Decisions, agreed on 2026-12-18 before the first run

- **336M on corpus-v1, the 125M pilot left out.** The tokenizer runs (125M for one and four hours)
  already showed that the corpus, tokenizer, trainer and evaluation work; what the pilot would add is
  done by the 336M run itself. 702M waits for corpus v2, as it needs about 14B tokens of distinct text.
- **Shape:** 1024 wide, 24 layers, 16 query and 4 key/value heads, SwiGLU 2816, untied output layer,
  RoPE base 10,000, context 1,024: 337.7M parameters (304.1M outside the embeddings) with hubor-v1.
- **Budget:** 6.7B tokens, about 20 per parameter. corpus-v1 train is 2.88B tokens, about 3.2B with
  Wikipedia counted twice, so the run sees it about 2.1 times. At the 16,300 tokens per second measured
  in phase 3 this is about 4.8 days.
- **Data:** each epoch visits every 1,025-token window of web and ParlaMint once and of Wikipedia twice,
  in a new random order; the window borders move by 389 tokens each epoch.
- **Batch:** 64 rows of 1,024 tokens, 65,536 tokens per step (4 per pass, 16 passes accumulated):
  about 102,000 steps. Accumulation costs no speed on this machine, so the batch can be small; the plan
  first said 131,072 tokens, halved before the code was written so that two-hour learning-rate runs
  have enough steps (about 1,800) to say something.
- **Learning rate:** warmup-stable-decay. 500 warmup steps, the peak held, a linear decay to zero over
  the last 15% of the steps. A checkpoint is kept where the decay starts, so the run can be lengthened
  from there later. AdamW (0.9, 0.95), weight decay 0.1, gradient clipping 1.0, float32 master weights
  with bfloat16 passes, as in phase 3 and 5.
- **Checkpoints** every 2 hours (about 4 GB: float32 weights, optimizer state, data position), the last
  two kept; `--resume` continues exactly. **Snapshots** every 1B tokens: bfloat16 weights for
  `generate` and a full sliding-window evaluation. Quick evaluation every 30 minutes.
- **Stops by itself** if the loss is NaN or stays 1 nat above its running average for 50 steps.
- **While it runs** the machine may do light work (pgAdmin, browsing), nothing heavy on the GPU.

## Learning-rate runs: design, written before the runs

Three runs of 2 hours each (117M tokens, about 1,790 steps) with peak learning rates 3e-4, 6e-4 and
1.2e-3, everything else as in the full run, the decay over their own last 15%. Compared on the full
validation set ("All" bits per character) at the end.

**Decision rule:** the lowest wins; if two are within 0.005 (2.5 times the seed noise measured in
phase 5), the lower learning rate, as the safer one over five days. If the winner is 3e-4 or 1.2e-3, one
more run beyond it (1.5e-4 or 2.4e-3).

**Expectations:**

- About 16,000 to 16,500 tokens per second with this batch.
- 6e-4 and 1.2e-3 within 0.01 of each other; 3e-4 about 0.02 to 0.03 worse after only 1,800 steps.
- The best ends at about 1.27 to 1.30 bits per character overall (the 125M model reached 1.257 after
  160M tokens; 336M learns more per token, but sees fewer here).
- No loss spikes at 1.2e-3; if any, at most short ones.

## Before the learning-rate runs: encoding and checks, 2026-12-18

**Encoding** (`pretrain.py encode`, 5.5 minutes) into `~/data/hubor/work/streams/corpus-v1-hubor-v1/`:

| Stream | Documents | Tokens |
|---|---|---|
| train web | 3,545,521 | 2,477,506,573 (3 parts) |
| train Wikipedia | 394,553 | 342,616,052 |
| train ParlaMint | 565 | 44,996,958 |
| validation web / Wikipedia / ParlaMint | 3,643 / 1,984 / 8 | 2,592,949 / 1,636,259 / 586,202 |

Train is 2.865B tokens, 3.208B with Wikipedia counted twice, so 6.7B tokens are 2.09 epochs. The first
attempt failed: MLX arrays hold at most 2**31 − 1 elements, and the web stream is 2.48B tokens. Streams
over 1B tokens are now saved in parts; a window never crosses a part border.

**First smoke run: 700 tokens per second instead of 16,000.** The 16 accumulated passes were unrolled
into one compiled graph (as in `train.py`, where 4 passes were fine), which kept the activations of all
16 micro-batches in memory at once and drove the machine into swap. Now each micro-batch's gradient is
computed and evaluated on its own, and a second compiled function applies the update.

**Speed check, 20 steps:** 16,250 tokens per second, as measured in phase 3.

**Resume check, 31 steps:** a run stopped after its checkpoint at step 8 and resumed ended at 2.7536
bits per character; the same run without a stop at 2.7546, and once more at 2.7534. The difference
from a resume is the same size as between two identical runs, which differ because the GPU does not sum
in a fixed order. The unit test checks on a tiny model that weights and optimizer state resume exactly.

## Learning-rate runs: results, 2026-12-18 and 19

Commit of the trainer: the working tree after `7018268` (pretrain.py not yet committed). Each run 1,786
steps, 117M tokens, 2.0 hours; outputs in `results/lr-*/`.

| Peak | Web | Wikipedia | ParlaMint | **All** | Quick (web, step 1,350) | Tokens/s | Highest loss after warmup | Highest grad norm after warmup |
|---|---|---|---|---|---|---|---|---|
| 3e-4 | 1.3249 | 1.3038 | 1.0859 | **1.2844** | 1.4524 | 16,363 | 5.048 | 0.685 |
| 6e-4 | 1.2883 | 1.2602 | 1.0561 | **1.2466** | 1.4220 | 16,381 | 4.793 | 0.746 |
| 1.2e-3 | 1.2783 | 1.2482 | 1.0483 | **1.2363** | 1.4198 | 16,379 | 4.712 | 0.373 |

- **1.2e-3 is lowest**, 0.0103 below 6e-4: more than the 0.005 of the rule, and the order is the same on
  every source. No run stopped, no loss spike in any.
- **Against the expectations:** the speed was as expected (16,363 to 16,381). 6e-4 and 1.2e-3 are 0.0103
  apart, just outside the expected 0.01. 3e-4 is 0.048 behind the best, worse than the expected 0.02
  to 0.03. The best, 1.236, is better than the expected 1.27 to 1.30. No spikes at 1.2e-3, as expected.
- **The gap is made in the decay:** at step 1,350, before it, 6e-4 and 1.2e-3 were 0.002 apart on the
  quick evaluation; the higher peak gained more from the decay.

**By the rule, one more run at 2.4e-3**, as 1.2e-3 is at the edge of the range.

### The 2.4e-3 run: rule written before it

- Same settings as the other three. Compared with 1.2e-3 by the same rule: the lower "All" wins; within
  0.005, the lower learning rate (1.2e-3).
- **No further runs** whichever wins: a short run favours a higher learning rate (the best peak falls as
  a run gets longer), so going higher on two-hour evidence would be the wrong way to err over five days.
- **1.2e-3 also if 2.4e-3 is unsteady:** a stop, or loss or gradient-norm jumps after warmup clearly above
  those of 1.2e-3 (highest loss 4.71, highest grad norm 0.37).
- **Expected:** within 0.01 of 1.2e-3, either way; a few short loss jumps are possible.

### The 2.4e-3 run: result, 2026-12-19

| Peak | All | Web | Wikipedia | ParlaMint | Highest loss after warmup | Highest grad norm | Tokens/s | Quick bpc at steps 450/900/1349 |
|---|---|---|---|---|---|---|---|---|
| 1.2e-3 | **1.2363** | 1.2783 | 1.2482 | 1.0483 | 4.712 | 0.373 | 16,379 | 1.738 / 1.5061 / 1.4198 |
| 2.4e-3 | 1.2684 | 1.3101 | 1.2838 | 1.0738 | 4.877 | 0.246 | 16,338 | 1.8017 / 1.5461 / 1.459 |

- **1.2e-3 is chosen.** 2.4e-3 is worse by 0.032, on every source, and behind at every quick evaluation.
  It ran steadily (no stop, no spike, smaller gradient norms), so the steadiness clause was not needed.
- **Against expectations:** expected within 0.01 of 1.2e-3; it was 0.032 worse. The optimum on two-hour
  evidence lies between 6e-4 and 2.4e-3, close to 1.2e-3, so the edge of the range was not a real edge.
- **For the long run** the peak stays 1.2e-3: the best peak falls as a run gets longer, and 6e-4 was only
  0.010 behind, so there is room on the safe side; going lower on a guess would throw away measured gain.

### A stop that saves first (added 2026-12-19, before the long run)

Stopping used to lose up to two hours, the time since the last checkpoint. Now `pretrain stop --out
<dir>` (or SIGTERM, or Ctrl-C) lets the current step finish, saves a checkpoint and exits; the run writes
its process id to `run.pid`, `status` says whether it is running, and a second `run` on a running folder
is refused. Checked on a 31-step run: stopped at step 19 (checkpoint `step-19`, a `paused` line in the
log), the second `run` refused while it ran, the resume finished at 2.7533 bits per character, as the
uninterrupted smoke runs before (2.7546, 2.7534). Two new tests; 71 pass.

## The long run: 336m-v1, started 2026-12-19

- Started 2026-12-19 at 02:39, detached from the shell (its own session), with the settings agreed
  above and the chosen peak: `pretrain run --out ~/data/hubor/work/pretrain/336m-v1 --lr 1.2e-3`.
  337.7M parameters, 102,234 steps of 65,536 tokens (6.70B, about 2.1 epochs), decay from step 86,899.
- First progress line, step 100: 16,373 tokens per second, average loss 8.84, expected end
  2026-12-23 at about 20:19.
- **Expected:** no spike stop; quick bits per character below the two-hour runs' 1.42 within the first
  day; final "All" about 0.95–1.05 bits per character (the 4-hour 125M model was 1.137 on fewer tokens
  and a smaller model; a guess, not a fit).
- After warmup, step 600 (0.7 h): average loss 5.01, grad norm 0.37, 16,376 tokens per second; quick
  evaluation 1.7439 at step 450, as the two-hour 1.2e-3 run (1.738). Steady through the peak.

## The long run: result, 2026-12-23

Finished 2026-12-23 at 21:29 after 102,234 steps and 6.70B tokens: 114.8 hours, 114.2 of them
training (the rest went to evaluation and checkpoints), without a stop or a resume. Outputs in
`results/336m-v1/` (`run.json`, `progress.jsonl`, each snapshot's `eval.json`); the weights stay in
`~/data/hubor/work/pretrain/336m-v1/` (`snapshots/final` for `generate`, `checkpoints/step-102234` and
`decay-start` to fine-tune or lengthen the run).

| Snapshot | Step | Web | Wikipedia | ParlaMint | **All** |
|---|---|---|---|---|---|
| 1B tokens | 15,259 | 1.1282 | 1.0779 | 0.9325 | **1.0848** |
| 2B | 30,518 | 1.1038 | 1.0504 | 0.9108 | **1.0598** |
| 3B | 45,777 | 1.0932 | 1.0397 | 0.9040 | **1.0497** |
| 4B | 61,036 | 1.0862 | 1.0315 | 0.9005 | **1.0428** |
| 5B | 76,294 | 1.0818 | 1.0274 | 0.8962 | **1.0385** |
| 6B (decay from step 86,899) | 91,553 | 1.0533 | 0.9944 | 0.8732 | **1.0094** |
| final | 102,234 | 0.9824 | 0.9125 | 0.8150 | **0.9369** |

- **Against the expectations:**
  - no spike stop, as expected; the highest loss after warmup was 4.60 at step 700, the highest
    gradient norm 0.47 at step 80,500;
  - the quick evaluation was below the two-hour runs' 1.42 after 1,350 steps (1.4173), well within the
    first day;
  - the final "All" is 0.937, a little better than the expected 0.95 to 1.05;
  - 16,287 tokens per second on average, as measured before.
- **The decay did most of the late work:** over the stable phase the gain shrank from 0.025 (1B to 2B)
  to 0.004 (4B to 5B); the 15% of steps under a falling learning rate brought 0.10 more (5B to final),
  as the two-hour runs showed on a small scale.
- **Second epoch:** from about 3.2B tokens the run read the corpus again. The validation went on
  falling steadily, with no sign of overfitting.

**Samples** from `snapshots/final` (`generate`, temperature 0.8, top-p 0.9, seed 0, 120 tokens):

- **Grammar:** fluent and correct in all four. Suffixes, agreement, word order and punctuation are
  right, the long sentences hold together.
- **Facts:** made up where the prompt asks for them. The Balaton "több mint 13 000 km hosszan húzódik"
  and lies "Magyarország és Ausztria határán"; the numbers have the right form but not the right
  values.
- **Register:** each beginning gets its own kind of text: a story, an encyclopedia article with a
  `Földrajz` heading, an essay, a letter.
- **Repetition:** the letter goes round in circles ("sikerült összecsuknom a kabátomat…") and starts
  again from "Kedves Anna!", as a base model does without a stopping point.
