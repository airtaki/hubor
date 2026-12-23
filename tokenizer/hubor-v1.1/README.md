# hubor-v1.1 tokenizer

hubor-v1 with the tool-call tags of the chat format (`sources/FORMAT.md`). Everything else is the same,
so a model pretrained with hubor-v1 is fine-tuned and run with this one.

- **File:** `tokenizer.json` (Hugging Face `tokenizers`), SHA-256
  `f3fbd5de11b7525f0affc7f7a37517171cf6f5636310caeae8a03659da7b6ee6`.
- **Made by:** `uv run python -I -m hubor_model.tokenizer tool-tags` from `tokenizer/hubor-v1`.
- **What changed:** ids 4 to 7, which were `<|reserved_0|>` to `<|reserved_3|>`:

  | id | token |
  |---|---|
  | 4 | `<tool_call>` |
  | 5 | `</tool_call>` |
  | 6 | `<tool_response>` |
  | 7 | `</tool_response>` |

  The merges, every other id and the pre-tokenizer are unchanged.
- **Not special:** the four tags are added tokens, so the text `<tool_call>` always encodes as one
  token, but they are not marked special: decoding keeps them, so they show in the output and Ollama can
  find them. The ChatML tokens (`<|im_start|>`, `<|im_end|>`) and `<|endoftext|>` stay special.
- **Pretraining never saw ids 4 to 7.** Their embeddings are still the random ones from the start of
  pretraining (weight decay has shrunk them); fine-tuning teaches them.
