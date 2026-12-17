# Overlap of held-out sets with train, split 2026-12-17-201208

Distinct 13-word sequences (lower case, `\w+` words) of each held-out document, and how many of them also occur anywhere in train (6575 files). Nothing is removed.

| Split | Source | Documents | With any shared sequence | Half or more shared | Sequences | Shared |
|---|---|---|---|---|---|---|
| validation | fineweb2_hq | 3,643 | 34.75% | 3.54% | 1,543,589 | 8.91% |
| validation | wikipedia | 1,984 | 43.20% | 3.58% | 868,641 | 5.96% |
| validation | parlamint | 8 | 100.00% | 0.00% | 395,544 | 3.04% |
| test | fineweb2_hq | 3,560 | 34.78% | 3.65% | 1,307,990 | 10.10% |
| test | wikipedia | 1,988 | 44.97% | 4.33% | 885,021 | 7.89% |
| test | parlamint | 6 | 100.00% | 0.00% | 358,743 | 3.10% |
| fresh | wikipedia | 3,549 | 23.70% | 0.90% | 2,044,426 | 3.32% |

Documents with the highest shared share (at least 20 sequences):

| Shared | Sequences | Split | Source | Id |
|---|---|---|---|---|
| 97% | 29 | test | wikipedia | `huwiki:Boguszówka` |
| 94% | 227 | test | wikipedia | `huwiki:Wenckheim-kastély (Békéscsaba-Gerla)` |
| 93% | 816 | test | wikipedia | `huwiki:Potočani (Odžak)` |
| 93% | 42 | validation | wikipedia | `huwiki:Ernst Hebak` |
| 92% | 38 | test | wikipedia | `huwiki:Saint-Michel metróállomás` |
| 91% | 199 | fresh | wikipedia | `huwiki:Kodály InterCity` |
| 91% | 215 | test | wikipedia | `huwiki:A Death Note fejezeteinek listája` |
| 91% | 604 | test | wikipedia | `huwiki:Államok vezetőinek listája 1107-ben` |
| 90% | 261 | validation | wikipedia | `huwiki:Ádám teremtése` |
| 90% | 125 | validation | wikipedia | `huwiki:Férfi kormányos nélküli négyes evezés a 2008. évi nyári olimpiai játékokon` |
| 90% | 957 | validation | wikipedia | `huwiki:Államok vezetőinek listája 948-ban` |
| 88% | 109 | validation | fineweb2_hq | `<urn:uuid:1ea4abc3-41bf-4797-bddb-05cc2d25537e>` |
| 88% | 99 | validation | fineweb2_hq | `<urn:uuid:d361d297-c359-4481-991b-34c7da2079a2>` |
| 88% | 276 | test | wikipedia | `huwiki:Államok vezetőinek listája 620-ban` |
| 88% | 1,268 | test | fineweb2_hq | `<urn:uuid:a5095237-4b06-40fe-97e3-5438134d459f>` |
| 87% | 95 | test | wikipedia | `huwiki:Az 1968. évi téli olimpia magyarországi résztvevőinek listája` |
| 87% | 250 | test | wikipedia | `huwiki:14-es busz (Sopron)` |
| 87% | 395 | test | wikipedia | `huwiki:Donje Mokrice` |
| 86% | 307 | validation | wikipedia | `huwiki:Államok vezetőinek listája 718-ban` |
| 86% | 87 | validation | fineweb2_hq | `<urn:uuid:f158c004-eb10-4861-8367-e5159ad770f1>` |
| 86% | 1,511 | fresh | wikipedia | `huwiki:Komari (Lukavac)` |
| 86% | 946 | fresh | wikipedia | `huwiki:Kiseljak (Sapna)` |
| 86% | 112 | test | wikipedia | `huwiki:Női egyéni sprint pálya-kerékpározás az 1992. évi nyári olimpiai játékokon` |
| 85% | 130 | test | wikipedia | `huwiki:Téridő` |
| 85% | 82 | test | fineweb2_hq | `<urn:uuid:ff358215-e4f7-4a5f-a140-5c656fc68e9d>` |
| 85% | 1,274 | fresh | wikipedia | `huwiki:Borice` |
| 85% | 158 | test | fineweb2_hq | `<urn:uuid:e9c56cb9-f1ed-4b84-b235-9f8f727e5126>` |
| 85% | 79 | test | fineweb2_hq | `<urn:uuid:6fc96467-7a46-4ce2-94c4-7b7a4e04afad>` |
| 84% | 96 | validation | fineweb2_hq | `<urn:uuid:9c17dd32-9af7-4dd8-a6a0-1bd30e46d6a4>` |
| 84% | 179 | validation | wikipedia | `huwiki:Magyar Mozgókép Díj a legjobb forgatókönyvírónak` |

Timings (s): {"overlap": 53.6}
