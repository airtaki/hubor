# First fine-tuning trial: the 336M base model on the hand-written dialogues

Phase 9 of `PLAN.md`, a first trial before the character test. Runners: `model/hubor_model/finetune.py`
(training) and `model/hubor_model/talk.py replay` (reading the held-out turns). Each run works in
`~/data/hubor/work/finetune/<run>/`; its `run.json`, `progress.jsonl`, `summary.json` and the replay
files are copied to `results/<run>/` here.

## Design, written on 2026-12-23 before any run

- **Question:** does fine-tuning on the 241 hand-written dialogues alone, without variants, give a model
  that keeps the chat format, calls tools in valid JSON and sounds like Hubi? And which learning rate
  to use from here on.
- **Base:** the final checkpoint of the pretraining run `336m-v1` (float32 master weights).
- **Data:** `~/data/hubor/work/sft/2026-12-23-201246` from `dialogues/convert.ts`: 229 training and 12
  held-out dialogues (18.1, T6.8, T3.2, T5.4, 1.25, 8.3, 16.5, 15.2, 2.4, 16.10, 17.13, 12.4; the first
  4 with tool calls and 8 without, by SHA-256 of the id). Training: 50,019 tokens, of which 14,834 are
  learned (Hubi's turns and their `<|im_end|>`); the longest dialogue is 712 tokens. Held out: 2,961
  tokens, 1,037 learned.
- **Format:** ChatML with Qwen-style tool calls, tokenizer `hubor-v1.1` (the tool tags on ids 4 to 7,
  which pretraining never saw).
- **Runs:** peak learning rate 2e-5, 5e-5 and 1e-4; otherwise the same: 4 epochs of 29 steps, 8
  dialogues a step, 10% warmup then a cosine decay to zero, AdamW (0.9, 0.95) without weight decay,
  gradient clipping 1.0, seed 0. The whole model is trained.
- **Measure:** the held-out loss (nats per learned token) before training and after every epoch.
  The epoch with the lowest one is that run's result; the run with the lowest result wins.
- **Then:** the winner's best epoch replays the 12 held-out dialogues (`talk.py replay`, temperature
  0.7, top-p 0.9, seed 0), and the developer reads them.

## Expectations, written before the runs

- **Before training** the held-out loss is high, about 3 to 4 nats: the base model has never seen the
  chat format, the tool tags or JSON calls.
- **The best held-out loss** is about half of that, 1.5 to 2.2 nats. Lower would be surprising with 229
  dialogues.
- **2e-5** is still improving at epoch 4. **5e-5** is lowest at epoch 2 or 3. **1e-4** reaches the
  lowest training loss, but its held-out loss turns up after epoch 1 or 2 (overfitting: the training
  loss keeps falling while the held-out loss rises). The winner is 5e-5, or 1e-4 at an early epoch.
- **Replay** of the winner:
  - nearly every turn ends with `<|im_end|>` (at most 2 of the 32 held-out turns cut off);
  - at least 80% of its tool calls are valid JSON with allowed arguments (the originals make 5 calls, too
    few for a firm number: this is a first look);
  - it calls the original's tool in at least half of the turns where the original calls one;
  - it seldom calls a tool where the original does not (at most 2 such turns);
  - greetings and short everyday turns are recognizably Hubi: short, dry, natural Hungarian;
  - facts from memory are often wrong, and the answers about itself are only partly right.

## Runs: results, 2026-12-23

From `checkpoints/step-102234` of `336m-v1`, on the data and settings above. Each run took about a
minute (52 to 63 seconds for 116 steps and five evaluations). Outputs in `results/sft-trial-lr-*/`;
the epoch snapshots (about 0.65 GB each) are in `~/data/hubor/work/finetune/sft-trial-lr-*/`.

Held-out loss in nats per learned token (1,037 tokens), training loss (average over the epoch) after
the slash:

