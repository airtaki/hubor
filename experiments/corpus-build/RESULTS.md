# Corpus build (phase 4.8)

Runner: `corpus/hubor_corpus/build.py`. Input: the v1 split (`~/data/hubor/work/split/v1`, run
2026-12-17-201208). Output: `~/data/hubor/corpus/v1/` with `MANIFEST.json`; a copy of the manifest
is kept in `corpus/manifests/corpus-v1.json`.

## Decisions (approved 2026-12-17)

- **Licence:** `corpus-v1` is for this private learning project; the web text is used under the EU text
  and data mining exception, and weights trained on it are not published for now
  (`sources/notes.md`, `corpus/SOURCES.md`).
- **Weights of the train mix:** web 1, Wikipedia 2, ParlaMint 1. The weight is recorded in the
  manifest; the text is not copied twice, the trainer (phase 8) mixes by it. Quality score and
  `minhash_cluster_size` are not used for weighting in v1; the score stays in the data.
- **ParlaMint sentence spaces:** in ParlaMint (all splits), a sentence end glued to the next sentence
  gets its space back: after a lower-case letter, before an upper-case letter followed by a lower-case
  letter or a space. `E.ON`, `U.S.` and `1.A pont` stay. ParlaMint went through no earlier step that
  this could upset (it was not deduplicated against itself by sentence, and its split is by session).
  A first version of the rule missed the article `A` ("forintot.A Magyarországon"); the widened rule
  matched 26,095 places in train, and 15 of 15 random matches were real glued sentences.
- **Form:** per split and source, documents ordered by blake2b-64 of `"order:" + id`, in shards of at
  most 500M characters. Columns: id, source, url, date, text, chars, words (whitespace-separated),
  quality_score. Any first shards of a split are a random sample of it; the tokenizer (phase 5) can
  train on them.
- **Manifest:** counts per split and source, weights, licences, source revisions, the pipeline runs in
  order, the held-out id list, the text change count, and every shard's size and SHA-256. The build
  refuses to run with uncommitted changes (a smoke test with `--limit` may), so the manifest names the
  code that built the corpus.

## Expectations, written before the build

- Train: 3,940,639 documents, 12.50B characters, about 1.9B words (FineWeb-2 averages about 6.5
  characters per word with its space).
- ParlaMint: about 26,000 spaces added in train, a few hundred in validation and test.
- Web 22 shards, Wikipedia 3, ParlaMint 1; held-out sets one shard each. About 7 GB, a few minutes.
- Train mix: web 10.93B ×1, Wikipedia 1.35B ×2, ParlaMint 0.22B ×1 = 13.85B weighted characters
  (web 78.9%, Wikipedia 19.5%, ParlaMint 1.6%), about 3.0B tokens by estimate.

## First build attempt, 2026-12-17: failed before writing anything

The build at commit `28fecf6` stopped on the web train split: reordering a table concatenates each
column, and the web text (about 13 GB of UTF-8) is over the 2 GB a pyarrow `string` column holds in one
piece (`offset overflow while concatenating arrays`). A first fix (reorder as `large_string`, then cast
each shard's slice back) failed the same way, because a slice keeps its offsets into the large buffer.

**Fix:** the table is held as `large_string` in one chunk, and each shard's rows are taken out of it
separately, which gives a compact column that casts back to `string`. A full check build with the fix
(uncommitted code, to a scratch folder, deleted afterwards) ran in 88 s and gave the counts expected;
the real build runs after the fix is committed.

## Build 2026-12-17-205704: corpus-v1

Commit `a9f57c6` (clean tree), 88 s. Output `~/data/hubor/corpus/v1/` (5.9 GB, 33 shards), manifest
copied to `corpus/manifests/corpus-v1.json`.

| Split | Source | Documents | Words | Characters | Shards |
|---|---|---|---|---|---|
| train | fineweb2_hq | 3,545,521 | 1,511,766,282 | 10,927,044,633 | 22 |
| train | wikipedia | 394,553 | 179,409,248 | 1,347,195,241 | 3 |
| train | parlamint | 565 | 30,074,930 | 223,896,000 | 1 |
| validation | fineweb2_hq | 3,643 | 1,574,039 | 11,325,252 | 1 |
| validation | wikipedia | 1,984 | 863,178 | 6,468,838 | 1 |
| validation | parlamint | 8 | 394,034 | 2,940,604 | 1 |
| test | fineweb2_hq | 3,560 | 1,335,544 | 9,675,186 | 1 |
| test | wikipedia | 1,988 | 878,577 | 6,555,977 | 1 |
| test | parlamint | 6 | 359,678 | 2,693,640 | 1 |
| fresh | wikipedia | 3,549 | 2,021,692 | 15,406,794 | 1 |

Against the expectations:

- **Train documents and characters: as expected**, 3,940,639 and 12.50B (ParlaMint 26,095 characters
  longer for the added spaces).
- **Words: missed.** 1.72B, not 1.9B. Web text has 7.2 characters per word with its space, not 6.5; the
  6.5 was a guess, not a measurement.
- **ParlaMint: 26,946 spaces added**, 26,095 in train as measured before and 851 in validation and test.
- **Shards and mix: as expected.** 22, 3 and 1 train shards. Weighted characters 13.85B: web 78.9%,
  Wikipedia 19.5%, ParlaMint 1.6%, about 3.0B tokens by estimate.
- **Size and time:** 5.9 GB in 88 s; the estimate was 7 GB in a few minutes.

**Checks after the build:**

- All 33 shard checksums match the manifest.
- None of the 14,738 held-out ids is in train.
- Validation, test and fresh hold exactly the ids of the held-out list.
- No glued sentence end is left in ParlaMint train.
- The first web shard spans all crawl years (2013 to 2024), as a random sample should.

## Conclusion

`corpus-v1` is built and recorded: 12.50B characters and 1.72B words of train, about 2.7B tokens by
estimate (3.0B weighted), with fixed validation, test and fresh sets. Phase 5 (tokenizer) reads it
from `~/data/hubor/corpus/v1/`; its first shards are a random sample of each source. The real token
count comes with the tokenizer.
