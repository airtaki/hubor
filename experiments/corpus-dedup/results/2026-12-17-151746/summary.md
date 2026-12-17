# Deduplication run 2026-12-17-151746

4.5 deduplication v1: boilerplate at 100, keeper by lowest repeated share, 13-word decontamination

Boilerplate at 100 documents or more; paragraphs of at least 100 characters; a web document goes when it loses 50% of its characters or ends under 200; contamination: 13 words in a row shared with sources/dialogues.md, sources/personality.md, sources/phrases.md (11,071 distinct runs).

Plan: 4,192,520 web paragraph copies to remove, 21,103 web documents that are exact copies.

| Source | Documents in | Characters in | Documents out | Characters out | Characters removed |
|---|---|---|---|---|---|
| wikipedia | 402,074 | 1,375,626,850 | 402,074 (100.00%) | 1,375,626,850 | 0.00% |
| parlamint | 579 | 229,503,298 | 579 (100.00%) | 229,503,298 | 0.00% |
| fineweb2_hq | 3,914,171 | 12,496,658,914 | 3,571,043 (91.23%) | 11,046,297,039 | 11.61% |

## FineWeb2-HQ

Paragraphs removed (in all documents, kept or dropped):

| Reason | Characters | Share of the input |
|---|---|---|
| boilerplate | 77,695,342 | 0.62% |
| edited-copy | 11,820,418 | 0.09% |
| copy | 1,150,689,323 | 9.21% |
| repeat | 12,574,049 | 0.10% |

Documents dropped (characters before removal):

| Reason | Documents | Characters |
|---|---|---|
| contamination | 0 (0.00%) | 0 (0.00%) |
| exact-copy | 21,103 (0.54%) | 124,919,161 (1.00%) |
| mostly-removed | 320,841 (8.20%) | 952,069,074 (7.62%) |
| too-short | 1,184 (0.03%) | 404,094 (0.00%) |

News alignment, share of the web characters:

| Alignment | Before | After |
|---|---|---|
| (not news) | 88.09% | 89.80% |
| changed | 4.06% | 3.93% |
| critical | 5.84% | 4.41% |
| government | 0.73% | 0.60% |
| other | 1.20% | 1.18% |
| public | 0.08% | 0.08% |

Timings (s): {"keys": 39.6, "plan": 5.3, "run": 53.5}