| Peak | Before | Epoch 1 | Epoch 2 | Epoch 3 | Epoch 4 | **Best** |
|---|---|---|---|---|---|---|
| 2e-5 | 3.752 | 2.844 / 3.317 | 2.676 / 2.605 | 2.636 / 2.300 | 2.631 / 2.179 | **2.631** (epoch 4) |
| 5e-5 | 3.752 | 2.689 / 3.164 | 2.532 / 2.138 | 2.530 / 1.556 | 2.551 / 1.309 | **2.530** (epoch 3) |
| 1e-4 | 3.752 | 2.584 / 3.062 | 2.525 / 1.670 | 2.587 / 0.895 | 2.692 / 0.571 | **2.525** (epoch 2) |

- **The winner by the rule is 1e-4 at epoch 2** (2.525), but only 0.005 below 5e-5 at epoch 3
  (2.530). On 1,037 held-out tokens that gap is too small to say either is better.
- **Against the expectations:**
  - the loss before training was 3.75, as expected (3 to 4);
  - the shapes came out as expected: 2e-5 still improving at epoch 4, only just; 5e-5 lowest at epoch
    3; 1e-4 lowest at epoch 2, then up while its training loss fell to 0.57, which is overfitting;
  - **the best loss is 2.53, not the expected 1.5 to 2.2.** The expectation counted the format as the
    main thing to learn. But most learned tokens are the content of Hubi's answers, which no amount of
    format learning makes predictable; for comparison, the base model scores 2.98 nats per token on
    held-out web text.
- **Overfitting comes fast:** at 1e-4 the training loss is a fifth of the held-out loss by epoch 4. With
  229 dialogues, two passes at a high rate or three at a middle one are as far as it goes.

## Replay: blind design, written before the replay

The two runs are too close on the held-out loss to choose by it, so both are replayed and read blind,
instead of the winner alone as planned above.

- **Snapshots:** `sft-trial-lr-1e-4/epoch-2` and `sft-trial-lr-5e-5/epoch-3`.
- **Replay:** `talk.py replay` on the 12 held-out dialogues, temperature 0.7, top-p 0.9, seed 0, at most
  256 tokens a turn. Each of Hubi's 32 turns is generated from the original dialogue up to that turn.
- **Blind file** (`results/replay-blind/blind.md`): every turn shows the dialogue so far, Hubi's original
  line and the two generated answers as A and B, the letters drawn at random for every turn; the draw
  is in `key.json`, opened only after `scores.md` is filled in. The machine counts are written to the
  key as well, and stay closed until then.
- **Scores**, for each answer, 1 to 5: natural Hungarian, Hubi's voice, fits the turn (answers what was
  asked, right tool or none); grammar errors as a count; and which of the two is better (A, B or =).
- **Decision rule:** the snapshot with more "better" turns goes on to the chat; with a tie or a gap of
  one or two turns, the lower learning rate (5e-5), as the less overfitted one.
- **Expectations** are the replay expectations above, for both snapshots; and the two read much the
  same, with the 1e-4 one closer to the original lines word for word (more memorized).

## Replay: results, 2026-12-23

Read and scored blind (`results/replay-blind/`: `blind.md`, `scores.md`, `key.json`); the developer read
`blind.md` as well and agreed with the scores without scoring separately.

| Snapshot | Natural Hungarian | Hubi's voice | Fits the turn | Grammar errors | Better | Cut off | Calls made (expected 5) | Valid calls |
|---|---|---|---|---|---|---|---|---|
| `lr-1e-4/epoch-2` | 3.06 | 1.62 | 1.53 | 2 | 11 | 0 | 1 | 0 |
| `lr-5e-5/epoch-3` | 3.03 | 1.66 | 1.56 | 0 | 12 | 1 | 3 (all where none was expected) | 0 |

Equal on 9 turns. **By the rule, 5e-5 goes on** (a gap of one turn), though the two read the same.

- **Against the expectations:** both far below them.
  - Hungarian: fluent and nearly always grammatical, as in pretraining.
  - Hubi's voice: almost absent. Short dry lines now and then, no jokes; the only answer as good as the
    original is "Szívesen." after a thank-you.
  - Roles: it often speaks as the user ("A nagymamám már nincs.", "a kutyák a családom tagjai") or repeats
    the user's line.
  - Facts: made up ("több mint 4000 intelligens fajról érkezett hír", a long looping account of the
    Kálmán filter); it never says it is too small and offers the larger model.
  - Tools: none of the 5 expected calls was made correctly; the calls that appear are in the wrong place
    with the wrong tool (`memory_save` with light arguments, `light_control` for the weather), and the
    tags come out swapped or alone (`…kívánok.</tool_call>`).
  - Cut off: at most 1 of 32, as expected.

