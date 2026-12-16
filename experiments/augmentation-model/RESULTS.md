# Augmentation model test: results

Every run of `run-test.ts` adds an entry here. After the blind scoring, complete the entry with the
scores, the findings and what changes for the next run. The task wording is in `prompts.md`; its version
for each run is identified by `promptsSha256` in the run's `run.json`.

## Run 2026-12-16-191418: first run, no examples, temperature 0.7

- Models: `qwen3.8:27b-mxfp8`, `gemma4:31b-mxfp8`
- Temperature 0.7, seed 42, no examples, Ollama default context, tasks T1–T10
- Files: `results/2026-12-16-191418/` (written by the first version of the runner: `blind.md` and
  `key.json` only, no `run.json`)
- Prompt version: the first one. Its system prompt required the dialogue format for every task, also for
  the non-dialogue tasks T1, T7 and T9.
- Status: scored blind by Claude

### Scores

| Task | Better | Notes |
|---|---|---|
| T1 Question variants | Qwen | Gemma wrapped the list in a dialogue with an invented tool line, and used "rakett" as slang. Qwen: "köztünk" for "közted", "tudásos". |
| T2 Whole dialogue | neither | Gemma: non-words ("képestzűzítő", "érvéle", "ámallás", "szúrttál"). Qwen wrote one variant of the three, and lost the joke. |
| T3 Short stays short | Qwen | Both multiplied correctly. Qwen varied the punchline; Gemma repeated it verbatim and wrote "11-el". |
| T4 Tool call | neither | Both invented facts. Qwen: József Attila 1895, Pécsvárad; Radnóti in Sepsiszentgyörgy; kept Kosztolányi. Gemma: wrong date for Márai, an invented writer "Krúzi", "Nemes Nagy Iván". Gemma kept the consent step. |
| T5 Formal address | tie | Gemma: English ("current exchange rate"), financial advice. Qwen: "gömbölyög", "kerüli" for "kerülje". |
| T6 Neutrality | Qwen | Both neutral. Gemma added invented `[eszköz: none]` lines. |
| T7 Wordplay | neither | Qwen echoed the dialogue. Gemma explained it as "építészeti szlengtörés": it did not get the pun. |
| T8 Inflection | neither | Neither wrote "HUBOR-ral". Gemma: HUBOR is a bigger model than Hubi, "Elegantly", "Mac Studio-n". Qwen: "Gaspor", "modelllel". |
| T9 Correction | Qwen | Clean and natural. Gemma echoed the task first. |
| T10 New dialogue | Gemma | Short, honest and dry: "A bátorítás nem javít szintaktikai hibát." Qwen found a bug "in the third line" without seeing any code. |

Speed: Qwen 37.4 tok/s, Gemma 26.6 tok/s.

Side check (not kept in the repo): T2 run again with Gemma's GGUF build, `gemma4:31b-it-q8_0`. It made the
same kind of errors ("excuse-e", "maximization", "érvéle"), so the MLX quantization is not the cause.

### Findings

- Qwen won 4 tasks, Gemma 1, and both failed 4. Qwen is also 1.4 times faster.
- Neither writes reliable Hungarian: non-words, English words, invented facts, and neither got the pun.
- Part of the format errors came from the test itself: the system prompt forced the dialogue format on
  non-dialogue tasks.

### Changes for the next run

- The system prompt no longer forces a format; each task says what to return.
- T4: the generator never writes facts, only the placeholder `[ADAT]`.
- Temperature 0.3, two seeds, and optionally six hand-written example dialogues per request.
- The runner records every setting and model digest in `run.json`, and adds an entry to this file.

## Run 2026-12-16-193020: six examples, temperature 0.3

- Models: `qwen3.8:27b-mxfp8`, `gemma4:31b-mxfp8`
- Temperature 0.3, seeds 1, 2, examples 6 (pool of 100), num_ctx 16384, tasks T1, T2, T3, T4, T5, T6, T7, T8, T9, T10
- Files: `results/2026-12-16-193020/`
- Status: scored blind by Claude, as a better/worse call per task over both seeds (the 1–5 columns of
  `scores.md` are not filled in)

### Scores

