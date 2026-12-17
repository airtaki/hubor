# Corpus survey: results

Phase 4.2 of `PLAN.md`. What the downloaded samples of every corpus source hold (see
`corpus/SOURCES.md`): size, encoding errors, spelling, mixed languages, boilerplate, swearing, news
sites by political alignment, quality scores, duplicate clusters, personal data and tokens per word.
The numbers decide the cleaning (4.3), the quality selection (4.4), the political balance (4.6) and
which sources the corpus is built from.

The runner is `survey.py`. Each run has a folder under `results/` with `run.json` (settings, versions,
checksums of the lists and the Hunspell dictionary), `stats.json` (every number), `summary.md` (the
tables) and `scores.md` (the blind reading). The blind excerpts and their key hold third-party text,
so they stay outside the repo, in `~/data/hubor/work/corpus-survey/<run>/` (`blind.md`, `key.json`).

## Method

- **Sources:** FineWeb-2 shard `000_00000` (2.51M documents, all 96 Common Crawl snapshots),
  FineWeb2-HQ shard `000_00000` (71,324 documents), HPLT 3.0 quality bin 10 (101,660 documents),
  Hungarian Wikipedia dump 2026-12-01.
- **Every document** (Wikipedia: the sample only, since its wikitext must be converted first): size;
  *õ, û* and *ô* for *ő, ű*, both anywhere in a document and more often than *ő, ű* (a broken
  encoding); mojibake; the replacement character; non-NFC text; words with *cz* (old spelling, but
  names such as *Rácz* also have it); swearing and slurs from `corpus/lists/profanity.tsv`; e-mail
  addresses and phone numbers; lines with boilerplate keywords; news sites by alignment from
  `corpus/lists/news-domains.tsv`; duplicate cluster sizes; HPLT register labels and foreign
  segments.
- **A sample of 20,000 documents per source** (seed 20261217): the share of word tokens Hunspell
  accepts (magyarispell 1.9), characters in lines where fewer than half of at least five words are
  accepted (foreign or broken lines), characters in lines found in five or more sampled documents
  (boilerplate).
- **Groups:** FineWeb-2 documents also in the HQ shard against the rest (the rest still holds about
  9% HQ documents from other HQ shards); FineWeb2-HQ by quality-score quartile; HPLT by its top
  register label (at least 0.5).
- **Provisional BPE:** byte-level, 32,000 tokens, trained on the even-numbered sample documents (the
  first 5,000 characters of each), measured on the odd-numbered ones. Only to estimate tokens per
  word; it is not the phase 5 tokenizer.
- **Blind reading:** 20 random documents per source and 10 more HPLT documents labelled as machine
  translation, shuffled, the first 1,500 characters of each. Scored in `scores.md` (good, borderline
  or junk; machine translation yes, no or unsure) before the key is opened.

## Expectations, written before the first run

Written in the plan of 2026-12-17, before any measurement:

- Broken encoding (*õ, û* for *ő, ű*): in 0.5 to 2% of FineWeb-2 documents, fewer in FineWeb2-HQ and
  Wikipedia.
- Hunspell-accepted words: Wikipedia about 90%, FineWeb2-HQ about 92%, FineWeb-2 about 88%, HPLT bin
  10 about 90%.
- Strong swearing: in 2 to 4% of FineWeb-2 documents, under 1% in FineWeb2-HQ, under 0.5% in
  Wikipedia.
- News sites: 10 to 20% of FineWeb-2 documents.
- Machine translation: HPLT's classifier labels too much; far fewer than its 19% will read as
  machine translated.
- Tokens per word: 1.6 to 1.8.

Two smoke tests ran after these were written, on the first 3,000 documents of each file (not a
random sample), to check the runner: `results/` keeps no folder for them. They showed that presence
alone overstates encoding errors in long documents, so the "more often than *ő, ű*" measure was
added; that *cz* words need a rate, not a count; and that forum subdomains of news sites must not
count as news. The expectations above were not changed.

## Run 2026-12-17-100659: first full survey

