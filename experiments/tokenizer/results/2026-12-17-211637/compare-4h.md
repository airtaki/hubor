# Tokenizer comparison, run 2026-12-17-211637

Shape 125m, 240.0 minutes of training each; sliding-window bits per character on corpus-v1 validation.

| Run | Parameters | Steps | Tokens seen | Tokens/s | Web | Wikipedia | ParlaMint | All |
|---|---|---|---|---|---|---|---|---|
| bpe-16384-seed0 | 100.7M | 43,494 | 713M | 49,557 | 1.1677 | 1.1508 | 0.9747 | 1.1350 |
| bpe-32768-seed0 | 125.8M | 38,956 | 638M | 44,323 | 1.1698 | 1.1529 | 0.9750 | 1.1369 |
