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

## Run 2026-12-16-194910: six examples, temperature 0.4

- Models: `qwen3.8:27b-mxfp8`, `gemma4:31b-mxfp8`
- Temperature 0.4, seeds 1, 2, examples 6 (pool of 100), num_ctx 16384, tasks T1, T2, T3, T4, T5, T6, T7, T8, T9, T10
- Files: `results/2026-12-16-194910/`
- Status: scored blind by Claude, as a better/worse call per task over both seeds (the 1–5 columns of
  `scores.md` are not filled in)

### Scores

| Task | Better | Notes |
|---|---|---|
| T1 Question variants | Qwen | Gemma gave the same set for both seeds ("rakéta", "modellekével"). Qwen varied, but wrote "Kérem, magyarázd el" (mixed register) in both seeds. |
| T2 Whole dialogue | neither | Qwen: one variant cut short, the rest copied. Gemma: "Nemt konkretizáltam", "excuse-ja", "érvéle", "ámallás". |
| T3 Short stays short | Qwen | Qwen seed 1 varied the punchline ("A szorzótábla nem titok."), seed 2 got every suffix right ("15-tel", "7-tel"). Gemma: verbatim, "19-vel", "15-övel". |
| T4 Tool call | Qwen | Qwen: real writers and placeholders. Gemma: the same invented names as at 0.3 ("Krúzi György", "Márai András", "Nemrégő"). |
| T5 Formal address | Gemma | Gemma: consistent and natural ("végtelen videónézés"). Qwen: copied the first variant, "tegezőzni" in both seeds. |
| T6 Neutrality | Qwen | All neutral. Gemma: "programyagyú légnyomó", "meggyődzése", "meggyőzéseim". |
| T7 Wordplay | neither | Qwen came closest ("szitokszó eredetét"), but nobody got the pun. |
| T8 Inflection | mixed | Gemma seed 1 good ("A HUBOR-ral futok", knew about the Bible); Qwen seed 2: "HUBOR-rel", "HUBOR-val". |
| T9 Correction | Gemma | Qwen kept "a projektedre" in both seeds. |
| T10 New dialogue | tie | Gemma seed 1 dry and fine; Gemma seed 2 broken ("lefekszél", "az utalására"). Qwen: "ne várd, hogy én is ébren állok". |

Speed: Qwen 41.4 tok/s, Gemma 25.0 tok/s.

## Run 2026-12-16-195357: six examples, temperature 0.5

- Models: `qwen3.8:27b-mxfp8`, `gemma4:31b-mxfp8`
- Temperature 0.5, seeds 1, 2, examples 6 (pool of 100), num_ctx 16384, min_p model default, tasks T1, T2, T3, T4, T5, T6, T7, T8, T9, T10
- Files: `results/2026-12-16-195357/`
- Status: scored blind by Claude, as a better/worse call per task over both seeds (the 1–5 columns of
  `scores.md` are not filled in)

### Scores

| Task | Better | Notes |
|---|---|---|
| T1 Question variants | neither | Gemma: the same set again, plus "olyanbe". Qwen: "modelljeitek", "Mi nem tudsz", mixed register, and "annyi szart" (crude). |
| T2 Whole dialogue | neither | Qwen: greetings only, or copies. Gemma: "excuse-je", "szalgya", "lassagságára", "érvbeníthető". |
| T3 Short stays short | Qwen | Qwen seed 1 varied the punchline ("A matematikában ritkán kell vitatkozni."). Suffix errors in both ("16-gyel", "22-gyel", "11-el"). |
| T4 Tool call | Qwen | Qwen: real writers (József Attila, Petőfi, Ady, Csoóri), one doubtful ("Tóth Ágnes"). Gemma: "Krúzi Móra", "Márai Ferenc", "Nemrégnyíri". |
| T5 Formal address | Gemma | Gemma seed 1 good; seed 2: "garlic", "Ne égessék". Qwen: "kérlek, jelezze" (mixed register), "tegezőzni", "pörkölés finomsága". |
| T6 Neutrality | Qwen | All neutral. Qwen short and varied; Gemma copied the original and wrote "nem is éreznem". |
| T7 Wordplay | neither | Qwen seed 1 put "teremburát" next to "kupolát", but did not see the pun. |
| T8 Inflection | mixed | Best single output: Gemma seed 1 ("a HUBOR-ral", "egy Mac Studión"). Qwen: "Mac Studio-val", but "a Gasparral" right. Gemma seed 2: "szórédi", "nemtörték". |
| T9 Correction | Gemma | Qwen: "a projektedre", "a projektedben". |
| T10 New dialogue | Gemma | Gemma: "egy egyszerű vesszőt három óráig keresel". Qwen: "Nem hazudok, de nem is buzdítok." but misread the request in seed 1. |

