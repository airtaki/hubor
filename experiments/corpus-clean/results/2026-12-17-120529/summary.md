# Corpus cleaning 2026-12-17-120529

Tuning run 1: FineWeb2-HQ file 000_00000, the whole Wikipedia dump 2026-12-01, the whole ParlaMint-HU 4.1; boilerplate list as proposed by Claude, not yet reviewed

Settings: {"swear_min_hits": 5, "swear_share": 0.01, "min_chars": 200}. Output: `/Users/taki/data/hubor/work/clean/2026-12-17-120529`.

## fineweb2_hq

| Measure | Documents | Characters |
|---|---|---|
| In | 71,324 | 271,056,738 |
| Out | 71,137 (99.74%) | 270,252,899 (99.70%) |
| Dropped: mojibake | 3 (0.00%) | 29,429 (0.01%) |
| Dropped: replacement_chars | 1 (0.00%) | 2,164 (0.00%) |
| Dropped: short | 179 (0.25%) | 62,154 (0.02%) |
| Dropped: swearing | 4 (0.01%) | 35,284 (0.01%) |
| Boilerplate lines removed | 12,618 lines | 429,329 (0.16%) |

| Count | Value |
|---|---|
| encoding_repaired | 624 |
| wiki_edit_links | 10,430 |
| emails_masked | 228 |
| phones_masked | 117 |
| swear_hits | 1,212 |
| docs_changed | 7,797 |
| old_spelling | 139 |
| news_changed | 5,003 (7.03% of kept) |
| news_critical | 2,516 (3.54% of kept) |
| news_government | 398 (0.56% of kept) |
| news_other | 1,096 (1.54% of kept) |
| news_public | 57 (0.08% of kept) |

## wikipedia

| Measure | Documents | Characters |
|---|---|---|
| In | 402,075 | 1,375,669,537 |
| Out | 402,066 (100.00%) | 1,375,591,152 (99.99%) |
| Dropped: mojibake | 1 (0.00%) | 953 (0.00%) |
| Dropped: swearing | 8 (0.00%) | 35,698 (0.00%) |
| Boilerplate lines removed | 83 lines | 1,188 (0.00%) |

| Count | Value |
|---|---|
| encoding_repaired | 63 |
| wiki_edit_links | 10 |
| emails_masked | 210 |
| phones_masked | 79 |
| swear_hits | 1,732 |
| docs_changed | 319 |
| old_spelling | 7,343 |
| Wikipedia pages read | 577,098 |
| Wikitext characters | 3,774,260,950 |
| skipped_disambiguation | 36,806 (6.38% of pages) |
| skipped_short | 138,217 (23.95% of pages) |

## parlamint

| Measure | Documents | Characters |
|---|---|---|
| In | 579 | 229,503,325 |
| Out | 579 (100.00%) | 229,503,298 (100.00%) |
| Boilerplate lines removed | 0 lines | 0 (0.00%) |

| Count | Value |
|---|---|
| encoding_repaired | 0 |
| wiki_edit_links | 0 |
| emails_masked | 6 |
| phones_masked | 5 |
| swear_hits | 19 |
| docs_changed | 10 |
| old_spelling | 0 |
| speeches | 116,346 |
| foreign_speeches | 0 |
| foreign_chars | 0 |
| note_chars | 4,883,411 |

Timings (s): {"fineweb2_hq": 3.9, "wikipedia": 353.5, "parlamint": 2.9}
