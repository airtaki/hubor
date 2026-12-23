"""Teacher-forced: where the target is a chat or tool token (ids 2-7), how is the probability spread over ids 1-63?"""
import sys
from pathlib import Path
import mlx.core as mx
from hubor_model import chat, finetune, generate
weights, data = Path(sys.argv[1]), Path(sys.argv[2])
model = generate.load_model(weights); tok = chat.load_tokenizer(weights / "tokenizer.json")
for split in ("train", "valid"):
    items = finetune.encode(tok, finetune.read_jsonl(data / f"{split}.jsonl"), 1024)
    stats = {t: [0, 0.0, 0.0, 0.0] for t in (3, 4, 5)}  # count, p(target), p(ids 1-63), top1-correct
    for _, ids, mask in items:
        x = mx.array([ids[:-1]]); logits = model(x)[0].astype(mx.float32)
        p = mx.softmax(logits, axis=-1)
        for i, t in enumerate(ids[1:]):
            if t in stats and mask[i + 1]:
                row = p[i]; s = stats[t]
                s[0] += 1; s[1] += row[t].item(); s[2] += row[1:64].sum().item(); s[3] += int(mx.argmax(row).item() == t)
    for t, (n, pt, pall, top) in stats.items():
        if n: print(f"{weights.parent.name}/{weights.name} {split} id {t}: n={n}  p(target) {pt/n:.3f}  p(ids 1-63) {pall/n:.3f}  argmax=target {top/n:.2f}")
