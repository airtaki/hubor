# Corpus cleaning 2026-12-17-130058

Full v1 run: all 75 FineWeb2-HQ files, Wikipedia 2026-12-01, ParlaMint-HU 4.1; rules of run 3, boilerplate list reviewed by the developer

Settings: {"swear_min_hits": 5, "swear_share": 0.01, "min_chars": 200, "web_rules_sources": ["fineweb2_hq"]}. Output: `/Users/taki/data/hubor/work/clean/v1`.

## fineweb2_hq

| Measure | Documents | Characters |
|---|---|---|
| In | 4,527,332 | 19,106,372,547 |
| Out | 4,517,845 (99.79%) | 19,041,640,470 (99.66%) |
| Dropped: mojibake | 68 (0.00%) | 837,336 (0.00%) |
| Dropped: replacement_chars | 401 (0.01%) | 7,190,160 (0.04%) |
| Dropped: short | 8,173 (0.18%) | 2,820,014 (0.01%) |
| Dropped: swearing | 845 (0.02%) | 4,364,517 (0.02%) |
| Boilerplate lines removed | 1,249,285 lines | 47,656,231 (0.25%) |

| Count | Value |
|---|---|
| encoding_repaired | 36,909 |
| wiki_edit_links | 126,463 |
| emails_masked | 16,650 |
| phones_masked | 7,721 |
| swear_hits | 80,693 |
| docs_changed | 479,334 |
| old_spelling | 7,817 |
| news_changed | 277,890 (6.15% of kept) |
| news_critical | 244,571 (5.41% of kept) |
| news_government | 42,479 (0.94% of kept) |
| news_other | 92,704 (2.05% of kept) |
| news_public | 5,103 (0.11% of kept) |

## wikipedia

| Measure | Documents | Characters |
|---|---|---|
| In | 402,075 | 1,375,669,537 |
| Out | 402,074 (100.00%) | 1,375,626,850 (100.00%) |
| Dropped: mojibake | 1 (0.00%) | 953 (0.00%) |
| Boilerplate lines removed | 83 lines | 1,188 (0.00%) |

| Count | Value |
|---|---|
| encoding_repaired | 0 |
| wiki_edit_links | 10 |
| emails_masked | 210 |
| phones_masked | 79 |
| swear_hits | 1,732 |
| docs_changed | 256 |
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

Timings (s): {"fineweb2_hq": 215.6, "wikipedia": 369.3, "parlamint": 2.8}
