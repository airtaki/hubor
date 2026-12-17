# Deduplication measurement 2026-12-17-150116

4.5 measurement: selected HQ v1, Wikipedia and ParlaMint from clean v1

Paragraphs of at least 100 characters; a paragraph's count is the number of documents holding it.

| Source | Documents | Characters | Paragraphs counted | Their characters | Repeats inside a document |
|---|---|---|---|---|---|
| wikipedia | 402,074 | 1,375,626,850 | 3,146,408 | 1,163,189,917 | 302,548 |
| parlamint | 579 | 229,503,298 | 99,740 | 228,275,062 | 52,909 |
| fineweb2_hq | 3,924,389 | 12,526,849,284 | 34,246,693 | 11,304,776,864 | 17,706,400 |

Distinct paragraphs: 33,227,134; in more than one document: 2,047,191.

## Repeated paragraphs by number of documents

| Documents | Paragraphs | Web characters in them | Web copies beyond one (or all, if an edited source has it) |
|---|---|---|---|
| 2 | 1,401,453 | 829,230,231 (6.62%) | 419,187,796 (3.35%) |
| 3-4 | 444,277 | 419,566,723 (3.35%) | 292,438,343 (2.33%) |
| 5-9 | 156,595 | 293,930,894 (2.35%) | 247,169,572 (1.97%) |
| 10-19 | 34,519 | 132,018,612 (1.05%) | 121,320,293 (0.97%) |
| 20-49 | 7,768 | 57,828,569 (0.46%) | 55,804,206 (0.45%) |
| 50-99 | 1,518 | 26,947,312 (0.22%) | 26,563,861 (0.21%) |
| 100+ | 1,061 | 80,177,490 (0.64%) | 79,901,729 (0.64%) |

## Web characters removed, by boilerplate threshold

At or above the threshold a paragraph is removed from every web document; below it one copy stays (none on the web when Wikipedia or ParlaMint has it). Before the rule that drops documents losing half their text.

| Threshold | Characters | Share of web |
|---|---|---|
| 5 | 1,302,529,016 | 10.40% |
| 10 | 1,255,767,694 | 10.02% |
| 20 | 1,245,069,375 | 9.94% |
| 50 | 1,243,045,012 | 9.92% |
| 100 | 1,242,661,561 | 9.92% |

## Across sources and whole documents

- Paragraphs shared by Wikipedia and the web: 29,023, 11,821,880 web characters (0.09%).
- Paragraphs shared by ParlaMint and the web: 0, 0 web characters (0.00%).
- Exact duplicate documents beyond the first: web 21,079 (124,902,684 characters), Wikipedia 1, ParlaMint 0; web documents equal to a Wikipedia or ParlaMint document: 24.

Timings (s): {"keys": 38.9, "aggregate": 4.1, "examples": 20.9}
