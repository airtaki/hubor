"""HUBOR's tokenizer (phase 5 of PLAN.md): byte-level BPE with Llama 3's pre-tokenizer.

    uv run python -I -m hubor_model.tokenizer train --vocab 16384 32768 65536 --label "..."
    uv run python -I -m hubor_model.tokenizer measure --run <run>
    uv run python -I -m hubor_model.tokenizer prepare --run <run>
    uv run python -I -m hubor_model.tokenizer compare --run <run> --minutes 60 --plan 16384:0 32768:0 65536:0 32768:1
    uv run python -I -m hubor_model.tokenizer tool-tags                 # hubor-v1 to hubor-v1.1

`train` learns one BPE tokenizer per vocabulary size on a sample of corpus-v1's train split, mixed as
the train mix weights it. `measure` compares them on the validation split: characters per token,
tokens per word, how typical Hungarian words and numbers are split, and that decoding gives back the
text exactly. `prepare` encodes the same training text and the validation split with each tokenizer,
and `compare` trains one model per plan entry (vocabulary:seed) for the same time with `train.py` and
gathers their bits per character. `tool-tags` writes hubor-v1.1: hubor-v1 with four reserved tokens
turned into the tool-call tags of the chat format.

Choices (experiments/tokenizer/RESULTS.md):
- Byte level: any text can be encoded, no unknown token.
- The pre-tokenizer splits text exactly as Llama 3's does (words with their leading space, numbers in
  groups of up to three digits). llama.cpp, and so Ollama, can only run pre-tokenizers it knows, and it
  knows this one as `llama-bpe`.
- No normalizer: llama.cpp would not run it. The corpus is NFC already; the agent normalizes its input.
- 64 special tokens first (ids 0 to 63): end of text, padding, the ChatML pair and 60 reserved slots,
  so a later tool-call format does not change the vocabulary.
"""

from __future__ import annotations

import argparse
import datetime
import json
import platform
import subprocess
import sys
import time
from collections.abc import Iterator
from pathlib import Path

import pyarrow.parquet as pq
import tokenizers
from tokenizers import Regex, Tokenizer, decoders, models, pre_tokenizers, trainers

REPO = Path(__file__).resolve().parents[2]
DATA = Path.home() / "data/hubor"
CORPUS = DATA / "corpus/v1"
WORK = DATA / "work/tokenizer"
RESULTS = REPO / "experiments/tokenizer/results"

SPECIAL = ["<|endoftext|>", "<|pad|>", "<|im_start|>", "<|im_end|>"] + [f"<|reserved_{i}|>" for i in range(60)]
# Llama 3's pre-tokenizer pattern, as in its tokenizer.json.
LLAMA3_PATTERN = (r"(?i:'s|'t|'re|'ve|'m|'ll|'d)|[^\r\n\p{L}\p{N}]?\p{L}+|\p{N}{1,3}| ?[^\s\p{L}\p{N}]+[\r\n]*"
                  r"|\s*[\r\n]+|\s+(?!\S)|\s+")
# The chat format's tool tags (sources/FORMAT.md) take the first four reserved slots, ids 4 to 7.
TOOL_TAGS = ["<tool_call>", "</tool_call>", "<tool_response>", "</tool_response>"]
SAMPLE_CHARS = 1_000_000_000
SOURCES = ("fineweb2_hq", "wikipedia", "parlamint")
# Words to show how each vocabulary splits them: inflection, compounds, preverbs, harmony pairs,
# capitals, double-letter spellings, numbers.
EXAMPLES = ["házaitokban", "megértették", "legeslegnagyobb", "elkészíthetnénk", "Magyarországon", "egészségügyi",
            "kormányrendelet", "országgyűlési", "tanácskozásokon", "visszaszolgáltatásáról", "megszentségteleníthetetlenségeskedéseitekért",
            "könyvben", "kertben", "házban", "asztalnál", "kéznél", "Budapesten", "BUDAPEST", "Petőfi Sándor", "őszülő",
            "hűtőszekrény", "2026. december 17-én", "1 234 567 forint", "3,14", "www.parlament.hu"]


def new_tokenizer() -> Tokenizer:
    tok = Tokenizer(models.BPE())
    tok.pre_tokenizer = pre_tokenizers.Sequence([
        pre_tokenizers.Split(Regex(LLAMA3_PATTERN), behavior="isolated", invert=False),
        pre_tokenizers.ByteLevel(add_prefix_space=False, trim_offsets=True, use_regex=False),
    ])
    tok.decoder = decoders.ByteLevel()
    return tok


def train_tokenizer(texts: Iterator[list[str]], vocab: int, length: int | None = None) -> Tokenizer:
    tok = new_tokenizer()
    trainer = trainers.BpeTrainer(vocab_size=vocab, min_frequency=2, special_tokens=SPECIAL,
                                  initial_alphabet=pre_tokenizers.ByteLevel.alphabet(), show_progress=False)
    tok.train_from_iterator(texts, trainer=trainer, length=length)
    return tok