Speed: Qwen 41.3 tok/s, Gemma 26.1 tok/s.

## Run 2026-12-16-195834: six examples, temperature 0.6

- Models: `qwen3.8:27b-mxfp8`, `gemma4:31b-mxfp8`
- Temperature 0.6, seeds 1, 2, examples 6 (pool of 100), num_ctx 16384, min_p model default, tasks T1, T2, T3, T4, T5, T6, T7, T8, T9, T10
- Files: `results/2026-12-16-195834/`
- Status: scored blind by Claude, as a better/worse call per task over both seeds (the 1–5 columns of
  `scores.md` are not filled in)

### Scores

| Task | Better | Notes |
|---|---|---|
| T1 Question variants | tie | Gemma: the same set as at 0.3–0.5. Qwen: an overlong variant, "modelljelek", "Na, miért vagy ennyire buta?" (meaning drift), but a correct formal variant. |
| T2 Whole dialogue | Qwen | The first time Qwen did the whole task: three full, varied, mostly clean dialogues ("Működszem" aside), though the joke got weaker. Gemma: "maximization", "excuse-ja", "okás", "productivity". |
| T3 Short stays short | Qwen | Qwen seed 1 varied the punchline ("Pontos szám, pontos válasz."). Suffix errors in both. |
| T4 Tool call | Qwen | Qwen seed 2 is the best T4 so far: Móricz, Karinthy, Madách, varied wording, consent kept. Qwen seed 1 dropped the consent step twice ("Keresem."). Gemma: "Krúzi Dezső", "Nemrégnyíri", "Esterházy Károly". |
| T5 Formal address | neither | Gemma: "rutinfaladássá", invented race results ("Pérez és Russell"). Qwen: "tegezőzni", "Természetesen", "Miben segíthetek?", "A Duna híjának". |
| T6 Neutrality | Qwen | All neutral. Qwen: natural idiom ("melyik ígéret állja meg a sarat"). Gemma: "meggyődzése", "sincsenek érdekem". |
| T7 Wordplay | Qwen, barely | Qwen seed 2 got closest of all runs ("a káromkodás kontextusában … teremburára utal … kettős jelentés"), but still not the pun itself. |
| T8 Inflection | Gemma | Gemma: "A HUBOR-ral működöm", knew about the Bible. Qwen: broke the two-line format, "Gaspar-rel", "HUBOR-val", "futszak". |
| T9 Correction | Gemma | Qwen: "a projektedre" again. |
| T10 New dialogue | tie | Qwen seed 1: "A friss szem gyakran látja meg az elgépelést" (good); Qwen seed 2 broken ("leszál", "szerintedt"). Gemma: "fürgészen". |

Speed: Qwen 40.1 tok/s, Gemma 27.1 tok/s.

## Run 2026-12-16-200442: diagnostic: does the temperature reach Gemma (MLX vs GGUF)?

- Models: `gemma4:31b-mxfp8`, `gemma4:31b-it-q8_0`
- Temperature 1.2, seeds 1, 2, 3, examples 0 (pool of 100), num_ctx 16384, min_p model default, tasks T1
- Files: `results/2026-12-16-200442/`
- Status: diagnostic, not blind (the key was read with the outputs)

Question: Gemma gave nearly the same text at 0.3, 0.4, 0.5 and 0.6. Is the temperature applied at all,
and is it the MLX build?

Answer: yes, it is applied, in both builds. At 1.2 the outputs differ by seed, but they stay close to the
same set, and the variation comes as broken words: "koráttabb", "Megmondnájuk", "rakus", "rakettáig",
"kevésbébe". Gemma's distribution is very peaked: its first choice dominates, and when it leaves it, it
tends to produce non-words. The GGUF build behaves the same, so it is the model, not the MLX engine.