- **Files:** FineWeb-2 train shard 0 (2,512,000 documents), FineWeb2-HQ shard 0 (71,324), HPLT 3.0
  bin 10 file 1 (101,660), Wikipedia dump 2026-12-01 (577,098 articles, 20,000 sampled). Settings
  are the defaults (`--sample 20000 --seed 20261217`); everything else is in `run.json`.
- **Runtime:** 330 seconds on 18 workers.
- **Lists:** the developer reviewed both lists before the run and commented out some patterns and
  three government-aligned news sites. While the run was going, a comment explaining the three sites
  was added to `news-domains.tsv`, and `run.json` hashes the file at the end of the run, so its hash
  is that of the file with the comment. The entries in force did not change.
- **Output:** `results/2026-12-17-100659/` (`summary.md`, `stats.json`, `run.json`, `scores.md`).
  The blind excerpts and their key are in `~/data/hubor/work/corpus-survey/2026-12-17-100659/`.

### Against the expectations

| Expectation | Measured | Verdict |
|---|---|---|
| *õ, û* dominant in 0.5–2% of FineWeb-2, fewer in HQ and Wikipedia | FineWeb-2 0.58%, HQ 0.87%, Wikipedia 0.02%, HPLT 2.31% | FineWeb-2 and Wikipedia as expected; HQ is not cleaner than FineWeb-2 |
| Hunspell: Wikipedia ~90, HQ ~92, FineWeb-2 ~88, HPLT ~90% | 80.3, 91.3, 92.0, 95.1% | Wikipedia far lower, the web sources higher; the measure is flawed (below) |
| Strong swearing in 2–4% of FineWeb-2, <1% HQ, <0.5% Wikipedia | 1.70, 0.75, 0.48%; HPLT 1.75% | Lower than expected in FineWeb-2, but concentrated in spam (below); Wikipedia's hits are mostly false |
| News sites: 10–20% of FineWeb-2 | 7.4% of documents, 4.9% of characters | Lower than expected |
| Machine translation: far fewer than HPLT's 19% | Pending the blind reading | – |
| Tokens per word 1.6–1.8 | 1.73, 1.74, 1.64; Wikipedia 2.20 | As expected for web text; Wikipedia higher (names, numbers, foreign titles) |

### Findings

- **Adult spam in FineWeb-2.** Strong swearing is 1,444 per million words in FineWeb-2 against 32 in
  FineWeb2-HQ and 18 in HPLT bin 10. A follow-up count over the whole shard (scratch script, not part
  of the runner) found 14,528 documents (0.58%) with 30 or more hits, holding 52 million words: 4.1%
  of the shard's words. They are keyword-stuffed pornographic pages, many on expired `.eu` domains,
  with over 200 hits each. Of the 1.85 million hits, 96% are in these documents. Both quality filters
  (HQ, HPLT bin 10) remove them; phase 4.3 must remove them from FineWeb-2.
- **The Hunspell measure undercounts structured text.** In a check of 1,500 Wikipedia articles the
  most rejected "words" were suffixes split off by the tokenizer: *ben, ban, től, ig, ra, nál, án*
  from forms like *1990-ben* and *II-ben*. Next came English titles and names, Roman numerals,
  abbreviations (*Bp, szerk, stb, kb, ford*) and leftovers of tables (*rowspan, style, small*).
  Wikipedia's 80% is mostly these, not bad Hungarian. Before Hunspell becomes a filter (4.3),
  suffixes after a digit or hyphen, Roman numerals and capitalised words need their own treatment.
- **The swearing list has false positives.** A scan of the raw Wikipedia dump showed that the
  `basz` pattern matches *Baszileiosz, Baszra, basszbariton, basszista* and, through the optional
  *rá* prefix, *Rábaszentandrás*; `fasz\w*` matches *faszén, faszerkezet, faszobor* (compounds of
  *fa*); `buzi\w*` matches *Buzinkay, Buziásfürdő*; `cig[óo]\w*` matches *Cigoli*; `franc` matches the
  name *Franc*. In web text the real hits dominate (the top terms in FineWeb-2 are real), but the
  list must be fixed before it filters anything.
