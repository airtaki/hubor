"""Deduplication across sources (phase 4.5 of PLAN.md).

    uv run python -I -m hubor_corpus.dedup measure --label "..."
    uv run python -I -m hubor_corpus.dedup run --label "..."

`measure` counts, for every paragraph of at least MIN_PARA characters, how many documents of the
selected FineWeb2-HQ, Wikipedia and ParlaMint hold it, and whole documents that are exact copies. It
writes the distribution, projections for candidate thresholds and excerpts of repeated paragraphs for
review. `run` removes repeated paragraphs from the web documents (all copies of boilerplate, all web
copies of what Wikipedia or ParlaMint holds, every copy but one of the rest), drops web documents that
are exact copies, lose half their text or end too short, and drops any document that shares 13 words
in a row with Hubi's own material. Method and results: experiments/corpus-dedup/RESULTS.md.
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
import re
import subprocess
import sys
import time
from pathlib import Path

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

from hubor_corpus.rules import host_of

REPO = Path(__file__).resolve().parents[2]
DATA = Path.home() / "data/hubor"
SOURCES = {  # name -> (input folder, priority: the lowest keeps a shared paragraph)
    "wikipedia": (DATA / "work/clean/v1/wikipedia", 0),
    "parlamint": (DATA / "work/clean/v1/parlamint", 1),
    "fineweb2_hq": (DATA / "work/quality/v1/fineweb2_hq", 2),
}
WEB = 2
MIN_PARA = 100
WS_RE = re.compile(r"\s+")
BUCKETS = [(2, 2), (3, 4), (5, 9), (10, 19), (20, 49), (50, 99), (100, 10**12)]
THRESHOLDS = [5, 10, 20, 50, 100]
TOP_REVIEW = 200
BAND_REVIEW = 15


def log(msg: str) -> None:
    print(f"[{datetime.datetime.now():%H:%M:%S}] {msg}", flush=True)


def key64(s: str) -> int:
    return int.from_bytes(hashlib.blake2b(s.encode(), digest_size=8).digest(), "big", signed=True)


def norm(s: str) -> str:
    return WS_RE.sub(" ", s.strip().lower())


def paragraph_keys(text: str) -> tuple[list[tuple[int, int]], int]:
    """(key, length) of each distinct paragraph of at least MIN_PARA characters, in order, and the
    characters of paragraphs repeated within the same document (counted once per extra copy)."""
    seen: set[int] = set()
    out = []
    intra = 0
    for line in text.split("\n"):
        if len(line.strip()) < MIN_PARA:
            continue
        k = key64(norm(line))
        if k in seen:
            intra += len(line)
            continue
        seen.add(k)
        out.append((k, len(line)))
    return out, intra


def removed_web_copies(web_docs: int, total_docs: int, edited: bool, threshold: int) -> int:
    """How many web copies of a paragraph go: all of them when it is boilerplate (in at least
    `threshold` documents) or when an edited source (Wikipedia, ParlaMint) holds it; otherwise all but
    one."""
    if total_docs >= threshold or edited:
        return web_docs
    return max(web_docs - 1, 0)


def rank(s: str) -> int:
    """A stable pseudo-random order for review samples."""
    return int.from_bytes(hashlib.blake2b(s.encode(), digest_size=8).digest(), "big")


def bucket_of(n: int) -> str:
    for lo, hi in BUCKETS:
        if lo <= n <= hi:
            return f"{lo}" if lo == hi else (f"{lo}+" if hi > 10**9 else f"{lo}-{hi}")
    return "1"


# ------------------------------------------------------------------------------------ worker side


def keys_task(job: tuple[str, int, str, str, int]) -> dict:
    source, prio, path, work, fidx = job
    table = pq.read_table(path, columns=["id", "text"])
    para_rows = {"key": [], "src": [], "doc": [], "chars": []}
    doc_rows = {"key": [], "src": [], "chars": [], "doc": []}
    docs = chars = paras = para_chars = intra = 0
    for doc_id, text in zip(table.column("id").to_pylist(), table.column("text").to_pylist()):
        docs += 1
        chars += len(text)
        doc_rows["key"].append(key64(norm(text)))
        doc_rows["src"].append(prio)
        doc_rows["chars"].append(len(text))
        doc = key64("doc:" + doc_id)
        doc_rows["doc"].append(doc)
        ks, extra = paragraph_keys(text)
        intra += extra
        for k, n in ks:
            para_rows["key"].append(k)
            para_rows["src"].append(prio)
            para_rows["doc"].append(doc)
            para_rows["chars"].append(n)
            paras += 1
            para_chars += n
    stem = f"{source}-{Path(path).stem}"
    pq.write_table(pa.table({"key": pa.array(para_rows["key"], pa.int64()), "src": pa.array(para_rows["src"], pa.int8()),
                             "doc": pa.array(para_rows["doc"], pa.int64()), "chars": pa.array(para_rows["chars"], pa.int32()),
                             "file": pa.array([fidx] * len(para_rows["key"]), pa.int32())}),
                   Path(work) / "paragraphs" / f"{stem}.parquet")
    pq.write_table(pa.table({"key": pa.array(doc_rows["key"], pa.int64()), "src": pa.array(doc_rows["src"], pa.int8()),
                             "chars": pa.array(doc_rows["chars"], pa.int64()), "doc": pa.array(doc_rows["doc"], pa.int64()),
                             "file": pa.array([fidx] * len(doc_rows["key"]), pa.int32())}),
                   Path(work) / "documents" / f"{stem}.parquet")
    return {"source": source, "docs": docs, "chars": chars, "paragraphs": paras, "paragraph_chars": para_chars,
            "intra_doc_repeat_chars": intra}


def examples_task(job: tuple[str, str, frozenset]) -> dict:
    source, path, wanted = job
    cols = ["text", "url"]
    table = pq.read_table(path, columns=cols)
    found: dict[int, list] = {}
    for text, url in zip(table.column("text").to_pylist(), table.column("url").to_pylist()):
        host = host_of(url) if source == "fineweb2_hq" else source
        for line in text.split("\n"):
            if len(line.strip()) < MIN_PARA:
                continue
            k = key64(norm(line))
            if k in wanted:
                e = found.setdefault(k, [line, set()])
                if len(e[1]) < 2000:
                    e[1].add(host)
    return found


# -------------------------------------------------------------------------------------- main side


def git_info() -> dict:
    run = lambda *a: subprocess.run(a, cwd=REPO, capture_output=True, text=True).stdout.strip()
    return {"commit": run("git", "rev-parse", "HEAD"), "dirty": bool(run("git", "status", "--porcelain"))}


def measure(args: argparse.Namespace) -> None:
    started = datetime.datetime.now()
    run_id = started.strftime("%Y-%m-%d-%H%M%S")
    work = DATA / "work/dedup" / run_id
    results = REPO / "experiments/corpus-dedup/results" / run_id
    for d in (work / "paragraphs", work / "documents", results):
        d.mkdir(parents=True, exist_ok=True)
    jobs = []
    for source, (folder, prio) in SOURCES.items():
        files = sorted(Path(folder).glob("*.parquet"))
        if args.limit:
            files = files[:args.limit]
        jobs += [(source, prio, str(f), str(work), len(jobs) + i) for i, f in enumerate(files)]
    workers = args.workers or os.cpu_count() or 4
    ctx = multiprocessing.get_context("spawn")
    timings = {}

    t = time.time()
    per_source: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    with concurrent.futures.ProcessPoolExecutor(workers, mp_context=ctx) as pool:
        for i, r in enumerate(pool.map(keys_task, jobs, chunksize=4), 1):
            per_source[r.pop("source")].update(r)
            if i % 1000 == 0:
                log(f"keys: {i}/{len(jobs)} files")
    timings["keys"] = round(time.time() - t, 1)

    t = time.time()
    paras = pq.read_table(work / "paragraphs")
    paras = paras.append_column("w", pc.cast(pc.equal(paras["src"], 0), pa.int8())) \
                 .append_column("p", pc.cast(pc.equal(paras["src"], 1), pa.int8())) \
                 .append_column("h", pc.cast(pc.equal(paras["src"], WEB), pa.int8()))
    agg = paras.group_by("key").aggregate([("doc", "count"), ("doc", "min"), ("w", "sum"), ("p", "sum"),
                                           ("h", "sum"), ("chars", "max")])
    del paras
    agg = agg.rename_columns({"doc_count": "docs", "doc_min": "keeper", "w_sum": "wiki", "p_sum": "parla",
                              "h_sum": "web", "chars_max": "chars"})
    repeated = agg.filter(pc.greater(agg["docs"], 1))
    n_distinct = agg.num_rows
    del agg
    pq.write_table(repeated, work / "repeated.parquet", compression="zstd")
    docs_tab = pq.read_table(work / "documents")
    dagg = docs_tab.group_by(["key", "src"]).aggregate([("chars", "count"), ("chars", "max")])
    timings["aggregate"] = round(time.time() - t, 1)

    rows = repeated.to_pylist()
    buckets: dict[str, list[int]] = {}
    proj = {T: 0 for T in THRESHOLDS}
    cross = {"wiki_web": [0, 0], "parla_web": [0, 0]}
    for r in rows:
        b = buckets.setdefault(bucket_of(r["docs"]), [0, 0, 0])
        b[0] += 1
        b[1] += r["web"] * r["chars"]
        b[2] += removed_web_copies(r["web"], r["docs"], r["wiki"] + r["parla"] > 0, 10**12) * r["chars"]
        for T in THRESHOLDS:
            proj[T] += removed_web_copies(r["web"], r["docs"], r["wiki"] + r["parla"] > 0, T) * r["chars"]
        if r["wiki"] and r["web"]:
            cross["wiki_web"][0] += 1
            cross["wiki_web"][1] += r["web"] * r["chars"]
        if r["parla"] and r["web"]:
            cross["parla_web"][0] += 1
            cross["parla_web"][1] += r["web"] * r["chars"]
    exact = collections.Counter()
    for k, src, n, ch in zip(*(dagg.column(c).to_pylist() for c in ("key", "src", "chars_count", "chars_max"))):
        if n > 1:
            exact[f"{src}:docs"] += n - 1
            exact[f"{src}:chars"] += (n - 1) * ch
    # Whole web documents that are also a Wikipedia or ParlaMint document.
    by_key = collections.defaultdict(set)
    for k, src in zip(dagg.column("key").to_pylist(), dagg.column("src").to_pylist()):
        by_key[k].add(src)
    exact["web_also_edited"] = sum(1 for s in by_key.values() if WEB in s and len(s) > 1)

    # Review: the most repeated paragraphs and samples from the middle buckets.
    rows.sort(key=lambda r: -r["docs"])
    top = [r for r in rows if r["web"]][:TOP_REVIEW]
    bands: dict[str, list] = {}
    for band in ("5-9", "10-19", "20-49", "50-99"):
        cand = sorted((r for r in rows if bucket_of(r["docs"]) == band and r["web"]), key=lambda r: r["key"])
        bands[band] = cand[:BAND_REVIEW]
    wanted = frozenset(r["key"] for r in top) | frozenset(r["key"] for v in bands.values() for r in v)
    t = time.time()
    ex: dict[int, list] = {}
    with concurrent.futures.ProcessPoolExecutor(workers, mp_context=ctx) as pool:
        for found in pool.map(examples_task, [(j[0], j[2], wanted) for j in jobs], chunksize=4):
            for k, (line, hosts) in found.items():
                e = ex.setdefault(k, [line, set()])
                if len(e[1]) < 2000:
                    e[1] |= hosts
    timings["examples"] = round(time.time() - t, 1)

    totals = {s: dict(c) for s, c in per_source.items()}
    web_chars = totals.get("fineweb2_hq", {}).get("chars", 0)
    stats = {"sources": totals, "distinct_paragraphs": n_distinct, "repeated_paragraphs": len(rows),
             "buckets": {k: {"paragraphs": v[0], "web_chars": v[1], "web_extra_copy_chars": v[2]} for k, v in buckets.items()},
             "projection_web_chars_removed": {str(T): v for T, v in proj.items()},
             "cross_source": {k: {"paragraphs": v[0], "web_chars": v[1]} for k, v in cross.items()},
             "exact_documents": dict(exact)}
    run_info = {"id": run_id, "label": args.label, "startedAt": started.isoformat(timespec="seconds"),
                "finishedAt": datetime.datetime.now().isoformat(timespec="seconds"),
                "inputs": {s: str(f) for s, (f, _) in SOURCES.items()}, "files": len(jobs), "workDir": str(work),
                "settings": {"min_paragraph_chars": MIN_PARA, "thresholds": THRESHOLDS,
                             "priority": {s: p for s, (_, p) in SOURCES.items()}},
                "timingsSeconds": timings,
                "versions": {"python": sys.version.split()[0], "platform": platform.platform(), "pyarrow": pa.__version__},
                "git": git_info()}
    (results / "run.json").write_text(json.dumps(run_info, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (results / "stats.json").write_text(json.dumps(stats, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (results / "summary.md").write_text(summary(run_info, stats, web_chars), encoding="utf-8")
    write_review(work, run_id, top, bands, ex)
    log(f"done: {results}")


def pct(a: float, b: float) -> str:
    return f"{100 * a / b:.2f}%" if b else "–"


def summary(run_info: dict, s: dict, web_chars: int) -> str:
    md = [f"# Deduplication measurement {run_info['id']}", "", run_info["label"] or "", "",
          f"Paragraphs of at least {run_info['settings']['min_paragraph_chars']} characters; a paragraph's count is "
          "the number of documents holding it.", "",
          "| Source | Documents | Characters | Paragraphs counted | Their characters | Repeats inside a document |",
          "|---|---|---|---|---|---|"]
    for src, v in s["sources"].items():
        md.append(f"| {src} | {v['docs']:,} | {v['chars']:,} | {v['paragraphs']:,} | {v['paragraph_chars']:,} | "
                  f"{v['intra_doc_repeat_chars']:,} |")
    md += ["", f"Distinct paragraphs: {s['distinct_paragraphs']:,}; in more than one document: {s['repeated_paragraphs']:,}.",
           "", "## Repeated paragraphs by number of documents", "",
           "| Documents | Paragraphs | Web characters in them | Web copies beyond one (or all, if an edited source has it) |",
           "|---|---|---|---|"]
    for lo, hi in BUCKETS:
        name = bucket_of(lo)
        v = s["buckets"].get(name, {"paragraphs": 0, "web_chars": 0, "web_extra_copy_chars": 0})
        md.append(f"| {name} | {v['paragraphs']:,} | {v['web_chars']:,} ({pct(v['web_chars'], web_chars)}) | "
                  f"{v['web_extra_copy_chars']:,} ({pct(v['web_extra_copy_chars'], web_chars)}) |")
    md += ["", "## Web characters removed, by boilerplate threshold", "",
           "At or above the threshold a paragraph is removed from every web document; below it one copy stays "
           "(none on the web when Wikipedia or ParlaMint has it). Before the rule that drops documents losing "
           "half their text.", "", "| Threshold | Characters | Share of web |", "|---|---|---|"]
    for T, v in s["projection_web_chars_removed"].items():
        md.append(f"| {T} | {v:,} | {pct(v, web_chars)} |")
    c = s["cross_source"]
    e = s["exact_documents"]
    md += ["", "## Across sources and whole documents", "",
           f"- Paragraphs shared by Wikipedia and the web: {c['wiki_web']['paragraphs']:,}, "
           f"{c['wiki_web']['web_chars']:,} web characters ({pct(c['wiki_web']['web_chars'], web_chars)}).",
           f"- Paragraphs shared by ParlaMint and the web: {c['parla_web']['paragraphs']:,}, "
           f"{c['parla_web']['web_chars']:,} web characters ({pct(c['parla_web']['web_chars'], web_chars)}).",
           f"- Exact duplicate documents beyond the first: web {e.get('2:docs', 0):,} ({e.get('2:chars', 0):,} characters), "
           f"Wikipedia {e.get('0:docs', 0):,}, ParlaMint {e.get('1:docs', 0):,}; web documents equal to a Wikipedia or "
           f"ParlaMint document: {e.get('web_also_edited', 0):,}.",
           "", f"Timings (s): {json.dumps(run_info['timingsSeconds'])}"]
    return "\n".join(md) + "\n"


def write_review(work: Path, run_id: str, top: list, bands: dict, ex: dict) -> None:
    def item(r: dict) -> list[str]:
        line, hosts = ex.get(r["key"], ["(not found)", set()])
        hs = sorted(hosts)
        return [f"- **{r['docs']:,} documents** (web {r['web']:,}, Wikipedia {r['wiki']:,}, ParlaMint {r['parla']:,}), "
                f"{len(hs):,} hosts: {', '.join(hs[:4])}{' …' if len(hs) > 4 else ''}", f"  > {line[:400]}"]
    md = [f"# Deduplication measurement {run_id}: review", "",
          "Third-party text, kept outside the repo.", "", f"## The {len(top)} most repeated paragraphs with web copies", ""]
    for r in top:
        md += item(r)
    for band, rs in bands.items():
        md += ["", f"## Sample of paragraphs in {band} documents", ""]
        for r in rs:
            md += item(r)
    (work / "review.md").write_text("\n".join(md) + "\n", encoding="utf-8")


# ------------------------------------------------------------------------------------------- run

BOILERPLATE_DOCS = 100       # a paragraph in at least this many documents is boilerplate
MAX_REMOVED_SHARE = 0.5      # a web document that loses at least this share of its characters goes
MIN_DOC_CHARS = 200          # as does one left shorter than this
NGRAM = 13                   # words in a row shared with Hubi's material that drop a document
PROTECTED = [REPO / "sources/dialogues.md", REPO / "sources/personality.md", REPO / "sources/phrases.md"]
OUTPUT = DATA / "work/dedup/v1"
WORD_RE = re.compile(r"\w+")
SPEAKER_RE = re.compile(r"^\s*(?:user|hubi)\s*:\s*", re.IGNORECASE | re.MULTILINE)
PARA_REASONS = {1: "boilerplate", 2: "edited-copy", 3: "copy", 4: "repeat"}
DOC_REASONS = ["contamination", "exact-copy", "mostly-removed", "too-short"]
REVIEW_CHANGED = 30
REVIEW_DROPPED = 10
REVIEW_CHARS = 3000


def protected_ngrams(paths: list[Path]) -> set[tuple[str, ...]]:
    """Every run of NGRAM words in Hubi's own material, lower-cased, without speaker labels."""
    grams: set[tuple[str, ...]] = set()
    for path in paths:
        words = WORD_RE.findall(SPEAKER_RE.sub("", path.read_text(encoding="utf-8")).lower())
        grams.update(tuple(words[i:i + NGRAM]) for i in range(len(words) - NGRAM + 1))
    return grams


