"""Cleaning step of the corpus (phase 4.3 of PLAN.md).

Two commands, run from the repo root:

    uv run python -I -m hubor_corpus.clean candidates --hq-files 000_00000,000_00001,000_00002
    uv run python -I -m hubor_corpus.clean run --sources hq,wiki,parlamint --label "..." [--hq-files ...]

`candidates` counts the lines repeated across FineWeb2-HQ documents, for the reviewed boilerplate
list (corpus/lists/boilerplate-lines.tsv). `run` cleans the sources of corpus v1 into Parquet shards
under ~/data/hubor/work/clean/<id>/<source>/; counts per rule go to experiments/corpus-clean/results/<id>/,
and samples of what was removed, which hold third-party text, to ~/data/hubor/work/corpus-clean/<id>/.
"""

from __future__ import annotations

import argparse
import collections
import concurrent.futures
import datetime
import hashlib
import heapq
import json
import multiprocessing
import os
import platform
import subprocess
import sys
import time
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import Any

import mwparserfromhell
import pyarrow as pa
import pyarrow.parquet as pq

from hubor_corpus import parlamint, wiki
from hubor_corpus.rules import LISTS, Result, Rules, Settings, clean_text, host_of, line_key, normalize_unicode

REPO = Path(__file__).resolve().parents[2]
DATA = Path.home() / "data/hubor"
RAW = DATA / "raw"
HQ_DIR = RAW / "fineweb2-hq/hun_Latn"
WIKI_DUMP = RAW / "wikipedia/huwiki-latest-pages-articles.xml.bz2"
PARLAMINT_DIR = RAW / "parlamint/extracted"
EXCERPT = 1500
SAMPLES = 20
BEFORE_AFTER = 30
WIKI_BATCH = 400

SCHEMA = pa.schema([
    ("id", pa.string()), ("source", pa.string()), ("url", pa.string()), ("date", pa.string()),
    ("text", pa.string()), ("chars", pa.int64()), ("quality_score", pa.float64()),
    ("old_spelling", pa.bool_()), ("news_alignment", pa.string()), ("encoding_repaired", pa.bool_()),
])


def log(msg: str) -> None:
    print(f"[{datetime.datetime.now():%H:%M:%S}] {msg}", flush=True)


def rank(doc_id: str) -> int:
    """A stable pseudo-random rank, so samples do not depend on the order workers finish."""
    return int.from_bytes(hashlib.blake2b(doc_id.encode(), digest_size=8).digest(), "big")


# ------------------------------------------------------------------------------------ worker side

_W: dict[str, Any] = {}


def init_worker(settings: dict, out_dir: str) -> None:
    _W["rules"] = Rules.load(Settings(**settings))
    _W["out"] = Path(out_dir)


