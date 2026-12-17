# Corpus split: held-out sets (phase 4.7)

Runner: `corpus/hubor_corpus/split.py`. Input: corpus v1 after step 4.6 (`~/data/hubor/work/politics/v1`).
Output: `~/data/hubor/work/split/v1/{train,validation,test,fresh}/`.

## Why

- **Validation** measures loss at every checkpoint while training (phase 8); **test** runs once, at the
  end. The test sets stay fixed for good: every model (the 125M pilot, the 336M/702M model, the large
  models of phase 10) is compared on them in bits per character.
- **Fresh** serves the comparison with large models (phase 10). The large models were trained on web
  crawls and Wikipedia, so they may have read our held-out web and Wikipedia documents. Wikipedia
  articles created after the newest compared model was published cannot be in its training text.
  Their content may still be known (a new article can translate an older one in another language),
  but the Hungarian wording is new.
- No held-out document enters train, tokenizer training (phase 5) included.

## Method

- **Hash split.** Each document's split comes from blake2b-64 of `"split:" + id`, mapped to [0, 1). It
  does not depend on file order, and the same document lands in the same split in every corpus
  version. FineWeb ids stay the same in v2; Wikipedia ids are titles (a renamed article gets a new id),
  ParlaMint ids are session days, so a ParlaMint session is never split between train and test.

  | Source | Validation | Test |
  |---|---|---|
  | fineweb2_hq | 0.1% | 0.1% |
  | wikipedia | 0.5% | 0.5% |
  | parlamint | 1% | 1% |

- **Fresh set.** Wikipedia articles whose earliest revision is at or after 2026-08-14T00:00:00Z.
  - Creation times come from `huwiki-20261201-stub-meta-history.xml.gz` (revision metadata of the same
    1 December 2026 dump as the articles; 2,503,566,583 bytes, MD5
    `a6d6577868adb3c02e8d241ddb9b6b66`, matching the dump's `md5sums.txt`). The earliest revision of a
    page is its creation; a page moved to a new title keeps its history, so it keeps its old date.
  - The cutoff: the newest compared model is Qwen3.8-27B, whose weights were uploaded to Hugging Face on
    2026-08-13 (the `Qwen/Qwen3.8-27B` commit history; later commits change only the chat template and
    the model card). Gemma 4 31B was published on 2026-04-02. A model's training text predates its
    publication, so the day after the later upload is a safe cutoff for both.
  - The fresh set goes before the hash: a fresh article is never in validation or test.
- **Overlap check.** For each held-out document, the share of its distinct 13-word sequences (lower
  case, `\w+` words) that also occur anywhere in train. Measured and reported, not removed: short
  boilerplate and quotations will always share some sequences, and paragraph dedup (step 4.5) already
  left no paragraph of 100+ characters in two documents.

## Creation times, 2026-12-17

`split.py wiki-created` read the stub dump in 131 s: 830,403 main-namespace pages, redirects included,
created from 2003-07-08 to 2026-12-01. About 1,400 to 1,900 pages a month were created in 2026; 6,363
pages were created at or after the cutoff, redirects included.

## Expectations, written before the run

- **Held-out sizes**, within ±5% of the shares above for web and Wikipedia:
  - web: validation and test each about 0.1% of 10.95B characters, about 11M characters;
  - Wikipedia: each about 0.5%, about 7M characters;
  - ParlaMint: 1% of 579 sessions is 5.8 on average, but the count varies (2 to 10 sessions each is
    plausible); about 0.4M characters per session.
- **Fresh set:** 2,000 to 6,000 articles (6,363 pages minus redirects and pages dropped in cleaning),
  short on average: 5M to 15M characters.
- **Wikipedia documents without a creation time:** under 0.1% (only title mismatches; both dumps are the
  same date).
- **Train:** about 99.8% of web, about 98.5% of Wikipedia and about 98% of ParlaMint characters; v1
  stays about 2.7B tokens.
- **Overlap:** web test, 1% to 3% of 13-word sequences shared with train (boilerplate, quotations,
  shared news wording); Wikipedia test, 1% to 3% (lists, standard phrases); fresh set under 1%.
- **Time:** the split about 2 minutes; the overlap check 5 to 10 minutes.

## Split 2026-12-17-195858

`split.py run`, 5 s. Every Wikipedia document had a creation time.

| Source | Split | Documents | Characters | Share of the source's characters |
|---|---|---|---|---|
| fineweb2_hq | train | 3,545,956 | 10,930,464,115 | 99.81% |
| fineweb2_hq | validation | 3,643 | 11,325,252 | 0.10% |
| fineweb2_hq | test | 3,560 | 9,675,186 | 0.09% |
| wikipedia | train | 394,553 | 1,347,195,241 | 97.93% |
| wikipedia | validation | 1,984 | 6,468,838 | 0.47% |
| wikipedia | test | 1,988 | 6,555,977 | 0.48% |
| wikipedia | fresh | 3,549 | 15,406,794 | 1.12% |
| parlamint | train | 565 | 223,869,905 | 97.55% |
| parlamint | validation | 8 | 2,940,195 | 1.28% |
| parlamint | test | 6 | 2,693,198 | 1.17% |

Against the expectations:

- **Sizes: as expected.** Web documents within 3% of 0.1%; web test has fewer characters than validation
  (9.7M against 11.3M) because a few long documents decide the character count. Wikipedia 0.47% and 0.48%.
  ParlaMint 8 and 6 sessions.
- **Fresh set: 3,549 articles, 15.4M characters**, at the top of the expected range. Median 2,143
  characters; the longest are full translations of other Wikipedias' articles (Björn Höcke, 85k
  characters), as the known limit says. The list is in `results/2026-12-17-195858/fresh-articles.tsv`.