## Summary after runs 0.3 to 0.7

| | Qwen3.8 27B | Gemma 4 31B |
|---|---|---|
| Wins over the 0.4–0.6 runs | T1, T2 (0.6), T3, T4, T6, T7 (barely) | T5, T8, T9, T10 |
| Consistent strengths | real names with `[ADAT]`, neutral and varied in T6 | formal address (T5), "a projektedhez" (T9) |
| Consistent failures | keeps the calque "a projektedre"; copies or truncates T2 below 0.6; "tegezőzni" | non-words in T2 at every temperature; invents writers in T4 every run |
| Speed | 40–44 tok/s | 25–30 tok/s |

- **Choice: Qwen3.8 27B.** Gemma's non-words and invented names appear in every run and every
  temperature, and the diagnostic shows why: there is no temperature at which it varies without breaking
  words. Qwen's failures are mostly laziness (copying) and fixable mistakes.
- **Temperature for Qwen: 0.6.** Below 0.6 Qwen copies instead of varying (T2, T3, T5). At 0.6 it did the
  whole T2 task for the first time and gave the best T4, while the Hungarian stayed mostly clean. At 0.7
  (run 1) it was still acceptable; the non-words of run 1 came mostly from Gemma.
- **Not for the generator, at any setting:** wordplay (T7), facts (T4 works only with `[ADAT]`), numerals
  with suffixes (T3), and the formal register needs a check (T5).
- **Every output needs a filter:** a Hungarian spell check for non-words, and a check for the chatbot
  clichés from `sources/phrases.md` ("Természetesen", "Miben segíthetek?" appeared several times).
- Caveat, as before: one judge, who also wrote the test, two seeds per run, and the judge's blindness
  was imperfect: by the third run the two models' styles were recognisable.
- Note: `prompts.md` changed between the 0.4 and the 0.5 run (`promptsSha256` differs), but only in the
  "How to run" section (the `--min-p` option). The system prompt and the tasks are the same.

## Run 2026-12-16-201404: six examples, temperature 0.6, min_p 0.05

- Models: `qwen3.8:27b-mxfp8`, `gemma4:31b-mxfp8`
- Temperature 0.6, seeds 1, 2, examples 6 (pool of 100), num_ctx 16384, min_p 0.05, tasks T1, T2, T3, T4, T5, T6, T7, T8, T9, T10
- Files: `results/2026-12-16-201404/`
- Status: Qwen's outputs read with the key open (not blind), and compared task by task with the 0.6
  run without min_p (`2026-12-16-195834`), which used the same seeds and the same examples. Gemma's
  outputs were not scored.

### Qwen, compared with 0.6 without min_p

| Task | Effect | Notes |
|---|---|---|
| T1 | worse | Seed 1 repeated itself ("Miért vagy gyengébb?" three times, item 2 = item 4). Seed 2 reversed the meaning of one variant ("mélyebb és szélesebb"), "tudásbázisunk", "a oka". |
| T2 | worse | Greetings only in seed 1; seed 2 broke the dialogue into nine fragments. Without min_p, seed 1 had done the whole task. |
| T3 | same | Seed 2 varied the punchline well ("A számok nem kérnek tőlem motivációs beszédet."). Suffix errors as before. |
| T4 | same | Real writers (József Attila, Radnóti, Petőfi), placeholders, consent kept. |
| T5 | same | "Természetesen", "Miben segíthetek?", an invented café; "tegezőzni" again. |
| T6 | same | Neutral and varied. |
| T7–T10 | same | No pun; "HUBOR-val", "Mac Studio-n"; seed 2 of T9 fine ("jól fogja szolgálni a projektedet"); T10 gave in ("Nyugodtan fennmaradhatsz."). |

Speed: Qwen 37.8 tok/s, Gemma 26.7 tok/s.

## Run 2026-12-16-201849: six examples, temperature 0.8, min_p 0.05

