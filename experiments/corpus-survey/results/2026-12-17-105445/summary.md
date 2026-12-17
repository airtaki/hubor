# Corpus survey 2026-12-17-105445

Fixed measures: swearing patterns with explicit endings, Hunspell on lower-case words without hyphenated suffixes and with abbreviations, Wikipedia tables dropped; otherwise as 2026-12-17-103247

Cheap measurements over every document of the downloaded files (Wikipedia: over the sample); spelling, repeated lines and tokens over the sample. Percentages are shares of documents unless the row says otherwise.

## Size

| Measure | fineweb2 | fineweb2_hq | hplt3_bin10 | wikipedia |
|---|---|---|---|---|
| Documents | 2,512,000 | 71,324 | 101,660 | 20,000 |
| Characters | 9,554,213,481 | 271,056,738 | 2,111,651,096 | 50,831,456 |
| Words | 1,280,881,604 | 36,847,232 | 269,324,351 | 6,517,435 |
| Characters per document, median | 1,884 | 1,422 | 10,231 | 1,057 |
| Characters per document, p10–p90 | 585–7,382 | 455–7,580 | 5,517–48,499 | 160–5,765 |
| Tokens per word (provisional BPE) | 1.73 | 1.74 | 1.64 | 2.02 |
| Characters per token | 4.31 | 4.25 | 4.79 | 3.86 |

## Encoding and spelling

Hunspell judges lower-case words; capitalised words (mostly names) and suffixes hyphenated to a number or abbreviation (1990-ben) are left out, and abbreviations count with their period. The first runs counted every word; that measure stays as its own row.

| Measure | fineweb2 | fineweb2_hq | hplt3_bin10 | wikipedia |
|---|---|---|---|---|
| Any õ or û | 2.05% | 2.62% | 10.66% | 0.40% |
| More õ, û than ő, ű (broken encoding) | 0.58% | 0.87% | 2.31% | 0.02% |
| Any ô | 0.56% | 0.42% | 4.80% | 1.42% |
| More ô than ő, ű | 0.06% | 0.05% | 0.90% | 0.80% |
| Mojibake (Ã©, Å‘…) | 0.01% | 0.01% | 0.00% | 0.00% |
| Replacement character | 0.06% | 0.01% | 0.77% | 0.00% |
| Not NFC | 0.00% | 0.00% | 0.00% | 0.00% |
| 1%+ of words with cz (old spelling?) | 0.43% | 0.19% | 0.25% | 1.65% |
| Hunspell: accepted word tokens | 95.11% | 96.18% | 97.24% | 95.73% |
| Hunspell: accepted, all words (first measure) | 91.97% | 91.26% | 95.07% | 84.03% |
| Hunspell: document median | 98.79% | 99.00% | 98.69% | 98.66% |
| Hunspell: document p10 | 92.84% | 94.44% | 93.06% | 87.05% |
| Documents under 80% accepted | 3.26% | 1.90% | 0.80% | 5.55% |
| Characters in low-acceptance lines | 1.67% | 2.37% | 0.14% | 1.40% |
| Characters in repeated lines | 0.37% | 0.39% | 1.32% | 2.06% |
| Lines with boilerplate keywords | 0.85% | 0.26% | 1.10% | 0.03% |

## Swearing and personal data

| Measure | fineweb2 | fineweb2_hq | hplt3_bin10 | wikipedia |
|---|---|---|---|---|
| Strong swearing | 1.39% | 0.44% | 1.00% | 0.07% |
| Slurs | 0.56% | 0.19% | 0.45% | 0.12% |
| Mild swearing | 2.25% | 1.25% | 1.98% | 0.15% |
| Strong swearing per million words | 1,366.4 | 22.3 | 12.2 | 2.6 |
| E-mail address | 3.37% | 0.86% | 3.51% | 0.04% |
| Phone number | 2.08% | 0.13% | 1.90% | 0.01% |

## News sites

| Alignment | fineweb2 | fineweb2_hq | hplt3_bin10 | wikipedia |
|---|---|---|---|---|
| government | 0.63% of docs, 0.48% of chars | 0.56% of docs, 0.33% of chars | 0.37% of docs, 0.16% of chars | – of docs, – of chars |
| critical | 2.30% of docs, 1.89% of chars | 3.53% of docs, 3.58% of chars | 0.92% of docs, 0.41% of chars | – of docs, – of chars |
| changed | 2.69% of docs, 1.71% of chars | 7.02% of docs, 3.21% of chars | 0.62% of docs, 0.26% of chars | – of docs, – of chars |
| public | 0.09% of docs, 0.04% of chars | 0.08% of docs, 0.04% of chars | 0.01% of docs, 0.00% of chars | – of docs, – of chars |
| other | 2.00% of docs, 1.08% of chars | 1.54% of docs, 0.72% of chars | 0.53% of docs, 0.20% of chars | – of docs, – of chars |

