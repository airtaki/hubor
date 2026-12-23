# Corpus cleaning: results

Phase 4.3 of `PLAN.md`. The cleaning code is the package `corpus/hubor_corpus/` (reused for corpus
v2); this file records how its rules were tuned and what each run removed. Each run keeps a folder
under `results/` with `run.json` (settings, versions, git state, list hashes), `stats.json` (counts per
rule and source) and `summary.md`. Samples of removed lines and dropped documents hold third-party
text, so they go outside the repo, to `~/data/hubor/work/corpus-clean/<run>/`.

Scope: the sources of corpus v1 (FineWeb2-HQ, Wikipedia, ParlaMint-HU). Quality selection (4.4) and
deduplication across sources (4.5) come later; cleaning repairs text inside documents and drops only
documents that are plainly broken.

## Method

Decided on 2026-12-17.

### Rules for every source, in order

1. **Unicode:** NFC; control and zero-width characters removed (line breaks and tabs kept, tabs
   turned into spaces); non-breaking and other spaces made plain; spaces collapsed, line ends
   stripped, runs of blank lines cut to one. Documents with 3 or more replacement characters (U+FFFD)
   or mojibake sequences (*Ã©, Å‘*) are dropped: they were 0.01 to 0.06% in the survey.
2. **Encoding repair:** *õ, û* (and capitals) become *ő, ű* only in documents where they outnumber
   *ő, ű*. *ô* is left alone: the survey found it in French and Slovak names in Wikipedia.