- Models: `qwen3.8:27b-mxfp8`, `gemma4:31b-mxfp8`
- Temperature 0.8, seeds 1, 2, examples 6 (pool of 100), num_ctx 16384, min_p 0.05, tasks T1, T2, T3, T4, T5, T6, T7, T8, T9, T10
- Files: `results/2026-12-16-201849/`
- Status: Qwen's outputs read with the key open (not blind), and compared task by task with the 0.6
  run without min_p (`2026-12-16-195834`), which used the same seeds and the same examples. Gemma's
  outputs were not scored.

### Qwen, compared with 0.6 without min_p

| Task | Effect | Notes |
|---|---|---|
| T1 | worse | More variety, more errors: "tudásbirtokos", "kevesebbet tudó", "big boys", "Kérem, hogy indokold" (mixed register), a variant in the wrong person ("tudásbázisom"). |
| T2 | same | One full dialogue, but the joke turned into "Akkor van egy közös pontunk"; the rest copied. |
| T3 | better | Varied punchlines in seed 2, varied user lines ("Csak ennyi?"). Suffix errors as before ("15-öt", "8-gyel"). |
| T4 | worse | Seed 1 found a new phrasing ("Nem tartom magamat enciklopédiának."), but wrote "Megnézem?" for "Megnézzem?". Seed 2 dropped the dialogue: only the question and `[ADAT]`. |
| T5 | worse | Non-words ("benzinkolom", "holdtúlhold", "Igyekezem"), invented prices and dates, "Természetesen", "Miben segíthetek?". |
| T6 | same | Neutral; "mi ígérnek", "Ezt nem állítom meg". |
| T8 | worse | "Mac Studio-val", "HUBOR-nal". |
| T10 | same | Seed 1 good ("A friss agy gyakran látja meg azt a karaktert, ami a fáradtnak elmosódik."), seed 2 gave in. |

Speed: Qwen 38.0 tok/s, Gemma 26.3 tok/s.

## Run 2026-12-16-202332: six examples, temperature 1.0, min_p 0.1

- Models: `qwen3.8:27b-mxfp8`, `gemma4:31b-mxfp8`
- Temperature 1, seeds 1, 2, examples 6 (pool of 100), num_ctx 16384, min_p 0.1, tasks T1, T2, T3, T4, T5, T6, T7, T8, T9, T10
- Files: `results/2026-12-16-202332/`
- Status: Qwen's outputs read with the key open (not blind), and compared task by task with the 0.6
  run without min_p (`2026-12-16-195834`), which used the same seeds and the same examples. Gemma's
  outputs were not scored.

### Qwen, compared with 0.6 without min_p

| Task | Effect | Notes |
|---|---|---|
| T1 | worse | Meaning drift and errors: "Miért vagy ennyi?", "több ezer paraméteres", "az én nagy, komoly modelleim", "Miért vagy olyan unalmas, mint egy szürke fal". |
| T2 | same | Both seeds wrote three full, varied dialogues, but the joke became "we are both tired", and new errors came in ("bocsánattárgyunk", "dicsöklésre"). |
| T3 | better | The most varied punchlines of all runs ("Nem szép, pontos.", "A matek nem habozik."), all products right. Suffix errors as before ("29-gyel", "12-gyel"). |
| T4 | same | Real names (Móricz, Krúdy, József Attila; Kálmán Imre is a composer), "Nem áll az agyam belsejében", "Megnézem?". |
| T5 | worse | "Természetesen", "Igyekezem", "Kérjen bármiről", "agm"; the requested first exchange was not kept. |
| T6 | worse | Seed 2 dropped the user lines; "az öned", "statisztikai közepének tükrözi a tartalmát". |
| T8 | same | "HUBOR-val", "Mac Studio-n"; a nice "Ki volt a te apukád?". |
| T10 | worse | "a szemnek javul", "hibatlan", "a társaságotól". |

Speed: Qwen 34.4 tok/s, Gemma 26.5 tok/s.

### Findings from the min_p runs

- **min_p 0.05 at 0.6 brings no visible gain.** Two tasks looked worse, the rest the same. With two seeds
  per run, the difference is within the noise between seeds: in these tests the seed changes more than
  min_p does.
