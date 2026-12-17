# Corpus survey 2026-12-17-103247

News sites restored: mandiner.hu, pestisracok.hu, 888.hu back in news-domains.tsv; otherwise as 2026-12-17-100659

Cheap measurements over every document of the downloaded files (Wikipedia: over the sample); spelling, repeated lines and tokens over the sample. Percentages are shares of documents unless the row says otherwise.

## Size

| Measure | fineweb2 | fineweb2_hq | hplt3_bin10 | wikipedia |
|---|---|---|---|---|
| Documents | 2,512,000 | 71,324 | 101,660 | 20,000 |
| Characters | 9,554,213,481 | 271,056,738 | 2,111,651,096 | 58,195,003 |
| Words | 1,280,881,604 | 36,847,232 | 269,324,351 | 7,263,681 |
| Characters per document, median | 1,884 | 1,422 | 10,231 | 1,264 |
| Characters per document, p10–p90 | 585–7,382 | 455–7,580 | 5,517–48,499 | 161–6,637 |
| Tokens per word (provisional BPE) | 1.73 | 1.74 | 1.64 | 2.20 |
| Characters per token | 4.30 | 4.25 | 4.79 | 3.67 |

## Encoding and spelling

| Measure | fineweb2 | fineweb2_hq | hplt3_bin10 | wikipedia |
|---|---|---|---|---|
| Any õ or û | 2.05% | 2.62% | 10.66% | 0.46% |
| More õ, û than ő, ű (broken encoding) | 0.58% | 0.87% | 2.31% | 0.02% |
| Any ô | 0.56% | 0.42% | 4.80% | 1.62% |
| More ô than ő, ű | 0.06% | 0.05% | 0.90% | 0.79% |
| Mojibake (Ã©, Å‘…) | 0.01% | 0.01% | 0.00% | 0.00% |
| Replacement character | 0.06% | 0.01% | 0.77% | 0.01% |
| Not NFC | 0.00% | 0.00% | 0.00% | 0.00% |
| 1%+ of words with cz (old spelling?) | 0.43% | 0.19% | 0.25% | 1.92% |
| Hunspell: accepted word tokens | 91.97% | 91.26% | 95.07% | 80.31% |
| Hunspell: document median | 95.28% | 93.29% | 96.45% | 83.33% |
| Hunspell: document p10 | 84.44% | 82.14% | 90.13% | 57.72% |
| Documents under 80% accepted | 6.07% | 7.38% | 1.01% | 39.92% |
| Characters in low-acceptance lines | 1.95% | 2.66% | 0.16% | 10.79% |
| Characters in repeated lines | 0.37% | 0.39% | 1.32% | 1.84% |
| Lines with boilerplate keywords | 0.85% | 0.26% | 1.10% | 0.03% |

## Swearing and personal data

| Measure | fineweb2 | fineweb2_hq | hplt3_bin10 | wikipedia |
|---|---|---|---|---|
| Strong swearing | 1.70% | 0.75% | 1.75% | 0.48% |
| Slurs | 0.60% | 0.23% | 0.58% | 0.19% |
| Mild swearing | 2.36% | 1.30% | 2.11% | 0.26% |
| Strong swearing per million words | 1,444.2 | 32.1 | 17.5 | 23.1 |
| E-mail address | 3.37% | 0.86% | 3.51% | 0.04% |
| Phone number | 2.08% | 0.13% | 1.90% | 0.07% |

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
| Hunspell: accepted word tokens | 92.04% | 83.62% |
| Hunspell: document median | 95.29% | 93.33% |
| Characters in repeated lines | 0.37% | 0.02% |
| Strong swearing | 1.71% | 0.67% |
| More õ, û than ő, ű | 0.58% | 0.86% |
| News, any alignment | 7.66% | 13.24% |
| Sample documents | 19,841 | 159 |

### fineweb2_hq

| Measure | q1 | q2 | q3 | q4 |
|---|---|---|---|---|
| Documents | 17,831 | 17,831 | 17,831 | 17,831 |
| Characters per document, median | 1,619 | 1,542 | 1,437 | 1,192 |
| Hunspell: accepted word tokens | 91.74% | 91.97% | 91.76% | 89.35% |
| Hunspell: document median | 93.85% | 93.53% | 93.45% | 92.06% |
| Characters in repeated lines | 0.18% | 0.13% | 0.25% | 0.21% |
| Strong swearing | 0.81% | 0.80% | 0.76% | 0.65% |
| More õ, û than ő, ű | 0.81% | 0.85% | 0.67% | 1.17% |
| News, any alignment | 12.01% | 12.79% | 13.56% | 12.52% |
| Sample documents | 5,080 | 4,893 | 4,998 | 5,029 |

### hplt3_bin10

| Measure | IN | MT | NA | IP | OP | none | SP | HI | ID | LY |
|---|---|---|---|---|---|---|---|---|---|---|
| Documents | 34,272 | 18,877 | 15,390 | 11,166 | 8,126 | 7,746 | 4,045 | 1,559 | 467 | 12 |
| Characters per document, median | 25,141 | 6,942 | 8,309 | 10,036 | 11,917 | 10,827 | 11,251 | 7,939 | 9,019 | 38,368 |
| Hunspell: accepted word tokens | 95.34% | 92.42% | 95.03% | 94.58% | 96.14% | 94.93% | 96.95% | 95.18% | 94.65% | 92.38% |
| Hunspell: document median | 96.81% | 93.88% | 96.65% | 96.47% | 97.59% | 96.84% | 98.03% | 97.32% | 96.33% | 94.70% |
| Characters in repeated lines | 1.02% | 0.70% | 0.90% | 2.06% | 0.29% | 0.13% | 0.02% | 0.00% | 0.00% | 0.00% |
| Strong swearing | 1.04% | 2.76% | 1.90% | 1.50% | 2.62% | 2.10% | 0.87% | 1.09% | 3.21% | 0.00% |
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
| wikipedia | 577,098 articles, 3.77B wikitext characters × 0.45 plain-text ratio ≈ 1.69B characters ≈ 0.46B tokens |

