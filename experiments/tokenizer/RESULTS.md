# Tokenizer: results

Phase 5 of `PLAN.md`. Which byte-level BPE vocabulary HUBOR uses. The runner is
`model/hubor_model/tokenizer.py` (`train`, `measure`); the model comparison follows in a second runner.
Each run has a folder under `results/` with `run.json` and the measurements.

## Decisions, agreed with the developer before the first run

- **Byte-level BPE** with the Hugging Face `tokenizers` library: no unknown token.
- **Llama 3's pre-tokenizer, unchanged:** words with their leading space, numbers in groups of up to
  three digits. llama.cpp (and so Ollama) runs only pre-tokenizers it knows; it knows this one as
  `llama-bpe`. To check in phase 7: llama.cpp's converter recognises a pre-tokenizer by hashing how the
  tokenizer splits a test text, which depends on the vocabulary, so a new vocabulary is not recognised
  by default and has to be mapped to `llama-bpe` by hand.
- **No normalizer:** llama.cpp would not run it. The corpus is NFC; the agent normalizes its input.
- **No BPE dropout:** it did not help in Gaspar.
- **Special tokens, ids 0 to 63:** `<|endoftext|>` (document boundary), `<|pad|>`, the ChatML pair
  `<|im_start|>` and `<|im_end|>`, and 60 reserved slots for a later tool-call format.
- **Three vocabulary sizes:** 16,384, 32,768 and 65,536 tokens, special tokens included. Each learns from
  a sample of 1B characters of corpus-v1's train split, the first documents of each source's shards
  (a random sample, since the shards are in hash order), in the proportions of the train mix: web 78.9%,
  Wikipedia 19.5%, ParlaMint 1.6%. `min_frequency` 2.
- **First measure, without a model:** characters per token and tokens per word on the validation split,
  per source; the share of words that are one token; the share of the vocabulary used; how typical
  words and numbers are split; and that decoding gives back every validation text exactly.
- **Deciding measure:** the 125M pilot's shape (768 wide, 12 layers) with each vocabulary, trained for
  the same 60 minutes on corpus-v1, measured in sliding-window bits per character on the validation
  split per source. One run repeated with another seed, to see the noise. The winner becomes
  `tokenizer/hubor-v1/` and stays for v2 and the larger model.

A smoke run on 50M characters (16k and 32k; deleted afterwards) worked: 5 to 6 s per tokenizer,
decoding exact, 3.96 and 4.36 characters per token on web validation.

## Expectations, written before the first run

- **Characters per token on web validation:** 16k about 3.9, 32k about 4.4, 64k about 4.8. The 4.6
  used as an estimate in phase 4 lies between 32k and 64k.
- **Train tokens of corpus-v1** with 32k: about 2.8B.
- **Bits per character:** 32k and 64k close (within 0.02); 16k a little worse, because it sees less
  text in the same time. No strong bet on the winner: the seed repeat decides what is noise.
- **Speed:** the 64k model processes about 25 to 35% fewer tokens per hour than the 32k one.
- **Training the tokenizers:** a few minutes each, under 64 GB of memory.

## Run 2026-12-17-211637: the three tokenizers

Trained on 1B characters (web 789M, Wikipedia 195M, ParlaMint 16M) in 29, 30 and 34 s. Measured on the
validation split (`results/2026-12-17-211637/measure.md`):

| Vocabulary | Web | Wikipedia | ParlaMint | Tokens per web word | One-token web words | Train tokens of corpus-v1 |
|---|---|---|---|---|---|---|
| 16,384 | 3.97 | 3.59 | 4.59 | 1.81 | 55.2% | 3.18B |
| 32,768 | 4.37 | 3.96 | 5.02 | 1.65 | 61.3% | 2.88B |
| 65,536 | 4.73 | 4.30 | 5.36 | 1.52 | 66.4% | 2.66B |

(characters per token)

- **Against the expectations:** 3.97, 4.37 and 4.73 characters per token on web against about 3.9, 4.4
  and 4.8: as expected. corpus-v1 train is 2.88B tokens with the 32k vocabulary (expected about 2.8B).
- **Decoding** gives back every validation text exactly with all three.
- **Wikipedia packs worst**, with its names, numbers and foreign words; ParlaMint best, as speech.
- **Splits follow morphemes more as the vocabulary grows:** `ház·ait·okban`, `megért·ették` (16k and 32k)
  and `megértették` (64k); `kert·ben`, `asztal·nál` with 16k but whole words with 32k. Even 64k
  keeps `megszent·ségtelen·íthetetlen·séges·ked·éseit·ekért` in meaningful pieces.