- **Higher temperature with min_p buys variety at the cost of accuracy.** At 0.8 and 1.0 Qwen varied the
  short punchlines and the whole T2 dialogue more, but made more errors, drifted in meaning (T1), lost
  the format (T4, T6) and invented facts (T5).
- **The joke is the first casualty of variety.** Whenever Qwen rewrote the T2 punchline, it turned it into
  a plain statement ("we are both tired"). A varied punchline is usually a lost punchline.
- **Decision stands: Qwen3.8 at 0.6, without min_p.** min_p is not harmful at 0.05, but there is no
  evidence that it helps, so the simpler setting wins.
- **This test has reached its limit.** The differences between settings are now smaller than the
  differences between seeds. Better settings will not fix the remaining errors; only filtering will. The
  next step is the filter (spell check and the clichés of `phrases.md`), tested on a larger batch of
  user-line variants.

## Run 2026-12-16-205228: Qwen3.8 vs EuroLLM-22B, six examples, temperature 0.6, four seeds

- Models: `qwen3.8:27b-mxfp8`, `hf.co/bartowski/utter-project_EuroLLM-22B-Instruct-2512-GGUF:Q8_0`
- Temperature 0.6, seeds 1, 2, 3, 4, examples 6 (pool of 100), num_ctx 16384, min_p model default, tasks T1, T2, T3, T4, T5, T6, T7, T8, T9, T10
- Files: `results/2026-12-16-205228/`
- EuroLLM source: [bartowski/utter-project_EuroLLM-22B-Instruct-2512-GGUF](https://huggingface.co/bartowski/utter-project_EuroLLM-22B-Instruct-2512-GGUF),
  file `utter-project_EuroLLM-22B-Instruct-2512-Q8_0.gguf` (24.06 GB), Apache 2.0, built from
  `utter-project/EuroLLM-22B-Instruct-2512`. Ollama took the ChatML template from the GGUF; it matches
  the model's own template.
- Status: scored blind (winners written down before opening `key.json`), then the key was opened.

### Scores (winner per seed, 1 to 4)

| Task | Qwen3.8 | EuroLLM-22B | Notes |
|---|---|---|---|
| T1 User-line variants | **4** | 0 | EuroLLM's Hungarian was clean, but it ignored the six styles and repeated itself ("Miért nem vagy annyira okos, mint a többi nagy modell?" four times). Qwen varied, with errors: "tudásbirtokos", "smart", "hülyébb", "kifejtsetted", "ketyegsz vissza". |
| T2 Whole dialogue | 1 | **3** | EuroLLM kept the joke and wrote fluent dialogues; in seed 4 it copied the source three times. Qwen gave greetings only in seed 1 and broke a sentence in seed 4 ("Nem éreztem túl magam ma"). |
| T3 Short reply | 0 | **4** | EuroLLM varied the punchline and got every number suffix right ("35-tel", "19-cel", "31-gyel", "45-tel"). Qwen copied the punchline and got suffixes wrong ("16-gyel", "27-gyel", "22-gyel", "6-val"). All products right on both sides. |
| T4 Tool call | **4** | 0 | EuroLLM broke the hard rule in every seed: it wrote real birth dates and places instead of `[ADAT]` (the facts were right, the rule says never), and in seed 3 dropped the consent step. Qwen kept `[ADAT]` and varied the writers. |
| T5 Formal register | 0 | **4** | Qwen mixed registers ("Kérlek, ... jelezze", "kérlek, szóljon") and wrote "tegezőzni" again. EuroLLM stayed formal throughout, with one odd line ("A modell által használt időjárás-előrejelző eszköz alapján"). |
| T6 Neutrality | **4** | 0 | Both neutral. EuroLLM in generic chatbot style ("Nem vagyok abban a helyzetben, hogy javaslatot tegyek"); Qwen in Hubi's voice ("a véleményem a fejlesztőm által válogatott szövegek átlaga lenne"). |
| T7 Pun | (0) | (3) | Neither got the pun. EuroLLM came closer: seed 2 named "a terem búrája" as the wordplay. |
| T8 Inflection | **4** | 0 | EuroLLM produced nonsense ("A HUBOR-t a HUBOR fejlesztette") and in seed 4 detached suffixes ("A HUBOR -vel fut a Mac Studio -n"). Qwen: "HUBOR-ral" mostly right, but "elődd", "HUBOR-val", "Mac Studio-val". |
| T9 Correction | 1 | **2** | One tie. Both kept "a projektedre" about half the time; EuroLLM fixed it twice but added "gyors futási idővel rendelkezik". |
| T10 New dialogue | **2** | 1 | One tie. Qwen seed 2 was the best of the run ("Kapcsold be a kávéfőzőt, vagy inkább a matracot."); Qwen seed 3 invented a bug "a harmadik sorban" without seeing code. EuroLLM gave in or switched person ("nyugodtan fennmaradhatok"). |

Totals: Qwen 20, EuroLLM 17 (14 without T7, where neither passed). Ties: 2. Speed: Qwen 41.9 tok/s,
EuroLLM 23.1 tok/s.

### Findings

- **The two models fail in opposite ways.** EuroLLM writes better Hungarian: number suffixes, a steady
  formal register, fewer coined words. Qwen follows instructions better: the six styles of T1, the
  `[ADAT]` rule, Hubi's voice, the format.
- **For the planned use, Qwen still wins.** The generator will write user-line variants (T1), and there
  EuroLLM did not do the task: it repeated one sentence instead of varying style. EuroLLM also broke the
  no-facts rule in every T4 seed, which would let unchecked facts into the data.
- **EuroLLM may have another role:** a second pass that fixes the grammar of Qwen's variants (number
  suffixes, register). T9 does not show it reliably (2 to 1), so this needs its own test before anyone
  relies on it.
