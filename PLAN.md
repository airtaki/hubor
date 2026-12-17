# HUBOR plan

Draft, 2026-12-16. The phases from Hubi's character to a running agent: what each one is for, what it
takes in and gives out, and how we know it is done. Decisions already taken live in
`sources/notes.md`; measurements live in each experiment's `RESULTS.md`. This file links them into one
path and is updated as phases finish.

## Ground rules

These hold for every phase.

- **Runs where everything else runs.** HUBOR must load in Ollama and answer through an OpenAI-compatible
  API, so the agent can talk to it like any other model. That fixes four things from the start:
  - **A standard Llama-style architecture** (RMSNorm, RoPE, SwiGLU, grouped-query attention), written by
    hand in MLX for learning, with weight names and `config.json` matching the Hugging Face Llama format.
  - **A Hugging Face tokenizer** (`tokenizer.json`, BPE), because conversion and Ollama expect one.
  - **A fixed chat template**, used the same way in the fine-tuning data, the Modelfile and the agent.
  - **Two ways to serve it:** Hugging Face safetensors → GGUF (llama.cpp) → `ollama create hubor`, and
    `mlx_lm.server` straight from the MLX weights. Both offer an OpenAI-compatible endpoint, which the
    TypeScript agent reaches with the `openai` package and a configurable `baseURL`.
- **Local and private.** Training and inference run on the Mac Studio (M5 Max, 64 GB). Long runs save
  checkpoints, survive a power cut and report their progress at every checkpoint (see phase 8).
- **Clean training data.** Only text whose licence allows it. Output of other models never becomes
  training data, except variants of hand-written dialogues made by a local model whose licence allows
  it, as recorded in `sources/notes.md` (2026-12-15 and 2026-12-16).
- **Every experiment is recorded**, with its settings, exact versions, outputs, scores and conclusion.
  Blind comparisons stay blind. Before each experiment we write down what we expect, as in Gaspar.
- **Python for the model side, TypeScript for the text and agent side**, talking only through files and
  HTTP (see `CLAUDE.md`).

## Phases

Phases 1 and 2 are going on now and run alongside the rest. Phase 6 can start, with a stand-in model,
long before HUBOR exists.

### 1. Character and dialogues

- **Goal:** Hubi's character, written down well enough to train from.
- **In:** the developer's ideas and decisions.
- **Out:** `sources/personality.md`, `phrases.md`, `glossary.md`, a few hundred hand-written dialogues in
  `dialogues.md`, and their variants.
- **Variants:** user lines only, made by `qwen3.8:27b-mxfp8` at temperature 0.6, then a rule-based filter
  (spelling, known wrong forms, number suffixes, phrases to avoid), then the developer's review. The
  model choice is measured in `experiments/augmentation-model/`.
- **Done when:** the dialogues cover the checklist of situations (to be written), and the filter passes
  every variant that goes into the training set.
- **Status:** character drafts and 109 dialogues exist; the generator is chosen; the filter is not
  written yet. Build it when the first new batch from `dialogues-inbox.md` arrives.

### 2. Character test

- **Goal:** a fixed set of 50 to 100 prompts, each with what Hubi should do, run after every training to
  check that Hubi is still Hubi. It is also the behaviour spec, so it comes before the data.
- **In:** `personality.md`, the dialogues.
- **Out:** a test file and a TypeScript runner against the OpenAI-compatible API, with a scoring sheet.
- **Covers:** tone and length, "I don't know, let me check", tool use, informal and formal address,
  Hungarian-only replies, mirrored political questions (each side asked the same way), prompt
  injection through tool results, crisis messages, the near-swearing easter eggs.
- **Done when:** a stand-in model (for example `gemma4:31b` with a character prompt) can be run and
  scored with it end to end.

### 3. Compute budget

- **Goal:** know how large a model the Mac Studio can train, and in how long.
- **How:** a small MLX script trains Llama-style models of a few sizes (for example 50M, 150M, 300M
  parameters) for a few hundred steps in bfloat16, and measures tokens per second and memory.
- **Out:** a table of size → tokens per second → days for a given number of tokens. With the rule of
  thumb of about 20 training tokens per parameter, this fixes the model size and the corpus size.
- **Done when:** model size, context length and training token budget are decided and recorded.
- **Status:** measured (`experiments/compute-budget/RESULTS.md`). With float32 master weights and
  warmup, as the real trainer will run:

  | Size | Tokens/s | 20 tokens per parameter | Days for it | Tokens in 14 days |
  |---|---|---|---|---|
  | 125M | about 43,000 | 2.5B | 0.7 | about 52B |
  | 336M | 16,300 (measured over an hour) | 6.7B | 4.8 | 19.7B |
  | 702M | about 9,900 | 14.0B | 16.4 | 12.0B |
  | 1.2B | about 6,150 | 24.3B | 45.7 | 7.4B |

  Rows other than 336M are the benchmark speeds less the 4.5% that float32 master weights cost.
  Memory is not the limit (the 1.2B model would need under 30 GB); time and the corpus are. The size is
  chosen step by step, as phase 8 describes.

