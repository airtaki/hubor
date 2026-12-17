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