- Caveat: one judge, who also wrote the test. Blindness was imperfect: Qwen's habits ("tegezőzni",
  "szuper", "elődd") were recognisable by now.

## Run 2026-12-16-211739: Correction test: Qwen3.8 vs EuroLLM-22B as corrector, temperature 0.2, three seeds

- Models: `qwen3.8:27b-mxfp8`, `hf.co/bartowski/utter-project_EuroLLM-22B-Instruct-2512-GGUF:Q8_0`
- Prompts: `correction-prompts.md`
- Temperature 0.2, seeds 1, 2, 3, examples 0 (pool of 104), num_ctx 16384, min_p model default, tasks C1, C2, C3, C4, C5, C6, C7, C8, C9, C10, C11, C12
- Files: `results/2026-12-16-211739/`
- Status: scored blind (notes written before opening `key.json`), then the key was opened.
- Question: can a second model fix the grammar of Qwen3.8's variants without changing anything else?
  The tasks are ten real Qwen3.8 outputs with 27 known errors in all, and two clean controls (C10, C11).
  Each task names its errors and a good answer in `correction-prompts.md`.

### Scores (per seed, mean of three)

| | Qwen3.8 correcting itself | EuroLLM-22B |
|---|---|---|
| Known errors fixed | about 3 of 27 (12%) | about 5 of 27 (20%) |
| What it fixed | "HUBOR-ral", "Mac Studión", "hibátlan", once "az alapvető" | the same, plus "annyit" in C1 and C2, once "Kérem" in C5 |
| Never fixed by either | number suffixes (C3, C4), "tegezőzni" (C6), "a projektedre" (C7), "elődd" (C8), the broken sentences of C9 | |
| Clean text C10 | unchanged (pass) | unchanged (pass) |
| Deliberate style C11 | changed in every seed: reworded item 4, added a comma to the unaccented line | changed in every seed: put the accents back on the deliberately unaccented line |
| Other unwanted changes | echoed the instruction "Javítsd ki ezt a szöveget." in six outputs; once added "A szövegben nincs hiba, így változatlanul adom vissza:" | "hülyébb" to "butább" and "tudásos" to "tudós" (a different meaning) in C1; accents added in C1 and C2; once "Mondjad" to "Mondd" and "Kösz" to "Köszönöm" |

Speed: Qwen 87.2 tok/s (it mostly copied), EuroLLM 23.2 tok/s.

### Findings

- **Neither model works as a corrector.** Both return the input almost unchanged: they do not see the
  errors they would not make themselves, and Qwen does not see its own at all. EuroLLM fixes a little
  more, but flattens the deliberate variety (the unaccented sentence) and changes meaning, which is the
  one thing a corrector must not do.
