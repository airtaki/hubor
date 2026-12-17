"""Held-out sets (phase 4.7 of PLAN.md): validation, test and a fresh set, kept out of all training.

    uv run python -I -m hubor_corpus.split wiki-created
    uv run python -I -m hubor_corpus.split run --label "..."
    uv run python -I -m hubor_corpus.split overlap --split <run>

`wiki-created` reads the Wikipedia stub-meta-history dump (every revision's metadata, no text) and
writes each main-namespace page's creation time: the timestamp of its earliest revision.
`run` puts every document of the corpus in one split. Wikipedia articles created after the newest
compared large model was published form the fresh set (phase 10). Every other document goes by a hash
of its id: the same document lands in the same split in every corpus version. Two more passes drop
from web train every document that holds at least half of a held-out web document's 13-word
sequences: near copies (recrawls, rewrapped or repunctuated copies, syndicated news) that paragraph
dedup cannot see. Sequences found in 100 or more train documents (boilerplate), or in 3 or more other
train pages of the held-out document's own site (the site's menu, sidebar or footer), do not count. Train keeps the file layout of the input; the held-out sets are one file per source.
`overlap` measures how many 13-word sequences of each held-out set also occur in train. It reports
and removes nothing.
Method and results: experiments/corpus-split/RESULTS.md.
"""

from __future__ import annotations

import argparse
import collections
import concurrent.futures
import datetime
import hashlib
import html
import json
import multiprocessing
import os
import platform
import re
import subprocess
import sys
import time
import zlib
from collections.abc import Iterable, Iterator
from pathlib import Path

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

from hubor_corpus.dedup import git_info, log, pct
from hubor_corpus.rules import host_of

REPO = Path(__file__).resolve().parents[2]
DATA = Path.home() / "data/hubor"
POLITICS_V1 = DATA / "work/politics/v1"
OUTPUT = DATA / "work/split/v1"
STUB = DATA / "raw/wikipedia/huwiki-20261201-stub-meta-history.xml.gz"
CREATED = DATA / "work/split/wiki-created-20261201.parquet"
SOURCES = ("fineweb2_hq", "wikipedia", "parlamint")
SPLITS = ("train", "validation", "test", "fresh")
HELD_OUT = ("validation", "test", "fresh")
# Share of each source per held-out split, by the hash of the document id: [0, v) validation,
# [v, v + t) test, the rest train.
SHARES = {"fineweb2_hq": (0.001, 0.001), "wikipedia": (0.005, 0.005), "parlamint": (0.01, 0.01)}
# Wikipedia articles created at or after this time form the fresh set. The newest compared model is
# Qwen3.8-27B: its weights were uploaded to Hugging Face on 2026-08-13 (the repo's commit history);
# Gemma 4 was published on 2026-04-02. A model's training text predates its publication.
FRESH_FROM = "2026-08-14T00:00:00Z"
NGRAM = 13
# Web train documents holding at least this share of a validation or test web document's distinct
# 13-word sequences are dropped. Wikipedia and the fresh set are not used: what they share with train
# is article templates (species, Olympic teams, satellites), not copies. Wikipedia and ParlaMint train
# documents are never dropped: when a web page copies them, they are the original.
COPY_SHARE = 0.5
COPY_SOURCES = ("fineweb2_hq",)
COPY_SPLITS = ("validation", "test")
DROP_FROM = ("fineweb2_hq",)
# A sequence found in this many train documents or more is a site template or boilerplate (the same
# limit as for paragraphs in step 4.5) and does not count. A held-out document with fewer remaining
# sequences is too short to judge.
BOILERPLATE_DOCS = 100
MIN_HELD_SEQUENCES = 20
# A sequence of a held-out page found in this many other train pages (other URLs) of the same site is
# the site's template: its menu, sidebar or footer. A recrawl of the page itself has the same URL.
SITE_TEMPLATE_PAGES = 3
WORD_RE = re.compile(r"\w+")
TAG_RE = re.compile(rb"<(title|ns|timestamp)>([^<]*)</")


def unit(doc_id: str) -> float:
    """A stable number in [0, 1) for a document id."""
    h = hashlib.blake2b(("split:" + doc_id).encode(), digest_size=8).digest()
    return int.from_bytes(h, "big") / 2**64