def mix_targets(total: int) -> dict[str, int]:
    """Characters per source in the sample, in the proportions of the train mix (weight × size)."""
    mix = json.loads((CORPUS / "MANIFEST.json").read_text())["train_mix"]
    return {s: round(total * mix[s]["share_of_mix"]) for s in SOURCES}


def sample(targets: dict[str, int], batch: int = 1000) -> Iterator[list[str]]:
    """The first documents of each source's train shards (a random sample: the shards are in hash
    order) until its character target, in batches."""
    for source, target in targets.items():
        got = 0
        for shard in sorted((CORPUS / "train" / source).glob("*.parquet")):
            pf = pq.ParquetFile(shard)
            for rg in range(pf.num_row_groups):
                texts = pf.read_row_group(rg, columns=["text"])["text"].to_pylist()
                for i in range(0, len(texts), batch):
                    part = []
                    for t in texts[i:i + batch]:
                        if got >= target:
                            break
                        part.append(t)
                        got += len(t)
                    if part:
                        yield part
                    if got >= target:
                        break
                if got >= target:
                    break
            if got >= target:
                break


def git_info() -> dict:
    run = lambda *a: subprocess.run(a, cwd=REPO, capture_output=True, text=True).stdout.strip()
    return {"commit": run("git", "rev-parse", "HEAD"), "dirty": bool(run("git", "status", "--porcelain"))}