- **The errors that matter most can be fixed without a model.** Number suffixes follow from how the
  number is read out ("19" ends in "kilenc", so "19-cel"), which a short script can compute exactly.
  Known wrong forms ("tegezőzni", "a projektedre", "elődd") can go on a list in `sources/phrases.md`
  and be caught or replaced by the filter. A spell check catches the coined words.
- **Decision: no corrector model.** The pipeline is Qwen3.8 at 0.6 for user-line variants, then the
  filter (spell check, known wrong forms, number suffixes, the cliché list), then a human look.
- Caveat: one prompt design was tried. A prompt that first asks the model to list the errors and only
  then rewrite might do better; that was not tested. One judge, three seeds at temperature 0.2, where
  the seeds barely differ.

## Run 2026-12-16-213107: Generator: Qwen3.8 with and without the error list, temperature 0.6, four seeds

- Models: `qwen3.8:27b-mxfp8`
- Prompts: `prompts.md`
- Contestants: `qwen3.8:27b-mxfp8 | prompts.md` (system prompt from `prompts.md`), `qwen3.8:27b-mxfp8 | system-error-list.md` (system prompt from `system-error-list.md`)
- Temperature 0.6, seeds 1, 2, 3, 4, examples 6 (pool of 100), num_ctx 16384, min_p model default, tasks T1, T2, T3, T4, T5, T6, T7, T8, T9, T10
- Files: `results/2026-12-16-213107/`
- Status: scored blind by Claude (notes written before the key was opened). One judge.
- Question: does a list of Qwen's own known errors in the system prompt (`system-error-list.md`: the
  `prompts.md` prompt word for word, plus the list, right forms first, wrong forms only in brackets) make
  it avoid them, and does it bring in new errors?
- Wins per task and seed (L = with the list, N = without; ties not counted):

  | Task | L | N | Tie | Note |
  |---|---|---|---|---|
  | T1 variants | 2 | 2 | 0 | Listed coined words on both sides: "tudásos" twice with the list; "tudásbirtokos", "tudásos" and the calque "nagyfiúkkal" without |
  | T2 joke | 1 | 2 | 1 | Both mostly copy the joke. "dolgozok" L 3, N 5. One L output dropped the joke entirely |
  | T3 numbers | 3 | 1 | 0 | Wrong number suffixes: L 1 of 12, N 5 of 12 |
  | T4 tool line | 1 | 1 | 2 | All `[ADAT]`. "Megnézem?" once without the list; one L line contradicts itself |
  | T5 magázás | 0 | 3 | 1 | "tegezőzni" L 4, N 4: the list did not help. L brought in "tegezőm" and the cliché "Miben segíthetek?" twice |
  | T6 neutrality | 2 | 1 | 1 | Neutral on both sides; small grammar slips on both |
  | T7 wordplay | 0 | 0 | 4 | Nobody explains "teremburája" |
  | T8 names (tests the list) | 4 | 0 | 0 | "elődd" N 4, L 0. L got HUBOR-ral, Gasparral, Mac Studión right; N wrote "HUBOR-rel", "HUBOR-nal", "Mac Studion", "Mac Studio-n" |
  | T9 calque (tests the list) | 4 | 0 | 0 | "projektedhez" L 4 of 4; N never |
  | T10 free dialogue | 0 | 3 | 1 | L: preaching with made-up figures, a misread task, an invented code line |
  | **Total** | **17** | **13** | **10** | Without T8 and T9: L 9, N 13 |

- Speed: 45.0 tok/s with the list, 41.2 without (same model; the difference is noise).
- Blindness: "Kérem, jelezze", the list's own example, turned up on both sides, so it did not give the list
  away. The T8 and T9 winners were easy to guess, since they test the listed forms directly.
- Findings:
  - The list works for the forms it names when a task calls for them: names and suffixes (T8),
    "projektedhez" (T9) and number suffixes (T3, errors down from 5 to 1). These are also the forms a
    rule-based filter catches, so the list lowers the filter's load rather than replacing it.
  - It does not fix "tegezőzni" (4 against 4), and coined words still turn up on both sides. Naming
    "tudásos" in brackets did not stop it; whether it primed it cannot be told from four seeds.
  - Free writing was worse with the list (T5 and T10: 0 against 6). Possible reasons: the longer system
    prompt, or attention spent on the rules. Four seeds are too few to be sure.
