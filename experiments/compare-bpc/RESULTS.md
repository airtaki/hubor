# Comparison with large models: bits per character

Phase 10, part 1 of `PLAN.md`. Runner: `score.py` in this folder. Each run works in
`~/data/hubor/work/compare-bpc/<run>/`; its `run.json` and `scores.json` are copied to `results/<run>/`
here.

## Design, written on 2026-12-23 before any run

- **Question:** do large multilingual models predict Hungarian text better than HUBOR, measured in bits
  per character? This tests the two hypotheses of 2026-12-17 (`PLAN.md`, phase 10) on the base models.
  It measures how well a model knows the language and the text, not how well it writes.
- **Models:**

  | Name | Weights | Notes |
  |---|---|---|
  | `hubor-336m` | `~/data/hubor/work/pretrain/336m-v1/snapshots/final` | bfloat16 |
  | `hubor-125m` | the four-hour 125M model of the tokenizer comparison (`weights-4h-seed0`) | bfloat16, for the trend with size |
  | `gemma-4-31b` | `mlx-community/gemma-4-31b-8bit`, revision `0d4d1351` | base model, 8-bit; the bfloat16 weights (62.5 GB) do not fit in 64 GB |
  | `qwen3.8-27b` | `mlx-community/Qwen3.8-27B-8bit`, revision `1159008f` | post-trained: Qwen released no base model of Qwen3.8; 8-bit |
  | `gemma-4-12b` (if it runs) | `google/gemma-4-12B`, bfloat16, and an 8-bit conversion of it | base model; a size point in the same family, and the cost of 8-bit quantization measured directly |

- **Texts** (all from `~/data/hubor/corpus/v1/`):
  - **fresh** (the main result): all 3,549 Wikipedia articles created on or after 2026-08-14, 15.4M
    characters. No compared model can have trained on them; their content may still be known from
    other languages.
  - **wiki-test, web-test, parlamint-test:** the first documents of each test shard (a random sample,
    as the shards are ordered by a hash of the id) up to 2M characters each. HUBOR never trained on
    them; the large models may have, so a large model that gains much more on wiki-test than on fresh
    against HUBOR shows contamination.
- **Same context for every model.** Every document is cut into pieces of at most 4,000 characters, at
  a line break where one falls in the last half of the piece, else at a space; the pieces put together
  give the document back exactly. Every model reads every piece on its own, from its own
  document-start token (`<|endoftext|>` for HUBOR and Qwen, `<bos>` for Gemma), and every character is
  scored once. 4,000 characters are about 920 HUBOR tokens, inside its context of 1,024; a piece that
  is longer in HUBOR tokens is read with a sliding window of 1,024 tokens, stride 512. So no model gets
  more history than another: a large model's long context brings no advantage here, which is also why
  these numbers are a little higher than HUBOR's own validation (0.937), where the history runs on
  across documents.
- **Measure:** the sum of the negative log-probabilities of all scored tokens, in bits, divided by the
  characters of the text, per text set. Also per document, to compare models on the same documents.
- **Checks:** for every piece and model, decoding the tokens must give the piece back exactly; pieces
  that do not are counted and reported, and left out for all models alike. A run of 200 pieces first
  measures the speed of each model.

## Expectations, written before the runs

- **hubor-336m:** 0.95 to 1.02 on fresh (0.912 on Wikipedia validation, but fresh articles are on new
  topics, and every piece starts cold).
- **hubor-125m:** 0.10 to 0.15 above hubor-336m.
- **gemma-4-31b:** 0.75 to 0.85 on fresh, clearly below HUBOR: Claude's hypothesis holds for bits per
  character.
- **qwen3.8-27b:** 0.85 to 1.00: post-training costs it on raw text, and Hungarian is a smaller part of
  its training.
- **Order on fresh:** gemma-4-31b < qwen3.8-27b < hubor-336m < hubor-125m.
- **Contamination:** the large models' lead over HUBOR is larger on wiki-test than on fresh, by a few
  hundredths.