Top hosts in fineweb2: index.hu 40,923 (changed), 24.hu 24,135 (critical), hu.wikipedia.org 13,331, hu.euronews.com 12,781, docplayer.hu 12,411, origo.hu 12,197 (changed), nemzeti.net 11,029, velvet.hu 9,885, femina.hu 9,865, cimkezes.origo.hu 7,685 (changed), boon.hu 6,641 (other), slideplayer.hu 6,629, napi.hu 6,246 (other), blikk.hu 5,977 (other), totalcar.hu 5,831, 444.hu 5,758 (critical), haon.hu 5,592 (other), hazipatika.com 5,590, hvg.hu 5,583 (critical), bumm.sk 5,460, rangado.24.hu 5,193 (critical), divany.hu 4,604, nol.hu 4,531, nemzetisport.hu 4,494, vezess.hu 4,483

Top hosts in fineweb2_hq: index.hu 3,614 (changed), hu.wikipedia.org 2,663, hu.euronews.com 2,056, 24.hu 978 (critical), origo.hu 835 (changed), velvet.hu 566, nemzeti.net 501, bumm.sk 490, hvg.hu 489 (critical), hu.motorsport.com 352, 444.hu 345 (critical), orientalista.hu 305, hazipatika.com 277, hu.m.wikipedia.org 272, vs.hu 271, inforadio.hu 247, tudosnaptar.kfki.hu 243, slideplayer.hu 237, napi.hu 233 (other), cimkezes.origo.hu 229 (changed), hu.urbandictionary.com 226, hatharom.com 223, mult-kor.hu 220, nemzetisport.hu 217, kulturpart.hu 214

Top hosts in hplt3_bin10: docplayer.hu 22,339, doksi.net 764, affirmations-media.com 506, clubsforyou.net 475, lexikon.uni-nke.hu 385, magyarnarancs.hu 354, satorosunnep.info 331, bloginet.stream 316, nepszava.hu 272 (critical), amiotthonunk.hu 262, umeyopy.projecthopeinaction.org 257, slideplayer.hu 255, origo.hu 233 (changed), jogaszvilag.hu 232, beszelo.c3.hu 228, liverhope-h2020.eu 197, hirek.prim.hu 195, epa.oszk.hu 194, penzcentrum.hu 191, gondola.hu 189, 24.hu 186 (critical), balk.hu 173, portfolio.hu 168 (other), mek.niif.hu 166, demokrata.hu 166

## Groups

### fineweb2

| Measure | rest | in_hq_shard |
|---|---|---|
| Documents | 2,489,658 | 22,342 |
| Characters per document, median | 1,889 | 1,410 |
| Hunspell: accepted word tokens | 95.14% | 91.16% |
| Hunspell: document median | 98.79% | 98.84% |
| Characters in repeated lines | 0.37% | 0.02% |
| Strong swearing | 1.40% | 0.39% |
| More õ, û than ő, ű | 0.58% | 0.86% |
| News, any alignment | 7.66% | 13.24% |
| Sample documents | 19,841 | 159 |

### fineweb2_hq

| Measure | q1 | q2 | q3 | q4 |
|---|---|---|---|---|
| Documents | 17,831 | 17,831 | 17,831 | 17,831 |
| Characters per document, median | 1,619 | 1,542 | 1,437 | 1,192 |
| Hunspell: accepted word tokens | 96.22% | 96.47% | 96.48% | 95.46% |
| Hunspell: document median | 99.01% | 98.94% | 99.00% | 99.07% |
| Characters in repeated lines | 0.18% | 0.13% | 0.25% | 0.21% |
| Strong swearing | 0.45% | 0.48% | 0.40% | 0.43% |
| More õ, û than ő, ű | 0.81% | 0.85% | 0.67% | 1.17% |
| News, any alignment | 12.01% | 12.79% | 13.56% | 12.52% |
| Sample documents | 5,080 | 4,893 | 4,998 | 5,029 |

### hplt3_bin10

