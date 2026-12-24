"""Bits per character of HUBOR and large models on the same Hungarian texts (phase 10, part 1).

    uv run --group compare python -I experiments/compare-bpc/score.py run --model hubor-336m --out DIR
    uv run --group compare python -I experiments/compare-bpc/score.py run --model gemma-4-31b --out DIR --limit 200
    uv run --group compare python -I experiments/compare-bpc/score.py report DIR [DIR ...]

`run` scores one model on every text set and writes one line per piece to `pieces.jsonl` in its
folder, so a stopped run goes on where it stopped. `report` sums the pieces of several runs into bits
per character, leaving out for all of them any piece that failed the round trip in one of them.

Every document is cut into pieces of at most 4,000 characters (`split`), and every model reads every
piece on its own from its own document-start token, so all models get the same history. See
`RESULTS.md` for why.
"""

from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
import time
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

CORPUS = Path.home() / "data/hubor/corpus/v1"
MAX_CHARS = 4000
SAMPLE_CHARS = 2_000_000
SETS = {
    "fresh": ("fresh/wikipedia", None),
    "wiki-test": ("test/wikipedia", SAMPLE_CHARS),
    "web-test": ("test/fineweb2_hq", SAMPLE_CHARS),
    "parlamint-test": ("test/parlamint", SAMPLE_CHARS),
}


@dataclass(frozen=True)
class Spec:
    kind: str  # "hubor" or "mlx-lm"
    path: str  # a folder for HUBOR, a Hugging Face repo for mlx-lm
    revision: str | None = None
    start: str | None = None  # the document-start token of an mlx-lm model


MODELS = {
    "hubor-336m": Spec("hubor", "~/data/hubor/work/pretrain/336m-v1/snapshots/final"),
    "hubor-125m": Spec("hubor", "~/data/hubor/work/tokenizer/2026-12-17-211637/bpe-32768/weights-4h-seed0"),
    "gemma-4-31b": Spec("mlx-lm", "mlx-community/gemma-4-31b-8bit",
                        "0d4d135190eb91c1fb4c6d8c567cd7abf9f7297b", "<bos>"),
    "qwen3.8-27b": Spec("mlx-lm", "mlx-community/Qwen3.8-27B-8bit",
                        "1159008f24a3f97d7afd366fcfee9a79f3bd2b94", "<|endoftext|>"),
    # google/gemma-4-12B (revision 1a2c7729) with its config relabelled as the `gemma4` type, and an
    # 8-bit conversion of that folder (RESULTS.md, "Gemma 4 12B: how it is loaded").
    "gemma-4-12b": Spec("mlx-lm", "~/data/hubor/work/compare-bpc/models/gemma-4-12b-bf16", None, "<bos>"),
    "gemma-4-12b-8bit": Spec("mlx-lm", "~/data/hubor/work/compare-bpc/models/gemma-4-12b-8bit", None, "<bos>"),
}