## Overlap 2026-12-17-195858: expectation missed for the web part

`split.py overlap`, 53 s over all 6,575 train files.

| Split | Source | Documents | With any shared sequence | Half or more shared | Shared sequences |
|---|---|---|---|---|---|
| validation | fineweb2_hq | 3,643 | 36.9% | 7.6% | 10.7% |
| test | fineweb2_hq | 3,560 | 36.5% | 7.6% | 12.3% |
| validation | wikipedia | 1,984 | 43.2% | 3.6% | 6.0% |
| test | wikipedia | 1,988 | 45.0% | 4.3% | 7.9% |
| fresh | wikipedia | 3,549 | 23.7% | 0.9% | 3.3% |
| validation | parlamint | 8 | 100% | 0% | 3.0% |
| test | parlamint | 6 | 100% | 0% | 3.1% |

I expected 1% to 3% for web and Wikipedia test and under 1% for the fresh set. Web came out four times
higher, Wikipedia two to three times, the fresh set three times.

**What the shared text is.** Reading the documents at each level, and searching train for six of the
web documents that share everything:

- **Web: near copies that paragraph dedup could not see.**
  - The same page crawled several times with small changes: a manutdfanatics.hu interview is in train
    three times, at 2,855, 2,882 and 5,731 characters.
  - The same text wrapped differently: a volkswagen.hu news item on a listing page and, with hard line
    breaks, on its own page.
  - The same text with different punctuation: an ujember.hu article (`1276–77` against `1276-77`),
    book blurbs on several shops, MTI news on several portals.
  - Bible chapters, on many sites with and without verse numbers.

  Paragraph dedup matches whole normalised paragraphs, so any of these changes hides the copy. This is
  what MinHash would catch, left out of v1 in step 4.5.
- **Wikipedia and the fresh set: templates.** Articles at 50% or more are series written from one
  pattern: bird species, satellites (`Koszmosz–462`), a country at an Olympic Games, "heads of state in
  year N". The shared sequences are the template, not a copy of the article. This is real Wikipedia
  language, and the large models have read the same templates.

Share of held-out documents (and their characters) by their share of shared sequences:

| Split | Source | 0 | under 10% | 10–30% | 30–50% | 50–70% | 70–90% | 90% and more |
|---|---|---|---|---|---|---|---|---|
| validation | fineweb2_hq | 2,300 (44.9%) | 492 (29.7%) | 337 (9.7%) | 237 (8.0%) | 174 (5.4%) | 78 (2.1%) | 25 (0.3%) |
| test | fineweb2_hq | 2,262 (48.5%) | 496 (24.2%) | 330 (8.8%) | 200 (8.1%) | 175 (7.3%) | 77 (2.9%) | 20 (0.2%) |
| validation | wikipedia | 1,127 (45.2%) | 492 (38.9%) | 206 (10.2%) | 88 (3.1%) | 46 (1.7%) | 22 (0.8%) | 3 (0.1%) |
| test | wikipedia | 1,094 (42.5%) | 469 (34.8%) | 238 (14.3%) | 101 (5.4%) | 53 (2.1%) | 27 (0.7%) | 6 (0.2%) |
| fresh | wikipedia | 2,708 (66.6%) | 471 (22.3%) | 220 (9.3%) | 118 (1.1%) | 21 (0.3%) | 10 (0.4%) | 1 (0.0%) |

