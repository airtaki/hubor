# Corpus split 2026-12-17-200914

4.7 split v1, third run: copy rule without boilerplate sequences, web train only

Fresh set: Wikipedia articles created at or after 2026-08-14T00:00:00Z. Wikipedia documents without a creation time: 0.

| Source | Split | Documents | Characters | Share of the source's characters |
|---|---|---|---|---|
| fineweb2_hq | train | 3,545,378 | 10,926,742,896 | 99.77% |
| fineweb2_hq | validation | 3,643 | 11,325,252 | 0.10% |
| fineweb2_hq | test | 3,560 | 9,675,186 | 0.09% |
| fineweb2_hq | train_copies | 578 | 3,721,219 | 0.03% |
| wikipedia | train | 394,553 | 1,347,195,241 | 97.93% |
| wikipedia | validation | 1,984 | 6,468,838 | 0.47% |
| wikipedia | test | 1,988 | 6,555,977 | 0.48% |
| wikipedia | fresh | 3,549 | 15,406,794 | 1.12% |
| parlamint | train | 565 | 223,869,905 | 97.55% |
| parlamint | validation | 8 | 2,940,195 | 1.28% |
| parlamint | test | 6 | 2,693,198 | 1.17% |

`train_copies`: web train documents dropped because they hold at least 50% of the distinct 13-word sequences of a validation or test web document. Sequences in 100 or more train documents do not count (4,644 of 2,848,228); 7,198 held-out documents indexed, 5 with fewer than 20 remaining sequences left out. 362 held-out documents have copies; copies per document: {"1": 287, "2": 48, "3": 14, "4": 3, "5": 2, "6": 2, "7": 1, "10": 1, "12": 2, "23": 1, "55": 1}.

Held-out documents with the most copies:

| Copies | Split | Id |
|---|---|---|
| 55 | validation | `<urn:uuid:99b10ca6-141c-4bb9-8814-5af23b382ebe>` |
| 23 | validation | `<urn:uuid:0fadc609-a783-441e-a300-2e7d5ebe7aaf>` |
| 12 | validation | `<urn:uuid:d361d297-c359-4481-991b-34c7da2079a2>` |
| 12 | test | `<urn:uuid:b4a91b1d-95db-4474-b34a-8cb14ec54870>` |
| 10 | validation | `<urn:uuid:ee24192f-5743-49aa-beff-98250584bd2d>` |
| 7 | validation | `<urn:uuid:e47f9064-f071-45e7-b907-4393f8b661c4>` |
| 6 | validation | `<urn:uuid:714b3bc8-4e52-4e03-8a59-b095e8f2e8fe>` |
| 6 | validation | `<urn:uuid:f158c004-eb10-4861-8367-e5159ad770f1>` |
| 5 | validation | `<urn:uuid:9b97b913-0e3e-4c4d-9c73-ec774e98c39e>` |
| 5 | test | `<urn:uuid:a1f15bd4-08fc-4342-8d31-4b9fdc3793ce>` |
| 4 | test | `<urn:uuid:c8938196-311e-49d0-a9f6-63358b0bd454>` |
| 4 | test | `<urn:uuid:1c029a0b-32ee-43f9-9645-cecf7c3e29fd>` |
| 4 | test | `<urn:uuid:59588acd-3b92-4a39-ac29-cfd94b92ebf6>` |
| 3 | validation | `<urn:uuid:05fdb37c-cc6e-48fc-918c-8eb812e898b3>` |
| 3 | validation | `<urn:uuid:c2b84086-507b-4581-b6e8-72dd3e75c84e>` |

Timings (s): {"pass1": 2.1, "pass2": 47.9, "pass3": 52.1}
