# Corpus split 2026-12-17-201208

4.7 split v1, fourth run: copy rule without boilerplate and site-template sequences

Fresh set: Wikipedia articles created at or after 2026-08-14T00:00:00Z. Wikipedia documents without a creation time: 0.

| Source | Split | Documents | Characters | Share of the source's characters |
|---|---|---|---|---|
| fineweb2_hq | train | 3,545,521 | 10,927,044,633 | 99.78% |
| fineweb2_hq | validation | 3,643 | 11,325,252 | 0.10% |
| fineweb2_hq | test | 3,560 | 9,675,186 | 0.09% |
| fineweb2_hq | train_copies | 435 | 3,419,482 | 0.03% |
| wikipedia | train | 394,553 | 1,347,195,241 | 97.93% |
| wikipedia | validation | 1,984 | 6,468,838 | 0.47% |
| wikipedia | test | 1,988 | 6,555,977 | 0.48% |
| wikipedia | fresh | 3,549 | 15,406,794 | 1.12% |
| parlamint | train | 565 | 223,869,905 | 97.55% |
| parlamint | validation | 8 | 2,940,195 | 1.28% |
| parlamint | test | 6 | 2,693,198 | 1.17% |

`train_copies`: web train documents dropped because they hold at least 50% of the distinct 13-word sequences of a validation or test web document. Sequences in 100 or more train documents (4,644 of 2,848,228), or in 3 or more other train pages of the held-out page's own site (22,144 sequence-site pairs), do not count; 7,189 held-out documents indexed, 14 with fewer than 20 remaining sequences left out. 349 held-out documents have copies; copies per document: {"1": 288, "2": 46, "3": 12, "4": 1, "5": 1, "10": 1}.

Held-out documents with the most copies:

| Copies | Split | Id |
|---|---|---|
| 10 | validation | `<urn:uuid:ee24192f-5743-49aa-beff-98250584bd2d>` |
| 5 | test | `<urn:uuid:a1f15bd4-08fc-4342-8d31-4b9fdc3793ce>` |
| 4 | test | `<urn:uuid:59588acd-3b92-4a39-ac29-cfd94b92ebf6>` |
| 3 | validation | `<urn:uuid:05fdb37c-cc6e-48fc-918c-8eb812e898b3>` |
| 3 | validation | `<urn:uuid:c2b84086-507b-4581-b6e8-72dd3e75c84e>` |
| 3 | validation | `<urn:uuid:d248562b-1208-45bd-ac8f-f586b14f416a>` |
| 3 | validation | `<urn:uuid:6c1a2d08-7daa-4989-ac3a-aacdbbe5a3a0>` |
| 3 | validation | `<urn:uuid:5cca96a4-b58c-4c0e-9e9c-cd8f85b3f9e8>` |
| 3 | validation | `<urn:uuid:270f1dd5-5a50-4daa-8d9c-7cb38a84b413>` |
| 3 | validation | `<urn:uuid:38493b1e-0460-4f3d-b879-611bb4aeaf42>` |
| 3 | validation | `<urn:uuid:69cb8812-2ae0-4417-a8ec-8443333a6bc0>` |
| 3 | test | `<urn:uuid:2137b2d7-a642-486f-8008-b17d627517e9>` |
| 3 | test | `<urn:uuid:88107d8b-f898-493a-8c23-6fea510fdd49>` |
| 3 | test | `<urn:uuid:25b0c67b-fa4b-4e02-b1a9-eb64a7117237>` |
| 3 | test | `<urn:uuid:6b77d51c-8a8f-4f83-9bd6-b6bdfaf15d42>` |

Timings (s): {"pass1": 2.1, "pass2": 55.9, "pass3": 51.0}