The per-document counts are in `~/data/hubor/work/split/overlap-2026-12-17-195858/documents.parquet`.

## Decision: drop near copies from train

The developer chose to clean train, not the held-out sets: the held-out sets stay defined by the hash
alone, so the test set is the same in every corpus version, and v2 needs this same step against HPLT.

- **Rule.** A second pass of `split.py run` indexes the distinct 13-word sequences of every validation
  and test web document. A train document (any source) is dropped if it holds at least 50% of one
  held-out web document's sequences. The pairs are written to `results/<run>/train-copies.tsv`.
- **Not applied to Wikipedia and the fresh set:** their overlap is article templates, not copies.
- The first split's output was moved to `~/data/hubor/work/split/2026-12-17-195858` (deleted later that day, with the developer's approval).

### Expectations, written before the run

- Of the 549 held-out web documents at 50% or more shared, 60% to 80% have at least one train document
  that alone holds half of them (the rest are spread over several, like Bible chapters on many sites).
- 1,000 to 3,000 train documents dropped, under 0.1% of web characters; most held-out documents with
  copies have 1 to 3, a few (syndicated MTI news, Bible chapters) dozens. A held-out document with
  more than 100 copies would be short boilerplate and needs a look.
- After the run, the overlap check: held-out web documents at half or more shared fall from 7.6% to 2%
  to 3%, shared sequences from 11–12% to 4% to 6%. Wikipedia and the fresh set barely change.

## Split 2026-12-17-200647: the copy rule hits site templates

Held-out sets as in the first run (the hash is the same). The second pass dropped 5,019 web and 14
Wikipedia train documents (5.9M and 0.17M characters), for 379 held-out documents. Against the
expectations: 379 of 549 is 69%, as expected, but the copies per held-out document were not.

- **One held-out page had 4,391 "copies":** a 418-character publicdomainpictures.net image page.
  Two thirds of its sequences are the site's licence text, and every image page of the site holds them.
  The next ones are the same: a fuzovelkifele.com sports news (55 pages of the site, all at exactly
  0.558: the site's footer), kriptomat.io coin pages (23), OSA archive catalogue records (21),
  SZTAKI dictionary "no result" pages (20). These are short pages that are mostly template; the
  "copies" are the site's other pages, not the text.
- **14 Wikipedia articles would have left train** (Joseph Conrad, Michael Schumacher, Bruce Lee), because
  a held-out web page copies them. Wikipedia is the original there.

**Fix.**

- Sequences found in 100 or more train documents are templates or boilerplate and do not count. This
  is the same limit that step 4.5 used for paragraphs. It needs one more pass over train, which
  counts how many train documents hold each held-out sequence.
- A held-out document with fewer than 20 remaining sequences is not judged.
- Only web train documents can be dropped.
- Syndicated news on fewer than 100 sites still counts as a copy.

The second run's output was moved to `~/data/hubor/work/split/2026-12-17-200647` (deleted later that day, with the developer's approval).

### Expectations for the third run, written before it

- Boilerplate: a few percent of the 2.85M held-out web sequences.
- 300 to 400 held-out documents with copies, no held-out document with more than about 30.
- 500 to 1,500 web train documents dropped (the 4,391 template pages stay).
- Overlap afterwards as expected before: web held-out documents at half or more shared from 7.6% to
  2%–3%, shared sequences from 11–12% to 4%–6%.

## Split 2026-12-17-200914: small sites' templates still count

4,644 of 2.85M held-out sequences were boilerplate (in 100 or more train documents), 5 held-out documents
too short to judge. 578 web train documents dropped (3.7M characters) for 362 held-out documents; no
Wikipedia article dropped. Against the expectations: 362 held-out documents and 578 drops are in the
range. But the top of the list is still templates:

- Sites with fewer than 100 pages in train: fuzovelkifele.com 55 pages at exactly 0.558,
  kriptomat.io 23, hu.motorsport.com 12, easyjet.com 12, szimpatika.hu 6, mult-kor.hu gallery pages 6,
  menshealth.hu 5. Even manutdfanatics.hu's 7 "copies" are mostly other articles sharing the sidebar.
- The real copies are across sites: jokes on fun24.hu and viccfaktor.hu, an article on
  stilusteremto.hu and ezpontaz.hu.

