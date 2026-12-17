# Corpus deduplication (phase 4.5)

Step 4.5 of [`PLAN.md`](../../PLAN.md): deduplication across the v1 sources and decontamination.
Code: [`corpus/hubor_corpus/dedup.py`](../../corpus/hubor_corpus/dedup.py). Inputs: the selected
FineWeb2-HQ (`~/data/hubor/work/quality/v1/fineweb2_hq`, run 2026-12-17-143831 of
[corpus-quality](../corpus-quality/RESULTS.md)), Wikipedia and ParlaMint from clean v1 (run
2026-12-17-133039 of [corpus-clean](../corpus-clean/RESULTS.md)).

## Why paragraphs, not MinHash

Decided with the developer on 2026-12-17, from a probe of 10% of the selected FineWeb2-HQ (457
files, 391,834 documents):

- Exact duplicate documents: 0.11%. FineWeb-2 already ran MinHash deduplication per language across
  all its crawls; the raw files keep the cluster size (`minhash_cluster_size`), a candidate for
  weighting in step 4.8.
- Characters in paragraphs (150+ characters) that are also in our Wikipedia: 0.09%. Step 4.4 removed
  the Wikipedia hosts.
- Extra copies of repeated paragraphs (150+ characters): 2.6% of the characters. Two kinds: site
  boilerplate in hundreds of documents (HVG's supporter appeal 1,009 times, the blog.hu comment policy
  on 170 hosts, euronews' self-description 441 times), and content in a few documents (the same news
  item or blurb on mirror hosts and in syndicated articles).
- The parliament's site (parlament.hu) holds 666 pages of speeches that ParlaMint also has.

So v1 is deduplicated by paragraph, not by MinHash: a paragraph match catches copies across sources
and near-duplicate documents (most of their paragraphs match). Documents rewritten in every paragraph
are missed; those are mostly spam. MinHash comes in v2, when HPLT and FineWeb-2 outside HQ, which
were deduplicated by other pipelines, are mixed in.

## Method

1. **Measure** (`measure`): every paragraph (line) of at least 100 characters, lower-cased with
   whitespace collapsed, is hashed; a paragraph's count is the number of documents holding it, over
   all three sources. Shorter lines are left to the reviewed boilerplate list of step 4.3. Output: the
   distribution, projected removals for thresholds 5 to 100, overlap across sources, exact duplicate
   documents, and excerpts of the most repeated paragraphs and of samples per count band.
2. **Threshold:** proposed by Claude from the reading, approved by the developer. A paragraph in at
   least that many documents is boilerplate and is removed from every web document. Below it, one
   copy stays: Wikipedia first, then ParlaMint, then the web document with the lowest hash of its
   id. Repeats inside one document keep their first copy. A web document that loses at least half of
   its characters, or ends under 200 characters, is dropped. Wikipedia and ParlaMint are not changed.
3. **Decontamination:** 13-word overlaps with `sources/dialogues.md`, `sources/personality.md`,
   `sources/phrases.md` and, once it exists, the character test; documents with a hit are dropped.
4. **Run** into `~/data/hubor/work/dedup/v1/`, with the reason for every removed paragraph and
   dropped document; then 30 documents read before and after.

## Expectations for the measurement, written before it

- Exact duplicate web documents: about 0.1%.
- Extra web copies of repeated paragraphs (100+ characters): 4 to 7% of the web characters (2.6% in
  the 10% probe with 150+ characters; the full corpus has more partners for each paragraph).
- Paragraphs shared by Wikipedia and the web: 0.1 to 0.3% of the web characters.
- ParlaMint and the web: most of the parlament.hu speech pages overlap.
- Time: 5 to 10 minutes.

## Measurement 2026-12-17-150116

Run `measure` on the selected FineWeb2-HQ (3,924,389 documents, 12.53B characters), Wikipedia
(402,074) and ParlaMint (579). Full numbers: [`summary.md`](results/2026-12-17-150116/summary.md).

| | Expected | Measured |
|---|---|---|
| Exact duplicate web documents | about 0.1% | 21,079 (0.54% of documents, 1.0% of characters) ✗ |
| Extra web copies of repeated paragraphs | 4 to 7% | 9.9% at a threshold of 20 ✗ |
| Paragraphs shared by Wikipedia and the web | 0.1 to 0.3% | 0.09% (29,023 paragraphs) ≈ |
| ParlaMint and the web | most parlament.hu speech pages | 0 ✗ |
| Time | 5 to 10 minutes | 65 s ✗ |

- **More duplication than expected.** The probe took every tenth file, so it saw only the copies
  whose partners were in the same tenth. Paragraphs in exactly two documents alone hold 3.35% of the
  web characters as extra copies; exact duplicate documents hold 1.0%.