def split_of(doc_id: str, source: str, created: str | None = None) -> str:
    if source == "wikipedia" and created is not None and created >= FRESH_FROM:
        return "fresh"
    v, t = SHARES[source]
    u = unit(doc_id)
    return "validation" if u < v else "test" if u < v + t else "train"


# ------------------------------------------------------------------------------------ wiki-created

def page_created(lines: Iterable[bytes]) -> Iterator[tuple[str, str]]:
    """(title, earliest revision timestamp) for each main-namespace page, from the dump's
    <title>, <ns> and <timestamp> lines in order."""
    title, ns, first = None, None, None
    for line in lines:
        m = TAG_RE.search(line)
        if not m:
            continue
        tag, value = m.group(1), m.group(2).decode()
        if tag == b"title":
            if title is not None and ns == "0" and first is not None:
                yield title, first
            title, ns, first = html.unescape(value), None, None
        elif tag == b"ns":
            ns = value
        elif first is None or value < first:
            first = value
    if title is not None and ns == "0" and first is not None:
        yield title, first


def wiki_created(args: argparse.Namespace) -> None:
    t0 = time.time()
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    gz = subprocess.Popen(["gzip", "-dc", str(args.stub)], stdout=subprocess.PIPE)
    grep = subprocess.Popen(["grep", "-E", "<(title|ns|timestamp)>"], stdin=gz.stdout, stdout=subprocess.PIPE,
                            env={**os.environ, "LC_ALL": "C"})
    gz.stdout.close()
    titles, created = [], []
    for title, first in page_created(grep.stdout):
        titles.append(title)
        created.append(first)
    if grep.wait() != 0 or gz.wait() != 0:
        sys.exit("reading the stub dump failed")
    pq.write_table(pa.table({"title": titles, "created": created}), out, compression="zstd")
    log(f"{len(titles):,} main-namespace pages in {time.time() - t0:.0f} s -> {out}")


# ------------------------------------------------------------------------------------ run

_W: dict = {}


def init_run(created_path: str) -> None:
    t = pq.read_table(created_path)
    _W["created"] = dict(zip(t["title"].to_pylist(), t["created"].to_pylist()))


def splits_of(t: pa.Table, source: str) -> tuple[list[str], int]:
    created = _W["created"]
    splits = []
    missing = 0
    for i in t["id"].to_pylist():
        c = None
        if source == "wikipedia":
            c = created.get(i.removeprefix("huwiki:"))
            missing += c is None
        splits.append(split_of(i, source, c))
    return splits, missing


def run_task(job: tuple[str, str]) -> tuple[str, str, dict, dict]:
    """Pass 1: the held-out documents of one file, and counts per split."""
    path, source = job
    t = pq.read_table(path)
    splits, missing = splits_of(t, source)
    col = pa.array(splits)
    held = {s: t.filter(pc.equal(col, s)) for s in HELD_OUT}
    chars = t["chars"].to_pylist()
    stats = collections.Counter()
    for s, c in zip(splits, chars):
        stats[(s, "docs")] += 1
        stats[(s, "chars")] += c
    stats[("missing_created", "docs")] += missing
    return source, path, {s: h for s, h in held.items() if h.num_rows}, stats


def copied(grams: set[int], index: dict[int, tuple[int, ...]], held_n: list[int],
           min_share: float = COPY_SHARE) -> tuple[int, float] | None:
    """The held-out document of which this text holds the largest share of distinct sequences, if that
    share reaches min_share."""
    counts: collections.Counter = collections.Counter()
    for g in grams:
        for d in index.get(g, ()):
            counts[d] += 1
    best = max(((c / held_n[d], d) for d, c in counts.items()), default=None)
    if best is None or best[0] < min_share:
        return None
    return best[1], best[0]


def init_count(created_path: str, index_path: str) -> None:
    init_run(created_path)
    t = pq.read_table(index_path)
    pages: dict[int, tuple[tuple[str, str], ...]] = {}
    for g, h, u in zip(t["g"].to_pylist(), t["host"].to_pylist(), t["url"].to_pylist()):
        pages[g] = pages.get(g, ()) + ((h, u),)
    _W["pages"] = pages


