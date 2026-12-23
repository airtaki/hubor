# HUBOR

An experiment in how good a small language model can get at one thing: Hungarian.

HUBOR is a small language model, trained from scratch, primarily on Hungarian text, on a single Mac
Studio. The agent built on it is **Hubi**: a character of its own, not a generic assistant.

## Goals

- **Native Hungarian.** Correct spelling, inflection and word order, in Hungarian learned from Hungarian
  text, not translated from English.
- **Knows little, but knows it well.** Facts come from tools (calculator, date, weather, web search), not
  from the model's memory. When Hubi cannot answer, it says so instead of guessing.
- **A character of its own.** Hubi's personality is designed before training, as carefully as a character
  in a novel, and trained into the model itself, not described in a prompt.
- **Security from the start.** Tool results are treated as data, never as instructions, and the model is
  tested against prompt injection.
- **Local and private.** Training and inference run on one machine at home, so no conversation leaves
  it. Training runs can take weeks and survive a power cut.

## Status

December 2026. The first base model is training.

| Phase | State |
|---|---|
| 1. Character and dialogues | Hubi's character drafted; 241 hand-written dialogues; the model for dialogue variants chosen |
| 2. Character test | not started |
| 3. Compute budget | done: the Mac Studio trains a 336M model on 6.7B tokens in about 5 days |
| 4. Pretraining corpus | `corpus-v1` built: 12.5B characters (about 2.9B tokens) of web text, Wikipedia and ParlaMint |
| 5. Tokenizer | `hubor-v1` chosen: byte-level BPE, 32,768 tokens |
| 6. Agent | not started |
| 7. Model and export check | model code written; the Ollama export check is still to do |
| 8. Pretraining | the 336M model is training on corpus-v1 (started 2026-12-19, about 5 days) |
| 9. Fine-tuning on dialogues | after phase 8 |
| 10. Comparison with large models | after phases 8 and 9 |

What each phase is for, and what is decided, is in [PLAN.md](PLAN.md). A four-hour 125M test model
already writes grammatical Hungarian sentences, though it loses the thread after a few of them; it is
a base model, so it continues text rather than answering.

## Repository

| Path | What it holds |
|---|---|
| [PLAN.md](PLAN.md) | the phases, their inputs and outputs, and what is decided |
| [DECISIONS.md](DECISIONS.md) | the technical and project decisions, with their dates and reasons |
| [sources/](sources/) | Hubi's character, phrases, glossary and dialogues (in Hungarian), the character decisions `notes.md`, the dialogue format `FORMAT.md` and the tool definitions `tools.json` |
| [corpus/](corpus/) | the corpus pipeline (`hubor_corpus`: cleaning, quality selection, deduplication, political filter, held-out split, build), its word lists, the source record [SOURCES.md](corpus/SOURCES.md) and the corpus manifests |
| [tokenizer/hubor-v1/](tokenizer/hubor-v1/) | the chosen tokenizer (`tokenizer.json`) |
| [model/](model/) | `hubor_model`: tokenizer training, the Llama-style model in MLX, training, pretraining, evaluation and generation |
| [experiments/](experiments/) | one folder per experiment, each with its runner, a `RESULTS.md` log (expectations, settings, scores, conclusion) and one folder per run under `results/` |

The data itself (downloads, intermediate files, the built corpus, checkpoints) lives outside the repo,
under `~/data/hubor/`.

## Design in brief

- **Model:** a standard Llama-style decoder (RMSNorm, RoPE, SwiGLU, grouped-query attention), written by
  hand in MLX, with weight names and `config.json` in the Hugging Face Llama format, so it can be
  converted to GGUF and run in Ollama. The first full-size model has 337.7M parameters, 24 layers, width
  1024 and a context of 1024 tokens.
- **Training:** bfloat16 compute on float32 master weights, AdamW, a warmup-stable-decay learning-rate
  schedule chosen by short runs, checkpoints every two hours, resumable after a stop, with a progress
  log that a short command reads.
- **Data:** only text whose licence allows it, and no output of other models. Daily domestic political
  news is left out of the web part, whichever side it is on; political knowledge comes from Wikipedia
  and parliamentary speech.
- **Measurement:** bits per character on fixed held-out sets, so models with different tokenizers are
  compared fairly. Expectations are written down before every run, and blind comparisons stay blind.
- **Two languages:** Python (uv, MLX) for everything that touches the model or the training text;
  TypeScript (Node, no build step) for dialogue tooling and the agent. They talk only through files and
  HTTP.

## Running it

Python with [uv](https://docs.astral.sh/uv/), on Apple silicon:

```bash
uv sync
uv run pytest
```

Continue a Hungarian text with a trained model:

```bash
uv run python -I -m hubor_model.generate "Tegnap este, amikor hazaértem,"
```

Follow, stop and resume the pretraining run:

```bash
uv run python -I -m hubor_model.pretrain status --out ~/data/hubor/work/pretrain/336m-v1
uv run python -I -m hubor_model.pretrain stop --out ~/data/hubor/work/pretrain/336m-v1
uv run python -I -m hubor_model.pretrain run --out ~/data/hubor/work/pretrain/336m-v1 --resume
```

TypeScript checks: `npm install`, then `npm run typecheck`.

## How it is made

HUBOR is one developer's learning project, made together with
[Claude Code](https://claude.com/claude-code), Anthropic's coding agent. The work is split like this:

- **The developer:** the idea and the goals; Hubi's character and the hand-written dialogues; the
  direction of every phase and every decision in it; the main hypotheses, such as the one about small
  versus large models in phase 10 of the plan; reviewing word lists, source choices and samples;
  blind scoring; and trying the models by hand.
- **Claude Code:** most of the code, the tests and the technical documentation; drafting each phase's
  plan with options to choose from; running the experiments and writing up their results, with the
  expectations for each run written down before it starts.

Each step was planned together and started only after the developer approved it; the developer also
changed or turned down proposals along the way. Only the developer commits.

## Background

HUBOR follows [Gaspar](https://github.com/airtaki/gaspar), a character-level GPT trained from scratch on
the 1908 Hungarian Károli Bible (10.8M parameters, 1.37 bits per character). Its measurements and
lessons, from residual connections to fair evaluation and tokenizing Hungarian, are the starting point
here.

## Magyarul

A HUBOR egy kicsi, a nulláról, elsősorban magyar szövegen tanított nyelvi modell, amely egyetlen Mac
Studión készül. A rá épülő ágens Hubi, egy gondosan megtervezett, saját karakter. A cél nem az, hogy
a nagy modellekkel versenyezzen, hanem hogy kiderüljön: mennyire lehet jó egy kis modell egyetlen
dologban, a magyar nyelvben.

Hol tart: elkészült a tanítókorpusz (12,5 milliárd karakter webes szövegből, a Wikipédiából és az
Országgyűlés felszólalásaiból) és a 32 768 tokenes tokenizáló, és 2026 decemberében tanul az első,
336 millió paraméteres alapmodell. Utána jön a finomhangolás Hubi párbeszédein.

A projekt a Claude Code segítségével készül: a kód és a műszaki dokumentáció nagy részét a Claude Code
írta, az ötlet, a célok, Hubi karaktere és párbeszédei, a hipotézisek és minden döntés a fejlesztőé.
