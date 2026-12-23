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
