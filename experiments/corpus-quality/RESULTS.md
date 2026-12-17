# Corpus quality selection: results

Phase 4.4 of `PLAN.md`, on the cleaned FineWeb2-HQ of corpus v1 (`~/data/hubor/work/clean/v1/`, run
2026-12-17-133039 of `experiments/corpus-clean`). Wikipedia and ParlaMint are edited text and pass
through unselected. The code is `corpus/hubor_corpus/quality.py`; each run keeps a folder under
`results/` with `run.json`, `stats.json` and `summary.md`. Per-document scores and review excerpts,
which hold third-party text, go to `~/data/hubor/work/quality/<run>/`.

## Why the plan changed

The plan for 4.4 was FineWeb2-HQ's quality score and a Hunspell threshold. Looking at the cleaned
text before writing any code (2026-12-17) changed that:

- **Machine translation.** About 26% of FineWeb2-HQ's characters come from 7,863 hosts that are a
  Hungarian subdomain of a foreign domain (*hun.caryhairbows.com*, *hu.topwar.ru*,
  *hu.ppffinancialblog.com*). Reading the largest showed machine-translated text: health doorway
  pages translated from Russian (URLs such as *kak-prinimat-piracetam*, *sodium-coco-sulfate-vred*),
  a Russian military portal, English finance and conspiracy blogs. Their documents run to 40,000 to
  60,000 characters, so about 30 of them are among the 100 largest hosts. The ground rules keep the
  output of other models out of the training data.
- **The quality score does not catch them.** *hu.ppffinancialblog.com* averages 0.47 and a sampled
  page 0.93; the survey had already found the score quartiles barely different on every cheap
  measure. The score is therefore not used to cut v1; it stays in the data for weighting (4.8).
- **Script data.** hvg.hu pages opened with a line of JSON, 4% of the characters; fixed in the
  cleaning step (`experiments/corpus-clean`, rerun 133039).
- **Wikipedia copies.** hu.wikipedia.org and hu.m.wikipedia.org pages, older copies of our own
  Wikipedia source, are 205M characters.

## Method

Decided with the developer on 2026-12-17.

1. **Measure** every FineWeb2-HQ document:
   - Hunspell acceptance with the survey's corrected measure (lower-case words only, no
     hyphen-joined suffixes, abbreviations accepted with their period). Distinct words are collected
     first and each is asked of Hunspell once.
   - Per host: documents, characters, mean quality score; whether it is a language subdomain
     (`hu.`, `hun.`, `hu-hu.`, `hungarian.`, `magyar.`) of a domain outside `.hu`; the share of its
     documents whose URL path has foreign words (two or more English function words such as *how,
     the, best, vs*, or one Russian transliteration such as *kak, dlja, vred, lechenie*); for
     reference, whether its pages sit under a `/hu/` path on a domain outside `.hu`.
2. **Host list** `corpus/lists/hosts.tsv`, one decision per host: `mt` (dropped as machine
   translation), `wiki-copy` (dropped, our Wikipedia covers it), `keep`. A host is **suspect** when
   it is a language subdomain outside `.hu`, or has at least 20 documents of which at least 30% have
   foreign URL paths. Suspect hosts are dropped unless the list says `keep`. Claude reads two
   excerpts from each of the 200 largest suspect hosts and proposes a decision; the developer
   reviews the list.
3. **Document thresholds:** Hunspell acceptance under a threshold set from the distribution and from
   reading documents around it (starting point 80%); documents flagged for old spelling (0.25% of
   the characters, mostly old books on mek.oszk.hu) are dropped from FineWeb2-HQ.
4. **Blind reading:** 20 excerpts each from documents dropped as machine translation, dropped by
   Hunspell, and kept, mixed and scored (good, borderline, junk; machine translation yes, unsure,
   no) before the key is opened.
5. **Output:** the selected FineWeb2-HQ as Parquet in `~/data/hubor/work/quality/v1/`, with the
   reason for every dropped document recorded.

## Expectations for the measurement, written before it

- About 18.3B characters and 4.52M documents in (the cleaning rerun).
- 10 to 30 million distinct judged words, most of them rejected (typos, rare compounds, names
  written in lower case, foreign words), but the rejected ones are a few percent of word tokens.
