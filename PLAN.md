# HUBOR plan

Written 2026-12-16, last updated 2026-12-22. The phases from Hubi's character to a running agent: what each one is for, what it
takes in and gives out, and how we know it is done. Decisions already taken live in
`DECISIONS.md` (Hubi's character: `sources/notes.md`); measurements live in each experiment's `RESULTS.md`. This file links them into one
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
  it, as recorded in `DECISIONS.md` (2026-12-15 and 2026-12-16).
- **Every experiment is recorded**, with its settings, exact versions, outputs, scores and conclusion.
  Blind comparisons stay blind. Before each experiment we write down what we expect, as in Gaspar.
- **Python for the model side, TypeScript for the text and agent side**, talking only through files and
  HTTP (see `CLAUDE.md`).

## Phases

Phases 3, 4 and 5 are done; phase 8 is running (the 336M model, started 2026-12-19). Phase 1 goes on
alongside the rest; phases 2, 6 and the export check of phase 7 can run while phase 8 trains, since they
need little or no GPU. Phase 6 can start with a stand-in model long before HUBOR exists.

### 1. Character and dialogues

- **Goal:** Hubi's character, written down well enough to train from.
- **In:** the developer's ideas and decisions.
- **Out:** `sources/personality.md`, `phrases.md`, `glossary.md`, `situations.md`, a few hundred
  hand-written dialogues in `dialogues.md` and `tool-dialogues.md`, and their variants.
- **Variants:** user lines only, made by `qwen3.8:27b-mxfp8` at temperature 0.6, then a rule-based filter
  (spelling, known wrong forms, number suffixes, phrases to avoid), then a manual review. The
  model choice is measured in `experiments/augmentation-model/`.
- **Done when:** the dialogues reach the targets in the checklist of situations
  (`sources/situations.md`), and the filter passes every variant that goes into the training set.
- **Status:** character drafts and 241 dialogues exist (200 in `dialogues.md`, 41 in `tool-dialogues.md`);
  the generator is chosen; the filter is not written yet, and the first new
  batch from `dialogues-inbox.md` has arrived and is merged.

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
- **Out:** a versioned corpus with a record of every source, its licence and size, and every filter
  step.
- **Done when:** the corpus reaches the token budget from phase 3 and its record is complete.
- **Status:** v1 done (2026-12-17), enough for the 336M budget when read about twice. v2 waits until the
  336M model shows whether a larger model is worth it. Known flaw of v1: wiki markup left in 1.83% of
  Wikipedia documents (found 2026-12-21; fix before the next run, phase 8).
- **Note:** this is likely the largest phase.
- **Two versions.** The budget from phase 3 asks for two corpora, built the same way:
  - **v1**, about 3 to 8B tokens, from the best-scored web text, Wikipedia and ParlaMint. It feeds the
    tokenizer (phase 5) and the first full model, so the whole road can be tried early. After steps 3
    to 6 it held 12.6B characters; after the held-out sets (step 7) train holds 12.5B characters, which
    the hubor-v1 tokenizer turned into 2.88B tokens (the estimate had been 2.7B). Built as `corpus-v1`
    on 2026-12-17; the 336M model trains on it (phase 8).
  - **v2**, at least 14B distinct tokens if the 702M model is to be trained on new text, from the
    larger web sources with our own selection. If v2 stays well below that, the next size is 336M.
  Tokens are counted with our own tokenizer, which came after v1, so the steps record sizes in words and
  characters. Measured with hubor-v1: corpus-v1 train is 1.72B words and 2.88B tokens, about 1.67 tokens
  per word, inside the guessed 1.6 to 1.8.
- **Sources** (checked 2026-12-17). The web corpora are all built from Common Crawl, so they overlap
  heavily and their sizes do not add up.

  | Source | Hungarian part | Licence | Notes |
  |---|---|---|---|
  | FineWeb-2 `hun_Latn` | 30.9B words, 49.9M documents, 92 GB download | ODC-By | Common Crawl 2013–2024, deduplicated globally per language |
  | FineWeb2-HQ `hun_Latn` | 4.5M documents, the top 10% of FineWeb-2 | ODC-By | most of its 84 GB are XLM-RoBERTa embeddings, not text |
  | HPLT 3.0 `hun_Latn` | 75M documents, 102B tokens (Gemma 3 tokenizer), 135 GB | CC0 | Common Crawl and Internet Archive; quality score and web-register labels per document, including machine translation |
  | FinePDFs `hun_Latn` | 3.1M documents, 37B tokens, 35 GB | ODC-By | text from PDFs, much of it legal and educational |
  | Hungarian Wikipedia | 1.26 GB compressed dump (2026-12-01) | CC BY-SA 4.0 | dense, well-spelled text; weighted 2 to 3 times |
  | ParlaMint-HU | about 30M tokens | CC BY 4.0 | parliamentary speech: close to spoken language, but political |
  | HunSum-1 | 1.14M news articles | CC BY-NC-SA | left out of v1 for political balance |
  | Webcorpus 2.0 (BME) | about 9B words | Common Crawl terms | built from Common Crawl around 2019; mostly overlaps FineWeb-2 and HPLT |

- **Licence of web text.** ODC-By and CC0 cover the packaging of the web corpora; the text itself
  belongs to its authors. Using it rests on the EU text and data mining exception (DSM Directive
  Article 4, Hungarian Copyright Act 35/A §), which allows mining unless the rights holder opted out in
  a machine-readable way; Common Crawl honours `robots.txt`. Decided 2026-12-17 (`DECISIONS.md`):
  used on that basis for this private project; the weights are not published for now.
- **Output of other models stays out**, as the ground rules say: FinePDFs only from its Docling branch
  (text extracted directly), not from its RolmOCR branch (read by a vision language model); HPLT
  documents labelled as machine translation are dropped. Quality scores from other models may be used
  to select text, since none of their output becomes training data.
- **Steps.** Each starts after approval; each measurement is an experiment with its expectations
  written first.
  1. **Source record:** `corpus/SOURCES.md` with URL, pinned revision (Hugging Face commit), licence,
     download date and size for every source. The data itself lives outside the repo, under
     `~/data/hubor/` (`raw/`, `work/`, `corpus/`).
  2. **Survey on samples:** a shard or two of each source. Measure words and characters, encoding
     errors (*õ* and *û* for *ő* and *ű*), the share of words Hunspell knows, mixed languages,
     boilerplate, swearing, and the share of news sites by political leaning.
  3. **Cleaning:** Unicode NFC, encoding repair, line filters for menus and cookie banners, marking old
     spelling, masking e-mail addresses and phone numbers, a filter on swearing density. Code in
     `corpus/hubor_corpus/`; rules, tuning runs and results in `experiments/corpus-clean/RESULTS.md`.
  4. **Quality selection:** for v1, machine-translated hosts dropped by a reviewed host list and a
     suspect rule, a Hunspell threshold against foreign-language pages, and the old-spelling flag;
     the FineWeb2-HQ score is kept for weighting. HPLT scores and register labels, and a quality
     classifier for fluent junk, are for v2. Results in `experiments/corpus-quality/RESULTS.md`.
  5. **Deduplication across sources:** for v1 by paragraph (100+ characters) and whole document across
     FineWeb2-HQ, Wikipedia and ParlaMint: boilerplate in 100+ documents removed, one copy of the rest
     kept in the most original holder, web copies of Wikipedia removed, near-copies dropped; and
     decontamination (13 words in a row) against the dialogues, `personality.md` and `phrases.md`;
     the character test and the held-out sets join the check once they exist. MinHash is for v2. Results in `experiments/corpus-dedup/RESULTS.md`.
  6. **Political balance:** daily domestic political text leaves the web part, whichever side it is on
     (decided 2026-12-17); political knowledge comes from ParlaMint and Wikipedia. A reviewed term list
     (`corpus/lists/politics-terms.tsv`) flags documents, and a blind reading checks the rule on both
     sides. Results in `experiments/corpus-politics/RESULTS.md`.
  7. **Held-out sets:** validation and test per source, chosen by a hash of the document id (web 0.1%,
     Wikipedia 0.5%, ParlaMint 1% each, whole sessions); the test sets are the fixed text for
     comparing bits per character. For the comparison with other models (phase 10) a fresh set:
     Wikipedia articles created after the newest compared model was published (from 2026-08-14,
     3,549 articles), since the large models may have read our held-out web documents. Web train
     documents that hold half of a held-out web document (near copies; boilerplate and site templates
     do not count) are dropped from train; every new source of v2 goes through the same rule. No
     held-out document enters tokenizer training. Ids, overlap and decisions:
     `experiments/corpus-split/RESULTS.md`.
  8. **Mix and version:** source weights, sharded Parquet files and a `MANIFEST.json` with every count
     and filter setting. This is `corpus-v1`; v2 follows the same road with the larger sources.
     Built 2026-12-17 (`~/data/hubor/corpus/v1/`, manifest in `corpus/manifests/corpus-v1.json`):
     12.50B characters and 1.72B words of train, weights web 1, Wikipedia 2, ParlaMint 1. Results in
     `experiments/corpus-build/RESULTS.md`.

### 5. Tokenizer

- **Goal:** a BPE tokenizer for Hungarian, saved as a Hugging Face `tokenizer.json`.
- **How:** train a few vocabulary sizes on a corpus sample and compare them fairly (bits per character
  with the same model and data, as Gaspar learned to measure). Add the chat template's special tokens.
- **Done when:** a vocabulary size is chosen, and a tiny model with it passes the export check in
  phase 7.
- **Chosen 2026-12-18: `tokenizer/hubor-v1/`**, byte-level BPE with 32,768 tokens, Llama 3's
  pre-tokenizer, 64 special tokens (`<|endoftext|>`, `<|pad|>`, `<|im_start|>`, `<|im_end|>` and 60
  reserved). 16k, 32k and 64k were compared by training the 125M shape for the same time: after one
  hour 16k led by 0.015 bits per character and 64k was out; after four hours 16k and 32k were equal
  within noise (0.002), and 32k won by the rule fixed before the run. corpus-v1 train is about 2.88B
  tokens with it. Results in `experiments/tokenizer/RESULTS.md`.
- **Moved here from phase 7:** the comparison needed a model, so the first version of the model code
  (`model/hubor_model/`: the Llama-style model with Hugging Face names, token streams, the training loop
  and the sliding-window evaluation) was written in this phase. Phase 7 builds on it.

### 6. Agent

- **Goal:** Hubi as a TypeScript agent: chat, tools (lights, calendar, weather, web search, calculator,
  memory, larger models; defined in `sources/tools.json`), helper models, configuration, memory.
- **How:** OpenAI-compatible API through the `openai` package, so HUBOR, local helper models in Ollama
  and cloud models with the user's own key are all reached the same way. Tool results are data, never
  instructions.
- **Can start early:** with a stand-in model in place of HUBOR, then switched by configuration.
- **Tool-call format** (decided 2026-12-21, `DECISIONS.md`): the OpenAI-compatible tool interface
  outside (JSON Schema definitions in `sources/tools.json`); inside the model's text, ChatML with
  Qwen/Hermes-style `<tool_call>` JSON and `<tool_response>` results. One departure: only the tool names
  go into the system message, because the full definitions would take 1,100 of the model's 1,024 tokens;
  the parameters are learned in fine-tuning. Memory is part of the same interface: the always-needed
  facts in the system message, the rest through `memory_search`, `memory_save` and `memory_delete`,
  limited by the agent to the current user's memories. Source format: `sources/FORMAT.md`; source
  dialogues: `sources/tool-dialogues.md`.
- **Memory search by meaning** (planned 2026-12-23): a plain text match misses most memories, since
  Hungarian inflects the words ("vásárolni", "vásárláskor", "bevásárlás"). The agent stores an
  embedding of every memory from a local multilingual embedding model through Ollama (for example
  `bge-m3`), next to the text; a search embeds the query and returns the closest few memories of
  the current partner by cosine similarity. No vector database: a few thousand vectors are compared
  in memory. A minimum similarity, measured on real Hungarian memories, makes an unrelated search
  return `[]`, as the dialogues expect; a text match may be added for names and numbers. The
  `memory_search` interface does not change, so the dialogues and the training data do not depend
  on it.
- **Open:** how Hubi recognises its developer.

### 7. Model and export check

- **Goal:** the HUBOR model code in MLX, proven to run outside MLX before any long training.
- **How:** write the Llama-style model and training loop; train a tiny model for a few minutes; export
  it to Hugging Face format, convert to GGUF, load it in Ollama and in `mlx_lm.server`, and check that
  the logits match the MLX model within a small tolerance. With the chat template, check that a tool
  call written in the `<tool_call>` format comes back from Ollama as a structured tool call.
- **Known step:** llama.cpp's converter recognises a pre-tokenizer by the hash of a test text's tokens,
  which depends on the vocabulary, so it will not recognise `hubor-v1` by itself; it has to be mapped to
  `llama-bpe` by hand. At run time llama.cpp knows this pre-tokenizer.
- **Done when:** the tiny model answers through Ollama's OpenAI-compatible endpoint with the expected
  outputs. Which architectures Ollama imports directly changes between versions; the GGUF route is the
  safer one.
- **Status:** the model and training code exist (written in phase 5), with a `generate` command to try a
  model by hand. The export check is still to do, on the four-hour 125M model from the tokenizer
  comparison, while phase 8 runs. Decided 2026-12-18 not to export earlier: the base model continues text
  but cannot hold a conversation, so Ollama brings nothing before fine-tuning.

### 8. Pretraining

- **Goal:** the base HUBOR model.
- **Training setup** (measured in phase 3, fixed for 336M on 2026-12-18): bfloat16 forward and backward
  pass on a copy of float32 master weights; AdamW (0.9, 0.95, weight decay 0.1, clipping 1.0); context
  1024 (2048 costs 14% speed); 65,536 tokens per step (4 rows of 1,024 per pass, 16 passes accumulated);
  a warmup-stable-decay learning rate (500 warmup steps, the peak held, a linear decay to zero over the
  last 15%), peak 1.2e-3, chosen by four two-hour runs (3e-4, 6e-4, 1.2e-3, 2.4e-3).
- **Sizes, step by step:**
  1. **125M pilot: left out (decided 2026-12-18).** It was to show whether the corpus, tokenizer and
     trainer work; the tokenizer comparison in phase 5 trained the 125M shape for one and four hours and
     showed that. The rest of its road (fine-tuning, character test, export) goes with the 336M model.
     **336M on corpus-v1** comes next: 6.7B tokens (corpus-v1 about 2.1 times), about 5 days, after
     three two-hour learning-rate runs. The export check of phase 7 runs alongside, on the four-hour
     125M model. Design and results in `experiments/pretrain-336m/RESULTS.md`.
  2. **702M later**, if the 336M model and its fine-tuning show that size is the limit. It needs about
     14B tokens of distinct text (corpus v2) and 16 days, since repeating a small corpus many times
     helps a large model less. 336M can also be trained further from its decay-start checkpoint.
  3. **1.2B is set aside:** about 46 days for its budget.
- **How:** for each size, a short run first to check learning rate, batch size and noise across seeds;
  then the full run with checkpoints, resumable after a stop. Evaluate on the held-out sets in bits per
  character.
- **Progress:** a full run takes days (the 336M run about 5, a 702M run about 16), so the trainer records
  where it stands: every 100 steps (about 7 minutes for 336M) one line in `progress.jsonl` next to the
  checkpoints, with tokens seen out of the budget (as a percentage), steps, elapsed time, an estimated
  finish time from the average speed so far, and the latest training loss; a quick validation every half
  hour and a full one at every snapshot (1B tokens). `pretrain status` shows it at any time, also after a
  restart; `pretrain stop` saves a checkpoint and exits, and `--resume` goes on from there. Live,
  step-by-step display is not needed.
- **Status:** the 336M run (`~/data/hubor/work/pretrain/336m-v1`) ran from 2026-12-19 02:39 to
  2026-12-23 21:29 without a stop: 6.70B tokens, 0.937 bits per character on the full validation set
  (web 0.982, Wikipedia 0.912, ParlaMint 0.815).
- **Before the next pretraining run** (found 2026-12-21 in samples of the running 336M model, which
  goes on as it is):
  1. Find why `wiki.py` leaves infoboxes (*Taxobox*, *Album infobox*, …) and table rows in the text:
     1.83% of Wikipedia train documents, 0.70% of its characters
     (`experiments/corpus-clean/RESULTS.md`, *Wiki markup left in corpus-v1*). Fix the extractor, add
     the failing articles as tests, and add a line check that drops what still looks like markup.
  2. Rebuild the corpus (clean through build) as a new version, so `corpus-v1` stays as the record of
     what the 336M model read, and tokenize new streams.
  3. Compare the samples and validation of the new run with the 336M run on the same prompts.
  4. Keep the ids that pretraining never sees from decaying to zero and collapsing into one output row
     (`experiments/sft-trial/RESULTS.md`, *The cause of the swapped tags*): leave them out of weight
     decay, or give the chat and tool tokens their spelling's rows before pretraining starts.
- **Done when:** the full run is finished and recorded, with its loss curve and evaluation, and the
  first part of phase 10 is measured on the base model.

### 9. Fine-tuning on dialogues

- **Goal:** the base model becomes Hubi.
- **How:** supervised fine-tuning on the dialogues in the chat template, including tool calls; compare
  settings with the character test from phase 2.
- **Done when:** the character test passes at an agreed level, and the model is exported to Ollama as in
  phase 7 and used by the agent.

### 10. Comparison with large models

- **Goal:** find out, by measurement rather than impression, whether a small model trained only on
  Hungarian speaks better Hungarian than large multilingual models (27–31B, such as the Gemma and Qwen
  models used in phases 1 and 2). The question is about language alone: grammar, natural phrasing and
  register, not world knowledge, which the agent can look up.
- **Two hypotheses, written down on 2026-12-17 before any measurement:**
  - The developer's: HUBOR's Hungarian will be better, because all its capacity and its tokenizer
    serve Hungarian, and it never sees English or machine-translated text.
  - Claude's: the large models will be better overall, since much of a model's capacity is shared
    across languages and they have likely read more Hungarian than HUBOR's whole corpus; HUBOR may
    still win on short everyday replies, on sounding natural rather than translated, and on keeping
    Hubi's voice.
- **Part 1, bits per character** (after phase 8, on base models): HUBOR and the base (not
  instruction-tuned) versions of the large models, on the same texts, with token log-probabilities
  from mlx-lm or another runtime that returns them. Bits per character do not depend on the tokenizer,
  so the comparison is fair across vocabularies. Texts: the fresh text from phase 4 step 7, which no
  model can have seen, and our held-out sets, read with the caveat that the large models may have
  seen them. Also measured on the four-hour 125M model from phase 5, to see the trend with size. Claude expects the large
  models to have the lower bits per character.
- **Part 2, blind reading of answers** (after phase 9): 40 to 50 short, everyday questions written by
  the developer, none taken from the dialogues or the character test. HUBOR-Hubi and the instruct
  versions of the large models answer each one; the large models get Hubi's character description as
  their system prompt, so all three try to sound like Hubi and the voice does not give the model away.
  Answers are capped at a similar length and shuffled. The developer scores each answer blind, before
  the key is opened, on:
  - **grammar:** the number of errors (agreement, suffixes, word order, spelling);
  - **naturalness:** 1 to 5, from translated-sounding to how a Hungarian speaker would say it;
  - **content:** right, partly right or wrong, kept apart so that knowledge does not colour the
    language scores.
  Claude may score them too, as a second reader to compare against.
- **Done when:** both parts are run, recorded in an experiment's `RESULTS.md`, and the conclusion
  says which hypothesis held, and where.

## Open questions

- Whether 702M (and corpus v2 with it) follows the 336M model, or the 336M model is trained further from
  its decay-start checkpoint (phases 4 and 8); decided once the 336M model is fine-tuned.
- Whether Ollama recognises the `<tool_call>` prefix in HUBOR's own chat template, or needs a built-in
  parser (phase 7).
- How Hubi recognises its developer without that being easy to fake (phase 6).
- How large the share of generated variants may be against hand-written dialogues.