## The cause of the swapped tags: tokens pretraining never saw

The chat and tool tokens (ids 2 to 7) never occurred in pretraining, and neither did the other reserved
ids (1 and 8 to 63). Measured on the weights:

- **Input embeddings:** weight decay shrank their rows to zero (norm 0.000 in the final pretraining
  snapshot, against about 1.8 for an ordinary token). After fine-tuning they are 0.01 to 0.02: when the
  model reads `<tool_call>` or `<|im_end|>`, it sees next to nothing.
- **Output rows:** all 63 unused rows moved together to the same vector (cosine 0.999 to 1.000 between
  any two of them). Fine-tuning barely parts them (still 0.997 to 0.999), so the model cannot give
  `<tool_call>` a different score from `</tool_call>` or `<|im_end|>`.
- **Effect,** teacher-forced on the training dialogues with `lr-5e-5/epoch-3`:
  - where `</tool_call>` is due, the model gives ids 1 to 63 together 0.76, the right one only 0.17;
    where `<tool_call>` is due, 0.06; neither is ever the most likely token;
  - where `<|im_end|>` is due, 0.61 on ids 1 to 63 but only 0.35 on `<|im_end|>`: the rest falls on
    other special tokens. That explains the tags left at the end of an answer.
  - with `lr-1e-4/epoch-2` the same pattern, a little less (0.74 on `<|im_end|>`, 0.28 on `</tool_call>`).

The tool calls could not have worked like this, however good the dialogues: that failure is in the
setup, not in the data. The weak voice and the role mix-ups are a separate matter, but the same cause
also blurs where an answer ends, so they are worth measuring again once it is fixed.

## Second trial: the new tokens started from their spelling. Design and expectations, written before the runs

- **Change:** before training, ids 2 to 7 (`<|im_start|>`, `<|im_end|>`, the four tool tags) get the
  mean of the rows of the tokens that spell them as plain text in hubor-v1 (`<`, `/`, `t`, `ool`, `_`,
  `c`, `all`, `>` for `</tool_call>`), in the embedding and in the output layer
  (`finetune.py --new-tokens spelling`). Generation (`generate`, `talk`) never writes padding or the
  reserved ids 8 to 63. Everything else as in the first trial: the same data, base checkpoint, seed and
  settings; peak learning rates 5e-5 and 1e-4, 4 epochs.
- **What the start does,** measured on the base checkpoint: the six input rows go from norm 0 to 0.66 to
  0.77 (ordinary tokens about 1.8); the highest cosine between their output rows from 0.999 to 0.98.
  Opening and closing tags stay alike (0.974 for `<tool_call>`/`</tool_call>`, 0.980 for the response
  tags), as their spellings differ by the `/` only; `<|im_start|>`/`<|im_end|>` 0.89; an ordinary pair of
  tokens about 0.16.
- **Measured:** the held-out loss per epoch; teacher-forced on the training and held-out dialogues, the
  probability of the right token and how often it is the most likely, where `<|im_end|>`, `<tool_call>`
  and `</tool_call>` are due; then the replay of the best epoch of each run (machine counts only, the
  replay read blind only once the calls work).
- **Expectations:**
  - the held-out loss is lower than in the first trial at every epoch, by about 0.05 to 0.2 at the best
    epoch: the tags and `<|im_end|>` are a few percent of the learned tokens, but they were costing
    about 1 to 3 nats each;
  - the best epochs are the same as before (5e-5 at 3, 1e-4 at 2), as the change is in the start, not
    in how fast the rest overfits;
  - at the best epoch, where `<|im_end|>` is due its probability is above 0.8 and it is the most likely
    token every time; where a tag is due, the right one is the most likely in at least 80% of the cases
    on the training dialogues (it was 0% to 25%);
  - the opening and closing tags may still be confused sometimes, as their output rows start nearly
    alike: if fewer than half the tags come out right, that is the next thing to fix;
  - replay: no tags left at the end of an answer; of the 5 expected calls at least 3 made with the
    right tool in valid JSON; at most 2 calls where none is expected.