def count_task(job: tuple[str, str, str]) -> tuple[collections.Counter, collections.Counter]:
    """Pass 2: in how many train documents each held-out web sequence occurs, and in how many other
    train pages of the held-out page's own site."""
    path, source, _ = job
    t = pq.read_table(path, columns=["id", "url", "text"])
    splits, _ = splits_of(t, source)
    pages = _W["pages"]
    counts: collections.Counter = collections.Counter()
    site: collections.Counter = collections.Counter()
    for url, text, s in zip(t["url"].to_pylist(), t["text"].to_pylist(), splits):
        if s != "train":
            continue
        found = [g for g in set(ngrams(words(text))) if g in pages]
        counts.update(found)
        host = host_of(url)
        for g in found:
            for h, u in pages[g]:
                if h == host and u != url:
                    site[(g, h)] += 1
    return counts, site


def init_train(created_path: str, index_path: str) -> None:
    init_run(created_path)
    t = pq.read_table(index_path)
    index: dict[int, tuple[int, ...]] = {}
    for g, d in zip(t["g"].to_pylist(), t["doc"].to_pylist()):
        index[g] = index.get(g, ()) + (d,)
    _W["index"] = index
    _W["held_n"] = json.loads(Path(index_path).with_suffix(".json").read_text())


def train_task(job: tuple[str, str, str]) -> tuple[str, list, dict]:
    """Pass 3: write the train documents of one file, without near copies of held-out web documents."""
    path, source, train_dir = job
    t = pq.read_table(path)
    splits, _ = splits_of(t, source)
    t = t.filter(pc.equal(pa.array(splits), "train"))
    index, held_n = _W["index"], _W["held_n"]
    keep, dropped = [], []
    for i, u, text, c in zip(t["id"].to_pylist(), t["url"].to_pylist(), t["text"].to_pylist(), t["chars"].to_pylist()):
        hit = copied(set(ngrams(words(text))), index, held_n) if source in DROP_FROM else None
        keep.append(hit is None)
        if hit is not None:
            dropped.append((source, i, u, c, hit[0], round(hit[1], 3)))
    pq.write_table(t.filter(pa.array(keep, pa.bool_())), Path(train_dir) / Path(path).name, compression="zstd")
    stats = collections.Counter({("train_copies", "docs"): len(dropped), ("train_copies", "chars"): sum(d[3] for d in dropped)})
    return source, dropped, stats


