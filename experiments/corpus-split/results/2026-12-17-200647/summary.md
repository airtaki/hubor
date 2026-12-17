# Corpus split 2026-12-17-200647

4.7 split v1, second run: near copies of held-out web documents dropped from train

Fresh set: Wikipedia articles created at or after 2026-08-14T00:00:00Z. Wikipedia documents without a creation time: 0.

| Source | Split | Documents | Characters | Share of the source's characters |
|---|---|---|---|---|
| fineweb2_hq | train | 3,540,937 | 10,924,567,925 | 99.75% |
| fineweb2_hq | validation | 3,643 | 11,325,252 | 0.10% |
| fineweb2_hq | test | 3,560 | 9,675,186 | 0.09% |
| fineweb2_hq | train_copies | 5,019 | 5,896,190 | 0.05% |
| wikipedia | train | 394,539 | 1,347,028,426 | 97.92% |
| wikipedia | validation | 1,984 | 6,468,838 | 0.47% |
| wikipedia | test | 1,988 | 6,555,977 | 0.48% |
| wikipedia | fresh | 3,549 | 15,406,794 | 1.12% |
| wikipedia | train_copies | 14 | 166,815 | 0.01% |
| parlamint | train | 565 | 223,869,905 | 97.55% |
| parlamint | validation | 8 | 2,940,195 | 1.28% |
| parlamint | test | 6 | 2,693,198 | 1.17% |

`train_copies`: train documents dropped because they hold at least 50% of the distinct 13-word sequences of a validation or test web document (7,203 indexed). 379 held-out documents have copies; copies per document: {"1": 297, "2": 50, "3": 15, "4": 3, "5": 2, "6": 3, "7": 1, "10": 1, "12": 2, "20": 1, "21": 1, "23": 1, "55": 1, "4391": 1}.

Held-out documents with the most copies:

| Copies | Split | Id |
|---|---|---|
| 4391 | test | `<urn:uuid:50ccc8e1-b8b9-4e41-9420-b83ea6dee374>` |
| 55 | validation | `<urn:uuid:99b10ca6-141c-4bb9-8814-5af23b382ebe>` |
| 23 | validation | `<urn:uuid:0fadc609-a783-441e-a300-2e7d5ebe7aaf>` |
| 21 | test | `<urn:uuid:7064feab-79ab-4b0c-9fa6-034d3cd78608>` |
| 20 | validation | `<urn:uuid:a81457a0-4126-4bb0-9303-1e1ea2106e0a>` |
| 12 | validation | `<urn:uuid:d361d297-c359-4481-991b-34c7da2079a2>` |
| 12 | test | `<urn:uuid:b4a91b1d-95db-4474-b34a-8cb14ec54870>` |
| 10 | validation | `<urn:uuid:ee24192f-5743-49aa-beff-98250584bd2d>` |
| 7 | validation | `<urn:uuid:e47f9064-f071-45e7-b907-4393f8b661c4>` |
| 6 | validation | `<urn:uuid:0c878c55-47d7-4f21-b7c5-c41f1a5e1636>` |
| 6 | validation | `<urn:uuid:714b3bc8-4e52-4e03-8a59-b095e8f2e8fe>` |
| 6 | validation | `<urn:uuid:f158c004-eb10-4861-8367-e5159ad770f1>` |
| 5 | validation | `<urn:uuid:9b97b913-0e3e-4c4d-9c73-ec774e98c39e>` |
| 5 | test | `<urn:uuid:a1f15bd4-08fc-4342-8d31-4b9fdc3793ce>` |
| 4 | test | `<urn:uuid:c8938196-311e-49d0-a9f6-63358b0bd454>` |

Timings (s): {"pass1": 2.2, "pass2": 60.1}