- **News.** In FineWeb-2: government-aligned 0.35% of documents, critical 2.30%, sites that changed
  sides 2.69% (mostly index.hu, the largest single host, and origo.hu), public media 0.09%, other
  2.00%. FineWeb2-HQ holds proportionally more news (12.5% of documents against 7.4%). The changed
  sites need splitting by date in 4.6; FineWeb-2 has a `date` field.
- **HPLT bin 10 is long-document text.** The median document is 10,231 characters (FineWeb-2: 1,884).
  docplayer.hu supplies 22% of its documents: PDF-derived text, with most of its broken *õ, û* and
  replacement characters. Its Hunspell rate (95%) is the best of the four. The MT label covers
  18,877 documents (18.6%), whose swearing rate is high (2.76%) and encoding errors almost nil.
- **FineWeb2-HQ quartiles barely differ** on these measures. The highest-scored quartile (q4) has the
  shortest documents and slightly the worst spelling (89.4% against 91.7–92.0%). Quality score and
  the cheap measures see different things.
- **Repeated lines** are low everywhere (0.4% of characters in FineWeb-2, 1.3% in HPLT, 1.8% in
  Wikipedia, where section headings repeat). The most repeated ones are recipe and article
  boilerplate: *hozzávalók, tovább a cikkre, forrás: MTI*.

### Extrapolation (tokens with the provisional 32k BPE)

| Source | Estimate |
|---|---|
| FineWeb-2 (all) | 30.9B words × 1.73 ≈ 53.6B tokens; about 4% of it adult spam |
| FineWeb2-HQ | ≈ 4.1B tokens |
| HPLT 3.0 (all bins) | ≈ 62B tokens if every bin tokenizes like bin 10 (unverified) |
| Wikipedia | ≈ 0.46B tokens |

FineWeb2-HQ alone covers corpus v1 (3–8B tokens with Wikipedia) but not v2 (14B distinct tokens).

### Still open

- The blind reading of 90 excerpts (`scores.md` of run 2026-12-17-100659; run 2026-12-17-103247 drew the same excerpts), then the key.
- Fixing the Hunspell word splitting and the swearing list, then a second run to confirm the
  numbers that depend on them.

## Run 2026-12-17-103247: the three news sites restored

- **Question:** does leaving mandiner.hu, pestisracok.hu and 888.hu out of `news-domains.tsv` change
  the measured balance? The reasoning for leaving them out was that the government-aligned outlets
  published the same centrally directed stories, so deduplication would leave them little of their
  own.
- **Change:** the three sites were put back in `news-domains.tsv` (government-aligned) and the
  comment explaining their absence removed. Nothing else changed: same files, seed, settings and
  swearing list. The swearing list is only measured, never used to drop documents in the survey, so
  leaving it out would have removed three rows of output and changed nothing else.
- **Runtime:** 338 seconds.

### Compared with run 2026-12-17-100659

Every measurement outside the news rows is identical; the only other difference is the order of two
repeated lines with equal counts. The runner is deterministic for a given input.

| Government-aligned share | FineWeb-2 | FineWeb2-HQ | HPLT bin 10 |
|---|---|---|---|
| Documents, without the three sites | 0.35% (8,756) | 0.35% (249) | 0.14% (139) |
| Documents, with them | 0.63% (15,917) | 0.56% (398) | 0.37% (372) |
| Characters, without | 0.19% | 0.16% | 0.05% |
| Characters, with | 0.48% | 0.33% | 0.16% |

The other alignments are unchanged (FineWeb-2: critical 2.30% of documents, changed sides 2.69%,
public 0.09%, other 2.00%).

### Conclusion

The three sites hold 7,161 documents in the FineWeb-2 shard after FineWeb's deduplication: 45% of the
government-aligned documents and 61% of their characters. In HPLT bin 10 they are the majority (233
of 372). These are documents left after deduplication: where a story ran on several sites, FineWeb
kept one copy, and the copy kept may be on one of these three. Either way, the text is not present
elsewhere in the shard, and leaving the sites out roughly halves the measured government-aligned
share. They stay in the
list. Even with them, government-aligned sites are a quarter of the size of the critical ones by
documents (0.63% against 2.30%), before the changed-sides sites are split by date (4.6).