def train(args: argparse.Namespace) -> None:
    started = datetime.datetime.now()
    run_id = started.strftime("%Y-%m-%d-%H%M%S")
    results = RESULTS / run_id
    results.mkdir(parents=True, exist_ok=True)
    targets = mix_targets(args.chars)
    timings = {}
    for vocab in args.vocab:
        t0 = time.time()
        tok = train_tokenizer(sample(targets), vocab)
        out = WORK / run_id / f"bpe-{vocab}"
        out.mkdir(parents=True, exist_ok=True)
        tok.save(str(out / "tokenizer.json"))
        timings[vocab] = round(time.time() - t0, 1)
        print(f"[{datetime.datetime.now():%H:%M:%S}] bpe-{vocab}: {tok.get_vocab_size():,} tokens in {timings[vocab]:.0f} s", flush=True)
    run_info = {"id": run_id, "label": args.label, "startedAt": started.isoformat(timespec="seconds"),
                "finishedAt": datetime.datetime.now().isoformat(timespec="seconds"), "corpus": str(CORPUS),
                "sample_chars": targets, "vocab": args.vocab, "min_frequency": 2, "special_tokens": len(SPECIAL),
                "pre_tokenizer": "Llama 3 split pattern, then byte level", "output": str(WORK / run_id),
                "timingsSeconds": timings,
                "versions": {"python": sys.version.split()[0], "platform": platform.platform(), "tokenizers": tokenizers.__version__},
                "git": git_info()}
    (results / "run.json").write_text(json.dumps(run_info, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def words_of(text: str) -> int:
    return len(text.split())


def measure(args: argparse.Namespace) -> None:
    results = RESULTS / args.run
    toks = {int(p.name.split("-")[1]): Tokenizer.from_file(str(p / "tokenizer.json"))
            for p in sorted((WORK / args.run).glob("bpe-*"))}
    vocabs = sorted(toks)
    stats: dict = {}
    for source in SOURCES:
        texts = pq.read_table(CORPUS / "validation" / source / "shard-00000.parquet", columns=["text"])["text"].to_pylist()
        chars = sum(len(t) for t in texts)
        words = sum(words_of(t) for t in texts)
        for v in vocabs:
            enc = toks[v].encode_batch_fast(texts)
            n = sum(len(e.ids) for e in enc)
            st = stats.setdefault(str(v), {})
            st[source] = {"chars": chars, "words": words, "tokens": n, "chars_per_token": round(chars / n, 3),
                          "tokens_per_word": round(n / words, 3)}
            if args.roundtrip:
                bad = sum(toks[v].decode(e.ids) != t for e, t in zip(enc, texts))
                st[source]["roundtrip_mismatches"] = bad
    # Words of the validation text that are one token (with their leading space).
    sample_words = [w for t in pq.read_table(CORPUS / "validation/fineweb2_hq/shard-00000.parquet", columns=["text"])["text"].to_pylist()[:2000]
                    for w in t.split()]
    for v in vocabs:
        one = sum(len(toks[v].encode(" " + w).ids) == 1 for w in sample_words)
        stats[str(v)]["single_token_words"] = round(one / len(sample_words), 4)
        used = set()
        for e in toks[v].encode_batch_fast(pq.read_table(CORPUS / "validation/fineweb2_hq/shard-00000.parquet", columns=["text"])["text"].to_pylist()):
            used.update(e.ids)
        stats[str(v)]["vocab_used_in_web_validation"] = round(len(used) / toks[v].get_vocab_size(), 4)
    manifest = json.loads((CORPUS / "MANIFEST.json").read_text())
    train_chars = {s: manifest["splits"]["train"][s]["chars"] for s in SOURCES}
    for v in vocabs:
        stats[str(v)]["train_tokens_estimate"] = round(sum(train_chars[s] / stats[str(v)][s]["chars_per_token"] for s in SOURCES))
    md = [f"# Tokenizer measurement, run {args.run}", "", "Validation split of corpus-v1.", "",
          "| Vocabulary | Source | Characters per token | Tokens per word |", "|---|---|---|---|"]
    for v in vocabs:
        for s in SOURCES:
            x = stats[str(v)][s]
            md.append(f"| {v:,} | {s} | {x['chars_per_token']} | {x['tokens_per_word']} |")
    md += ["", "| Vocabulary | Single-token words (web) | Vocabulary used in web validation | Train tokens (estimate) |",
           "|---|---|---|---|"]
    for v in vocabs:
        x = stats[str(v)]
        md.append(f"| {v:,} | {x['single_token_words']:.1%} | {x['vocab_used_in_web_validation']:.1%} | {x['train_tokens_estimate']:,} |")
    if args.roundtrip:
        md += ["", "Decoding mismatches: " + ", ".join(f"{v:,}: {sum(stats[str(v)][s]['roundtrip_mismatches'] for s in SOURCES)}" for v in vocabs)]
    md += ["", "## Splits", "", "| Text | " + " | ".join(f"{v:,}" for v in vocabs) + " |", "|---" * (len(vocabs) + 1) + "|"]
    for w in EXAMPLES:
        cells = []
        for v in vocabs:
            ids = toks[v].encode(" " + w).ids
            cells.append("·".join(toks[v].decode([i]).replace("|", "\\|") for i in ids).strip())
        md.append(f"| {w} | " + " | ".join(f"`{c}`" for c in cells) + " |")
    (results / "measure.json").write_text(json.dumps(stats, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (results / "measure.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"done: {results / 'measure.md'}", flush=True)


def prepare(args: argparse.Namespace) -> None:
    """Token streams for the comparison: the same documents for every tokenizer."""
    from .data import encode_stream, save_stream
    targets = mix_targets(args.chars)
    info = {}
    for d in sorted((WORK / args.run).glob("bpe-*")):
        if args.vocab and int(d.name.split("-")[1]) not in args.vocab:
            continue
        t0 = time.time()
        tok = Tokenizer.from_file(str(d / "tokenizer.json"))
        out = d / args.stream
        tokens, meta = encode_stream(tok, sample(targets))
        save_stream(out / "train", tokens, {**meta, "sample_chars": targets})
        info[d.name] = {"train": meta}
        for source in SOURCES:
            texts = pq.read_table(CORPUS / "validation" / source / "shard-00000.parquet", columns=["text"])["text"].to_pylist()
            tokens, meta = encode_stream(tok, [texts])
            save_stream(out / f"validation-{source}", tokens, meta)
            info[d.name][f"validation-{source}"] = meta
        (out / "stream.json").write_text(json.dumps({"vocab_size": tok.get_vocab_size(), "tokenizer": str(d / "tokenizer.json"),
                                                     "corpus": str(CORPUS), **info[d.name]}, indent=2) + "\n", encoding="utf-8")
        print(f"[{datetime.datetime.now():%H:%M:%S}] {d.name}: {info[d.name]['train']['tokens']:,} train tokens "
              f"in {time.time() - t0:.0f} s", flush=True)
    (RESULTS / args.run / f"{args.stream}s.json").write_text(json.dumps(info, indent=2) + "\n", encoding="utf-8")


def compare(args: argparse.Namespace) -> None:
    """One training run per plan entry, one after another, each in its own process."""
    suffix = f"-{args.tag}" if args.tag else ""
    results = RESULTS / args.run / f"compare{suffix}"
    results.mkdir(parents=True, exist_ok=True)
    for entry in args.plan:
        vocab, seed = (int(x) for x in entry.split(":"))
        name = f"bpe-{vocab}-seed{seed}"
        if (results / name / "eval.json").exists():
            print(f"{name}: done already", flush=True)
            continue
        cmd = [sys.executable, "-I", "-m", "hubor_model.train", "--stream", str(WORK / args.run / f"bpe-{vocab}" / args.stream),
               "--shape", args.shape, "--minutes", str(args.minutes), "--seed", str(seed), "--out", str(results / name),
               "--weights", str(WORK / args.run / f"bpe-{vocab}" / f"weights{suffix}-seed{seed}"), "--label", f"{args.label} {name}".strip()]
        print(f"[{datetime.datetime.now():%H:%M:%S}] {name}", flush=True)
        subprocess.run(cmd, check=True)
    rows = []
    for d in sorted(results.iterdir()):
        if (d / "eval.json").exists():
            e, r = json.loads((d / "eval.json").read_text()), json.loads((d / "run.json").read_text())
            rows.append((d.name, r, e))
    md = [f"# Tokenizer comparison, run {args.run}", "",
          f"Shape {args.shape}, {args.minutes} minutes of training each; sliding-window bits per character on corpus-v1 validation.", "",
          "| Run | Parameters | Steps | Tokens seen | Tokens/s | Web | Wikipedia | ParlaMint | All |", "|---|---|---|---|---|---|---|---|---|"]
    for name, r, e in rows:
        v = e["validation"]
        md.append(f"| {name} | {r['params'] / 1e6:.1f}M | {e['steps']:,} | {e['tokens_seen'] / 1e6:.0f}M | {e['tokens_per_second']:,} | "
                  f"{v['fineweb2_hq']['bits_per_char']:.4f} | {v['wikipedia']['bits_per_char']:.4f} | "
                  f"{v['parlamint']['bits_per_char']:.4f} | {e['validation_bits_per_char']:.4f} |")
    (RESULTS / args.run / f"compare{suffix}.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md), flush=True)


def with_tool_tags(data: dict) -> dict:
    """A tokenizer.json with `TOOL_TAGS` in place of `<|reserved_0|>` to `<|reserved_3|>`, ids unchanged.

    The tags are added tokens but not special ones: they are always encoded as one token, also with
    `encode_special_tokens`, and decoding keeps them, so they show in the output and Ollama finds them.
    """
    data = json.loads(json.dumps(data))
    for i, tag in enumerate(TOOL_TAGS):
        old, tid = f"<|reserved_{i}|>", SPECIAL.index(f"<|reserved_{i}|>")
        entry = next(a for a in data["added_tokens"] if a["id"] == tid)
        if entry["content"] != old or data["model"]["vocab"].get(old) != tid or tag in data["model"]["vocab"]:
            raise ValueError(f"id {tid} is not {old}: not a hubor-v1 tokenizer")
        entry.update(content=tag, special=False)
        del data["model"]["vocab"][old]
        data["model"]["vocab"][tag] = tid
    return data


def tool_tags(args: argparse.Namespace) -> None:
    data = with_tool_tags(json.loads(args.source.read_text(encoding="utf-8")))
    args.out.mkdir(parents=True, exist_ok=True)
    path = args.out / "tokenizer.json"
    if path.exists():
        sys.exit(f"{path} exists already")
    Tokenizer.from_str(json.dumps(data))  # loads, or raises
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {path}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(required=True)
    t = sub.add_parser("train", help="train one tokenizer per vocabulary size")
    t.add_argument("--vocab", type=int, nargs="+", required=True)
    t.add_argument("--chars", type=int, default=SAMPLE_CHARS)
    t.add_argument("--label", default="")
    t.set_defaults(func=train)
    m = sub.add_parser("measure", help="compare the tokenizers of a run on the validation split")
    m.add_argument("--run", required=True)
    m.add_argument("--no-roundtrip", dest="roundtrip", action="store_false")
    m.set_defaults(func=measure)
    p = sub.add_parser("prepare", help="encode the comparison's training text and the validation split")
    p.add_argument("--run", required=True)
    p.add_argument("--chars", type=int, default=900_000_000)
    p.add_argument("--vocab", type=int, nargs="*", help="only these vocabulary sizes (default: all of the run)")
    p.add_argument("--stream", default="stream", help="folder name of the streams inside each bpe-* folder")
    p.set_defaults(func=prepare)
    c = sub.add_parser("compare", help="train one model per vocabulary:seed for the same time")
    c.add_argument("--run", required=True)
    c.add_argument("--plan", nargs="+", required=True)
    c.add_argument("--minutes", type=float, default=60)
    c.add_argument("--shape", default="125m")
    c.add_argument("--label", default="")
    c.add_argument("--stream", default="stream", help="folder name of the streams inside each bpe-* folder")
    c.add_argument("--tag", default="", help="suffix for the results folder, the table and the weights folders")
    c.set_defaults(func=compare)
    g = sub.add_parser("tool-tags", help="write hubor-v1.1: hubor-v1 with the tool-call tags")
    g.add_argument("--source", type=Path, default=REPO / "tokenizer/hubor-v1/tokenizer.json")
    g.add_argument("--out", type=Path, default=REPO / "tokenizer/hubor-v1.1")
    g.set_defaults(func=tool_tags)
    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