- Hunspell acceptance per document: median 96 to 97%; 1.5 to 2.5% of documents under 80% (the
  survey's 1.9% on file 0).
- Suspect hosts: 30 to 33% of the characters (31% before the JSON fix, which removed text mostly
  from hvg.hu, a host not suspect).
- The 200 largest suspect hosts hold 40 to 50% of the suspect characters.
- `/hu/` paths outside `.hu`: a few percent of the characters, many of them corporate sites.
- Time: 10 to 30 minutes in all, most of it Hunspell.

## Run 2026-12-17-134258: the measurement

`uv run python -m hubor_corpus.quality measure`, on clean v1 (rerun 2026-12-17-133039). Numbers in
[`results/2026-12-17-134258/summary.md`](results/2026-12-17-134258/summary.md); the host table,
the rejected words and the review excerpts stay in `~/data/hubor/work/quality/2026-12-17-134258/`.
About 7 minutes: collecting words 101 s, Hunspell 232 s, scoring 60 s.

| Expected | Measured |
|---|---|
| 18.3B characters, 4.52M documents | 18,274,237,055 and 4,517,834 ✓ |
| 10 to 30M distinct judged words, most rejected | 14.4M ✓; 5.6M rejected (39%) ✗ |
| Median acceptance 96 to 97% | 99% ✗, higher |
| 1.5 to 2.5% of documents under 80% | 1.11% ✗, fewer |
| Suspect hosts 30 to 33% of the characters | 32.21% ✓ |
| The 200 largest hold 40 to 50% of the suspect characters | 68.78% ✗, more concentrated |
| `/hu/` paths outside `.hu`: a few percent | 7.46% |
| 10 to 30 minutes | 7 minutes ✗, faster |

The survey's 1.9% under 80% came from file 0 alone; over all files the spelling is better than
that file suggested. The suspect hosts are more concentrated than expected, so reading 200 of them
decides most of the suspect text.

### Reading the 200 largest suspect hosts

Two excerpts each (the review file), and for hosts outside the 200, a search of the suspect list
for human services (Wikimedia projects, fan wikis, news, radio, software help) and three excerpts
from each hit.

- **Machine translation dominates.** About 180 of the 200 are doorway sites: an English or Russian
  domain, Russian transliterated URL slugs (`/kak-lechit-…`, `/beremennost-…`) or English ones,
  and fluent but wrong Hungarian (*„Csirkehimlő vagy csirkehimlő”*, *„Orosz Pergamon Hound”*). Most
  are health, beauty, building and pets. Wikipedia mirrors in machine translation
  (`hu.abcdef.wiki`, `hu.qaz.wiki`, `hu.frwiki.wiki`) belong here too.
- **Human text among the 200:** `hu.euronews.com`, `hu.motorsport.com`, `hu.ign.com`, `ted.com`
  (volunteer-translated talks), `hu.scribd.com` (books scanned or typed), `hu.clearharmony.net`
  (Falun Gong, written or translated by people).
- **Human text outside the 200:** Wikibooks, Wikisource, Wikiquote, Wikinews, Wiktionary (not in
  our Wikipedia dump), about 100 Hungarian fan wikis on `wikia.com`, Khan Academy, China Radio
  International's Hungarian service, Vatican Radio, News Front, PokerNews, Motor1, Blasting News,
  and the Webex and Azure help pages (professional localization).
- Airbnb listings are machine translated and stay dropped.

The search outside the 200 is not exhaustive: the 7,953 smaller suspect hosts hold 1.84B
characters (10% of HQ), and human sites among them that the search did not find are dropped.

### The host list, proposed

`corpus/lists/hosts.tsv`: 314 hosts with a decision, waiting for the developer's review.

| Decision | Hosts | Documents | Characters | Share of HQ |
|---|---|---|---|---|
| keep | 115 | 136,267 | 295,962,557 | 1.62% |
| mt | 194 | 177,144 | 3,597,714,308 | 19.69% |
| wiki-copy | 3 | 49,860 | 208,370,128 | 1.14% |
| drop | 2 | 2,150 | 6,321,240 | 0.03% |

With the default rule (suspect and not `keep` is dropped), the host step drops **30.59%** of the
HQ characters.

### Reading the spelling bands

15 documents from each acceptance band, read for whether they are usable Hungarian text.

- **Under 60%:** 13 of 15 are mostly not Hungarian (an English poem, Urban Dictionary entries,
  dictionary pages, an English maths problem, a Swedish translation memory). Two are Hungarian
  with English examples or opinion text.
- **60 to 70%:** about 5 of 15 are good human Hungarian (a blog, two news articles from euronews
  and origo, a Holocaust encyclopedia page, a political analysis); the low score comes from
  English names and titles. The rest are bilingual pages, Romanian, Serbian, Portuguese.
- **70 to 80%:** most are Hungarian and usable (forums, gossip news, Q&A), with some templated
  pages (file-extension pages, Flash game pages) and one keyword-stuffed spam page.
- **80 to 90%:** the spam here (machine-translated porn and parasite doorways) spells as well as
  the good text beside it (a craft blog, a Confucius wiki).

So acceptance separates **foreign-language** documents, not bad Hungarian. A cut at 80% would drop
many good documents in the 60 to 80% bands; a cut at **60%** drops almost only foreign text (0.49%
of the documents, 0.84% of the characters). Junk that is fluent Hungarian is left to the host rule
and, in v2, a quality classifier.

## Selection: decisions and expectations, written before the run

The developer reviewed `corpus/lists/hosts.tsv` and left it unchanged (sha256 `f148a2c52753…`), and
approved a spelling threshold of 60%.

`uv run python -I -m hubor_corpus.quality select --measurement 2026-12-17-134258`. Reasons are
assigned in this order, so each dropped document has one: host list (`mt`, `wiki-copy`,
`host-drop`), suspect host not listed as `keep` (`mt-suspect`), spelling acceptance under 60% with
at least 20 judged words (`spelling`), old-spelling flag (`old-spelling`). Kept documents go to
`~/data/hubor/work/quality/v1/fineweb2_hq/` with their acceptance; dropped ids and reasons to the
run's work folder. A smoke test on 40 files ran first and was deleted.

Expectations:

- Host reasons together drop 30.6% of the characters: list `mt` 19.7%, `mt-suspect` 9.7%,
  `wiki-copy` 1.1%, `host-drop` 0.03%.
- Spelling drops 0.5 to 0.8% of the characters (0.84% are under 60%, some of them on suspect hosts).
- Old spelling drops 0.2 to 0.25%.
- Kept: 3.9M documents (86 to 87%) and about 12.5B characters (68 to 69%), about 2.7B tokens at
  the HQ's 4.6 characters per token.
- Blind reading: most dropped-MT excerpts read as machine translation, most dropped-spelling
  excerpts as mostly not Hungarian; the kept excerpts still hold some fluent junk (the bands showed
  it at every acceptance), but fewer than the survey's HQ sample.
- Time: 1 to 3 minutes.

## Run 2026-12-17-143831: the selection

Output: `~/data/hubor/work/quality/v1/fineweb2_hq/` (6.0 GB). 6.7 seconds.

| | Documents | Characters |
|---|---|---|
| Kept | 3,924,389 (86.86%) | 12,526,849,284 (68.55%) |
| Host list: machine translation | 177,144 (3.92%) | 3,597,714,308 (19.69%) |
| Suspect host, not listed as keep | 339,982 (7.53%) | 1,778,384,975 (9.73%) |
| Host list: Wikipedia copy | 49,860 (1.10%) | 208,370,128 (1.14%) |
| Host list: other | 2,150 (0.05%) | 6,321,240 (0.03%) |
| Spelling acceptance under 60% | 16,734 (0.37%) | 108,919,111 (0.60%) |
| Old spelling | 7,575 (0.17%) | 47,678,009 (0.26%) |

Every count is inside the expected range. The kept 12.53B characters are about 2.7B tokens; with
Wikipedia (0.35B) and ParlaMint (0.05B), v1 is about 3.1B tokens before deduplication.

### Blind reading

60 excerpts, 20 per stratum, scored by Claude in
[`results/2026-12-17-143831/scores.md`](results/2026-12-17-143831/scores.md) before the key was
opened.

| Stratum | Good | Borderline | Junk | Machine translation: yes / unsure / no |
|---|---|---|---|---|
| Dropped as machine translation | 0 | 8 | 12 | 19 / 1 / 0 |
| Dropped by spelling | 3 | 13 | 4 | 1 / 0 / 19 |
| Kept | 16 | 1 | 3 | 3 / 3 / 14 |

- **The host rule is precise.** All 20 dropped-MT excerpts were read as machine translation or a
  template (hotels.com); none was good human text. This includes two `.hu` hosts caught by the
  foreign-slug rule (esportcenter.hu, ariat-tech.hu).
- **The spelling cut drops bilingual pages more than foreign ones.** 13 of 20 are pages with a
  Hungarian text beside its original (poems on magyarulbabelben.net, a Bible verse, a German
  letter with a Hungarian summary, French lessons). 3 were good Hungarian (a book list, a blog
  post, an event note) whose acceptance fell to 42 to 53% through foreign titles and names. The
  expectation that this stratum is "mostly not Hungarian" holds only half; the cost is 0.60% of the
  characters, and the Hungarian halves of bilingual pages are often human translations. Kept as it
  is for v1.
- **Junk left in the kept text:** 3 of 20, all machine translation: `dehu.abcdef.wiki` (a
  German-to-Hungarian Wikipedia mirror whose `dehu.` prefix the subdomain rule does not match), a
  keyword-spam page on angolozom.hu and a game blurb on pomu.hu. The survey's HQ sample had 1 junk
  of 20, so the expectation of less junk than there is not met; 20 excerpts cannot tell 5% from 15%.
- **A gap found by the reading:** language-pair subdomains (`dehu.`) and Wikipedia mirrors on the
  same domains (`*.abcdef.wiki`, `*.xcv.wiki`, `*.qaz.wiki`, `*.other.wiki`) are not suspect.
  Together they hold about 9.1M kept characters (0.07%). Left for v2 or a later rerun.

### Conclusion

v1 FineWeb2-HQ is 12.5B characters (68.6% of the cleaned text). Machine translation is the
dominant problem of the Hungarian web text and a reviewed host list removes most of it with high
precision; Hunspell acceptance finds pages in other languages, not bad Hungarian. Fluent junk that
passes both remains, as in the survey, and needs a classifier (v2).

## Rule added in step 4.5: pages that say they are machine translated

Reading the repeated paragraphs in step 4.5 ([corpus-dedup](../corpus-dedup/RESULTS.md)) showed
notices such as "Ez az oldal gépi fordítással lett lefordítva" (Microsoft support) and "A
szolgáltatás a Google által készített fordításokat tartalmazhat" (Tripadvisor) on kept pages. The
developer approved a new reason, `mt-notice`: a document whose text matches `MT_NOTICE_RE` in
`quality.py` is dropped. It is checked after the host reasons and before spelling. The output of run
2026-12-17-143831 was moved to `~/data/hubor/work/quality/2026-12-17-143831/fineweb2_hq` (deleted
later that day with the developer's approval, 6.0 GB), and the selection was run again with the same
measurement, host list and threshold.

Expectations, written before the run: `mt-notice` drops about 10,200 documents and 30M characters
(0.24%), the 10,218 documents and 30.2M characters a scan of the kept output found; kept falls by as
much; the host reasons are unchanged to the document; spelling and old spelling fall by a few
documents at most. The blind sample of this run is not read again: the only change is one rule.

Run 2026-12-17-151219 ([`summary.md`](results/2026-12-17-151219/summary.md)), 34 s: `mt-notice`
dropped 10,220 documents and 30,206,579 characters (0.24% of what run 2026-12-17-143831 kept, 0.17%
of the input), as expected. Kept: 3,914,171 documents, 12,496,658,914 characters. The host reasons are
unchanged to the document; two documents moved from spelling or old spelling to `mt-notice`. This
run's output in `~/data/hubor/work/quality/v1/fineweb2_hq` is the input of step 4.5.