| Measure | IN | MT | NA | IP | OP | none | SP | HI | ID | LY |
|---|---|---|---|---|---|---|---|---|---|---|
| Documents | 34,272 | 18,877 | 15,390 | 11,166 | 8,126 | 7,746 | 4,045 | 1,559 | 467 | 12 |
| Characters per document, median | 25,141 | 6,942 | 8,309 | 10,036 | 11,917 | 10,827 | 11,251 | 7,939 | 9,019 | 38,368 |
| Hunspell: accepted word tokens | 97.34% | 94.63% | 97.80% | 97.26% | 98.07% | 97.07% | 98.66% | 97.62% | 96.27% | 95.13% |
| Hunspell: document median | 98.78% | 95.94% | 99.27% | 98.64% | 99.23% | 98.81% | 99.51% | 98.82% | 97.75% | 98.65% |
| Characters in repeated lines | 1.02% | 0.70% | 0.90% | 2.06% | 0.29% | 0.13% | 0.02% | 0.00% | 0.00% | 0.00% |
| Strong swearing | 0.30% | 2.53% | 0.94% | 0.39% | 1.66% | 1.14% | 0.35% | 0.19% | 2.78% | 0.00% |
| More õ, û than ő, ű | 3.27% | 0.05% | 2.40% | 2.80% | 2.13% | 3.91% | 0.91% | 1.28% | 0.86% | 25.00% |
| News, any alignment | 0.19% | – | 10.23% | 0.43% | 3.68% | 2.49% | 7.66% | 0.38% | – | – |
| Sample documents | 6,659 | 3,787 | 3,051 | 2,136 | 1,625 | 1,537 | 834 | 281 | 88 | 2 |

## Duplicate clusters

| Measure | fineweb2 | fineweb2_hq | hplt3_bin10 | wikipedia |
|---|---|---|---|---|
| Cluster size 1 | 12.90% | 10.82% | 36.59% | – |
| Median | 6 | 8 | 2 | – |
| p90 | 27 | 42 | 8 | – |
| Max | 3,225,899 | 176,501 | 10,083 | – |

## Most repeated lines in the sample

- **fineweb2:** “leírás és paraméterek” (103); “hozzávalók:” (93); “tovább a cikkre »” (88); “tartalomjegyzék” (70); “email@example.com” (55); “vélemények” (55); “alultápláltságot jelent. mindenképp fordulj orvoshoz, hogy feltárd az okokat!” (54); “forrás: mti” (53); “elkészítés:” (51); “fokozottan vagy kitéve az infarktusnak és más betegségeknek. csökkentened kell a” (50)
- **fineweb2_hq:** “tartalomjegyzék” (268); “tovább a cikkre »” (156); “hozzávalók:” (141); “elkészítés:” (119); “források[szerkesztés]” (101); “források[szerkesztés | forrásszöveg szerkesztése]” (78); “szeretne azonnal értesülni a legfontosabb hírekről?” (72); “|web dokumentumok|” (70); “forrás: mti” (70); “jegyzetek[szerkesztés]” (67)
- **hplt3_bin10:** “tartalmi kivonat” (126); “tartalomjegyzék” (89); “hozzászólások” (81); “további a témáról.” (80); “0 thoughts on “ - ”” (76); “lehet, hogy érdekel.” (76); “dobbantó program tematikus füzetek gaskó krisztina gönczöl enikő horváth h. atti” (74); “fontos információk.” (65); “olvassa el is.” (65); “a kormány ifjúságpolitikai keretprogramja 2012 a kormány ifjúságpolitikai keretp” (64)
- **wikipedia:** “további információk” (8628); “kapcsolódó szócikkek” (2568); “a település népességének változása:” (1533); “pályafutása” (1241); “külső hivatkozások” (990); “életpályája” (655); “sikerei, díjai” (630); “a település népessége az elmúlt években az alábbi módon változott:” (628); “megjelenése” (579); “előfordulása” (477)

## Extrapolation

| Source | Estimate |
|---|---|
| fineweb2 | 30.9B words (FineWeb's word count) × 1.73 ≈ 53.6B tokens |
| fineweb2_hq | 2.34B words ≈ 4.1B tokens |
| hplt3 (all bins) | 296B characters / 4.79 ≈ 62B tokens if all bins tokenize like bin 10 |
| hplt3 bin 10 (this file) | 2.11B characters ≈ 0.44B tokens |
| wikipedia | 577,098 articles, 3.77B wikitext characters × 0.39 plain-text ratio ≈ 1.48B characters ≈ 0.38B tokens |