class Collector:
    """Counts, kept documents and review samples of one task."""

    def __init__(self, source: str):
        self.source = source
        self.stats: collections.Counter = collections.Counter()
        self.rows: list[dict] = []
        self.dropped: dict[str, list] = collections.defaultdict(list)
        self.changed: list = []
        self.removed_lines: collections.Counter = collections.Counter()

    def add(self, doc: dict, raw_text: str, r: Result, extra: dict | None = None) -> None:
        s = self.stats
        s["docs_in"] += 1
        s["chars_in"] += len(raw_text)
        s.update(r.counts)
        self.removed_lines.update(line_key(x) for x in r.removed_lines)
        k = rank(doc["id"])
        if r.text is None:
            s[f"dropped_{r.dropped}"] += 1
            s[f"dropped_chars_{r.dropped}"] += len(raw_text)
            self.dropped[r.dropped].append((k, doc["id"], doc.get("url"), raw_text[:EXCERPT]))
            return
        s["docs_out"] += 1
        s["chars_out"] += len(r.text)
        s["old_spelling"] += r.flags["old_spelling"]
        if r.flags["news_alignment"]:
            s[f"news_{r.flags['news_alignment']}"] += 1
        if r.counts["boilerplate_lines"] or r.counts["json_lines"] or r.counts["wiki_edit_links"] or r.counts["emails_masked"] or r.counts["phones_masked"] or r.flags["encoding_repaired"]:
            s["docs_changed"] += 1
            self.changed.append((k, doc["id"], doc.get("url"), raw_text[:EXCERPT], r.text[:EXCERPT]))
        self.rows.append({
            "id": doc["id"], "source": self.source, "url": doc.get("url"), "date": doc.get("date"),
            "text": r.text, "chars": len(r.text), "quality_score": (extra or {}).get("quality_score"),
            "old_spelling": r.flags["old_spelling"], "news_alignment": r.flags["news_alignment"],
            "encoding_repaired": r.flags["encoding_repaired"],
        })

    def finish(self, part: str) -> dict:
        if self.rows:
            path = _W["out"] / self.source / f"part-{part}.parquet"
            path.parent.mkdir(parents=True, exist_ok=True)
            pq.write_table(pa.Table.from_pylist(self.rows, schema=SCHEMA), path, compression="zstd")
        return {
            "source": self.source, "stats": self.stats,
            "dropped": {k: heapq.nsmallest(SAMPLES, v) for k, v in self.dropped.items()},
            "changed": heapq.nsmallest(BEFORE_AFTER, self.changed),
            "removed_lines": self.removed_lines,
        }


def hq_task(args: tuple[str, int]) -> dict:
    path, rg = args
    col = Collector("fineweb2_hq")
    table = pq.ParquetFile(path).read_row_group(rg, columns=["id", "url", "date", "text", "quality_score"])
    for doc in table.to_pylist():
        col.add(doc, doc["text"], clean_text(doc["text"], _W["rules"], doc["url"]),
                {"quality_score": doc["quality_score"]})
    return col.finish(f"{Path(path).stem}-{rg:03d}")


def wiki_task(args: tuple[int, list[tuple[str, str]]]) -> dict:
    batch_no, pages = args
    col = Collector("wikipedia")
    for title, wikitext in pages:
        col.stats["wikitext_chars"] += len(wikitext)
        doc = {"id": f"huwiki:{title}", "url": "https://hu.wikipedia.org/wiki/" + title.replace(" ", "_")}
        text, reason = wiki.extract(title, wikitext)
        if text is None:
            col.stats["pages"] += 1
            col.stats[f"skipped_{reason}"] += 1
            col.stats[f"skipped_wikitext_chars_{reason}"] += len(wikitext)
            continue
        col.stats["pages"] += 1
        col.add(doc, text, clean_text(text, _W["rules"], None, web=False))
    return col.finish(f"{batch_no:05d}")


def parlamint_task(path: str) -> dict:
    col = Collector("parlamint")
    doc, counts = parlamint.read_sitting(Path(path))
    col.stats.update(counts)
    col.add(doc, doc["text"], clean_text(doc["text"], _W["rules"], None, web=False))
    return col.finish(Path(path).stem)


# -------------------------------------------------------------------------------------- main side


def hq_files(names: str | None) -> list[Path]:
    files = sorted(HQ_DIR.glob("*.parquet"))
    if names:
        wanted = {n.strip() for n in names.split(",")}
        files = [f for f in files if f.stem in wanted]
        missing = wanted - {f.stem for f in files}
        if missing:
            sys.exit(f"missing FineWeb2-HQ files: {sorted(missing)}")
    return files


def wiki_batches(limit: int | None) -> Iterator[tuple[int, list]]:
    batch, n = [], 0
    for page in wiki.iter_pages(WIKI_DUMP, limit):
        batch.append(page)
        if len(batch) >= WIKI_BATCH:
            yield n, batch
            batch, n = [], n + 1
    if batch:
        yield n, batch


def git_state() -> dict:
    def git(*a: str) -> str:
        return subprocess.run(["git", *a], cwd=REPO, capture_output=True, text=True).stdout.strip()
    return {"commit": git("rev-parse", "HEAD"), "dirty": bool(git("status", "--porcelain"))}


def sha256(path: Path) -> str | None:
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None


