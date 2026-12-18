# Tokenizer measurement, run 2026-12-17-211637

Validation split of corpus-v1.

| Vocabulary | Source | Characters per token | Tokens per word |
|---|---|---|---|
| 16,384 | fineweb2_hq | 3.969 | 1.813 |
| 16,384 | wikipedia | 3.587 | 2.089 |
| 16,384 | parlamint | 4.59 | 1.626 |
| 32,768 | fineweb2_hq | 4.374 | 1.645 |
| 32,768 | wikipedia | 3.958 | 1.893 |
| 32,768 | parlamint | 5.016 | 1.488 |
| 65,536 | fineweb2_hq | 4.733 | 1.52 |
| 65,536 | wikipedia | 4.3 | 1.743 |
| 65,536 | parlamint | 5.363 | 1.392 |

| Vocabulary | Single-token words (web) | Vocabulary used in web validation | Train tokens (estimate) |
|---|---|---|---|
| 16,384 | 55.2% | 98.9% | 3,177,453,901 |
| 32,768 | 61.3% | 98.6% | 2,883,190,302 |
| 65,536 | 66.4% | 95.5% | 2,663,742,634 |

Decoding mismatches: 16,384: 0, 32,768: 0, 65,536: 0

## Splits

| Text | 16,384 | 32,768 | 65,536 |
|---|---|---|---|
| házaitokban | `ház·ait·okban` | `ház·ait·okban` | `ház·ait·okban` |
| megértették | `megért·ették` | `megért·ették` | `megértették` |
| legeslegnagyobb | `leg·es·leg·nagyobb` | `leg·esleg·nagyobb` | `leg·esleg·nagyobb` |
| elkészíthetnénk | `elkész·ít·het·nénk` | `elkész·íthet·nénk` | `elkész·íthet·nénk` |
| Magyarországon | `Magyarországon` | `Magyarországon` | `Magyarországon` |
| egészségügyi | `egészségügyi` | `egészségügyi` | `egészségügyi` |
| kormányrendelet | `kormány·rend·elet` | `kormány·rendelet` | `kormányrendelet` |
| országgyűlési | `országgyűlési` | `országgyűlési` | `országgyűlési` |
| tanácskozásokon | `tanács·koz·ásokon` | `tanácskoz·ásokon` | `tanácskoz·ásokon` |
| visszaszolgáltatásáról | `visszasz·olgáltat·ásáról` | `visszasz·olgáltat·ásáról` | `visszasz·olgáltat·ásáról` |
| megszentségteleníthetetlenségeskedéseitekért | `megsz·ent·ség·telen·ít·hetetlen·séges·ked·éseit·ek·ért` | `megsz·ent·ségtelen·íthetetlen·séges·ked·éseit·ekért` | `megszent·ségtelen·íthetetlen·séges·ked·éseit·ekért` |
| könyvben | `könyvben` | `könyvben` | `könyvben` |
| kertben | `kert·ben` | `kertben` | `kertben` |
| házban | `házban` | `házban` | `házban` |
| asztalnál | `asztal·nál` | `asztalnál` | `asztalnál` |
| kéznél | `kéz·nél` | `kéz·nél` | `kéznél` |
| Budapesten | `Budapesten` | `Budapesten` | `Budapesten` |
| BUDAPEST | `B·U·D·AP·ES·T` | `B·UD·AP·ES·T` | `B·UD·AP·EST` |
| Petőfi Sándor | `Petőfi· Sándor` | `Petőfi· Sándor` | `Petőfi· Sándor` |
| őszülő | `ősz·ülő` | `ősz·ülő` | `ősz·ülő` |
| hűtőszekrény | `hűtő·szekrény` | `hűtőszekrény` | `hűtőszekrény` |
| 2026. december 17-én | `·202·6·.· december· ·17·-én` | `·202·6·.· december· ·17·-én` | `·202·6·.· december· ·17·-én` |
| 1 234 567 forint | `·1· ·23·4· ·56·7· forint` | `·1· ·23·4· ·56·7· forint` | `·1· ·234· ·56·7· forint` |
| 3,14 | `·3·,·14` | `·3·,·14` | `·3·,·14` |
| www.parlament.hu | `www·.·par·lam·ent·.hu` | `www·.·par·lam·ent·.hu` | `www·.·parlament·.hu` |