- **ParlaMint:** HUBOR's best set (it trained on parliamentary speech); the large models' lead is
  smallest there.
- **8-bit quantization** (gemma-4-12b, if it runs): costs under 0.005 bits per character.
- **Round trip:** every tokenizer gives every piece back exactly, except perhaps a handful.

## Speed check, 2026-12-23

The first 200 pieces of a set, to time the full runs (folders `speed-*`; the numbers are on 200
pieces only and are not the result).

| Model | Pieces | Tokens/s | Characters per token | Bits per character on these pieces |
|---|---|---|---|---|
| hubor-336m | 200 of each set | 35,461 | 4.0 to 4.4 | fresh 0.892 |
| gemma-4-31b | 200 of fresh | 496 (374 over the first 100) | 2.84 | fresh 0.677 |

- At about 500 tokens per second a large model needs about 3 hours for fresh (5.4M of its tokens) and
  about 1.2 hours for the three test samples: about 4 hours per large model, not the 1 to 3 hours
  guessed in the plan.
- No piece failed the round trip in either model.
- Already on 200 pieces HUBOR is below the expected 0.95 to 1.02 on fresh; the full run decides.

## Gemma 4 12B: how it is loaded

`google/gemma-4-12B` (revision `1a2c7729`, 24 GB, one bfloat16 file) has the newer `gemma4_unified`
type, which mlx-lm 0.32.2 does not know, and no MLX build of the base model exists. Its file header
shows the language model's weights under exactly the names of the 31B model (`model.language_model.*`,
677 tensors with the vision and audio parts), and its text config differs from the 31B one only in
the sizes (width, layers, heads) and the type name. So it is loaded with mlx-lm's `gemma4` model from
a copy of its folder whose config gives the `gemma4` type; the weights are the same files. If that
fails, the 12B is left out.

## Full runs, 2026-12-23 to 2026-12-24

Folders `full-*`; the table over all six runs is in `results/report/scores.json`. All 8,470 pieces
(fresh 6,025, web-test 981, wiki-test 852, parlamint-test 612) were scored by every model; no piece
failed the round trip in any tokenizer, so none was left out.

| Model | fresh | wiki-test | web-test | parlamint-test |
|---|---|---|---|---|
| gemma-4-31b (8-bit) | **0.670** | **0.705** | **0.775** | **0.715** |
| gemma-4-12b (8-bit) | 0.839 | 0.885 | 0.919 | 0.838 |
| gemma-4-12b (bfloat16) | 0.843 | 0.888 | 0.921 | 0.839 |
| hubor-336m | 0.873 | 0.913 | 0.980 | 0.820 |
| qwen3.8-27b (8-bit, post-trained) | 0.962 | 1.025 | 1.103 | 1.054 |
| hubor-125m | 1.089 | 1.152 | 1.160 | 0.974 |

Difference from hubor-336m (negative: the model predicts the text better than HUBOR):

| Model | fresh | wiki-test | web-test | parlamint-test |
|---|---|---|---|---|
| gemma-4-31b | -0.204 | -0.208 | -0.205 | -0.104 |
| gemma-4-12b (bfloat16) | -0.031 | -0.026 | -0.059 | +0.019 |
| qwen3.8-27b | +0.089 | +0.111 | +0.123 | +0.235 |
| hubor-125m | +0.216 | +0.239 | +0.180 | +0.155 |

### Speed and heat

Tokens per second, as the progress lines give them (running averages from the start of the run):

| Model | After 100 pieces | After 1,000 | At the end | Characters per token | Time |
|---|---|---|---|---|---|
| hubor-336m | 37,122 | 37,826 | 36,737 | 4.15 | 2.3 min |
| hubor-125m | 82,227 | 89,759 | 89,009 | 4.15 | 1.0 min |
| qwen3.8-27b | 948 | 1,032 | 1,047 | 2.83 | 120.0 min |
| gemma-4-31b | 860 | 863 | 862 | 2.86 | 144.5 min |
| gemma-4-12b (bfloat16) | 1,872 | 2,011 | 2,020 | 2.86 | 61.6 min |
| gemma-4-12b (8-bit) | 2,058 | 2,134 | 2,135 | 2.86 | 58.3 min |

