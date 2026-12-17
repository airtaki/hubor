# Corpus sources

Phase 4 of `PLAN.md`. Every source the pretraining corpus draws on: where it comes from, the exact
revision, its licence, and every file downloaded, with its size and checksum. A source is added here
before any of its text is used.

The data itself is not in the repo. It lives under `~/data/hubor/`:

- `raw/`: files exactly as downloaded, never changed;
- `work/`: intermediate results of the pipeline;
- `corpus/`: finished corpus versions.

## Licence of web text

The web corpora below are licensed as collections (ODC-By, CC0). The text in them belongs to its
authors. Using it rests on the EU text and data mining exception (DSM Directive Article 4, Hungarian
Copyright Act 35/A §), which allows mining unless the rights holder opted out in a machine-readable
way; Common Crawl honours `robots.txt`. **Decided 2026-12-17** (`sources/notes.md`): `corpus-v1` is
used for this private learning project on that basis; later opt-outs (in terms of use, for example)
were not checked. Weights trained on the web text are not published for now; publishing them would
need a new decision on the web part.

Attribution: ODC-By, CC BY and CC BY-SA require naming the source. This file is that record; a
published model card would have to repeat it.

## Downloaded

All files downloaded on 2026-12-17. Every checksum below was compared with the one the source
publishes, and all match.

### FineWeb-2, Hungarian

- **What:** web text from 96 Common Crawl snapshots (summer 2013 to April 2024), language identified
  with GlotLID, filtered with per-language thresholds, deduplicated globally per language (MinHash).
  Each document keeps `minhash_cluster_size`, the size of its duplicate cluster.
- **Hungarian part:** 30,919,839,164 words, 49,935,986 documents, 199.69 GB of UTF-8 text, 91.73 GB on
  disk (dataset card). The test split has 34,779 documents.
- **URL:** <https://huggingface.co/datasets/HuggingFaceFW/fineweb-2>, subset `hun_Latn`
- **Revision:** `af9c13333eb981300149d5ca60a8e9d659b276b9` (last modified 2025-10-27)
- **Licence:** ODC-By 1.0, plus the Common Crawl terms of use
- **Files:**

  | File under `raw/fineweb-2/` | Bytes | SHA-256 |
  |---|---|---|
  | `data/hun_Latn/train/000_00000.parquet` | 4,841,451,108 | `f124e7b39990d97455c3a6d25a9a93748ab599f2895003b20add1b65d1f08e8c` |
  | `data/hun_Latn/test/000_00000.parquet` | 69,992,198 | `1ce674bbeb341070eb1214bb31c72ddaab7602f915bcf7c224d535c123cdfa81` |

- **Command:** `hf download` takes file names as positional arguments; with them, `--include` is
  ignored.

  ```bash
  hf download HuggingFaceFW/fineweb-2 data/hun_Latn/train/000_00000.parquet data/hun_Latn/test/000_00000.parquet --repo-type dataset --revision af9c13333eb981300149d5ca60a8e9d659b276b9 --local-dir ~/data/hubor/raw/fineweb-2
  ```

### FineWeb2-HQ, Hungarian

