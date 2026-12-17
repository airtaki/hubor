# Corpus build 2026-12-17-205704

corpus-v1: the v1 split in hash order, Wikipedia weight 2, ParlaMint sentence spaces

Commit a9f57c6fe1; 88 s. ParlaMint sentence spaces added: 26,946.

| Split | Source | Documents | Words | Characters | Shards | Bytes |
|---|---|---|---|---|---|---|
| train | fineweb2_hq | 3,545,521 | 1,511,766,282 | 10,927,044,633 | 22 | 5,575,762,240 |
| train | wikipedia | 394,553 | 179,409,248 | 1,347,195,241 | 3 | 679,792,791 |
| train | parlamint | 565 | 30,074,930 | 223,896,000 | 1 | 86,804,782 |
| validation | fineweb2_hq | 3,643 | 1,574,039 | 11,325,252 | 1 | 5,829,349 |
| validation | wikipedia | 1,984 | 863,178 | 6,468,838 | 1 | 3,331,388 |
| validation | parlamint | 8 | 394,034 | 2,940,604 | 1 | 1,136,413 |
| test | fineweb2_hq | 3,560 | 1,335,544 | 9,675,186 | 1 | 5,024,146 |
| test | wikipedia | 1,988 | 878,577 | 6,555,977 | 1 | 3,327,652 |
| test | parlamint | 6 | 359,678 | 2,693,640 | 1 | 1,023,549 |
| fresh | wikipedia | 3,549 | 2,021,692 | 15,406,794 | 1 | 7,090,265 |

Train mix (weight × characters): fineweb2_hq ×1 = 78.9%, wikipedia ×2 = 19.5%, parlamint ×1 = 1.6%; 13,845,331,115 weighted characters.