- No run slowed down over its length, and `pmset -g therm` recorded no thermal, performance or CPU
  power warning after the four runs nor after the two 12B runs, although the GPU stood at 95 to 96 °C during the large models
  (82 °C at most during pretraining). The machine did not throttle.
- Gemma 4 31B ran at 862 tokens/s here, not the 496 of the speed check: the check (23:17 to 23:23) ran
  while Qwen3.8 and Gemma 4 12B were still downloading.
- Qwen3.8 is faster than the slightly smaller Gemma because three quarters of its layers use linear
  attention.

### Against the expectations

- **hubor-336m 0.95 to 1.02 on fresh: wrong, it is better.** 0.873 on fresh, and 0.913 on wiki-test
  against 0.912 on Wikipedia validation: starting every piece cold costs it almost nothing.
- **hubor-125m 0.10 to 0.15 above: wrong, the gap is larger.** 0.15 to 0.24; size mattered more than
  expected, least on ParlaMint.
- **gemma-4-31b 0.75 to 0.85: wrong, it is better still.** 0.670 on fresh, 0.20 below HUBOR. Claude's
  hypothesis holds: a large base model predicts Hungarian text clearly better than HUBOR.
- **qwen3.8-27b 0.85 to 1.00: right**, 0.962, but it is worse than HUBOR on every set.
- **Order gemma-4-31b < qwen3.8-27b < hubor-336m < hubor-125m: wrong.** The order is gemma-4-31b <
  hubor-336m < qwen3.8-27b < hubor-125m on fresh, wiki-test and web-test; on ParlaMint Qwen is last.
- **Contamination: not seen.** Gemma's lead is 0.208 on wiki-test and 0.204 on fresh, a difference
  of 0.004, not the few hundredths expected; Qwen's deficit is even larger on wiki-test. All models,
  HUBOR included, find the fresh articles easier than the older ones (about 0.04 to 0.06): the
  difference is in the text, not in what the models saw.
- **ParlaMint: right.** Gemma's lead is halved there (0.104 against about 0.205), and Qwen's
  deficit is largest. HUBOR's training on parliamentary speech shows.
- **8-bit quantization under 0.005: right.** The 8-bit 12B differs from the bfloat16 one by 0.001 to
  0.004, and it is the 8-bit one that scores lower (better) on every set: the difference is noise of
  the rounding, not a loss. The 8-bit numbers of the 31B and the 27B can be read as their full numbers.
- **Round trip: right**, no failure at all.

### Gemma 4 12B

- Converted to 8 bits with `mlx_lm convert -q --q-bits 8 --q-group-size 64` (8.5 bits per weight,
  12 GB). The relabelled config differs from the 31B one only in the sizes (width, layers, heads, key
  and value heads); every other text setting has the same value.
- The 12B is about as good as HUBOR: 0.03 to 0.06 better on Wikipedia and web text, 0.02 worse on
  ParlaMint. Going from 12B to 31B within one family is worth 0.17 on fresh.
- So a 336M model trained only on Hungarian reads Hungarian about as well as a multilingual model
  about 35 times its size, and one about 90 times its size is clearly better.

### What it means

- The developer's hypothesis (HUBOR is better at Hungarian than the large models) holds against
  Qwen3.8 27B, is a draw against Gemma 4 12B, and fails against Gemma 4 31B. Neither large model was trained for Hungarian, so the result depends
  on how much Hungarian a model saw, not on its size alone.
- Qwen is post-trained, so it is measured at a disadvantage: chat training moves a model away from
  raw text. No Qwen3.8 base model exists; the comparison with it is a comparison with what can be
  fine-tuned.
- Bits per character measure how well a model knows the text, not whether its own writing is
  correct: in the augmentation trials Gemma 4 made up words that do not exist. A lower number here
  does not settle the second hypothesis (fluent but less correct writing); it only shows that Gemma
  knows the language better than HUBOR as a reader.
