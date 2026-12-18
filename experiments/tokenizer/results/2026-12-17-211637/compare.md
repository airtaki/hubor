# Tokenizer comparison, run 2026-12-17-211637

Shape 125m, 60.0 minutes of training each; sliding-window bits per character on corpus-v1 validation.

| Run | Parameters | Steps | Tokens seen | Tokens/s | Web | Wikipedia | ParlaMint | All |
|---|---|---|---|---|---|---|---|---|
| bpe-16384-seed0 | 100.7M | 10,848 | 178M | 49,520 | 1.2731 | 1.2755 | 1.0602 | 1.2437 |
| bpe-32768-seed0 | 125.8M | 9,727 | 159M | 44,268 | 1.2880 | 1.2937 | 1.0676 | 1.2586 |
| bpe-32768-seed1 | 125.8M | 9,745 | 160M | 44,347 | 1.2861 | 1.2914 | 1.0674 | 1.2567 |
| bpe-65536-seed0 | 176.2M | 8,184 | 134M | 37,266 | 1.3270 | 1.3428 | 1.0941 | 1.2989 |