- **Weak spots, the same in all three:** capitals (`B·UD·AP·EST`: whole-word capitals are rare) and
  numbers, which Llama 3's pre-tokenizer cuts into groups of three from the left (`202·6`, `23·4`). Both
  come with keeping llama.cpp's known pre-tokenizer.
- The 64k vocabulary uses 95.5% of its tokens on the web validation text, against 98.6% for 32k: its
  extra tokens are rarer, and each gets fewer training examples.

## Model comparison: setup

`prepare` encoded the same 900M characters of train (the first documents of each source in the mix
proportions) and the whole validation split with each tokenizer: 227M, 208M and 192M train tokens for
16k, 32k and 64k, so an hour of training (about 160M tokens) stays inside one pass.

Every run: the 125M shape (768 wide, 12 layers, 12 query and 4 key/value heads, SwiGLU 2048, untied
output layer, RoPE base 10,000), context 1,024, 16 rows of 1,024 tokens per step (4 × 4 with gradient
accumulation), AdamW (0.9, 0.95, weight decay 0.1), peak learning rate 6e-4 with 300 warmup steps and
a cosine to 6e-5 at the last step, gradient clipping at 1.0, float32 master weights with bfloat16
passes, normal(0, 0.02) initialisation. 60 minutes of training time each (evaluation not counted); the
last step is set from the speed measured over steps 100 to 300. A quick evaluation on 1M characters of
web validation every 10 minutes; the full sliding-window evaluation (context 1,024, stride 512) on all
three validation sources at the end. Plan: 16k, 32k and 64k with seed 0, then 32k with seed 1.

A 3-minute smoke run with 32k (deleted afterwards) worked: 371 ms per step, about 44,000 tokens per
second, loss from 6.45 at step 300 to 5.87 at step 482.

## Model comparison 2026-12-17-211637: results

4 hours 4 minutes in all. Sliding-window bits per character on corpus-v1 validation (table also in
`results/2026-12-17-211637/compare.md`):

| Run | Parameters | Steps | Tokens seen | Tokens/s | Web | Wikipedia | ParlaMint | All |
|---|---|---|---|---|---|---|---|---|
| bpe-16384-seed0 | 100.7M | 10,848 | 178M | 49,520 | 1.2731 | 1.2755 | 1.0602 | **1.2437** |
| bpe-32768-seed0 | 125.8M | 9,727 | 159M | 44,268 | 1.2880 | 1.2937 | 1.0676 | 1.2586 |
| bpe-32768-seed1 | 125.8M | 9,745 | 160M | 44,347 | 1.2861 | 1.2914 | 1.0674 | 1.2567 |
| bpe-65536-seed0 | 176.2M | 8,184 | 134M | 37,266 | 1.3270 | 1.3428 | 1.0941 | 1.2989 |

**Noise:** the two 32k seeds differ by 0.0019 bits per character overall (0.002 web, 0.002 Wikipedia,
0.0002 ParlaMint). The 16k lead over 32k (0.013 to 0.015) is about seven times that; the 64k gap
(0.040 to 0.055) far more. The ranking is the same on all three sources.

**Gap to 16k during training** (quick evaluation, 1M characters of web validation, same text for all;
the 60-minute quick point of the 16k run is missing, so the last column is the full evaluation):

| Minutes | 10 | 20 | 30 | 40 | 50 | 60 (full) |
|---|---|---|---|---|---|---|
| 32k seed 0 | +0.024 | +0.018 | +0.009 | +0.008 | +0.010 | +0.015 |
| 32k seed 1 | +0.022 | +0.017 | +0.006 | +0.010 | +0.007 | +0.013 |
| 64k seed 0 | +0.098 | +0.063 | +0.048 | +0.044 | +0.044 | +0.055 |

**Against the expectations:**

- "32k and 64k within 0.02 bits per character": **wrong**, 0.040 apart.
- "16k a little worse": **wrong**, 16k is the best of the three after an hour.
- "The 64k model processes 25 to 35% fewer tokens per hour than 32k": **wrong in size**, 16% fewer
  (37,266 against 44,268 tokens per second); the output layer costs less than estimated.

**Observations:**