3. **Boilerplate lines:** lines whose normalised form is on a reviewed list,
   `corpus/lists/boilerplate-lines.tsv`, are removed. The list starts from the lines repeated most
   often across documents and hosts in a sample of FineWeb2-HQ, each marked keep or drop by hand.
   *Added in 4.4 (below):* lines of script data are removed too: a line that opens a JSON object or
   array, or holds at least five `"key": value` pairs (hvg.hu's recommendation boxes).
4. **Personal data:** e-mail addresses become `email@example.com`, as FineWeb already does;
   Hungarian phone numbers (with *+36*, *0036* or *06*) become `06 XX XXX XXXX`, which reads like a
   number but cannot be dialled. Numbers without a country or trunk prefix are left alone, since
   they cannot be told apart from other numbers.
5. **Swearing density:** a document is dropped when its strong swearing and slurs together reach a
   count and a share of its words to be set on the samples (starting point: at least 5 hits and 1%
   of words). This aims at spam, not at literature or quotations. Mild swearing is not filtered.
6. **Flags, not removal:** old spelling (*cz* in at least max(3, 1%) of words); news site, alignment
   and year, for the political balance step (4.6).
7. **Length:** documents under 200 characters after cleaning are dropped.

Rules 2 and 5 apply to web text only (decided after tuning run 2, below): Wikipedia and ParlaMint
are edited UTF-8 text, where *õ* is Estonian and swear words come from titles, names and history.

### Wikipedia extraction

Its own extraction from wikitext, replacing the survey's quick one:

- main-namespace articles only, no redirects, no disambiguation pages;
- tables, references, galleries, maths, files, categories and templates removed;
- closing sections removed with their content: *Jegyzetek, Források, További információk, Kapcsolódó
  szócikkek, Külső hivatkozások, Irodalom, Fordítás, Lásd még, Megjegyzések* and the like;
- headings kept only above sections that still have text;
- pages with under 300 characters of text outside headings are dropped (the stubs whose content was
  in tables, as the blind reading showed).

### ParlaMint-HU

One document per sitting day from the plain-text files, speeches as paragraphs, without speaker
names. Transcribers' notes in double brackets are removed (*Taps a kormánypártok soraiban.*,
*Szavazás.*); they also hold the passages spoken in other languages, so these go with them. (The
metadata's `Lang` column marks every speech of release 4.1 as Hungarian, so it cannot be used.)

### Tuning

The rules are tuned on FineWeb2-HQ shard `000_00000` (71,324 documents, the survey's sample), the
whole Wikipedia dump and the whole of ParlaMint-HU. For each run: documents and characters removed per
rule and source, samples of removed lines and dropped documents for reading, and 30 documents read
before and after cleaning. Then one run over all of corpus v1's sources.

## Expectations, written before the first run

- **FineWeb2-HQ:**
  - dropped for Unicode or mojibake: under 0.1% of documents;
  - encoding repaired: about 0.9% of documents (the survey's 0.87%);
  - dropped for swearing density: under 0.1%, since the survey found strong swearing in only 0.44%
    of its documents and little dense spam;
  - boilerplate lines: 0.5 to 2% of characters;
  - phone numbers masked: in 0.1 to 0.2% of documents;
  - in all, under 1% of documents and 1 to 3% of characters removed.
- **Wikipedia:** 15 to 30% fewer pages than the dump's 577,098 articles (disambiguation pages and
  stubs left nearly empty), but under 10% fewer characters than the survey's extraction gave.
- **ParlaMint-HU:** 27 to 33 million words; no sitting day dropped; transcribers' notes and the other
  languages under 1% of characters.

## Before the first run

- A smoke test on small inputs (not kept) showed the mojibake pattern catching Scandinavian names
  (*Årsta*, *Åbo*): moving the survey's pattern into `rules.py` had turned its non-breaking space
  into a plain one, so the character range took in all of ASCII. The range is now written as code
  points, with a test.
- ParlaMint-HU 4.1 marks every speech `magyar` in the `Lang` metadata column. The passages spoken
  in other languages sit inside the transcribers' double-bracket notes, so they go with the notes.
  81 of 116,346 speeches keep a greeting in the advocate's language (German, Bulgarian, Rusyn)
  outside the brackets, before the Hungarian text; under 0.1% of the characters, left in.
- The boilerplate list (`corpus/lists/boilerplate-lines.tsv`) was drafted from the 600
  most repeated lines of FineWeb2-HQ files 000_00000 to 000_00002: 245 `drop`, 355 `keep`. Not yet
  reviewed.
- A rule was added for Wikipedia copies on the web: the edit link at the end of a heading
  (*Története[szerkesztés]*) is cut, the heading kept.

## Tuning runs 2026-12-17-120529, -121659 and -122359

Inputs: FineWeb2-HQ file 000_00000, the whole Wikipedia dump 2026-12-01 and the whole of ParlaMint-HU
4.1. Settings: at least 5 strong swear words or slurs and 1% of words; 200 characters at least. Each
run took about 6 minutes, nearly all of it Wikipedia (wikitext parsing); FineWeb2-HQ took 4 seconds.

- **Run 1 (120529)** dropped 8 Wikipedia articles for swearing, all real articles (*Tíz kicsi néger*,
  *Minstrel show*, *Claver Szent Péter*, *Abbász el-Faszi*). The rule aims at web spam.
- **Run 2 (121659)** applied the swearing rule to FineWeb2-HQ only. Reading the before and after
  samples showed the encoding repair turning the Estonian *õ* of Wikipedia into *ő* (*Emajõgi*,
  *Võrts-tó*): 63 articles.
- **Run 3 (122359)** applies both web rules (encoding repair and swearing density) to FineWeb2-HQ
  only. The figures below are from run 3.

| | FineWeb2-HQ, file 0 | Wikipedia | ParlaMint-HU |
|---|---|---|---|
| Documents in | 71,324 | 577,098 pages; 402,075 after skips | 579 sitting days |
| Documents out | 71,137 (99.74%) | 402,074 | 579 |
| Characters in | 271,056,738 | 1,375,669,537 | 229,503,325 |
| Characters out | 270,252,899 (99.70%) | 1,375,626,850 | 229,503,298 |
| Dropped: short / mojibake / U+FFFD / swearing | 179 / 3 / 1 / 4 | 0 / 1 / 0 / – | 0 |
| Boilerplate lines removed | 12,618 lines, 0.16% of characters | 83 lines | 0 |
| Wikipedia edit links cut | 10,430 | 10 | 0 |
| Encoding repaired | 624 documents (0.87%) | – | – |
| E-mail addresses / phone numbers masked | 228 / 117 | 210 / 79 | 6 / 5 |
| Old spelling flagged | 139 | 7,343 | 0 |

Wikipedia: of the 577,098 articles, 36,806 (6.4%) are disambiguation pages and 138,217 (24.0%) have
under 300 characters of prose once tables and closing sections are gone; a sample of these shows
flag, year and small-region stubs and lists whose content is a table. The 1,376M characters kept
compare with the survey's estimate of 1.48B for the whole dump (3.77B wikitext characters × the
sample's 0.39 plain-text ratio): about 0.35B tokens at the survey's ratio.

ParlaMint-HU: 30,639,658 words kept; the transcribers' notes removed were 4,883,411 characters (2.1%),
mostly *Taps a kormánypártok soraiban.*, *Szavazás.*, *Jelzésre:* and the chair's bell.

Before and after: the 30 changed FineWeb2-HQ documents in the review sample lost only page furniture
(infobox rows of Wikipedia copies, *Навигация по записям*, *15%*, *hirdetés*, *További információk a
képhez*) and edit links, and the *õ* to *ő* repairs read right (a Bible translation typed in
Latin-1: *külsõ udvar* → *külső udvar*). In the 9 Wikipedia and 10 ParlaMint samples the only changes
are non-breaking spaces in numbers (*36 863 hektár*), example e-mail addresses masked, and, in run 2,
the Estonian *õ*.

### Against the expectations

| Expectation | Result |
|---|---|
| FineWeb2-HQ: Unicode or mojibake drops under 0.1% | 0.01% ✓ |
| FineWeb2-HQ: encoding repaired in about 0.9% | 0.87% ✓ |
| FineWeb2-HQ: swearing drops under 0.1% | 0.01% ✓ |
| FineWeb2-HQ: boilerplate 0.5 to 2% of characters | 0.16% ✗, lower |
| FineWeb2-HQ: phone numbers in 0.1 to 0.2% of documents | at most 117 documents, 0.16% ✓ |
| FineWeb2-HQ: under 1% of documents and 1 to 3% of characters removed | 0.26% ✓ and 0.30% ✗, lower |
| Wikipedia: 15 to 30% fewer pages | 30.3%, at the edge |
| Wikipedia: under 10% fewer characters than the survey's extraction | 7% fewer ✓ |
| ParlaMint: 27 to 33 million words | 30.6 million ✓ |
| ParlaMint: no sitting day dropped | none ✓ |
| ParlaMint: notes and other languages under 1% of characters | 2.1% ✗, higher |

### Conclusions so far

- FineWeb2-HQ needs little cleaning: its classifier had already passed over pages heavy with
  furniture. Exact-line removal takes 0.16% of the characters; the rest of the page furniture is in
  lines too varied to list, which the quality step (4.4) and deduplication (4.5) must handle.
- 10,430 edit links in one file show how many Wikipedia copies FineWeb2-HQ holds (the survey found
  hu.wikipedia.org the second largest host). These are duplicates of our own Wikipedia text, to be
  removed by cross-source deduplication in 4.5.
- Next: a review of the boilerplate list, then one run over all 75 FineWeb2-HQ
  files, Wikipedia and ParlaMint, written to `~/data/hubor/work/clean/v1/`.

## Full v1 run: expectations, written before the run

The boilerplate list was reviewed on 2026-12-17 and kept as drafted (SHA-256
`baf75516…ca39ee`, as in run 3). Inputs: all 75 FineWeb2-HQ files, Wikipedia and ParlaMint-HU, with
the rules of run 3; output to `~/data/hubor/work/clean/v1/`.

- **FineWeb2-HQ:** 4,527,332 documents in, about 17.2B characters (file 0's 3,800 characters a
  document). Out: 0.2 to 0.4% of documents and 0.2 to 0.4% of characters removed, as in file 0.
  Boilerplate lines a little under file 0's 0.16% of characters, 0.10 to 0.16%, since the list was
  built from files 0 to 2. Encoding repaired in 0.8 to 1.0% of documents.
- **Wikipedia and ParlaMint:** the same figures as run 3, to the document, since the inputs and
  rules are the same.
- **Time:** FineWeb2-HQ 5 to 10 minutes (file 0 took 4 seconds from the disk cache; the other files
  are read from disk, text columns only), Wikipedia about 6 minutes, ParlaMint seconds.
- **Output size:** about 10 GB of Parquet (128 MB for file 0).

## Full v1 run 2026-12-17-130058

Output: `~/data/hubor/work/clean/v1/` (FineWeb2-HQ 8.5 GB in 4,562 Parquet files, Wikipedia 649 MB,
ParlaMint 88 MB). Took 9 minutes 47 seconds: FineWeb2-HQ 216 s, Wikipedia 369 s, ParlaMint 3 s.

| | FineWeb2-HQ | Wikipedia | ParlaMint-HU |
|---|---|---|---|
| Documents in | 4,527,332 | 402,075 | 579 |
| Documents out | 4,517,845 (99.79%) | 402,074 | 579 |
| Characters in | 19,106,372,547 | 1,375,669,537 | 229,503,325 |
| Characters out | 19,041,640,470 (99.66%) | 1,375,626,850 | 229,503,298 |
| Dropped: short / mojibake / U+FFFD / swearing | 8,173 / 68 / 401 / 845 | 0 / 1 / 0 / – | 0 |
| Boilerplate lines removed | 1,249,285 lines, 47.7M characters (0.25%) | 83 lines | 0 |
| Wikipedia edit links cut | 126,463 | 10 | 0 |
| Encoding repaired | 36,909 documents (0.82%) | – | – |
| E-mail addresses / phone numbers masked | 16,650 / 7,721 | 210 / 79 | 6 / 5 |
| Old spelling flagged | 7,817 | 7,343 | 0 |
| News sites (share of kept documents) | changed 6.15%, critical 5.41%, other 2.05%, government 0.94%, public 0.11% | – | – |

Wikipedia and ParlaMint match run 3 exactly, count for count.

| Expectation | Result |
|---|---|
| FineWeb2-HQ: about 17.2B characters in | 19.1B ✗: documents in the other files are longer than in file 0 (4,220 against 3,800 characters) |
| FineWeb2-HQ: 0.2 to 0.4% of documents removed | 0.21% ✓ |
| FineWeb2-HQ: 0.2 to 0.4% of characters removed | 0.34% ✓ |
| FineWeb2-HQ: boilerplate 0.10 to 0.16% of characters | 0.25% ✗, higher: the other files hold more of the listed lines than file 0, which was among the three the list was built from |
| FineWeb2-HQ: encoding repaired in 0.8 to 1.0% | 0.82% ✓ |
| Wikipedia and ParlaMint as in run 3 | identical ✓ |
| Time: about 15 minutes | 10 minutes ✓ (FineWeb2-HQ faster than expected) |
| Output: about 10 GB | 9.2 GB ✓ |

**Size of corpus v1 after cleaning:** 20.65B characters. At the survey's ratios (FineWeb2-HQ 2.34B
words ≈ 4.1B tokens; Wikipedia 3.89 characters a token; ParlaMint 30.6M words × 1.7) about 4.1B +
0.35B + 0.05B ≈ **4.5B tokens**, before deduplication across sources (4.5), which will take out the
Wikipedia copies in FineWeb2-HQ (126,463 edit links point to many thousands of them).

**Conclusion:** step 4.3 is done. The cleaned v1 sources go on to quality selection (4.4). The three
tuning outputs under `~/data/hubor/work/clean/2026-12-17-*` (2.6 GB) were deleted; their counts
and review samples are kept.

## JSON lines, found in step 4.4 (2026-12-17)

Measuring the cleaned FineWeb2-HQ for step 4.4 showed hvg.hu's median document at 13,320 characters
against a usual article of about 1,500: every hvg.hu page opens with a line of JSON, the data of a
recommendation box (`[{"available":true,"c_guid":…,"description":…}]`). Lines that open a JSON object
or array or hold at least five `"key": value` pairs: 85,924 lines in 85,703 documents, 767M characters
(4.0% of FineWeb2-HQ), 746M of them on hvg.hu, then mno.hu (13M) and privatbankar.hu (7M). Rule 3
now removes them.

Expectations for the rerun: FineWeb2-HQ loses 3.5 to 4.5% of its characters more than run 130058;
a few hundred more documents fall under 200 characters; Wikipedia and ParlaMint unchanged, or within
a handful of lines.

### Rerun 2026-12-17-133039 (now `~/data/hubor/work/clean/v1/`)

| Expectation | Result |
|---|---|
| FineWeb2-HQ loses 3.5 to 4.5% more characters | 4.02% ✓: 85,925 JSON lines, 767,363,422 characters; 18,274,237,055 characters kept |
| A few hundred more documents under 200 characters | 4 ✗: the hvg.hu articles are long enough without their JSON line; 11 documents fewer in all (4,517,834 kept) |
| Wikipedia and ParlaMint unchanged | identical ✓ |

The output of run 130058 was moved to `~/data/hubor/work/clean/2026-12-17-130058/` and deleted on
2026-12-17 (9.3 GB); its counts stay in the repo.

## Wiki markup left in corpus-v1, found in pretraining (2026-12-21)

**Trigger.** A sample from the 336M model's `tokens-3B` snapshot went from a news teaser's *(tovább)*
into a loop of `|speaking_label_edit =` lines: MediaWiki template parameters. The training run was at
57% and kept going; this section measures how much markup corpus-v1 holds.

**Method.** A read-only scan of `~/data/hubor/corpus/v1` (train and validation, every source), with
throwaway scripts outside the repo. It counts lines that start like wiki markup (`|`, `!`, `{{`, `}}`,
`{|`), `|key = value` parameter lines, and leftover `{{` openings by template name.

**Results.**

| Split / source | Documents | With markup lines | Markup-line characters | `\|key =` lines |
|---|---|---|---|---|
| train / Wikipedia | 394,553 | 7,239 (1.83%); 5,309 of them over 20% markup | 9.44M of 1,347M (0.70%) | 135,537 in 5,918 documents |
| train / FineWeb2-HQ | 3,545,521 | 1,714 with table-like lines | not measured; 18K in parameter lines | 354 in 140 documents |
| train / ParlaMint | 565 | 0 | 0 | 0 |
| validation / Wikipedia | 1,984 | 30 with parameter lines | 17K of 6.5M | 600 |

- The string `speaking_label` occurs nowhere: the model made the name up from the pattern, which it
  learned from real infoboxes (`image_caption`, `fossil_range`).
- **Wikipedia is the source.** Leftover templates, most frequent first: *Taxobox* (783), *Album
  infobox* (151), *nowrap*, *Személy infobox*, *Útvonaldiagram*, *oszloplista*, *plainlist*, *idézet*,
  tennis brackets. Besides whole infoboxes, table rows stay without their table: bus and train stop
  lists (`|0|| Eger, Koháry út ||1.4 km`, `|align=left|`), list articles of medal winners and
  championships (up to 35K markup characters in one article).
- FineWeb2-HQ hits are web text that happens to use pipes (forum headers, spec tables): not wiki
  markup, left alone.
- Share of training: Wikipedia has weight 2, so about 0.7% of 685M tokens a pass, more in tokens than
  in characters since markup splits into short tokens. That is roughly 0.2 to 0.3% of all training
  tokens: little, but regular enough for the model to learn the format.

**Not yet known: why the extractor let them through.** `wiki.py` removes every node that
mwparserfromhell parses as a `Template`, and tables as tags. The likely cause is wikitext the parser
does not take as a template or table (an unclosed or malformed `{{…}}`, or a table opened inside a
template that was removed), so `strip_code` keeps it as plain text. To be checked on the raw articles
named above.

**Conclusion.** The running 336M training is not affected by a fix: it reads tokenized streams
(`~/data/hubor/work/streams`), so a cleaner corpus changes only the next run. Tasks before the next
pretraining run are in `PLAN.md` (phase 8). Fine-tuning on dialogues should push the habit back, and
the character test will show whether markup still comes out.