def split(text: str, max_chars: int = MAX_CHARS) -> list[str]:
    """Pieces of at most `max_chars` characters that give `text` back when joined.

    A piece ends after a line break in its last half if there is one, else after a space there, else at
    `max_chars`.
    """
    pieces = []
    rest = text
    while len(rest) > max_chars:
        window = rest[:max_chars]
        cut = window.rfind("\n", max_chars // 2) + 1
        if cut == 0:
            cut = window.rfind(" ", max_chars // 2) + 1
        if cut == 0:
            cut = max_chars
        pieces.append(rest[:cut])
        rest = rest[cut:]
    if rest:
        pieces.append(rest)
    return pieces


def documents(folder: str, limit: int | None) -> Iterator[tuple[str, str]]:
    """(id, text) of a set's documents in shard order, until `limit` characters are reached."""
    import pyarrow.parquet as pq

    total = 0
    for shard in sorted((CORPUS / folder).glob("*.parquet")):
        table = pq.read_table(shard, columns=["id", "text"])
        for doc_id, text in zip(table.column("id").to_pylist(), table.column("text").to_pylist()):
            if limit is not None and total >= limit:
                return
            yield doc_id, text
            total += len(text)


def pieces_of_set(name: str) -> Iterator[tuple[str, int, str]]:
    folder, limit = SETS[name]
    for doc_id, text in documents(folder, limit):
        for i, piece in enumerate(split(text)):
            yield doc_id, i, piece


class Hubor:
    def __init__(self, spec: Spec):
        import mlx.core as mx
        from hubor_model.data import EOT
        from hubor_model.generate import load_model, load_tokenizer

        weights = Path(spec.path).expanduser()
        self.mx, self.eot = mx, EOT
        self.model = load_model(weights)
        self.tok = load_tokenizer(weights, None)
        self.info = {"weights": str(weights)}

    def encode(self, text: str) -> tuple[list[int], bool]:
        ids = self.tok.encode(text, add_special_tokens=False).ids
        return ids, self.tok.decode(ids, skip_special_tokens=False) == text

    def bits(self, ids: list[int], chars: int) -> float:
        from hubor_model.evaluate import score

        return score(self.model, self.mx.array([self.eot] + ids), chars)["bits"]


class MlxLm:
    def __init__(self, spec: Spec):
        import mlx.core as mx
        import mlx.nn as nn
        from huggingface_hub import snapshot_download
        from mlx_lm import load

        local = Path(spec.path).expanduser()
        path = str(local) if spec.path.startswith("~") else snapshot_download(
            spec.path, revision=spec.revision, local_files_only=True)
        self.mx, self.nn = mx, nn
        self.model, wrapper = load(path)
        self.tok = wrapper._tokenizer
        self.start = self.tok.convert_tokens_to_ids(spec.start)
        if self.start is None or self.start == self.tok.unk_token_id:
            raise SystemExit(f"{spec.path}: no token {spec.start}")
        self.special = set(self.tok.all_special_ids)
        self.info = {"repo": spec.path, "revision": spec.revision, "path": path,
                     "start": spec.start, "start_id": self.start}

    def encode(self, text: str) -> tuple[list[int], bool]:
        ids = self.tok.encode(text, add_special_tokens=False)
        clean = not self.special.intersection(ids)
        return ids, clean and self.tok.decode(ids, skip_special_tokens=False,
                                              clean_up_tokenization_spaces=False) == text

    def bits(self, ids: list[int], chars: int) -> float:
        mx, nn = self.mx, self.nn
        x = mx.array([[self.start] + ids])
        logits = self.model(x[:, :-1]).astype(mx.float32)
        nats = nn.losses.cross_entropy(logits, x[:, 1:], reduction="sum")
        return nats.item() / math.log(2)


def git_info() -> dict:
    run = lambda *a: subprocess.run(["git", *a], capture_output=True, text=True).stdout.strip()
    return {"commit": run("rev-parse", "HEAD"), "dirty": bool(run("status", "--porcelain"))}


def versions() -> dict:
    from importlib.metadata import PackageNotFoundError, version

    out = {"python": sys.version.split()[0]}
    for pkg in ("mlx", "mlx-lm", "transformers", "tokenizers"):
        try:
            out[pkg] = version(pkg)
        except PackageNotFoundError:
            pass
    return out


def run(args: argparse.Namespace) -> None:
    spec = MODELS[args.model]
    out = Path(args.out).expanduser()
    out.mkdir(parents=True, exist_ok=True)
    scorer = Hubor(spec) if spec.kind == "hubor" else MlxLm(spec)
    sets = args.sets or list(SETS)
    meta = {"model": args.model, "spec": spec.__dict__, "model_info": scorer.info, "sets": sets,
            "limit": args.limit, "max_chars": MAX_CHARS, "sample_chars": SAMPLE_CHARS,
            "git": git_info(), "versions": versions()}
    (out / "run.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    log = out / "pieces.jsonl"
    done = set()
    if log.exists():
        for line in log.read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            done.add((r["set"], r["id"], r["piece"]))
    started, tokens, chars, count = time.time(), 0, 0, 0
    with log.open("a", encoding="utf-8") as f:
        for name in sets:
            for n, (doc_id, i, piece) in enumerate(pieces_of_set(name)):
                if args.limit is not None and n >= args.limit:
                    break
                if (name, doc_id, i) in done:
                    continue
                ids, ok = scorer.encode(piece)
                bits = scorer.bits(ids, len(piece)) if ok else None
                f.write(json.dumps({"set": name, "id": doc_id, "piece": i, "chars": len(piece),
                                    "tokens": len(ids), "ok": ok, "bits": bits}, ensure_ascii=False) + "\n")
                f.flush()
                tokens, chars, count = tokens + len(ids), chars + len(piece), count + 1
                if count % 100 == 0:
                    rate = tokens / (time.time() - started)
                    print(f"{name} {n + 1} pieces, {rate:,.0f} tokens/s, {chars / tokens:.2f} chars/token",
                          flush=True)
    elapsed = time.time() - started
    print(f"done: {count} pieces, {tokens:,} tokens, {elapsed / 60:.1f} min"
          + (f", {tokens / elapsed:,.0f} tokens/s" if elapsed > 0 and tokens else ""))


def load_pieces(folder: Path) -> dict[tuple[str, str, int], dict]:
    lines = (folder / "pieces.jsonl").read_text(encoding="utf-8").splitlines()
    return {(r["set"], r["id"], r["piece"]): r for r in map(json.loads, lines)}


def summarize(runs: dict[str, dict[tuple[str, str, int], dict]]) -> dict:
    """Bits per character per model and set, on the pieces every run scored and passed."""
    keys = set.intersection(*(set(k for k, r in p.items() if r["ok"]) for p in runs.values()))
    seen = set().union(*runs.values())
    out = {"pieces": len(keys), "left_out": len(seen - keys), "models": {}}
    for model, pieces in runs.items():
        sets: dict[str, dict] = {}
        for key in keys:
            r = pieces[key]
            s = sets.setdefault(r["set"], {"pieces": 0, "chars": 0, "tokens": 0, "bits": 0.0})
            s["pieces"] += 1
            s["chars"] += r["chars"]
            s["tokens"] += r["tokens"]
            s["bits"] += r["bits"]
        for s in sets.values():
            s["bits_per_char"] = s["bits"] / s["chars"]
            s["chars_per_token"] = s["chars"] / s["tokens"]
        failed = sum(1 for r in pieces.values() if not r["ok"])
        out["models"][model] = {"sets": dict(sorted(sets.items())), "failed_round_trip": failed}
    return out


def report(args: argparse.Namespace) -> None:
    runs = {}
    for d in args.runs:
        folder = Path(d).expanduser()
        runs[json.loads((folder / "run.json").read_text(encoding="utf-8"))["model"]] = load_pieces(folder)
    result = summarize(runs)
    if args.json:
        Path(args.json).write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    sets = sorted({s for m in result["models"].values() for s in m["sets"]})
    print(f"{result['pieces']} pieces in common, {result['left_out']} left out")
    print("| Model | " + " | ".join(sets) + " | Failed round trip |")
    print("|---" * (len(sets) + 2) + "|")
    for model, m in result["models"].items():
        cells = [f"{m['sets'][s]['bits_per_char']:.4f}" if s in m["sets"] else "" for s in sets]
        print(f"| {model} | " + " | ".join(cells) + f" | {m['failed_round_trip']} |")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(required=True)
    r = sub.add_parser("run", help="score one model")
    r.add_argument("--model", required=True, choices=sorted(MODELS))
    r.add_argument("--out", required=True)
    r.add_argument("--sets", nargs="*", choices=list(SETS))
    r.add_argument("--limit", type=int, help="at most this many pieces of each set (a speed check)")
    r.set_defaults(func=run)
    s = sub.add_parser("report", help="sum several runs")
    s.add_argument("runs", nargs="+")
    s.add_argument("--json", help="also write the summary here")
    s.set_defaults(func=report)
    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
