"""Build a corpus version (phase 4.8 of PLAN.md): the split documents in a fixed random order, in shards,
with a MANIFEST.json that records every count, weight, licence, pipeline run and shard checksum.

    uv run python -I -m hubor_corpus.build --label "..."

The input is the output of split.py (train, validation, test, fresh per source). The build changes
one thing in the text: in ParlaMint, a sentence end glued to the next sentence ("is.De") gets its
space back. Everything else was settled in the earlier steps. Documents are ordered by a hash of their
id, so the first shards of a split are a random sample of it.
Method and results: experiments/corpus-build/RESULTS.md.
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import platform
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

from hubor_corpus.dedup import log

REPO = Path(__file__).resolve().parents[2]
DATA = Path.home() / "data/hubor"
SPLIT_V1 = DATA / "work/split/v1"
VERSION = "v1"
SOURCES = ("fineweb2_hq", "wikipedia", "parlamint")
SPLITS = ("train", "validation", "test", "fresh")
COLUMNS = ("id", "source", "url", "date", "text", "chars", "words", "quality_score")
SHARD_CHARS = 500_000_000      # about 270 MB of zstd Parquet per shard
# How often each source is seen relative to its size when training mixes the train split (phase 8).
WEIGHTS = {"fineweb2_hq": 1, "wikipedia": 2, "parlamint": 1}
SOURCE_INFO = {
    "fineweb2_hq": {"name": "FineWeb2-HQ hun_Latn", "licence": "ODC-By 1.0 (collection); text by its authors, used under the "
                    "EU text and data mining exception", "revision": "epfml/FineWeb2-HQ@c0c06e94fd3a44ae9e802b2b0fc533817601eb5e"},
    "wikipedia": {"name": "Hungarian Wikipedia", "licence": "CC BY-SA 4.0, the Wikipedia contributors",
                  "revision": "huwiki-20261201-pages-articles.xml.bz2"},
    "parlamint": {"name": "ParlaMint-HU 4.1", "licence": "CC BY 4.0", "revision": "http://hdl.handle.net/11356/1912"},
}
# The runs whose outputs lead to the split this build reads, in order (their results folders hold
# settings, versions, counts and conclusions).
PIPELINE = [
    ("clean", "corpus-clean", "2026-12-17-133039"),
    ("quality measurement", "corpus-quality", "2026-12-17-134258"),
    ("quality selection", "corpus-quality", "2026-12-17-151219"),
    ("dedup measurement", "corpus-dedup", "2026-12-17-151259"),
    ("dedup", "corpus-dedup", "2026-12-17-151746"),
    ("politics measurement", "corpus-politics", "2026-12-17-154336"),
    ("politics selection", "corpus-politics", "2026-12-17-155817"),
    ("split", "corpus-split", "2026-12-17-201208"),
]
HELD_OUT_IDS = "experiments/corpus-split/results/2026-12-17-201208/held-out-ids.tsv"
# A lower-case letter, a sentence end, then an upper-case letter followed by a lower-case letter or a
# space (the article "A"): "is.De" -> "is. De", "forintot.A" -> "forintot. A". Upper-case on both
# sides (E.ON, U.S.) and numbers ("1.A pont") are left alone.
GLUED_RE = re.compile(r"(?<=[a-záéíóöőúüű])([.!?])(?=[A-ZÁÉÍÓÖŐÚÜŰ](?:[a-záéíóöőúüű]| ))")


def unglue(text: str) -> tuple[str, int]:
    return GLUED_RE.subn(r"\1 ", text)


def order_key(doc_id: str) -> int:
    return int.from_bytes(hashlib.blake2b(("order:" + doc_id).encode(), digest_size=8).digest(), "big")


def shard_bounds(chars: list[int], limit: int) -> list[tuple[int, int]]:
    """Consecutive [start, end) ranges of rows, each with at most `limit` characters (or one row)."""
    bounds, start, total = [], 0, 0
    for i, c in enumerate(chars):
        if total and total + c > limit:
            bounds.append((start, i))
            start, total = i, 0
        total += c
    if start < len(chars):
        bounds.append((start, len(chars)))
    return bounds


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def git_info() -> dict:
    run = lambda *a: subprocess.run(a, cwd=REPO, capture_output=True, text=True).stdout.strip()
    return {"commit": run("git", "rev-parse", "HEAD"), "dirty": bool(run("git", "status", "--porcelain"))}


def load(split_dir: Path, split: str, source: str, limit: int | None) -> pa.Table | None:
    if split == "train":
        files = sorted((split_dir / "train" / source).glob("*.parquet"))
        if limit:
            files = files[:limit]
    else:
        files = [p for p in [split_dir / split / f"{source}.parquet"] if p.exists()]
    if not files:
        return None
    return pa.concat_tables([pq.read_table(f, columns=["id", "source", "url", "date", "text", "chars", "quality_score"])
                             for f in files])


def build_one(t: pa.Table, source: str, out: Path, stats: dict) -> list[dict]:
    if source == "parlamint":
        fixed, texts = 0, []
        for x in t["text"].to_pylist():
            y, n = unglue(x)
            texts.append(y)
            fixed += n
        t = t.set_column(t.schema.get_field_index("text"), "text", pa.array(texts, pa.string()))
        t = t.set_column(t.schema.get_field_index("chars"), "chars", pc.utf8_length(t["text"]).cast(pa.int64()))
        stats["parlamint_sentence_spaces_added"] = stats.get("parlamint_sentence_spaces_added", 0) + fixed
    words = pc.list_value_length(pc.utf8_split_whitespace(t["text"])).cast(pa.int64())
    t = t.append_column("words", words)
    if t.schema.field("date").type != pa.string():
        t = t.set_column(t.schema.get_field_index("date"), "date", t["date"].cast(pa.string()))
    keys = pa.array([order_key(i) for i in t["id"].to_pylist()], pa.uint64())
    # The web text is over the 2 GB a `string` column can hold in one piece: hold it as `large_string`
    # in one chunk, and take each shard's rows out of it on their own, back as `string`.
    t = t.select(list(COLUMNS))
    small = t.schema
    big = pa.schema([f.with_type(pa.large_string()) if f.type == pa.string() else f for f in small])
    t = t.cast(big).combine_chunks()
    order = pc.sort_indices(keys)
    chars = pc.take(t["chars"], order).to_pylist()
    out.mkdir(parents=True, exist_ok=True)
    shards = []
    for n, (a, b) in enumerate(shard_bounds(chars, SHARD_CHARS)):
        part = t.take(order.slice(a, b - a)).cast(small)
        path = out / f"shard-{n:05d}.parquet"
        pq.write_table(part, path, compression="zstd", row_group_size=10_000)
        shards.append({"file": str(path.relative_to(out.parents[1])), "docs": part.num_rows,
                       "chars": pc.sum(part["chars"]).as_py(), "words": pc.sum(part["words"]).as_py(),
                       "bytes": path.stat().st_size, "sha256": sha256(path)})
    return shards


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--input", default=str(SPLIT_V1))
    ap.add_argument("--output", default=str(DATA / "corpus" / VERSION))
    ap.add_argument("--label", default="")
    ap.add_argument("--limit", type=int, default=None, help="only the first N train files per source (smoke test)")
    args = ap.parse_args()
    started = datetime.datetime.now()
    run_id = started.strftime("%Y-%m-%d-%H%M%S")
    git = git_info()
    if git["dirty"] and not args.limit:
        sys.exit("the working tree has uncommitted changes: commit first, so the manifest names the code that built the corpus")
    out = Path(args.output)
    if out.exists() and any(out.iterdir()):
        sys.exit(f"{out} is not empty; move it away first")
    results = REPO / "experiments/corpus-build/results" / run_id
    results.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    stats: dict = {}
    splits: dict = {}
    for split in SPLITS:
        for source in SOURCES:
            t = load(Path(args.input), split, source, args.limit)
            if t is None:
                continue
            shards = build_one(t, source, out / split / source, stats)
            splits.setdefault(split, {})[source] = {
                "docs": sum(s["docs"] for s in shards), "chars": sum(s["chars"] for s in shards),
                "words": sum(s["words"] for s in shards), "shards": shards}
            log(f"{split}/{source}: {splits[split][source]['docs']:,} documents, {len(shards)} shards")
    train = splits["train"]
    mix_chars = sum(WEIGHTS[s] * v["chars"] for s, v in train.items())
    manifest = {
        "name": f"corpus-{VERSION}", "built": started.isoformat(timespec="seconds"), "run": run_id, "label": args.label,
        "builder": "corpus/hubor_corpus/build.py", "git": git,
        "versions": {"python": sys.version.split()[0], "platform": platform.platform(), "pyarrow": pa.__version__},
        "input": str(args.input),
        "pipeline": [{"step": step, "experiment": f"experiments/{exp}", "run": run} for step, exp, run in PIPELINE],
        "held_out_ids": HELD_OUT_IDS,
        "order": "ascending blake2b-64 of 'order:' + id, within each split and source",
        "schema": {"id": "source document id", "source": "fineweb2_hq, wikipedia or parlamint", "url": "page URL",
                   "date": "crawl date (web) or sitting day (ParlaMint)", "text": "document text",
                   "chars": "Unicode characters of text", "words": "whitespace-separated tokens of text",
                   "quality_score": "FineWeb2-HQ classifier score (web only)"},
        "text_changes": {"parlamint_sentence_spaces_added": stats.get("parlamint_sentence_spaces_added", 0)},
        "sources": {s: {**SOURCE_INFO[s], "weight": WEIGHTS[s]} for s in SOURCES},
        "train_mix": {s: {"weight": WEIGHTS[s], "chars": v["chars"], "share_of_mix": round(WEIGHTS[s] * v["chars"] / mix_chars, 4)}
                      for s, v in train.items()},
        "splits": splits,
    }
    manifest["train_mix"]["weighted_chars"] = mix_chars
    text = json.dumps(manifest, indent=2, ensure_ascii=False) + "\n"
    (out / "MANIFEST.json").write_text(text, encoding="utf-8")
    (results / "MANIFEST.json").write_text(text, encoding="utf-8")
    if not args.limit:
        dest = REPO / "corpus/manifests" / f"corpus-{VERSION}.json"
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(out / "MANIFEST.json", dest)
    md = [f"# Corpus build {run_id}", "", args.label, "", f"Commit {git['commit'][:10]}{' (dirty)' if git['dirty'] else ''}; "
          f"{time.time() - t0:.0f} s. ParlaMint sentence spaces added: {stats.get('parlamint_sentence_spaces_added', 0):,}.", "",
          "| Split | Source | Documents | Words | Characters | Shards | Bytes |", "|---|---|---|---|---|---|---|"]
    for split, by in splits.items():
        for source, v in by.items():
            md.append(f"| {split} | {source} | {v['docs']:,} | {v['words']:,} | {v['chars']:,} | {len(v['shards'])} | "
                      f"{sum(s['bytes'] for s in v['shards']):,} |")
    md += ["", "Train mix (weight × characters): " + ", ".join(
        f"{s} ×{v['weight']} = {v['share_of_mix']:.1%}" for s, v in manifest["train_mix"].items() if isinstance(v, dict))
           + f"; {mix_chars:,} weighted characters."]
    (results / "summary.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    log(f"done: {out}")


if __name__ == "__main__":
    main()