## Second trial: results, 2026-12-23

Outputs in `results/sft-trial2-lr-*/` (with the replays of the best epochs). The two measuring scripts
are in `tools/`: `tag_probs.py` (teacher-forced probabilities of the chat and tool tokens) and
`blind_replay.py` (the blind A/B file of the first trial).

**Held-out loss** (nats per learned token; the first trial in brackets):

| Peak | Before | Epoch 1 | Epoch 2 | Epoch 3 | Epoch 4 | **Best** |
|---|---|---|---|---|---|---|
| 5e-5 | 3.333 (3.752) | 2.584 (2.689) | **2.483** (2.532) | 2.498 (2.530) | 2.516 (2.551) | **2.483** (2.530) |
| 1e-4 | 3.333 (3.752) | **2.488** (2.584) | 2.492 (2.525) | 2.597 (2.587) | 2.696 (2.692) | **2.488** (2.525) |

**Teacher-forced**, probability of the right token (how often it is the most likely), on the training
dialogues; the held-out ones in the same direction:

| Snapshot | `<\|im_end\|>` (534) | `<tool_call>` (59) | `</tool_call>` (59) |
|---|---|---|---|
| first trial, 5e-5 epoch 3 | 0.35 (96%) | 0.06 (0%) | 0.17 (0%) |
| 5e-5 epoch 2 | 0.60 (98%) | 0.08 (36%) | 0.40 (100%) |
| 5e-5 epoch 4 | 0.71 (99%) | 0.19 (66%) | 0.56 (100%) |
| 1e-4 epoch 1 | 0.56 (97%) | 0.02 (0%) | 0.29 (100%) |
| 1e-4 epoch 2 | 0.79 (97%) | 0.22 (71%) | 0.75 (100%) |

**Replay** (12 held-out dialogues, 32 turns, 5 expected calls):

| Snapshot | Cut off | Calls made | Valid | Right tool | Where none was expected | Tags without a call |
|---|---|---|---|---|---|---|
| 5e-5 epoch 2 | 0 | 1 | 1 | 0 | 1 | 1 |
| 1e-4 epoch 1 | 1 | 0 | 0 | 0 | 0 | 1 |
| 1e-4 epoch 2 | 0 | 0 | 0 | 0 | 0 | 1 |

- **Against the expectations:**
  - the held-out loss is lower at every best epoch, by 0.04 to 0.05: just under the expected 0.05 to 0.2;
  - the best epochs came one earlier than expected (5e-5 at 2, 1e-4 at 1);
  - `<|im_end|>`: fixed. Almost all the probability that went to other special tokens now goes to the
    right one (0.60 of 0.61 at 5e-5 epoch 2); the rest is the ordinary doubt whether the answer ends
    there. Its probability stays below the expected 0.8 except at 1e-4 epoch 2;
  - `</tool_call>`: always the most likely where it is due, as expected;
  - `<tool_call>`: not as expected. It is the most likely in only 0% to 71% of the cases, and on the
    held-out dialogues its probability is 0.01 to 0.05. Where the model does want a tag there, it often
    writes the closing one (1e-4 epoch 2, T3.2: `</tool_call>` then a `weather` call with made-up
    arguments);
  - replay: no expected call was made with the right tool; the only valid call repeats an earlier one
    where none was due (T5.4); tags left at the end of an answer went from 4 to 1;
  - so by the rule above the replays are not read blind yet.
- **What is left is mainly the decision to call.** With the tokens fixed, the model knows where a call
  closes and where an answer ends, but it rarely decides to open one, and when it does the opening and
  closing tag still get mixed up (their output rows start at cosine 0.974). 44 dialogues with 59 calls
  are few for learning when to call a tool. The other answers of these replays were not read.

## Third trial: a random part sets the tags apart. Design and expectations, written before the runs