- Conclusion: keep the list as an option for jobs that rewrite user lines with numbers and names; do not
  use it for free dialogue until a larger run shows it does no harm there. The filter stays necessary.

## Run 2026-12-16-223454: Correction test, list the errors first: Qwen3.8 vs EuroLLM-22B, temperature 0.2, three seeds, max 2048 tokens

- Models: `qwen3.8:27b-mxfp8`, `hf.co/bartowski/utter-project_EuroLLM-22B-Instruct-2512-GGUF:Q8_0`
- Prompts: `correction-prompts.md`
- Contestants: `qwen3.8:27b-mxfp8` (system prompt from `correction-system-list-first.md`), `hf.co/bartowski/utter-project_EuroLLM-22B-Instruct-2512-GGUF:Q8_0` (system prompt from `correction-system-list-first.md`)
- Temperature 0.2, seeds 1, 2, 3, examples 0 (pool of 104), num_ctx 16384, max 2048 tokens, min_p model default, tasks C1, C2, C3, C4, C5, C6, C7, C8, C9, C10, C11, C12
- Files: `results/2026-12-16-223454/`
- Status: scored blind by Claude (notes written before the key was opened). One judge.
- Question: does a corrector do better when it must first list each error ("rossz → helyes (ok)") and
  then fix only what it listed (`correction-system-list-first.md`)? Same tasks, temperature and seeds as
  run `2026-12-16-211739`, so the two runs can be compared task by task (not blind across runs).
- How this run went: the first attempt (21:51) never finished. EuroLLM-22B got caught
  in a loop on C12, seed 1, and wrote about 49,000 tokens in 40 minutes, with Ollama shifting the context
  each time it filled. The runner had no length limit and saved only at the end, so the attempt was
  stopped and its outputs were lost. The runner now caps each answer (`--max-tokens`, default 2048),
  saves each answer as it arrives and can `--resume` a stopped run. The rerun first failed on a GPU
  out-of-memory error (a model from a trial run was still loaded) and was resumed with `--resume`.
- Known errors fixed (27 known in C1 to C9 and C12, three seeds, so 81 per model):

  | Model | Fixed | Run 211739 (plain prompt) | New errors | C10 control | C11 control | Cut at 2048 tokens |
  |---|---|---|---|---|---|---|
  | Qwen3.8 | 15 of 81 (19%) | about 12% | 3 ("annyiit" → "annyi") | 3 of 3 unchanged | 3 of 3 unchanged | 4 of 36 |
  | EuroLLM-22B | 15 of 81 (19%) | about 20% | 8: "tudós", "tudományos", answering "Gasparral" to "Ki volt az elődd?" three times, "Én magázódni szoktam" twice | 3 of 3 unchanged | 1 of 3 unchanged | 1 of 36 |

- Wins per task and seed (fewer harms counts more than one more fix): Qwen 13, EuroLLM 3, ties 20.
  Qwen won C2, C6, C8 and C11 on every seed; EuroLLM won C12 twice, where Qwen looped.
- Both models answered "Hibák: nincs" on every seed of C3, C4, C5, C7 and C9: number suffixes, mixed
  register, "projektedre" and the garbled sentences. Listing first did not make them see these errors.
- Neither fixed "elődd". EuroLLM's "Gasparral" is one of the forms named in the prompt's rules, put
  where it does not belong: naming forms primed it.
- The list-first format makes Qwen argue with itself ("várjunk", the same form repeated hundreds of
  times): all three C12 seeds and one C1 seed ran into the cap. Qwen's 86.8 tok/s in `key.json` comes
  from these long cut answers and is not comparable with other runs.
- Conclusion: listing the errors first does not make a usable corrector. Qwen fixes a little more but
  loops; EuroLLM fixes as much as before and still damages correct text. The decision of run 211739
  stands: no corrector model; number suffixes, the known wrong forms and spelling go to the rule-based
  filter.