def run(args: argparse.Namespace) -> None:
    started = datetime.datetime.now()
    run_id = started.strftime("%Y-%m-%d-%H%M%S")
    results = REPO / "experiments/corpus-split/results" / run_id
    out = Path(args.output)
    if out.exists() and any(out.iterdir()):
        sys.exit(f"{out} is not empty; move it away first")
    results.mkdir(parents=True, exist_ok=True)
    jobs = []
    for src in SOURCES:
        (out / "train" / src).mkdir(parents=True, exist_ok=True)
        files = sorted((Path(args.input) / src).glob("*.parquet"))
        if args.limit:
            files = files[:args.limit]
        jobs += [(str(f), src, str(out / "train" / src)) for f in files]
    t0 = time.time()
    held: dict = collections.defaultdict(list)
    tot = collections.Counter()
    with concurrent.futures.ProcessPoolExecutor(args.workers or os.cpu_count(), mp_context=multiprocessing.get_context("spawn"),
                                                initializer=init_run, initargs=(str(args.created),)) as pool:
        for src, path, h, stats in pool.map(run_task, [j[:2] for j in jobs], chunksize=4):
            for s, table in h.items():
                held[(s, src)].append((path, table))
            for (s, k), v in stats.items():
                tot[(src, s, k)] += v
    for s in HELD_OUT:
        (out / s).mkdir(parents=True, exist_ok=True)
        for src in SOURCES:
            parts = [table for _, table in sorted(held.get((s, src), []), key=lambda x: x[0])]
            if parts:
                pq.write_table(pa.concat_tables(parts), out / s / f"{src}.parquet", compression="zstd")
    t1 = time.time()
    # Pass 2: count in how many train documents each sequence of the held-out web documents occurs.
    held_grams = []
    for s in COPY_SPLITS:
        for src in COPY_SOURCES:
            for _, table in sorted(held.get((s, src), []), key=lambda x: x[0]):
                for i, u, text in zip(table["id"].to_pylist(), table["url"].to_pylist(), table["text"].to_pylist()):
                    held_grams.append(((s, src, i), host_of(u), u, set(ngrams(words(text)))))
    work = DATA / "work/split" / f"index-{run_id}"
    work.mkdir(parents=True, exist_ok=True)
    pg, ph, pu = [], [], []
    for _, h, u, grams in held_grams:
        pg += grams
        ph += [h] * len(grams)
        pu += [u] * len(grams)
    pq.write_table(pa.table({"g": pa.array(pg, pa.int64()), "host": ph, "url": pu}), work / "pages.parquet")
    all_grams = set(pg)
    del pg, ph, pu
    seen: collections.Counter = collections.Counter()
    site: collections.Counter = collections.Counter()
    with concurrent.futures.ProcessPoolExecutor(args.workers or os.cpu_count(), mp_context=multiprocessing.get_context("spawn"),
                                                initializer=init_count, initargs=(str(args.created), str(work / "pages.parquet"))) as pool:
        for c, st in pool.map(count_task, jobs, chunksize=4):
            seen.update(c)
            site.update(st)
    boiler = {g for g, n in seen.items() if n >= BOILERPLATE_DOCS}
    site_template = {k for k, n in site.items() if n >= SITE_TEMPLATE_PAGES}
    t2 = time.time()
    # Pass 3: index the remaining sequences, then write train without copies.
    held_ids, held_n, pairs_g, pairs_d = [], [], [], []
    too_short = 0
    for key, h, _, grams in held_grams:
        grams = {g for g in grams if g not in boiler and (g, h) not in site_template}
        if len(grams) < MIN_HELD_SEQUENCES:
            too_short += 1
            continue
        d = len(held_ids)
        held_ids.append(key)
        held_n.append(len(grams))
        pairs_g += grams
        pairs_d += [d] * len(grams)
    pq.write_table(pa.table({"g": pa.array(pairs_g, pa.int64()), "doc": pa.array(pairs_d, pa.int32())}), work / "held.parquet")
    (work / "held.json").write_text(json.dumps(held_n))
    log(f"passes 1-2 done in {t2 - t0:.0f} s; {len(boiler):,} of {len(all_grams):,} sequences are boilerplate, "
        f"{len(site_template):,} site template; "
        f"index of {len(held_ids):,} held-out web documents ({too_short:,} too short)")
    dropped = []
    with concurrent.futures.ProcessPoolExecutor(args.workers or os.cpu_count(), mp_context=multiprocessing.get_context("spawn"),
                                                initializer=init_train, initargs=(str(args.created), str(work / "held.parquet"))) as pool:
        for src, d, stats in pool.map(train_task, jobs, chunksize=4):
            dropped += d
            for (s, k), v in stats.items():
                tot[(src, s, k)] += v
                tot[(src, "train", k)] -= v
    dropped.sort(key=lambda r: (r[4], r[1]))
    per_held = collections.Counter(r[4] for r in dropped)
    (results / "train-copies.tsv").write_text(
        "held_split\theld_id\tshare\ttrain_source\ttrain_id\ttrain_url\ttrain_chars\n"
        + "".join(f"{held_ids[h][0]}\t{held_ids[h][2]}\t{sh}\t{src}\t{i}\t{u}\t{c}\n" for src, i, u, c, h, sh in dropped),
        encoding="utf-8")
    fresh = held.get(("fresh", "wikipedia"), [])
    created = pq.read_table(args.created)
    cmap = dict(zip(created["title"].to_pylist(), created["created"].to_pylist()))
    rows = sorted((cmap[i.removeprefix("huwiki:")], i.removeprefix("huwiki:"), c)
                  for _, table in fresh for i, c in zip(table["id"].to_pylist(), table["chars"].to_pylist()))
    (results / "fresh-articles.tsv").write_text("created\ttitle\tchars\n" + "".join(f"{a}\t{b}\t{c}\n" for a, b, c in rows),
                                                encoding="utf-8")
    run_info = {"id": run_id, "label": args.label, "startedAt": started.isoformat(timespec="seconds"),
                "finishedAt": datetime.datetime.now().isoformat(timespec="seconds"),
                "input": str(args.input), "output": str(out), "created": str(args.created),
                "settings": {"shares": SHARES, "fresh_from": FRESH_FROM, "hash": "blake2b-64 of 'split:' + id",
                             "ngram": NGRAM, "copy_share": COPY_SHARE, "copy_sources": COPY_SOURCES, "copy_splits": COPY_SPLITS,
                             "drop_from": DROP_FROM, "boilerplate_docs": BOILERPLATE_DOCS, "site_template_pages": SITE_TEMPLATE_PAGES,
                             "min_held_sequences": MIN_HELD_SEQUENCES},
                "timingsSeconds": {"pass1": round(t1 - t0, 1), "pass2": round(t2 - t1, 1), "pass3": round(time.time() - t2, 1)},
                "versions": {"python": sys.version.split()[0], "platform": platform.platform(), "pyarrow": pa.__version__},
                "git": git_info()}
    stats = {f"{a}|{b}|{c}": v for (a, b, c), v in sorted(tot.items())}
    (results / "run.json").write_text(json.dumps(run_info, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (results / "stats.json").write_text(json.dumps(stats, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    md = [f"# Corpus split {run_id}", "", args.label or "", "",
          f"Fresh set: Wikipedia articles created at or after {FRESH_FROM}. "
          f"Wikipedia documents without a creation time: {tot[('wikipedia', 'missing_created', 'docs')]:,}.", "",
          "| Source | Split | Documents | Characters | Share of the source's characters |", "|---|---|---|---|---|"]
    rows_of = SPLITS + ("train_copies",)
    for src in SOURCES:
        all_chars = sum(tot[(src, s, "chars")] for s in rows_of)
        for s in rows_of:
            if tot[(src, s, "docs")]:
                md.append(f"| {src} | {s} | {tot[(src, s, 'docs')]:,} | {tot[(src, s, 'chars')]:,} | "
                          f"{pct(tot[(src, s, 'chars')], all_chars)} |")
    md += ["", f"`train_copies`: web train documents dropped because they hold at least {COPY_SHARE:.0%} of the distinct "
           f"{NGRAM}-word sequences of a validation or test web document. Sequences in {BOILERPLATE_DOCS} or more train "
           f"documents ({len(boiler):,} of {len(all_grams):,}), or in {SITE_TEMPLATE_PAGES} or more other train pages of the "
           f"held-out page's own site ({len(site_template):,} sequence-site pairs), do not count; "
           f"{len(held_ids):,} held-out documents indexed, "
           f"{too_short:,} with fewer than {MIN_HELD_SEQUENCES} remaining sequences left out. "
           f"{len(per_held):,} held-out documents have copies; copies per document: "
           f"{json.dumps(dict(sorted(collections.Counter(per_held.values()).items())))}.", "",
           "Held-out documents with the most copies:", "", "| Copies | Split | Id |", "|---|---|---|"]
    md += [f"| {n} | {held_ids[h][0]} | `{held_ids[h][2]}` |" for h, n in per_held.most_common(15)]
    md += ["", f"Timings (s): {json.dumps(run_info['timingsSeconds'])}"]
    (results / "summary.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    log(f"done: {results}")


# ------------------------------------------------------------------------------------ overlap

def words(text: str) -> list[int]:
    return [zlib.crc32(w.encode()) for w in WORD_RE.findall(text.lower())]


def ngrams(ws: list[int], n: int = NGRAM) -> Iterator[int]:
    """Hashes of the n-word sequences. A tuple of ints hashes the same in every process."""
    for i in range(len(ws) - n + 1):
        yield hash(tuple(ws[i:i + n]))


def init_overlap(held_path: str) -> None:
    _W["held"] = frozenset(pq.read_table(held_path)["h"].to_pylist())


def overlap_task(path: str) -> set[int]:
    held = _W["held"]
    found = set()
    for text in pq.read_table(path, columns=["text"])["text"].to_pylist():
        for h in ngrams(words(text)):
            if h in held:
                found.add(h)
    return found


def overlap(args: argparse.Namespace) -> None:
    started = datetime.datetime.now()
    split_dir = Path(args.input)
    results = REPO / "experiments/corpus-split/results" / args.split
    work = DATA / "work/split" / f"overlap-{args.split}"
    work.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    docs = []  # (split, source, id, set of n-gram hashes)
    for s in HELD_OUT:
        for f in sorted((split_dir / s).glob("*.parquet")):
            t = pq.read_table(f, columns=["id", "text"])
            for i, text in zip(t["id"].to_pylist(), t["text"].to_pylist()):
                docs.append((s, f.stem, i, set(ngrams(words(text)))))
    all_held = set().union(*(d[3] for d in docs))
    pq.write_table(pa.table({"h": pa.array(sorted(all_held), pa.int64())}), work / "held.parquet")
    log(f"{len(docs):,} held-out documents, {len(all_held):,} distinct {NGRAM}-grams")
    files = [str(f) for src in SOURCES for f in sorted((split_dir / "train" / src).glob("*.parquet"))]
    if args.limit:
        files = files[:args.limit]
    found: set[int] = set()
    with concurrent.futures.ProcessPoolExecutor(args.workers or os.cpu_count(), mp_context=multiprocessing.get_context("spawn"),
                                                initializer=init_overlap, initargs=(str(work / "held.parquet"),)) as pool:
        for r in pool.map(overlap_task, files, chunksize=4):
            found |= r
    tot = collections.Counter()
    worst = []
    for s, src, i, grams in docs:
        hit = len(grams & found)
        tot[(s, src, "grams")] += len(grams)
        tot[(s, src, "hits")] += hit
        tot[(s, src, "docs")] += 1
        tot[(s, src, "docs_any")] += hit > 0
        tot[(s, src, "docs_half")] += bool(grams) and hit * 2 >= len(grams)
        if grams:
            worst.append((hit / len(grams), len(grams), s, src, i))
    worst.sort(reverse=True)
    pq.write_table(pa.table({"split": [d[0] for d in docs], "source": [d[1] for d in docs], "id": [d[2] for d in docs],
                             "grams": [len(d[3]) for d in docs], "shared": [len(d[3] & found) for d in docs]}),
                   work / "documents.parquet", compression="zstd")
    run_info = {"split": args.split, "startedAt": started.isoformat(timespec="seconds"),
                "finishedAt": datetime.datetime.now().isoformat(timespec="seconds"), "train_files": len(files),
                "ngram": NGRAM, "timingsSeconds": {"overlap": round(time.time() - t0, 1)}, "git": git_info()}
    (results / "overlap.json").write_text(json.dumps({"run": run_info, "stats": {f"{a}|{b}|{c}": v for (a, b, c), v in sorted(tot.items())}},
                                                     indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    md = [f"# Overlap of held-out sets with train, split {args.split}", "",
          f"Distinct {NGRAM}-word sequences (lower case, `\\w+` words) of each held-out document, and how many of them "
          f"also occur anywhere in train ({len(files)} files). Nothing is removed.", "",
          "| Split | Source | Documents | With any shared sequence | Half or more shared | Sequences | Shared |",
          "|---|---|---|---|---|---|---|"]
    for s in HELD_OUT:
        for src in SOURCES:
            if tot[(s, src, "docs")]:
                md.append(f"| {s} | {src} | {tot[(s, src, 'docs')]:,} | {pct(tot[(s, src, 'docs_any')], tot[(s, src, 'docs')])} | "
                          f"{pct(tot[(s, src, 'docs_half')], tot[(s, src, 'docs')])} | {tot[(s, src, 'grams')]:,} | "
                          f"{pct(tot[(s, src, 'hits')], tot[(s, src, 'grams')])} |")
    md += ["", "Documents with the highest shared share (at least 20 sequences):", "",
           "| Shared | Sequences | Split | Source | Id |", "|---|---|---|---|---|"]
    md += [f"| {r:.0%} | {n:,} | {s} | {src} | `{i}` |" for r, n, s, src, i in [w for w in worst if w[1] >= 20][:30]]
    md += ["", f"Timings (s): {json.dumps(run_info['timingsSeconds'])}"]
    (results / "overlap.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    log(f"done: {results / 'overlap.md'}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(required=True)
    w = sub.add_parser("wiki-created", help="creation time of each Wikipedia page from the stub dump")
    w.add_argument("--stub", default=str(STUB))
    w.add_argument("--output", default=str(CREATED))
    w.set_defaults(func=wiki_created)
    r = sub.add_parser("run", help="put every document in a split")
    r.add_argument("--input", default=str(POLITICS_V1))
    r.add_argument("--output", default=str(OUTPUT))
    r.add_argument("--created", default=str(CREATED))
    r.add_argument("--label", default="")
    r.add_argument("--limit", type=int, default=None, help="only the first N files per source (smoke test)")
    r.add_argument("--workers", type=int, default=None)
    r.set_defaults(func=run)
    o = sub.add_parser("overlap", help="share of held-out 13-word sequences that also occur in train")
    o.add_argument("--split", required=True, help="the run id of the split")
    o.add_argument("--input", default=str(OUTPUT))
    o.add_argument("--limit", type=int, default=None, help="only the first N train files (smoke test)")
    o.add_argument("--workers", type=int, default=None)
    o.set_defaults(func=overlap)
    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