## Run 2026-12-17-105445: fixed measures

- **Question:** what do the swearing and spelling numbers look like once the two measurement flaws
  found in the first run are fixed?
- **Changes**, everything else as run 2026-12-17-103247:
  - `profanity.tsv`: patterns that ended in `\w*` now list their endings, so names and compounds that
    share a stem no longer match (*Baszileiosz, Baszra, Rábaszentandrás, basszista, faszén,
    faszerkezet, faszobor, Buzinkay, Buziásfürdő, Cigoli, Kurve, Gecinulus, Segger, köcsögduda*,
    *Négerfalva*). *pina* and *franc* match only in lower case, which leaves out the names *Pina* and
    *Franc*. A scratch test of 56 innocent and 42 offensive words passed. The tiers and the
    commented-out patterns are unchanged. In the whole Wikipedia dump the pages with strong swearing
    went from 0.70% to 0.14% (wikitext, scratch scan); the one ambiguous word left is *Baszta* (32
    hits).
  - Hunspell: the measure now judges lower-case words only. It leaves out capitalised words (mostly
    names) and words hyphenated to what precedes them (*1990-ben, II-ben, EU-ban, Rákóczi-féle*).
    A word followed by a period also counts as accepted when Hunspell accepts it with the period: the
    dictionary knows *stb., kb., szerk., II.* The old all-words measure stays as its own row.
  - Wikipedia conversion: tables are dropped, as `<ref>` and galleries already were. The survey
    measures prose; whether tables belong in the corpus is for 4.3.
- **Runtime:** 342 seconds.

### Compared with run 2026-12-17-103247

| Measure | FineWeb-2 | FineWeb2-HQ | HPLT bin 10 | Wikipedia |
|---|---|---|---|---|
| Hunspell, all words (old) | 91.97% | 91.26% | 95.07% | 80.31% → 84.03% |
| Hunspell, new measure | 95.11% | 96.18% | 97.24% | 95.73% |
| Document median, old → new | 95.3 → 98.8% | 93.3 → 99.0% | 96.5 → 98.7% | 83.3 → 98.7% |
| Documents under 80%, old → new | 6.07 → 3.26% | 7.38 → 1.90% | 1.01 → 0.80% | 39.92 → 5.55% |
| Strong swearing, documents | 1.70 → 1.39% | 0.75 → 0.44% | 1.75 → 1.00% | 0.48 → 0.07% |
| Strong swearing per million words | 1,444 → 1,366 | 32 → 22 | 17.5 → 12.2 | 23.1 → 2.6 |
| Slurs, documents | 0.60 → 0.56% | 0.23 → 0.19% | 0.58 → 0.45% | 0.19 → 0.12% |

The web sources keep their numbers in the old row, because their text did not change; Wikipedia's
old row moves because its tables are gone. Dropping them also shrank the Wikipedia sample by 13% of
its characters (58.2M → 50.8M), lowered its tokens per word from 2.20 to 2.02, and lowered the
Wikipedia estimate from 0.46B to 0.38B tokens. Everything else matches run 2026-12-17-103247.

### Conclusions

- **Spelling.** With names and suffixes out of the way, all four sources sit at 95–97% accepted
  words and a document median near 99%, and the measure now separates documents: Wikipedia's
  documents under 80% fell from 40% to 5.6%. The rest of Wikipedia's rejections, in a check of
  1,500 articles, are mostly what they should be: English and Latin words, URL fragments, 19th-century
  spelling (*mellynek, mértföldnyire*) and a few table leftovers. The measure is fit to use as a
  filter signal in 4.3. HPLT's MT-labelled documents have the lowest spelling of its groups (94.6%).