def first_hit(text: str, grams: set[tuple[str, ...]], firsts: set[str]) -> str | None:
    words = WORD_RE.findall(text.lower())
    for i in range(len(words) - NGRAM + 1):
        if words[i] in firsts and tuple(words[i:i + NGRAM]) in grams:
            return " ".join(words[i:i + NGRAM])
    return None


def walk_lines(text: str, remove: dict[int, int], drop_repeats: bool):
    """(line, reason) for each line: 0 keeps it, otherwise a PARA_REASONS code."""
    seen: set[int] = set()
    for line in text.split("\n"):
        if len(line.strip()) < MIN_PARA:
            yield line, 0
            continue
        k = key64(norm(line))
        if k in remove:
            yield line, remove[k]
        elif drop_repeats and k in seen:
            yield line, 4
        else:
            seen.add(k)
            yield line, 0


def strip_paragraphs(text: str, remove: dict[int, int], drop_repeats: bool) -> tuple[str, dict[int, int]]:
    """The text without the removed paragraphs, and the removed characters per reason."""
    kept, removed = [], collections.Counter()
    for line, reason in walk_lines(text, remove, drop_repeats):
        if reason:
            removed[reason] += len(line)
        else:
            kept.append(line)
    return "\n".join(kept), dict(removed)


def annotate(text: str, remove: dict[int, int], drop_repeats: bool) -> str:
    return "\n".join(f"[−{PARA_REASONS[r]}] {line}" if r else line
                     for line, r in walk_lines(text, remove, drop_repeats))