**Fix.** A sequence of a held-out page that occurs in 3 or more other train pages (other URLs) of the
same site is that site's template and does not count. A recrawl of the page itself has the same URL,
so it still counts as a copy. The output was moved to `~/data/hubor/work/split/2026-12-17-200914` (deleted later that day, with the developer's approval).

### Expectations for the fourth run, written before it

- 200 to 400 web train documents dropped, for 150 to 300 held-out documents; no held-out document with
  more than about 10 copies, and the many-copy cases from other sites (fun24/viccfaktor), not one.
- Overlap afterwards: web held-out documents at half or more shared from 7.6% to 3% to 5%; shared
  sequences from 11–12% to 6% to 9%. Lower than before is not possible here, as site templates and
  boilerplate stay shared on purpose.

## Split 2026-12-17-201208: the v1 split

`~/data/hubor/work/split/v1`. Three passes, 109 s.

| Source | Split | Documents | Characters | Share of the source's characters |
|---|---|---|---|---|
| fineweb2_hq | train | 3,545,521 | 10,927,044,633 | 99.78% |
| fineweb2_hq | validation | 3,643 | 11,325,252 | 0.10% |
| fineweb2_hq | test | 3,560 | 9,675,186 | 0.09% |
| fineweb2_hq | dropped as copies | 435 | 3,419,482 | 0.03% |
| wikipedia | train | 394,553 | 1,347,195,241 | 97.93% |
| wikipedia | validation | 1,984 | 6,468,838 | 0.47% |
| wikipedia | test | 1,988 | 6,555,977 | 0.48% |
| wikipedia | fresh | 3,549 | 15,406,794 | 1.12% |
| parlamint | train | 565 | 223,869,905 | 97.55% |
| parlamint | validation | 8 | 2,940,195 | 1.28% |
| parlamint | test | 6 | 2,693,198 | 1.17% |

- **Copy rule.**
  - 4,644 held-out sequences were boilerplate and 22,144 sequence–site pairs were site template.
  - 14 held-out documents were too short to judge after that.
  - 435 web train documents were dropped as copies of 349 held-out documents: 288 with one copy, the
    most 10 (jokes on fun24.hu and other joke sites).
  - Against the expectations: 435 is a little over the 200 to 400 range; the rest is as expected.
- **Reading 15 random dropped pairs:**
  - 14 are real copies: MTI news on two portals (bumm.sk and index.hu, transindex and 24.hu,
    pestisracok and parameter.sk, karpathir and bukarestiradio, penzcentrum and infostart, mexradio
    and konyvesmagazin), the same story, product text or book blurb on two sites, jokes, and two spam
    pages built from other sites' text.
  - 1 is a site's templated descriptions (gombis.hu game pages), which the site-template rule did not
    catch because the site has few pages in train.
- **Overlap after the copy rule** (`results/2026-12-17-201208/overlap.md`):

  | Split | Source | Half or more shared, before | After | Shared sequences, before | After |
  |---|---|---|---|---|---|
  | validation | fineweb2_hq | 7.6% | 3.5% | 10.7% | 8.9% |
  | test | fineweb2_hq | 7.6% | 3.7% | 12.3% | 10.1% |

  No held-out web document has 90% or more shared any more (45 had before). Wikipedia, ParlaMint and
  the fresh set are unchanged, as intended. The expectation was 3% to 5% and 6% to 9%: met for the
  first, test is a little over for the second. What stays shared is mostly boilerplate and site
  templates (kept on purpose, they are not copies of the document) and copies spread over several
  train documents, none of which holds half (Bible chapters, MTI news rewritten by each portal).
- **Held-out ids.** All 14,738 held-out document ids are in `results/2026-12-17-201208/held-out-ids.tsv`:
  this is the fixed v1 validation, test and fresh set.

## Conclusion

- v1 train is 12.50B characters, about 2.7B tokens by estimate: 10.93B web, 1.35B Wikipedia, 0.22B
  ParlaMint. Held out: 30M characters of validation and test, 15.4M of fresh Wikipedia.
- The test sets stay defined by the hash; every corpus version drops from train what copies them. v2
  must run the same copy rule against these held-out sets for every new source (HPLT ids differ from
  FineWeb ids, so the hash alone cannot keep a page out).
- The overlap that remains is reported with every evaluation: bits per character on the web test set
  measure partly text the model has seen in another form. For a clean comparison with large models
  the fresh set is the one to use (3.3% shared, mostly article templates).
- For v2: MinHash in step 4.5 would remove most of these near copies before the split, inside train
  too; the copy rule here then becomes a check.
