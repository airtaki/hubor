# HUBOR: summary

Closed on 2026-12-24. A Hungarian version is in [SUMMARY.hu.md](SUMMARY.hu.md).

## The question and the answer

HUBOR set out to find how good a small language model, trained from scratch on one Mac Studio, can get
at one thing: Hungarian. The answer, for a 336M model on 6.7B tokens:

- **Its Hungarian is good.** Suffixes, agreement, word order and punctuation come out right, in
  generated text and in chat answers alike: in the blind replay of the first fine-tuning trial, 2
  grammar errors in 64 generated answers.
- **It does not think.** It loses the thread, speaks as the user, makes up facts and never makes a
  correct tool call. Grammar came cheaply; meaning did not.

The project's goal, a model that speaks Hungarian well, was reached. The agent built on it, Hubi, was
not: 336M parameters and 241 dialogues are not enough for a character that follows a conversation and
uses tools.

## What was built

| Part | Result | Record |
|---|---|---|
| Hubi's character | personality, phrases, glossary, situations, 241 hand-written dialogues (200 conversational, 41 with tools; 59 tool calls in 44 dialogues) | `sources/` |
| Compute budget | the M5 Max (64 GB) trains 336M at 16,300 tokens per second: 6.7B tokens in about 5 days | `experiments/compute-budget/` |
| Corpus `corpus-v1` | 12.5B characters, 1.72B words, 2.88B tokens: FineWeb2-HQ web text (3.5M documents), Wikipedia (395k articles), ParlaMint (565 sessions); cleaned, filtered, deduplicated, daily political news left out | `corpus/`, `experiments/corpus-*/` |
| Tokenizer `hubor-v1` | byte-level BPE, 32,768 tokens; equal to 16k within noise after four hours of training (0.0019 bits per character), chosen for packing 10% more text | `tokenizer/`, `experiments/tokenizer/` |
| Model | Llama-style decoder written by hand in MLX: 337.7M parameters, 24 layers, width 1024, context 1024 | `model/` |
| Pretraining | 6.70B tokens in 114.8 hours (2026-12-19 to 23) without a stop; **0.937 bits per character** on the held-out set (web 0.982, Wikipedia 0.912, ParlaMint 0.815) | `experiments/pretrain-336m/` |
| Fine-tuning | three trials on the dialogues; held-out loss from 3.75 to 2.46 nats per token; the chat and tool format works, the content does not | `experiments/sft-trial/` |
| Large models as helpers | Qwen3.8 27B, Gemma 4 31B and EuroLLM 22B tested blind for writing dialogue variants and correcting Hungarian | `experiments/augmentation-model/` |

## Fine-tuning in numbers

Blind replay of the 12 held-out dialogues (32 of Hubi's turns), scored 1 to 5 per answer:

| | Natural Hungarian | Hubi's voice | Fits the turn | Grammar errors | Correct tool calls |
|---|---|---|---|---|---|
| first trial, two snapshots | 3.03 and 3.06 | 1.62 and 1.66 | 1.53 and 1.56 | 0 and 2 | 0 of 5 |

The language score is held down by content, not by grammar: fluent sentences that do not answer the
question. After the third trial every tool call that appears has both tags in the right order and valid
JSON; but the calls come in the wrong places, with unknown tools or another tool's arguments, and none
of the 5 expected calls was made correctly.

## What was learned

1. **Grammar is the cheap part.** A 336M model learns Hungarian morphology fully from about 20 tokens
   per parameter. Keeping roles apart, staying on the topic and knowing when to call a tool need far
   more capacity or far more examples.
2. **Tokens that pretraining never saw must be given a start.** Weight decay shrank their input rows to
   zero and pulled all 63 unused output rows into one vector, so `<tool_call>`, `</tool_call>` and
   `<|im_end|>` could not be told apart. Starting them from the mean of their spelling plus a random part
   fixed the format; in a new pretraining run they should be left out of weight decay.
3. **241 dialogues overfit in two or three passes.** The training loss falls to a fifth of the held-out
   loss by the fourth epoch. When to call a tool, and with which arguments, is not learned from 59
   examples.
4. **The decay does the late work.** In the warmup-stable-decay schedule the last 15% of the steps, under
   a falling learning rate, brought 0.10 bits per character; the last billion tokens of the stable phase
   brought 0.004.
5. **Large multilingual models do not write reliable Hungarian either.** Gemma 4 coins non-words at every
   temperature, Qwen3.8 keeps calques and wrong number suffixes, and neither corrects Hungarian text
   reliably. The errors that matter most (number suffixes, known wrong forms) are caught better by rules
   than by a model.
6. **Writing the expectation first pays.** About half the expectations missed, in both directions, and
   each miss pointed at something: the tag collapse, the cost of the decay, the size of the content
   loss.

## Against large models

The first part of phase 10 compared how well each model predicts Hungarian text, in bits per character
(lower is better), on Wikipedia articles newer than every model compared and on held-out web,
Wikipedia and ParlaMint text (`experiments/compare-bpc/RESULTS.md`):

| Model | Fresh Wikipedia | Web | ParlaMint |
|---|---|---|---|
| Gemma 4 31B (base, 8-bit) | **0.670** | **0.775** | **0.715** |
| Gemma 4 12B (base) | 0.843 | 0.921 | 0.839 |
| HUBOR 336M | 0.873 | 0.980 | 0.820 |
| Qwen3.8 27B (post-trained, 8-bit) | 0.962 | 1.103 | 1.054 |
| HUBOR 125M | 1.089 | 1.160 | 0.974 |

- HUBOR reads Hungarian about as well as Gemma 4 12B, a model 35 times its size, and beats it on
  parliamentary speech. It beats Qwen3.8 27B everywhere, though Qwen has no base model and chat
  training costs it here. Gemma 4 31B is clearly better, by 0.2 bits per character.
- Of the two hypotheses of 2026-12-17, Claude's (the large models are better overall) holds for the
  best large model; the developer's holds against the weaker ones.
- No sign that the large models had read the test text, and 8-bit quantization costs nothing
  measurable.
- This measures reading, not writing: whether HUBOR's own Hungarian is more correct than a large
  model's (part 2 of phase 10, a blind rating of written answers) was not measured.

## What was left open

- Part 2 of phase 10, the blind reading of written answers against a large model's, was not run.
- The character test (phase 2), the agent (phase 6), the Ollama export (phase 7) and the variant filter
  (phase 1) were not built.
- The known flaw of `corpus-v1` (wiki markup in 1.83% of Wikipedia documents) was not fixed, as no
  second pretraining run followed.
- The weights stay private, as decided on 2026-12-17.

## Where the data is

Code, sources, results and logs are in this repository. The corpus, the token streams, the checkpoints
and the fine-tuned snapshots are outside it, under `~/data/hubor/`: the base model in
`work/pretrain/336m-v1/` (`snapshots/final`, `checkpoints/step-102234`, `decay-start`), the fine-tuning
runs in `work/finetune/`.
