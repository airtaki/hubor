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