def run(args: argparse.Namespace) -> None:
    started = datetime.datetime.now()
    run_id = started.strftime("%Y-%m-%d-%H%M%S")
    out_dir = Path(args.out).expanduser() if args.out else DATA / "work/clean" / run_id
    results_dir = REPO / "experiments/corpus-clean/results" / run_id
    review_dir = DATA / "work/corpus-clean" / run_id
    if out_dir.exists() and any(out_dir.iterdir()):
        sys.exit(f"output folder is not empty: {out_dir}")
    for d in (out_dir, results_dir, review_dir):
        d.mkdir(parents=True, exist_ok=True)
    sources = [s.strip() for s in args.sources.split(",")]
    settings = {"swear_min_hits": args.swear_min_hits, "swear_share": args.swear_share,
                "min_chars": args.min_chars}
    run_settings = {**settings, "web_rules_sources": ["fineweb2_hq"]}
    log(f"run {run_id}: {sources} -> {out_dir}")

    merged: dict[str, dict] = {}

    def merge(res: dict) -> None:
        m = merged.setdefault(res["source"], {"stats": collections.Counter(), "dropped": collections.defaultdict(list),
                                              "changed": [], "removed_lines": collections.Counter()})
        m["stats"].update(res["stats"])
        for k, v in res["dropped"].items():
            m["dropped"][k] = heapq.nsmallest(SAMPLES, m["dropped"][k] + v)
        m["changed"] = heapq.nsmallest(BEFORE_AFTER, m["changed"] + res["changed"])
        m["removed_lines"].update(res["removed_lines"])

    timings = {}
    ctx = multiprocessing.get_context("spawn")
    with concurrent.futures.ProcessPoolExecutor(args.workers, mp_context=ctx, initializer=init_worker,
                                                initargs=(settings, str(out_dir))) as pool:
        for source in sources:
            t = time.time()
            if source == "hq":
                files = hq_files(args.hq_files)
                tasks = [(str(f), rg) for f in files for rg in range(pq.ParquetFile(f).num_row_groups)]
                log(f"fineweb2_hq: {len(files)} files, {len(tasks)} row groups")
                for i, res in enumerate(pool.map(hq_task, tasks), 1):
                    merge(res)
                    if i % 100 == 0:
                        log(f"fineweb2_hq: {i}/{len(tasks)} row groups")
            elif source == "wiki":
                futures = collections.deque()
                for item in wiki_batches(args.wiki_limit):
                    futures.append(pool.submit(wiki_task, item))
                    while len(futures) > 4 * (args.workers or os.cpu_count() or 4):
                        merge(futures.popleft().result())
                while futures:
                    merge(futures.popleft().result())
            elif source == "parlamint":
                files = parlamint.sitting_files(PARLAMINT_DIR)
                log(f"parlamint: {len(files)} sitting days")
                for res in pool.map(parlamint_task, [str(f) for f in files]):
                    merge(res)
            else:
                sys.exit(f"unknown source: {source}")
            name = {"hq": "fineweb2_hq", "wiki": "wikipedia", "parlamint": "parlamint"}[source]
            timings[name] = round(time.time() - t, 1)
            st = merged.get(name, {}).get("stats", {})
            log(f"{name}: {st.get('docs_in', 0):,} in, {st.get('docs_out', 0):,} out ({timings[name]} s)")

    finished = datetime.datetime.now()
    stats = {name: dict(sorted(m["stats"].items())) for name, m in merged.items()}
    run_info = {
        "id": run_id, "label": args.label,
        "startedAt": started.isoformat(timespec="seconds"), "finishedAt": finished.isoformat(timespec="seconds"),
        "args": {k: str(v) for k, v in vars(args).items() if k != "func"},
        "settings": run_settings, "outDir": str(out_dir), "reviewDir": str(review_dir), "git": git_state(),
        "versions": {"python": sys.version.split()[0], "platform": platform.platform(),
                     "pyarrow": pa.__version__, "mwparserfromhell": mwparserfromhell.__version__},
        "lists": {name: sha256(LISTS / name) for name in ("profanity.tsv", "news-domains.tsv", "boilerplate-lines.tsv")},
        "inputs": {"fineweb2_hq": [f.name for f in hq_files(args.hq_files)] if "hq" in sources else None,
                   "wikipedia": str(WIKI_DUMP) if "wiki" in sources else None,
                   "parlamint": str(PARLAMINT_DIR) if "parlamint" in sources else None},
        "timingsSeconds": timings,
    }
    (results_dir / "run.json").write_text(json.dumps(run_info, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (results_dir / "stats.json").write_text(json.dumps(stats, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (results_dir / "summary.md").write_text(summary(run_info, stats), encoding="utf-8")
    write_review(review_dir, run_id, merged)
    log(f"done: {results_dir}")


def pct(a: float, b: float) -> str:
    return f"{100 * a / b:.2f}%" if b else "–"


def summary(run_info: dict, stats: dict) -> str:
    md = [f"# Corpus cleaning {run_info['id']}", "", run_info["label"] or "", "",
          f"Settings: {json.dumps(run_info['settings'])}. Output: `{run_info['outDir']}`.", ""]
    for name, s in stats.items():
        din, cin = s.get("docs_in", 0), s.get("chars_in", 0)
        md += [f"## {name}", "", "| Measure | Documents | Characters |", "|---|---|---|",
               f"| In | {din:,} | {cin:,} |",
               f"| Out | {s.get('docs_out', 0):,} ({pct(s.get('docs_out', 0), din)}) | "
               f"{s.get('chars_out', 0):,} ({pct(s.get('chars_out', 0), cin)}) |"]
        for key in sorted(k for k in s if k.startswith("dropped_") and not k.startswith("dropped_chars_")):
            reason = key[len("dropped_"):]
            md.append(f"| Dropped: {reason} | {s[key]:,} ({pct(s[key], din)}) | "
                      f"{s.get('dropped_chars_' + reason, 0):,} ({pct(s.get('dropped_chars_' + reason, 0), cin)}) |")
        md.append(f"| Boilerplate lines removed | {s.get('boilerplate_lines', 0):,} lines | "
                  f"{s.get('boilerplate_chars', 0):,} ({pct(s.get('boilerplate_chars', 0), cin)}) |")
        md.append(f"| JSON lines removed | {s.get('json_lines', 0):,} lines | "
                  f"{s.get('json_chars', 0):,} ({pct(s.get('json_chars', 0), cin)}) |")
        md += ["", "| Count | Value |", "|---|---|"]
        for key in ("encoding_repaired", "wiki_edit_links", "emails_masked", "phones_masked", "swear_hits", "docs_changed",
                    "old_spelling"):
            md.append(f"| {key} | {s.get(key, 0):,} |")
        for key in sorted(k for k in s if k.startswith("news_")):
            md.append(f"| {key} | {s[key]:,} ({pct(s[key], s.get('docs_out', 0))} of kept) |")
        if "pages" in s:
            md.append(f"| Wikipedia pages read | {s['pages']:,} |")
            md.append(f"| Wikitext characters | {s.get('wikitext_chars', 0):,} |")
            for key in sorted(k for k in s if k.startswith("skipped_") and "chars" not in k):
                md.append(f"| {key} | {s[key]:,} ({pct(s[key], s['pages'])} of pages) |")
        for key in ("speeches", "foreign_speeches", "foreign_chars", "note_chars"):
            if key in s:
                md.append(f"| {key} | {s[key]:,} |")
        md.append("")
    md.append(f"Timings (s): {json.dumps(run_info['timingsSeconds'])}")
    return "\n".join(md) + "\n"


def write_review(review_dir: Path, run_id: str, merged: dict) -> None:
    md = [f"# Corpus cleaning {run_id}: review samples", "",
          "Third-party text, kept outside the repo. Excerpts are the first 1,500 characters.", ""]
    for name, m in merged.items():
        md += [f"## {name}", "", "### Most removed boilerplate lines", ""]
        md += [f"- {n:,} × “{line[:150]}”" for line, n in m["removed_lines"].most_common(60)] or ["- none"]
        for reason, items in sorted(m["dropped"].items()):
            md += ["", f"### Dropped: {reason}", ""]
            for _k, doc_id, url, excerpt in items:
                md += [f"#### {doc_id}", "", url or "", "", "```text", excerpt, "```", ""]
        md += ["", "### Before and after (documents changed by a rule)", ""]
        for _k, doc_id, url, before, after in m["changed"]:
            md += [f"#### {doc_id}", "", url or "", "", "Before:", "", "```text", before, "```", "",
                   "After:", "", "```text", after, "```", ""]
    (review_dir / "review.md").write_text("\n".join(md) + "\n", encoding="utf-8")


# ------------------------------------------------------------------------------------- candidates


def lines_task(args: tuple[str, int]) -> tuple[collections.Counter, dict]:
    """Document frequency of line keys in one row group, and the hosts of each key (up to 20)."""
    path, rg = args
    table = pq.ParquetFile(path).read_row_group(rg, columns=["url", "text"])
    df: collections.Counter = collections.Counter()
    hosts: dict[str, set] = {}
    for doc in table.to_pylist():
        host = host_of(doc["url"])
        keys = {line_key(x) for x in normalize_unicode(doc["text"]).split("\n")}
        for key in keys:
            if 3 <= len(key) <= 200:
                df[key] += 1
                h = hosts.setdefault(key, set())
                if len(h) < 20:
                    h.add(host)
    return df, hosts


def candidates(args: argparse.Namespace) -> None:
    files = hq_files(args.hq_files)
    tasks = [(str(f), rg) for f in files for rg in range(pq.ParquetFile(f).num_row_groups)]
    log(f"candidates: {len(files)} files, {len(tasks)} row groups")
    df: collections.Counter = collections.Counter()
    hosts: dict[str, set] = collections.defaultdict(set)
    docs = sum(pq.ParquetFile(f).metadata.num_rows for f in files)
    ctx = multiprocessing.get_context("spawn")
    with concurrent.futures.ProcessPoolExecutor(args.workers, mp_context=ctx) as pool:
        for d, h in pool.map(lines_task, tasks):
            df.update(d)
            for k, v in h.items():
                s = hosts[k]
                if len(s) < 20:
                    s.update(v)
    out = Path(args.out).expanduser()
    out.parent.mkdir(parents=True, exist_ok=True)
    rows = [f"# Line candidates from {len(files)} FineWeb2-HQ files ({docs:,} documents): documents, hosts (capped at 20), line",
            "documents\thosts\tline"]
    for key, n in df.most_common(args.top):
        rows.append(f"{n}\t{len(hosts[key])}\t{key}")
    out.write_text("\n".join(rows) + "\n", encoding="utf-8")
    log(f"{len(df):,} distinct lines; top {args.top} written to {out}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(required=True)
    c = sub.add_parser("candidates", help="count repeated lines for the boilerplate list")
    c.add_argument("--hq-files", default="000_00000,000_00001,000_00002")
    c.add_argument("--top", type=int, default=400)
    c.add_argument("--out", default=str(DATA / "work/corpus-clean/boilerplate-candidates.tsv"))
    c.add_argument("--workers", type=int, default=None)
    c.set_defaults(func=candidates)
    r = sub.add_parser("run", help="clean the sources")
    r.add_argument("--sources", default="hq,wiki,parlamint")
    r.add_argument("--hq-files", default=None, help="comma-separated file stems; all files if omitted")
    r.add_argument("--wiki-limit", type=int, default=None)
    r.add_argument("--label", default="")
    r.add_argument("--out", default=None)
    r.add_argument("--workers", type=int, default=None)
    r.add_argument("--swear-min-hits", type=int, default=5)
    r.add_argument("--swear-share", type=float, default=0.01)
    r.add_argument("--min-chars", type=int, default=200)
    r.set_defaults(func=run)
    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