- **The threshold barely moves the total:** 10.40% removed at 5, 9.94% at 20, 9.92% at 100. Almost
  all of it is the extra copies of paragraphs in few documents; the threshold only decides whether one
  copy of a frequent paragraph survives.
- **ParlaMint shows nothing,** because each speech is one line in our ParlaMint text and the web
  pages split it into paragraphs, so no paragraph key can match. A substring probe found 49 of the
  384 parlament.hu speech pages in ParlaMint; the rest are older than ParlaMint-HU (2014 onward). The
  49 pages are left in: too few to matter.
- **Repeats inside one document:** 17.7M web characters (0.14%).

### Reading the repeated paragraphs

From `review.md` (outside the repo): the 200 most repeated paragraphs with web copies (304 to 9,618
documents), 15 sampled from each band 5–9, 10–19, 20–49 and 50–99, and 25 sampled from 100–303.

- **100 and above:** boilerplate almost throughout: supporter appeals (HVG, Új Szó), comment and
  cookie notices, disclaimers, invented author bios on spam sites (androbit.net), app-store blurbs
  (SofaScore), sidebar teasers (mult-kor.hu's "–" lines), and self-declared machine-translation
  notices (Microsoft support, Tripadvisor). Of 25 sampled in 100–303, about 4 are content: article
  leads that also stand as teasers on many pages (888.hu, napi.hu, a mozi.24.hu trivia).
- **50–99:** mixed, about a third content (teasers of 888.hu, gphirek.hu and archivnet.hu articles, a
  docplayer document) and two thirds boilerplate or spam.
- **5–49:** mostly content repeated on listing pages of the same site (news leads on origo.hu tag
  pages, hvg.hu, nemzetisport.hu), syndicated news on networks of local sites (`info*.hu`,
  `*napilap.hu`), and spam networks posting the same text on many hosts.

So below 100 documents a repeated paragraph is mostly content and one copy should stay; at 100 and
above it is mostly boilerplate. The choice of copy matters: a news lead is on its article and on tag
or listing pages, and the lowest hash would often keep it on a listing page, cutting the lead from
the article.

### Found on the way: self-declared machine translation

The top paragraphs include notices like "Ez az oldal gépi fordítással lett lefordítva" (Microsoft
support) and "A szolgáltatás a Google által készített fordításokat tartalmazhat" (Tripadvisor). A
scan of the selected HQ for such notices found 10,218 documents, 30.2M characters (0.24%), on 193
hosts: support.office.com 6,033, tripadvisor.co.hu 2,337, support.microsoft.com 1,038, invia.hu 149,
conrad.hu 146, e-justice.europa.eu 93, helpguide.sony.net 85, then a long tail.

## Decisions, approved by the developer on 2026-12-17

1. **Boilerplate at 100 documents.** A paragraph in 100 or more documents is removed from every web
   document. Below that one copy stays.
2. **The copy that stays** is in the holder with the lowest share of characters repeated elsewhere
   (ties: the lowest hash of the document id), so an article keeps its lead and a listing page loses
   it. A paragraph that Wikipedia or ParlaMint holds leaves every web document. A paragraph repeated
   inside one document keeps its first copy. Wikipedia and ParlaMint are not changed.
3. **Pages that say they are machine translated** are dropped in the quality selection (reason
   `mt-notice`, see [corpus-quality](../corpus-quality/RESULTS.md)). The selection was run again
   (2026-12-17-151219), then the measurement (2026-12-17-151259): 9.88% of the web characters at a
   threshold of 100, exact copies and overlaps unchanged.
4. **Decontamination** against `sources/dialogues.md`, `sources/personality.md` and
   `sources/phrases.md`: 13 words in a row, lower-cased, speaker labels taken out.

A web document is dropped when it is an exact copy (of a Wikipedia or ParlaMint document, or of a web
document with a lower id hash), when it loses at least half of its characters, or when less than 200
characters are left. The run writes the corpus to `~/data/hubor/work/dedup/v1/<source>/`, with the
column `removed_chars`; the dropped documents with their reason go to the work folder of the run.

## Expectations for the run, written before it

- Paragraphs removed from the web, share of the input characters: boilerplate about 0.6%, copies of
  Wikipedia about 0.1%, other copies 9 to 9.5%, repeats inside a document about 0.15%.
- Documents dropped: exact copies about 21,100 (0.54%); losing half or more 2 to 4% of the web
  documents; too short under 0.5%; contamination 0 to 5, each read.
- Web characters out: 87 to 89% of the input, about 11B characters, about 2.4B tokens; v1 then about
  2.8B tokens with Wikipedia and ParlaMint, which stay unchanged unless contamination hits them.
- News sites lose a little more than the rest (their leads stand on tag and listing pages): each
  alignment's share falls or stays, by at most half a point.
- Time: 2 to 4 minutes.

## Run 2026-12-17-151746

Full numbers: [`summary.md`](results/2026-12-17-151746/summary.md). 99 s (keys 40 s, plan 5 s,
removal 54 s). Output: `~/data/hubor/work/dedup/v1/` (6.0 GB).

| | Expected | Measured |
|---|---|---|
| Boilerplate removed | about 0.6% | 0.62% ✓ |
| Copies of Wikipedia removed | about 0.1% | 0.09% ✓ |
| Other copies removed | 9 to 9.5% | 9.21% ✓ |
| Repeats inside a document | about 0.15% | 0.10% ≈ |
| Exact copies dropped | about 21,100 | 21,103 documents (1.00% of characters) ✓ |
| Dropped for losing half or more | 2 to 4% of documents | 320,841 (8.20%) ✗ |
| Dropped as too short | under 0.5% | 1,184 (0.03%) ✓ |
| Contamination | 0 to 5 | 0 ✓ |
| Web characters out | 87 to 89% | 88.39%: 3,571,043 documents, 11,046,297,039 characters ✓ |
| Wikipedia, ParlaMint | unchanged | unchanged ✓ |
| News shares | fall by at most half a point | critical 5.84% → 4.41% ✗; changed 4.06 → 3.93; government 0.73 → 0.60 |
| Time | 2 to 4 minutes | 99 s ✗ |

- **Far more near-duplicate documents than expected.** The same page was often crawled many times
  with a changed frame (comment counts, sidebars), so FineWeb-2 kept every crawl. One hvg.hu
  interview (`20120611_vdszssz_korrupcio_barany`) was in the input nine times, as http and https,
  between 19,207 and 21,563 characters; one copy is left. The documents dropped for losing half or
  more are mostly such repeats, plus listing and tag pages (cimkezes.origo.hu), syndicated agency news
  on networks of local sites (infomovar.hu), and paginated versions of one article (archivnet.hu
  `?oldal=4`).
- **The news shift is the same effect.** hvg.hu lost 46% of its characters (479.6M → 260.2M),
  cimkezes.origo.hu 68%, 888.hu 69%, mno.hu 70%, mozi.24.hu 75%; index.hu (3%), origo.hu (3%), 24.hu
  (4%), 444.hu (8%) and telex.hu (6%) barely changed. The repeats inflated a few sites, on both sides;
  after deduplication the shares measure the sites' text, not how often they were crawled. These are
  the numbers step 4.6 starts from.
- **Content lost with its keeper.** When the holder chosen to keep a paragraph is itself dropped (it
  lost half of its text elsewhere), the paragraph is gone from every document: 90,437 of the
  1,986,490 kept copies, 25.9M characters (0.21% of the web input). Accepted for v1; a second pass
  that moves such paragraphs to the next holder is noted for v2.

### Reading the review

From `review.md` (outside the repo): 30 kept web documents that lost paragraphs, 10 dropped for
losing half or more, 10 too short, 10 exact copies. Read by Claude, not blind: there is no key to
hide, the question is whether a removal was wrong.

- **Boilerplate removals were right in every case read:** HVG and napi.hu appeals and investment
  disclaimers, a shop's "description being corrected" notice, invented author bios on androbit.net,
  the quotes euronews repeats in a sidebar.
- **Copy removals** took leads standing on tag pages (origo, euronews tags), repeats of the same book
  or story on another URL (a Vanek úr chapter, an Emil és a detektívek copy on Scribd, a blog story),
  syndicated news, and spam networks repeating the same text (health and "php" spam sites). In one
  case a short index.hu item lost its only paragraph's lead to another copy; the text survives in
  that copy.
- **The dropped documents** were repeats of an article whose other copy stays (the hvg.hu interview,
  a mult-kor.hu article on www2, a hajraegeszseg.hu article), tag pages, agency news on a local-site
  network, and a paginated archive page. None was the only copy of its text, apart from the short
  lines that stayed with it (titles, dates, captions).

## Conclusion

v1 after deduplication: FineWeb2-HQ 3,571,043 documents and 11.05B characters (about 2.4B tokens at
4.6 characters per token), Wikipedia 402,074 and ParlaMint 579 unchanged, about **2.8B tokens** in
all. The duplication was mostly the same pages crawled again and again, not boilerplate. Open for
later steps: the keeper second pass and MinHash for v2; `minhash_cluster_size` as a weighting signal
in step 4.8; the news shares above as the input of step 4.6.