### 4. Pretraining corpus

- **Goal:** enough clean, licensed Hungarian text for the chosen budget.
- **Steps:** pick sources and check each licence (public web corpora's Hungarian part, Wikipedia,
  public-domain literature, others); download; identify the language; filter quality; remove
  duplicates; keep political news sources balanced or leave daily political news out; decide what to
  do with swearing; hold out validation and test sets.
- **Out:** a versioned corpus with a record of every source, its licence and size, and every filter
  step.
- **Done when:** the corpus reaches the token budget from phase 3 and its record is complete.
- **Note:** this is likely the largest phase.

### 5. Tokenizer

- **Goal:** a BPE tokenizer for Hungarian, saved as a Hugging Face `tokenizer.json`.
- **How:** train a few vocabulary sizes on a corpus sample and compare them fairly (bits per character
  with the same model and data, as Gaspar learned to measure). Add the chat template's special tokens.
- **Done when:** a vocabulary size is chosen, and a tiny model with it passes the export check in
  phase 7.

### 6. Agent

- **Goal:** Hubi as a TypeScript agent: chat, tools (calculator, date, weather, web search), helper
  models, configuration, memory.
- **How:** OpenAI-compatible API through the `openai` package, so HUBOR, local helper models in Ollama
  and cloud models with the user's own key are all reached the same way. Tool results are data, never
  instructions.
- **Can start early:** with a stand-in model in place of HUBOR, then switched by configuration.
- **Open:** the tool-call format HUBOR will be trained on; how Hubi recognises its developer.

### 7. Model and export check

- **Goal:** the HUBOR model code in MLX, proven to run outside MLX before any long training.
- **How:** write the Llama-style model and training loop; train a tiny model for a few minutes; export
  it to Hugging Face format, convert to GGUF, load it in Ollama and in `mlx_lm.server`, and check that
  the logits match the MLX model within a small tolerance.
- **Done when:** the tiny model answers through Ollama's OpenAI-compatible endpoint with the expected
  outputs. Which architectures Ollama imports directly changes between versions; the GGUF route is the
  safer one.

### 8. Pretraining

- **Goal:** the base HUBOR model.
- **Training setup** (measured in phase 3): bfloat16 forward and backward pass on a copy of float32
  master weights; AdamW with linear learning-rate warmup; context 1024 (2048 costs 14% speed); 4,096
  tokens per step, with gradient accumulation for a larger effective batch.
- **Sizes, step by step:**
  1. **125M pilot.** Trains on its compute-optimal 2.5B tokens in under a day. It goes through the
     whole road: pretraining, a first fine-tuning on the dialogues, the character test, export to
     Ollama. It shows whether the corpus, tokenizer, trainer and export work, and what a small HUBOR
     can already do.
  2. **Then 336M or 702M**, decided from the pilot and from the corpus. 336M reaches its
     compute-optimal budget in about five days and can be trained well past it in two weeks. 702M
     needs about 14B tokens and 16 days: it is the choice only if the pilot is healthy and the corpus
     holds about 14B tokens of distinct text, since repeating a small corpus many times helps a large
     model less.
  3. **1.2B is set aside:** about 46 days for its budget.
- **How:** for each size, a short run first to check learning rate, batch size and noise across seeds;
  then the full run with checkpoints, resumable after a stop. Evaluate on the held-out sets in bits per
  character.
- **Progress:** the full run is expected to take at least two weeks, so at every checkpoint the trainer
  records where it stands: tokens seen out of the budget (as a percentage), steps, elapsed time, an
  estimated finish time from the average speed so far, and the latest training and validation loss. It
  appends this as one line to a progress log next to the checkpoints, so a short command can show it at
  any time, also after a restart. Live, step-by-step display is not needed.
- **Done when:** the full run is finished and recorded, with its loss curve and evaluation.

### 9. Fine-tuning on dialogues

- **Goal:** the base model becomes Hubi.
- **How:** supervised fine-tuning on the dialogues in the chat template, including tool calls; compare
  settings with the character test from phase 2.
- **Done when:** the character test passes at an agreed level, and the model is exported to Ollama as in
  phase 7 and used by the agent.

## Open questions

- 336M or 702M after the 125M pilot (phases 4 and 8).
- Which sources make up the corpus, and how large it can get (phase 4).
- The tool-call format and the chat template's exact tokens (phases 5, 6, 9).
- How Hubi recognises its developer without that being easy to fake (phase 6).
- How large the share of generated variants may be against hand-written dialogues.