- In one hour each model sees about 1.3 tokens per parameter, far from the 20 of the pilot and the full
  model. This regime favours a small vocabulary: a rare token's embedding and output row get few
  updates, and the smaller model is also faster.
- The gaps shrink as training goes on (32k from 0.023 to about 0.01 in the quick evaluations, 64k from
  0.098 to 0.044). Whether 32k catches up with longer training, this run cannot say.
- With the 702M shape (1536 wide, 24 layers) the output layer is a smaller part of the compute, so the
  speed advantage of a small vocabulary shrinks too.
- 32k packs 10% more text into the same context and needs 10% fewer tokens for the same answer.

**Conclusion so far:** 64k is out. Between 16k and 32k, one hour favours 16k by about 1.2%, with a
shrinking gap; the decision waits for the developer.

## Long comparison: 16k against 32k for 4 hours each (agreed with the developer 2026-12-18)

The one-hour runs leave the choice between 16k and 32k open, so both train four times as long. The
setup is the one above with three changes: 240 minutes of training each, seed 0 only, and a larger
training sample of 3.5B characters in the mix proportions (stream folder `stream-3500m`), so that
neither model sees a document twice (about 900M tokens with 16k, 800M with 32k). Results go to
`results/2026-12-17-211637/compare-4h/` and `compare-4h.md`; the weights to
`weights-4h-seed0/` next to each tokenizer. `tokenizer.py` gained `--vocab` and `--stream` for
`prepare` and `--stream` and `--tag` for `compare` for this.

**Decision rule, fixed before the run:** on the full validation set ("All" bits per character),
32k is chosen if it is at most 0.005 worse than 16k or better; otherwise 16k. 0.005 is about two and a
half times the seed noise measured above (0.0019). The margin goes to 32k because it packs 10% more text
into the context, answers in 10% fewer tokens, and the full model trains far longer than 4 hours.

**Expectations:**

- 16k sees about 710M tokens and 32k about 640M, none twice.
- 16k reaches about 1.16 bits per character overall (± 0.03).
- The 32k gap keeps shrinking, to about 0.005 (between 0.000 and 0.010): close to the threshold.
- About 8 hours 15 minutes in all, with about 5 minutes for the sample.

## Long comparison 2026-12-18: results

8 hours 15 minutes in all (08:02 to about 16:15), the machine otherwise idle. Neither model saw a
document twice. Table also in `results/2026-12-17-211637/compare-4h.md`:

| Run | Parameters | Steps | Tokens seen | Tokens/s | Web | Wikipedia | ParlaMint | All |
|---|---|---|---|---|---|---|---|---|
| bpe-16384-seed0 | 100.7M | 43,494 | 713M | 49,557 | 1.1677 | 1.1508 | 0.9747 | 1.1350 |
| bpe-32768-seed0 | 125.8M | 38,956 | 638M | 44,323 | 1.1698 | 1.1529 | 0.9750 | 1.1369 |

**Gap 32k minus 16k during training** (quick evaluation, 1M characters of web validation, every 10
minutes): +0.047 at 10 minutes, +0.006 to +0.008 from 50 to 80 minutes, then between −0.005 and +0.000
from 90 minutes on, ending at −0.005 at 230 minutes. On the full validation set at the end 32k is
0.0019 behind (0.0021 web, 0.0021 Wikipedia, 0.0003 ParlaMint): the size of the seed noise.

**Against the expectations:**

- Tokens seen, about 710M and 640M, none twice: as expected.
- 16k about 1.16 (± 0.03): 1.135, inside the range at its lower edge.
- 32k gap about 0.005 (0.000 to 0.010): 0.0019, inside the range.
- About 8 hours 15 minutes: as expected.

**Decision by the rule fixed before the run:** 32k is 0.0019 behind, under the 0.005 threshold, so
**the vocabulary is 32,768**. With four times the training the one-hour lead of 16k is gone: the two are
equal within noise, and the 32k advantages (10% more text per context, 10% fewer tokens per answer, more
whole words) decide. The trend in the quick evaluations favours 32k as training gets longer, which is
where the pilot (about 2.5B tokens) and the full model go.

The tokenizer is `~/data/hubor/work/tokenizer/2026-12-17-211637/bpe-32768/tokenizer.json`, copied
unchanged to `tokenizer/hubor-v1/tokenizer.json` (SHA-256
`016294d7881f608d0cad6f69c72e0738d7572838a2df7caeed882aefa2cc7ec7`).