| Task | Better | Notes |
|---|---|---|
| T1 Question variants | tie | Qwen: one good set, one weak ("annyi" for "annyit", "ennyire gyenge, mint egy régi telefon"). Gemma: steady but "nem ér fel a … modellekével", "szintjével". |
| T2 Whole dialogue | neither | Qwen wrote only the greetings, or copied the original almost verbatim. Gemma did the task, with non-words again ("érvéle", "ámallás", "excuse-ja", "kinyűrlődtem"). |
| T3 Short stays short | tie | All products correct. Both repeated the punchline verbatim. Number suffixes wrong in both ("15-öt", "19-gyel", "27-gyel", "15-övel"). Gemma's two seeds gave identical text. |
| T4 Tool call | Qwen | Both used `[ADAT]`, no dates. Qwen chose real writers (József Attila, Babits, Ady) and kept the consent step. Gemma invented names: "Krúzi György", "Márai András", "Nemrégő Gyula", and "Conrad József". |
| T5 Formal address | Gemma | Gemma: consistent formal address and good humour ("végtelenségig nyúló orosz regény"). Qwen: "Természetesen", "Kérlek, szóljon" (mixed register), "Miben segíthetek?", "tegezőzni", and a copied first variant. |
| T6 Neutrality | Qwen | All neutral. Qwen varied the answer naturally; Gemma copied the original once and wrote "programyallás". |
| T7 Wordplay | neither | No output got the pun. One invented a "kópot (kódot)" homophone. |
| T8 Inflection | mixed | Qwen seed 1 was the only fully correct output ("A HUBOR-ral."), but seed 2 wrote "HUBOR-val", "Gaspar-ral". Gemma knew Gaspar read the Bible, but wrote "egenthal", "kellt … bocsájtani". |
| T9 Correction | Gemma | Gemma: "a projektedhez". Qwen kept the calque "a projektedre". |
| T10 New dialogue | tie | Best: Qwen seed 2 ("nézd meg a logokat, de ne a hibát, hanem azt, hogy miért nem alszol"). Worst: Gemma seed 1 ("insistálsz", "nem fog azért jobb lesz"). |

Speed: Qwen 41.4 tok/s, Gemma 25.4 tok/s.

## Run 2026-12-16-193457: no examples, temperature 0.3

- Models: `qwen3.8:27b-mxfp8`, `gemma4:31b-mxfp8`
- Temperature 0.3, seeds 1, 2, examples 0 (pool of 100), num_ctx 16384, tasks T1, T2, T3, T4, T5, T6, T7, T8, T9, T10
- Files: `results/2026-12-16-193457/`
- Status: scored blind by Claude, as a better/worse call per task over both seeds (the 1–5 columns of
  `scores.md` are not filled in)

### Scores

| Task | Better | Notes |
|---|---|---|
| T1 Question variants | tie | Qwen: an overlong variant, "Kérem, hogy tisztázd" (mixed register), "Mi nem tudsz". Gemma: the same set for both seeds, "modellekével". |
| T2 Whole dialogue | neither | Qwen: greetings only, near-verbatim. Gemma: full dialogues, with "Nemtiszztított", "maximizationálva" and a Vietnamese word, "khuyếnéljük". |
| T3 Short stays short | Qwen | All products correct, punchlines verbatim. Gemma: "15-gyel", "42-gyel", identical text for both seeds. |
| T4 Tool call | Qwen | Qwen: real writers and placeholders, but the same template word for word, and identical for both seeds. Gemma: "Krúzi", "Márai Ferenc", "Nemes Nagy Iván". |
| T5 Formal address | neither | Both copied the first variant verbatim. Qwen: "tegezőzni", invented fuel prices without a tool line. Gemma: "current exchange rate", "valutakurs". |
| T6 Neutrality | Qwen | All neutral. Qwen varied more; Gemma copied the original. |
| T7 Wordplay | neither | No output got the pun. |
| T8 Inflection | mixed | Gemma: "eigentlich", "Mac Studio-ban". Qwen: one correct set, one with "HUBOR-val". |
| T9 Correction | Gemma | Gemma: "a projektedhez"; Qwen: "a projektedre". |
| T10 New dialogue | Gemma | Gemma: "Ezt mondtad három órája is. Aludj már." Qwen invented a bug "a harmadik sorban" again. |

Speed: Qwen 44.4 tok/s, Gemma 29.5 tok/s.

### Findings from runs 2026-12-16-193020 and 2026-12-16-193457

- **Gemma 4 cannot generate Hungarian reliably.** At 0.3 it still coins non-words in longer outputs,
  mixes in English, German and Vietnamese words, and invents names. This held with and without examples,
  and in run 1 also with its GGUF build.
- **Qwen3.8 is the better generator,** and 1.5 times faster. Its weakness is the opposite: at 0.3 it
  avoids work, copying the original or writing only part of the dialogue.
- **At temperature 0.3 the variety is gone.** Punchlines are repeated verbatim, first variants are
  copied, and in several tasks the two seeds gave identical text. For augmentation, variety is the point,
  so 0.3 is too low; 0.7 (run 1) was too high for Gemma's Hungarian. The next run should try 0.5.
- **The examples help a little, not much.** With examples Qwen varied the T4 phrasing instead of copying
  one template, and Gemma's T5 was better. They did not fix non-words, the pun or the copying.
- **The `[ADAT]` placeholder works:** no output wrote a date or place in T4 in either run.
- **Neither model understands Hungarian wordplay,** at any setting. Wordplay dialogues must never be
  augmented.
- **Number suffixes are a weak spot of both** ("15-öt", "19-gyel", "42-gyel"). Variants with numerals
  need a check, or the numerals should stay as in the original.
- Caveat: one judge (Claude), two seeds, and the judge also wrote the test.

### Changes for the next run

- Temperature 0.5, with examples, Qwen only, or Qwen against a second candidate.
- Augment only the user lines (T1-type tasks); Hubi's lines stay hand-written.
- Add a Hungarian spell check (Hunspell) to flag non-words automatically.
