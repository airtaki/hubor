# hubor-v1 tokenizer

The tokenizer of HUBOR, from the pilot on. It stays fixed: a model trained with another tokenizer
cannot be compared with one trained with this.

- **File:** `tokenizer.json` (Hugging Face `tokenizers`), SHA-256
  `016294d7881f608d0cad6f69c72e0738d7572838a2df7caeed882aefa2cc7ec7`.
- **Model:** byte-level BPE, 32,768 tokens, no normalizer, no dropout. Every byte is in the vocabulary,
  so any text encodes and decodes back exactly.
- **Pre-tokenizer:** Llama 3's split pattern unchanged, then byte-level mapping, so llama.cpp and Ollama
  already know how to split text for it (its converter must be told so by hand: see phase 7 in
  `PLAN.md`).
- **Special tokens:** ids 0 to 63. `<|endoftext|>` (0, between documents), `<|pad|>` (1),
  `<|im_start|>` (2) and `<|im_end|>` (3) for the chat format, and 60 reserved ones for later use.
- **Trained on:** 1B characters of corpus-v1 train in the mix proportions (web 78.9%, Wikipedia 19.5%,
  ParlaMint 1.6%), run `2026-12-17-211637` of `model/hubor_model/tokenizer.py`.
- **Packing:** 4.37 characters per token on web validation, 3.96 on Wikipedia, 5.02 on ParlaMint;
  corpus-v1 train is about 2.88B tokens.
- **Chosen:** against 16k and 64k by training the 125M shape with each for the same time. See
  `experiments/tokenizer/RESULTS.md`.
