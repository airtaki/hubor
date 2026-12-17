# Overlap of held-out sets with train, split 2026-12-17-195858

Distinct 13-word sequences (lower case, `\w+` words) of each held-out document, and how many of them also occur anywhere in train (6575 files). Nothing is removed.

| Split | Source | Documents | With any shared sequence | Half or more shared | Sequences | Shared |
|---|---|---|---|---|---|---|
| validation | fineweb2_hq | 3,643 | 36.87% | 7.60% | 1,543,589 | 10.73% |
| validation | wikipedia | 1,984 | 43.20% | 3.58% | 868,641 | 5.96% |
| validation | parlamint | 8 | 100.00% | 0.00% | 395,544 | 3.04% |
| test | fineweb2_hq | 3,560 | 36.46% | 7.64% | 1,307,990 | 12.33% |
| test | wikipedia | 1,988 | 44.97% | 4.33% | 885,021 | 7.89% |
| test | parlamint | 6 | 100.00% | 0.00% | 358,743 | 3.10% |
| fresh | wikipedia | 3,549 | 23.70% | 0.90% | 2,044,426 | 3.32% |

Documents with the highest shared share (at least 20 sequences):

| Shared | Sequences | Split | Source | Id |
|---|---|---|---|---|
| 100% | 457 | validation | fineweb2_hq | `<urn:uuid:e47f9064-f071-45e7-b907-4393f8b661c4>` |
| 100% | 147 | validation | fineweb2_hq | `<urn:uuid:4380ea78-0a26-43b1-9461-1e2a58f492db>` |
| 100% | 144 | validation | fineweb2_hq | `<urn:uuid:6fed8f83-6b9f-43ca-99ae-3efe88423442>` |
| 100% | 113 | validation | fineweb2_hq | `<urn:uuid:bb06453f-9f8e-4d2d-8aec-e39e471dbca7>` |
| 100% | 112 | test | fineweb2_hq | `<urn:uuid:d41a697b-cd67-44a6-9a2e-f9b69fc844f6>` |
| 100% | 97 | test | fineweb2_hq | `<urn:uuid:9936cee3-8257-485c-ba60-207f9dd47885>` |
| 100% | 97 | test | fineweb2_hq | `<urn:uuid:00529dc4-48b0-4f3e-9f1a-1839fe86dbe0>` |
| 100% | 89 | validation | fineweb2_hq | `<urn:uuid:04bfa319-dd63-4414-b47f-921752eb0ff5>` |
| 100% | 88 | validation | fineweb2_hq | `<urn:uuid:6bda27d9-8e95-4a68-a622-76c44604125f>` |
| 100% | 88 | test | fineweb2_hq | `<urn:uuid:29100e05-3a3b-443f-84d1-7619f4b036e0>` |
| 100% | 82 | validation | fineweb2_hq | `<urn:uuid:e27ef115-eed2-4a20-91dd-dd4f3a899562>` |
| 100% | 79 | validation | fineweb2_hq | `<urn:uuid:a64da2f5-fef4-466d-9cc1-1a4ca23ca5fb>` |
| 100% | 69 | validation | fineweb2_hq | `<urn:uuid:434bc22d-4eea-4c8a-888b-74b54100295b>` |
| 100% | 66 | validation | fineweb2_hq | `<urn:uuid:05fdb37c-cc6e-48fc-918c-8eb812e898b3>` |
| 100% | 52 | validation | fineweb2_hq | `<urn:uuid:cc57d47d-e696-432a-9292-0606cd4261a7>` |
| 100% | 52 | validation | fineweb2_hq | `<urn:uuid:c3c2a1cb-4c79-4c98-bc18-99a21691e472>` |
| 100% | 46 | test | fineweb2_hq | `<urn:uuid:2b59bd57-fa2e-4a7f-b19c-79c693724d99>` |
| 100% | 45 | validation | fineweb2_hq | `<urn:uuid:6b01274a-f893-405b-9e6a-e4d93ff1011f>` |
| 100% | 43 | test | fineweb2_hq | `<urn:uuid:6dc85ab4-3d66-4e88-babd-a93b91c14912>` |
| 100% | 42 | test | fineweb2_hq | `<urn:uuid:4f4c600e-519d-4baf-9c15-d0fe94de12bf>` |
| 100% | 39 | test | fineweb2_hq | `<urn:uuid:d1049b90-62b5-4dda-8038-34d7876cfc57>` |
| 99% | 172 | test | fineweb2_hq | `<urn:uuid:352c6e77-9dd8-4ba2-8203-2bbb555c1878>` |
| 98% | 131 | test | fineweb2_hq | `<urn:uuid:b956ca79-35d2-47b8-b360-2f9db51f4cbe>` |
| 98% | 62 | test | fineweb2_hq | `<urn:uuid:56e09035-13b7-404e-a3f6-ad08bee08e44>` |
| 98% | 45 | validation | fineweb2_hq | `<urn:uuid:3491e1e3-7ca9-4ea2-bc8e-83a1bbdc9f2c>` |
| 98% | 40 | test | fineweb2_hq | `<urn:uuid:0bd61000-1b32-431a-bbdd-b145d660b558>` |
| 97% | 478 | validation | fineweb2_hq | `<urn:uuid:69cb8812-2ae0-4417-a8ec-8443333a6bc0>` |
| 97% | 76 | test | fineweb2_hq | `<urn:uuid:bf3a5936-0c47-4179-b761-715d30378166>` |
| 97% | 36 | validation | fineweb2_hq | `<urn:uuid:2510f83b-0d9b-4147-8e90-66c743be6355>` |
| 97% | 213 | test | fineweb2_hq | `<urn:uuid:b2353508-4476-4548-8e6a-16c5469e4955>` |

Timings (s): {"overlap": 54.1}