def doc_verdict(orig_chars: int, new_text: str, removed_chars: int, exact: bool, contaminated: bool) -> str | None:
    if contaminated:
        return "contamination"
    if exact:
        return "exact-copy"
    if removed_chars and removed_chars >= MAX_REMOVED_SHARE * orig_chars:
        return "mostly-removed"
    if removed_chars and len(new_text.strip()) < MIN_DOC_CHARS:
        return "too-short"
    return None


def plan_removals(paras: pa.Table, docs: pa.Table, threshold: int) -> tuple[pa.Table, pa.Table]:
    """Which web paragraph copies go, and which web documents are exact copies.

    paras: key, src, doc, chars, file (one row per distinct paragraph of a document);
    docs: key (of the whole text), src, chars, doc, file.
    Returns (file, doc, key, reason) and (file, doc).
    """
    paras = paras.append_column("edited", pc.cast(pc.less(paras["src"], WEB), pa.int32()))
    agg = paras.group_by("key").aggregate([("doc", "count"), ("edited", "sum")]) \
               .rename_columns({"doc_count": "docs", "edited_sum": "edited"})
    rep = agg.filter(pc.greater(agg["docs"], 1))
    web = paras.filter(pc.equal(paras["src"], WEB)).select(["key", "doc", "chars", "file"])
    rw = web.join(rep, "key", join_type="inner")
    # How much of each web document is repeated elsewhere: the copy of a paragraph stays in the
    # holder with the lowest share, so an article keeps its lead and a listing page loses it.
    dweb = docs.filter(pc.equal(docs["src"], WEB))
    rc = rw.group_by("doc").aggregate([("chars", "sum")]).rename_columns({"chars_sum": "rep_chars"})
    rc = rc.join(dweb.select(["doc", "chars"]).rename_columns({"chars": "doc_chars"}), "doc", join_type="inner")
    share = pc.divide(pc.multiply(pc.cast(rc["rep_chars"], pa.int64()), 1_000_000), rc["doc_chars"])
    rc = rc.append_column("share", pc.cast(share, pa.int64())).select(["doc", "share"])
    cand = rw.filter(pc.and_(pc.less(rw["docs"], threshold), pc.equal(rw["edited"], 0))).join(rc, "doc")
    mins = cand.group_by("key").aggregate([("share", "min")])
    cand = cand.join(mins, "key")
    cand = cand.filter(pc.equal(cand["share"], cand["share_min"]))
    keeper = cand.group_by("key").aggregate([("doc", "min")]).rename_columns({"doc_min": "keeper"})
    rw = rw.join(keeper, "key", join_type="left outer")
    is_keeper = pc.fill_null(pc.equal(rw["doc"], rw["keeper"]), False)
    reason = pc.if_else(pc.greater_equal(rw["docs"], threshold), 1,
                        pc.if_else(pc.greater(rw["edited"], 0), 2, pc.if_else(is_keeper, 0, 3)))
    rw = rw.append_column("reason", pc.cast(reason, pa.int8()))
    remove = rw.filter(pc.greater(rw["reason"], 0)).select(["file", "doc", "key", "reason"])
    # Whole web documents: equal to a Wikipedia or ParlaMint document, or a later copy of a web one.
    wmin = dweb.group_by("key").aggregate([("doc", "min")])
    edited_keys = docs.filter(pc.less(docs["src"], WEB)).group_by("key").aggregate([])
    edited_keys = edited_keys.append_column("in_edited", pa.array([True] * edited_keys.num_rows))
    dw = dweb.select(["key", "doc", "file"]).join(wmin, "key").join(edited_keys, "key", join_type="left outer")
    exact_mask = pc.or_(pc.not_equal(dw["doc"], dw["doc_min"]), pc.fill_null(dw["in_edited"], False))
    exact = dw.filter(exact_mask).select(["file", "doc"])
    return remove, exact