- **Change:** as the second trial, and each of the six new rows gets a random part as long as an
  ordinary row of its layer (`--new-tokens spelling-noise`, the random state from the run's seed).
  On the base checkpoint the highest cosine between their output rows falls from 0.98 to 0.21 (opening
  and closing tool tag 0.19), the input rows 0.08 to 0.18, like an ordinary pair of tokens (about 0.16);
  their length is that of an ordinary row (about 1.95 at the input). Peak learning rates 5e-5 and 1e-4,
  4 epochs, measured as in the second trial.
- **Expectations:**
  - where `<tool_call>` is due, the opening tag gets more probability than the closing one: the right one
    is the most likely at least as often as in the second trial (36% and 71% at the epochs above), and
    the closing tag is never written in its place in the replay;
  - `</tool_call>` and `<|im_end|>` as in the second trial, as they were already right;
  - the held-out loss within 0.03 of the second trial: the change touches six rows;
  - the decision to call stays rare: on the held-out dialogues `<tool_call>` still below 0.1, and at most
    2 of the 5 expected calls in the replay. That part needs more dialogues with tools, not a better start.

## Third trial: results, 2026-12-23

Outputs in `results/sft-trial3-lr-*/`.

**Held-out loss** (the second trial in brackets): 5e-5 best at epoch 2, **2.457** (2.483); 1e-4 best at
epoch 1, **2.457** (2.488). Per epoch: 5e-5 3.293, 2.518, 2.457, 2.470, 2.494; 1e-4 3.293, 2.457, 2.469,
2.562, 2.679.

**Teacher-forced**, probability of the right tag (how often it is the most likely):

| Snapshot | `<tool_call>` train (59) | held-out (5) | `</tool_call>` train | held-out |
|---|---|---|---|---|
| second trial, 5e-5 epoch 2 | 0.08 (36%) | 0.02 (0%) | 0.40 (100%) | 0.41 (100%) |
| 5e-5 epoch 2 | 0.41 (90%) | 0.07 (0%) | 0.996 (100%) | 0.997 (100%) |
| 5e-5 epoch 4 | 0.58 (95%) | 0.06 (0%) | 0.995 (100%) | 0.997 (100%) |
| 1e-4 epoch 1 | 0.08 (24%) | 0.02 (0%) | 0.981 (100%) | 0.985 (100%) |
| 1e-4 epoch 2 | 0.59 (100%) | 0.19 (20%) | 0.999 (100%) | 0.999 (100%) |

Where a tag is due, almost all the probability given to special tokens now goes to the right one (for
`<tool_call>` at 5e-5 epoch 2: 0.41 of 0.44).

**Replay:**

| Snapshot | Cut off | Calls made | Valid JSON | Allowed | Expected turns with a call | Right tool | Where none was expected | Tags without a call |
|---|---|---|---|---|---|---|---|---|
| 5e-5 epoch 2 | 0 | 2 | 2 | 1 | 0 of 5 | 0 | 2 | 0 |
| 1e-4 epoch 1 | 1 | 0 | 0 | 0 | 0 of 5 | 0 | 0 | 0 |
| 1e-4 epoch 2 | 0 | 4 | 4 | 0 | 2 of 5 | 0 | 2 | 0 |

- **Against the expectations:**
  - opening tag: as expected and more. On the training dialogues it is the most likely in 90% to 100% of
    the cases (36% and 71% before); the closing tag is never written in its place in any replay;
  - `</tool_call>`: better than expected, 0.98 to 0.999 (0.29 to 0.75 before);
  - held-out loss: 0.026 and 0.031 lower, about the expected 0.03;
  - the decision to call: still rare on the held-out dialogues (0.02 to 0.19), as expected; at most 2 of
    the 5 expected calls, as expected.
- **The format works now.** Every call in the replays has both tags in the right order and valid JSON,
  and no tag is left over. What is wrong is the content: unknown tools (`gemma`, `gemma4:31b` as a tool
  name), arguments from another tool (`light_control` with `day` for the weather, `memory_delete` with
  `query`), and calls repeated where the result is already there (T6.8).
- **So the start with a random part (`spelling-noise`) is the one to keep.** What is left, when to call
  and which tool with which arguments, is learned from examples, and 44 dialogues with 59 calls are few.