- **Spam stays.** With the fixed list, 14,447 FineWeb-2 documents (0.58%) have 30 or more strong
  hits; they hold 52.3 million words (4.1% of the shard) and 97% of all strong hits. The finding of
  the first run stands.
- **Swearing outside spam is rare.** In FineWeb2-HQ 0.44% of documents, in Wikipedia 0.07%, mostly
  quotations and titles. In HPLT the MT-labelled documents swear most (2.53%).
- **Blind reading.** The same 90 documents were drawn again; four Wikipedia excerpts are shorter
  because their tables are gone. Score the excerpts of this run:
  `~/data/hubor/work/corpus-survey/2026-12-17-105445/blind.md`, into
  `results/2026-12-17-105445/scores.md`.

## Blind reading of run 2026-12-17-105445

- **Reader:** Claude (claude-opus-5-5), on 2026-12-17. All 90 excerpts were scored in
  `results/2026-12-17-105445/scores.md` before `key.json` was opened. One reader only; the developer
  may score them too, which would give a second opinion to compare against.
- **Excerpts:** the first 1,500 characters of each document, so long documents are judged by their
  opening; PDF-derived documents often open with a title page or table of contents.
- **Scale:** good (natural, useful Hungarian), borderline (usable but flawed: lists, boilerplate,
  clumsy), junk (spam, menus, broken). Machine translation: yes, no or unsure.

| Source / stratum | n | Good | Borderline | Junk | MT yes | MT unsure |
|---|---|---|---|---|---|---|
| FineWeb-2, random | 20 | 10 | 7 | 3 | 2 | 3 |
| FineWeb2-HQ, random | 20 | 15 | 4 | 1 | 1 | 3 |
| HPLT bin 10, random | 20 | 6 | 6 | 8 | 2 | 4 |
| HPLT bin 10, MT label ≥ 0.5 | 10 | 0 | 2 | 8 | 8 | 1 |
| Wikipedia, random | 20 | 11 | 8 | 1 | 0 | 0 |

### Findings

- **The expectation about machine translation was wrong.** HPLT's MT label is accurate: of the 15
  documents with MT ≥ 0.5 (the 10 drawn for it and 5 that fell into the random draw), 10 read as
  machine translated, 4 as unsure and 1 as not; of the 15 random HPLT documents below 0.5, none read
  as machine translated and one as unsure. The labelled documents are nearly all health doorway
  spam on unrelated Hungarian domains (parasites, joints, blood pressure, detox), with Russian
  drug and place names left in and, in one, Cyrillic text. The label is a usable filter, and the
  19% it marks in bin 10 is real.
- **HPLT bin 10 is not the best web text.** Its random draw has the most junk of all sources (8 of
  20). The quality bins do not catch keyword-stuffed doorway pages, which are fluent enough sentence
  by sentence. Of its 5 docplayer.hu documents, one is good and four are borderline (PDFs opening on
  a title page or contents). This also explains why its Hunspell rate is the highest: spam built
  from real Hungarian phrases spells well.
- **FineWeb2-HQ is the cleanest web source** (15 of 20 good, 1 junk: a weight-loss doorway page).
  Its quality score did not stop one machine-translated health article.
- **FineWeb-2 without HQ** is half good; its junk is the same doorway spam and scraped product
  snippets.
- **Wikipedia's weak documents are partly the survey's own doing.** Five of its eight borderline
  documents and its one junk document are stubs and lists whose content was in tables, which this
  run drops (headings left with nothing under them, a list of years, a list of letters); the other
  three are two disambiguation pages and a short list. Phase 4.3 must either keep the tables as text
  or drop pages that are left nearly empty.
- **Translated text is not the same as machine translation.** Two documents read as human
  translations (a Buffett interview, a product setup guide) and were scored good.

### What this means for 4.3 and 4.4

- Filter HPLT by its MT label (≥ 0.5) and treat the label as a spam signal too.
- Spelling and swearing alone will not catch doorway spam; a quality classifier (FineWeb2-HQ's
  scores, or our own) or rules for keyword repetition and link-list lines are needed.
- FineWeb2-HQ is the safest backbone for corpus v1.