def write_by_file(table: pa.Table, folder: Path) -> None:
    if not table.num_rows:
        return
    table = table.sort_by("file")
    counts = table.group_by("file").aggregate([("file", "count")]).sort_by("file")
    offset = 0
    for f, n in zip(counts["file"].to_pylist(), counts["file_count"].to_pylist()):
        pq.write_table(table.slice(offset, n), folder / f"{f}.parquet")
        offset += n


_R: dict = {}


def init_run(work: str, out: str, grams: set) -> None:
    _R.update(work=Path(work), out=Path(out), grams=grams, firsts={g[0] for g in grams})


def run_task(job: tuple[str, int, str, int]) -> dict:
    source, prio, path, fidx = job
    is_web = prio == WEB
    table = pq.read_table(path)
    remove: dict[int, dict[int, int]] = collections.defaultdict(dict)
    rp = _R["work"] / "remove" / f"{fidx}.parquet"
    if rp.exists():
        t = pq.read_table(rp)
        for d, k, r in zip(t["doc"].to_pylist(), t["key"].to_pylist(), t["reason"].to_pylist()):
            remove[d][k] = r
    ep = _R["work"] / "exact" / f"{fidx}.parquet"
    exact = set(pq.read_table(ep)["doc"].to_pylist()) if ep.exists() else set()
    ids = table["id"].to_pylist()
    texts = table["text"].to_pylist()
    urls = table["url"].to_pylist()
    align = table["news_alignment"].to_pylist()
    keep, new_texts, removed_col, dropped = [], [], [], []
    stats = {"docs_in": 0, "chars_in": 0, "docs_out": 0, "chars_out": 0,
             "para": collections.Counter(), "drop_docs": collections.Counter(), "drop_chars": collections.Counter(),
             "align_in": collections.Counter(), "align_out": collections.Counter()}
    changed, gone, hits = [], [], []
    for i, (doc_id, text) in enumerate(zip(ids, texts)):
        doc = key64("doc:" + doc_id)
        rm = remove.get(doc, {})
        if is_web:
            new, removed = strip_paragraphs(text, rm, True)
        else:
            new, removed = text, {}
        rchars = sum(removed.values())
        hit = first_hit(text, _R["grams"], _R["firsts"])
        verdict = doc_verdict(len(text), new, rchars, doc in exact, hit is not None)
        stats["docs_in"] += 1
        stats["chars_in"] += len(text)
        stats["align_in"][align[i] or ""] += len(text)
        for r, n in removed.items():
            stats["para"][PARA_REASONS[r]] += n
        rank_ = rank("review:" + doc_id)
        if verdict:
            stats["drop_docs"][verdict] += 1
            stats["drop_chars"][verdict] += len(text)
            dropped.append({"id": doc_id, "chars": len(text), "removed_chars": rchars, "reason": verdict, "hit": hit})
            if hit:
                hits.append((rank_, doc_id, urls[i], verdict, hit, text[:600]))
            else:
                gone.append((rank_, i, verdict))
        else:
            stats["docs_out"] += 1
            stats["chars_out"] += len(new)
            stats["align_out"][align[i] or ""] += len(new)
            if rchars:
                changed.append((rank_, i))
        keep.append(verdict is None)
        if verdict is None:
            new_texts.append(new)
            removed_col.append(rchars)
    out = table.filter(pa.array(keep, pa.bool_()))
    out = out.set_column(out.schema.get_field_index("text"), "text", pa.array(new_texts, pa.string()))
    out = out.set_column(out.schema.get_field_index("chars"), "chars", pa.array([len(t) for t in new_texts], pa.int64()))
    out = out.append_column("removed_chars", pa.array(removed_col, pa.int64()))
    pq.write_table(out, _R["out"] / source / Path(path).name, compression="zstd")
    if dropped:
        pq.write_table(pa.Table.from_pylist(dropped), _R["work"] / "dropped" / f"{fidx}.parquet", compression="zstd")

    def sample(i: int, reason: str) -> tuple:
        doc_id = ids[i]
        body = annotate(texts[i], remove.get(key64("doc:" + doc_id), {}), is_web)
        return (rank("review:" + doc_id), doc_id, urls[i], reason, len(texts[i]), body[:REVIEW_CHARS])

    review_changed = [sample(i, "changed") for _, i in heapq.nsmallest(REVIEW_CHANGED, changed)]
    by_reason = collections.defaultdict(list)
    for r, i, v in gone:
        by_reason[v].append((r, i))
    review_gone = {v: [sample(i, v) for _, i in heapq.nsmallest(REVIEW_DROPPED, lst)] for v, lst in by_reason.items()}
    return {"source": source, "stats": stats, "changed": review_changed, "gone": review_gone, "hits": hits}