- **What:** the top 10% of FineWeb-2 documents per language, ranked by a classifier on XLM-RoBERTa
  embeddings that favours structured, knowledge-rich text (Messmer et al., 2025,
  [arXiv:2502.10361](https://arxiv.org/abs/2502.10361)). Adds `quality_score` and, per 512-token chunk,
  the 768-dimensional `embeddings`, which make up most of the file size. Only the scores are used, to
  select text; no model output becomes training data.
- **Hungarian part:** 4,527,332 documents, 83.8 GB on disk with the embeddings.
- **URL:** <https://huggingface.co/datasets/epfml/FineWeb2-HQ>, subset `hun_Latn`
- **Revision:** `c0c06e94fd3a44ae9e802b2b0fc533817601eb5e` (last modified 2025-02-19)
- **Licence:** ODC-By 1.0, as FineWeb-2
- **Files:** all 75 files of `hun_Latn/` (`000_00000.parquet` to `000_00074.parquet`), 83,793,490,300
  bytes, downloaded 2026-12-17. Their SHA-256 sums are in `checksums/fineweb2-hq.sha256` and all match
  the `lfs.oid` values of the Hugging Face tree API at the pinned revision. The first file,
  `000_00000.parquet` (1,206,343,541 bytes), was downloaded earlier for the survey.
- **Check:** `cd ~/data/hubor/raw/fineweb2-hq && shasum -a 256 -c ~/dev/hubor/corpus/checksums/fineweb2-hq.sha256`
- **Command:**

  ```bash
  hf download epfml/FineWeb2-HQ --repo-type dataset --revision c0c06e94fd3a44ae9e802b2b0fc533817601eb5e --include "hun_Latn/*" --local-dir ~/data/hubor/raw/fineweb2-hq
  ```

### HPLT 3.0, Hungarian

- **What:** web text from Common Crawl and the Internet Archive, deduplicated globally per language.
  Documents are sorted into bins by the Web Docs Scorer (WDS), a language-independent quality
  estimate; bin 10 is the best. Each document carries `doc_scores` and `web-register` label
  probabilities (for example news, opinion, how-to, machine translation).
- **Hungarian part:** 75,122,917 documents, 102,308,734,166 tokens (Gemma 3 tokenizer),
  295,708,473,656 characters, 9 files, 135.3 GB compressed (`manifest.json`).
- **URL:** <https://hplt-project.org/datasets/v3.0>; files listed in
  <https://data.hplt-project.org/three/sorted/hun_Latn.map>
- **Revision:** HPLT 3.0, `sorted` release; checksums in
  <https://data.hplt-project.org/three/sorted/hun_Latn.md5>
- **Licence:** CC0 for the packaging; the project states it does not own the text. Takedown requests go
  to the HPLT project.
- **Files:**

  | File under `raw/hplt3/` | Remote file | Bytes | MD5 |
  |---|---|---|---|
  | `hun_Latn-10_1.jsonl.zst` | `hun_Latn/10_1.jsonl.zst` (WDS bin 10) | 730,648,583 | `8813708b13b4b5dcdc31637ed540e568` |

- **Command:**

  ```bash
  curl -L -o ~/data/hubor/raw/hplt3/hun_Latn-10_1.jsonl.zst https://data.hplt-project.org/three/sorted/hun_Latn/10_1.jsonl.zst
  ```

### Hungarian Wikipedia

- **What:** the articles dump (current revisions of the main namespace, wikitext in XML).
- **Dump:** 2026-12-01. The file was downloaded through the `latest` link; its MD5 matches
  `huwiki-20261201-pages-articles.xml.bz2` in that dump's `md5sums.txt`.
- **URL:** <https://dumps.wikimedia.org/huwiki/20261201/>
- **Licence:** CC BY-SA 4.0 (text), with attribution to the Wikipedia contributors
- **Files:**

  | File under `raw/wikipedia/` | Bytes | MD5 | SHA-1 |
  |---|---|---|---|
  | `huwiki-latest-pages-articles.xml.bz2` | 1,263,635,840 | `238ce16a40463afa6006388a34bb2c7c` | `02d7642bdcfb1c7030d590e784b9892ed8d5edd0` |

- **Command** (the dated link, which gives the same file):

  ```bash
  curl -L -o ~/data/hubor/raw/wikipedia/huwiki-20261201-pages-articles.xml.bz2 https://dumps.wikimedia.org/huwiki/20261201/huwiki-20261201-pages-articles.xml.bz2
  ```

### ParlaMint-HU

- **What:** the minutes of the Hungarian National Assembly, from the official transcripts on
  parlament.hu, in the ParlaMint format: TEI XML and plain text, one file per sitting day, one speech
  per line with a metadata table (date, speaker, role, party, language). The plain-text files are used.
  Transcribers' notes are in double brackets (`[[A teremben lévők felállnak…]]`). The corpus README
  names 213 speeches in other languages (German, Slovak, Serbian and others, by advocates of the
  nationalities), marked in the metadata's `Lang` column.
- **Hungarian part:** 579 sitting days in `ParlaMint-HU.txt/2014` to `2023`; the README (written for an
  earlier release) gives 104,115 speeches and 27.5M words for 2014 to 2022.
- **URL:** <https://www.clarin.si/repository/xmlui/handle/11356/1912> (ParlaMint 4.1, issued
  2024-06-03)
- **Licence:** CC BY 4.0
- **Files:**

  | File under `raw/parlamint/` | Bytes | MD5 |
  |---|---|---|
  | `ParlaMint-HU.tgz` | 177,940,447 | `fd2508739a9da655b600399854773e01` (matches the repository page) |

  Unpacked into `raw/parlamint/extracted/` (2,372 entries, no links or paths outside it).
- **Command:**

  ```bash
  curl -L -o ~/data/hubor/raw/parlamint/ParlaMint-HU.tgz "https://www.clarin.si/repository/xmlui/bitstream/handle/11356/1912/ParlaMint-HU.tgz?sequence=17&isAllowed=y"
  ```

## Candidates, not downloaded yet

Sizes and licences here come from earlier research and are checked again before download.

| Source | Hungarian part | Licence | Status |
|---|---|---|---|
| [FinePDFs](https://huggingface.co/datasets/HuggingFaceFW/finepdfs) `hun_Latn` | 3,145,494 documents, 37.48B tokens, 35.28 GB | ODC-By 1.0 | for v2; only documents from the Docling branch (`processor` field), since the RolmOCR branch is the output of a vision language model |
| [HunSum-1](https://huggingface.co/datasets/SZTAKI-HLT/HunSum-1) | 1.14M news articles | CC BY-NC-SA | left out of v1 for political balance |
| [Webcorpus 2.0](https://hlt.bme.hu/en/resources/webcorpus2) | about 9B words | Common Crawl terms (web part) | not planned: built from Common Crawl around 2019, mostly overlaps FineWeb-2 and HPLT |