def run(args: argparse.Namespace) -> None:
    started = datetime.datetime.now()
    run_id = started.strftime("%Y-%m-%d-%H%M%S")
    work = DATA / "work/dedup" / run_id
    results = REPO / "experiments/corpus-dedup/results" / run_id
    out = Path(args.output)
    if out.exists() and any(out.iterdir()):
        sys.exit(f"{out} is not empty; move it away first")
    for d in (work / "paragraphs", work / "documents", work / "remove", work / "exact", work / "dropped", results):
        d.mkdir(parents=True, exist_ok=True)
    for source in SOURCES:
        (out / source).mkdir(parents=True, exist_ok=True)
    jobs = []
    for source, (folder, prio) in SOURCES.items():
        files = sorted(Path(folder).glob("*.parquet"))
        if args.limit:
            files = files[:args.limit]
        jobs += [(source, prio, str(f), str(work), len(jobs) + i) for i, f in enumerate(files)]
    workers = args.workers or os.cpu_count() or 4
    ctx = multiprocessing.get_context("spawn")
    timings = {}

    t = time.time()
    with concurrent.futures.ProcessPoolExecutor(workers, mp_context=ctx) as pool:
        for i, _ in enumerate(pool.map(keys_task, jobs, chunksize=4), 1):
            if i % 1000 == 0:
                log(f"keys: {i}/{len(jobs)} files")
    timings["keys"] = round(time.time() - t, 1)

    t = time.time()
    remove, exact = plan_removals(pq.read_table(work / "paragraphs"), pq.read_table(work / "documents"),
                                  args.threshold)
    plan = {"paragraph_copies_removed": remove.num_rows, "exact_copy_documents": exact.num_rows}
    write_by_file(remove, work / "remove")
    write_by_file(exact, work / "exact")
    del remove, exact
    timings["plan"] = round(time.time() - t, 1)
    log(f"plan: {plan}")

    t = time.time()
    grams = protected_ngrams(PROTECTED)
    totals: dict[str, dict] = {}
    changed, gone, hits = [], collections.defaultdict(list), []
    with concurrent.futures.ProcessPoolExecutor(workers, mp_context=ctx, initializer=init_run,
                                                initargs=(str(work), str(out), grams)) as pool:
        for i, r in enumerate(pool.map(run_task, [(j[0], j[1], j[2], j[4]) for j in jobs], chunksize=4), 1):
            tot = totals.setdefault(r["source"], {})
            for k, v in r["stats"].items():
                if isinstance(v, collections.Counter):
                    tot.setdefault(k, collections.Counter()).update(v)
                else:
                    tot[k] = tot.get(k, 0) + v
            if r["source"] == "fineweb2_hq":
                changed += r["changed"]
                for v, lst in r["gone"].items():
                    gone[v] += lst
            hits += r["hits"]
            if i % 1000 == 0:
                log(f"run: {i}/{len(jobs)} files")
    timings["run"] = round(time.time() - t, 1)

    stats = {"plan": plan, "protected_ngrams": len(grams),
             "sources": {s: {k: dict(v) if isinstance(v, collections.Counter) else v for k, v in d.items()}
                         for s, d in totals.items()}}
    run_info = {"id": run_id, "label": args.label, "startedAt": started.isoformat(timespec="seconds"),
                "finishedAt": datetime.datetime.now().isoformat(timespec="seconds"),
                "inputs": {s: str(f) for s, (f, _) in SOURCES.items()}, "output": str(out), "files": len(jobs),
                "workDir": str(work),
                "settings": {"min_paragraph_chars": MIN_PARA, "boilerplate_docs": args.threshold,
                             "max_removed_share": MAX_REMOVED_SHARE, "min_doc_chars": MIN_DOC_CHARS,
                             "ngram": NGRAM, "protected": [str(p.relative_to(REPO)) for p in PROTECTED],
                             "priority": {s: p for s, (_, p) in SOURCES.items()}},
                "timingsSeconds": timings,
                "versions": {"python": sys.version.split()[0], "platform": platform.platform(), "pyarrow": pa.__version__},
                "git": git_info()}
    (results / "run.json").write_text(json.dumps(run_info, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (results / "stats.json").write_text(json.dumps(stats, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (results / "summary.md").write_text(run_summary(run_info, stats), encoding="utf-8")
    write_run_review(work, run_id, sorted(changed)[:REVIEW_CHANGED],
                     {v: sorted(lst)[:REVIEW_DROPPED] for v, lst in gone.items()}, sorted(hits))
    log(f"done: {results}")


def run_summary(run_info: dict, s: dict) -> str:
    st = run_info["settings"]
    md = [f"# Deduplication run {run_info['id']}", "", run_info["label"] or "", "",
          f"Boilerplate at {st['boilerplate_docs']} documents or more; paragraphs of at least "
          f"{st['min_paragraph_chars']} characters; a web document goes when it loses {st['max_removed_share']:.0%} "
          f"of its characters or ends under {st['min_doc_chars']}; contamination: {st['ngram']} words in a row "
          f"shared with {', '.join(st['protected'])} ({s['protected_ngrams']:,} distinct runs).", "",
          f"Plan: {s['plan']['paragraph_copies_removed']:,} web paragraph copies to remove, "
          f"{s['plan']['exact_copy_documents']:,} web documents that are exact copies.", "",
          "| Source | Documents in | Characters in | Documents out | Characters out | Characters removed |",
          "|---|---|---|---|---|---|"]
    for src, v in s["sources"].items():
        md.append(f"| {src} | {v['docs_in']:,} | {v['chars_in']:,} | {v['docs_out']:,} ({pct(v['docs_out'], v['docs_in'])}) | "
                  f"{v['chars_out']:,} | {pct(v['chars_in'] - v['chars_out'], v['chars_in'])} |")
    web = s["sources"].get("fineweb2_hq")
    if web:
        md += ["", "## FineWeb2-HQ", "", "Paragraphs removed (in all documents, kept or dropped):", "",
               "| Reason | Characters | Share of the input |", "|---|---|---|"]
        for code, name in PARA_REASONS.items():
            n = web.get("para", {}).get(name, 0)
            md.append(f"| {name} | {n:,} | {pct(n, web['chars_in'])} |")
        md += ["", "Documents dropped (characters before removal):", "",
               "| Reason | Documents | Characters |", "|---|---|---|"]
        for name in DOC_REASONS:
            d = web.get("drop_docs", {}).get(name, 0)
            c = web.get("drop_chars", {}).get(name, 0)
            md.append(f"| {name} | {d:,} ({pct(d, web['docs_in'])}) | {c:,} ({pct(c, web['chars_in'])}) |")
        md += ["", "News alignment, share of the web characters:", "",
               "| Alignment | Before | After |", "|---|---|---|"]
        for a in sorted(set(web["align_in"]) | set(web["align_out"])):
            md.append(f"| {a or '(not news)'} | {pct(web['align_in'].get(a, 0), web['chars_in'])} | "
                      f"{pct(web['align_out'].get(a, 0), web['chars_out'])} |")
    for src in ("wikipedia", "parlamint"):
        v = s["sources"].get(src)
        if v and v.get("drop_docs"):
            md.append(f"\n{src}: dropped {dict(v['drop_docs'])}.")
    md += ["", f"Timings (s): {json.dumps(run_info['timingsSeconds'])}"]
    return "\n".join(md) + "\n"


def write_run_review(work: Path, run_id: str, changed: list, gone: dict, hits: list) -> None:
    md = [f"# Deduplication run {run_id}: review", "", "Third-party text, kept outside the repo. Removed lines "
          "are marked [−reason]; documents are cut at {REVIEW_CHARS} characters.".replace("{REVIEW_CHARS}", str(REVIEW_CHARS)),
          "", f"## Contamination hits ({len(hits)})", ""]
    for _, doc_id, url, verdict, hit, head in hits:
        md += [f"- `{doc_id}` {url or ''}", f"  - run: *{hit}*", f"  > {head[:300]}"]
    md += ["", f"## {len(changed)} kept web documents that lost paragraphs", ""]
    for n, (_, doc_id, url, _, chars, body) in enumerate(changed, 1):
        md += [f"### C{n}. {url} ({chars:,} characters)", "", "```text", body, "```", ""]
    for v, lst in gone.items():
        md += [f"## Dropped: {v} ({len(lst)})", ""]
        for n, (_, doc_id, url, _, chars, body) in enumerate(lst, 1):
            md += [f"### {v[0].upper()}{n}. {url} ({chars:,} characters)", "", "```text", body, "```", ""]
    (work / "review.md").write_text("\n".join(md) + "\n", encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(required=True)
    m = sub.add_parser("measure", help="count repeated paragraphs and documents across sources")
    m.add_argument("--label", default="")
    m.add_argument("--limit", type=int, default=None, help="only the first N files of each source (smoke test)")
    m.add_argument("--workers", type=int, default=None)
    m.set_defaults(func=measure)
    r = sub.add_parser("run", help="remove repeated paragraphs and documents, write the deduplicated corpus")
    r.add_argument("--label", default="")
    r.add_argument("--threshold", type=int, default=BOILERPLATE_DOCS, help="documents that make a paragraph boilerplate")
    r.add_argument("--output", default=str(OUTPUT))
    r.add_argument("--limit", type=int, default=None, help="only the first N files of each source (smoke test)")
    r.add_argument("--workers", type=int, default=None)
    r.set_defaults(func=run)
    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
