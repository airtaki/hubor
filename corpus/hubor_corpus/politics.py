"""Political balance (phase 4.6 of PLAN.md): daily domestic political text leaves the web part.

    uv run python -I -m hubor_corpus.politics measure --label "..."
    uv run python -I -m hubor_corpus.politics sides --measurement <run>
    uv run python -I -m hubor_corpus.politics select --measurement <run> --label "..."

`measure` counts, in every deduplicated FineWeb2-HQ document, the terms of
corpus/lists/politics-terms.tsv (Hungarian parties, national politicians, institutions). It writes the
counts per document, how much text candidate thresholds would flag per news alignment, how often each
term occurs (in a sample), and a blind reading of flagged, near and unflagged news documents.
`sides` adds a blind reading of unflagged documents from government-aligned and critical sites, to see
whether the rule leaves more politics on one side. `select` drops the flagged web documents and writes the corpus with Wikipedia and ParlaMint unchanged.
Method and results: experiments/corpus-politics/RESULTS.md.
"""

from __future__ import annotations

import argparse
import collections
import concurrent.futures
import datetime
import heapq
import json
import multiprocessing
import os
import platform
import random
import sys
import time
from pathlib import Path

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

from hubor_corpus.dedup import git_info, log, pct, rank
from hubor_corpus.quality import blind_excerpt
from hubor_corpus.rules import host_of

REPO = Path(__file__).resolve().parents[2]
DATA = Path.home() / "data/hubor"
DEDUP_V1 = DATA / "work/dedup/v1"
OUTPUT = DATA / "work/politics/v1"
TERMS = REPO / "corpus/lists/politics-terms.tsv"
WEB = "fineweb2_hq"
EDITED = ("wikipedia", "parlamint")
MIN_HITS = 3              # at least this many term matches …
MIN_DENSITY = 0.5         # … and at least this many per 1000 characters flag a document
GRID = [(3, 0.25), (3, 0.5), (3, 1.0), (3, 2.0), (5, 0.5), (10, 0.5)]
TERM_SAMPLE_EVERY = 20    # per-term counts on every 20th file
BLIND_PER_STRATUM = 20
MATCHES = {"prefix", "word"}
NOT_LETTER = r"[^\pL\pN]"


def load_terms(path: Path) -> list[tuple[str, str]]:
    terms = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        cols = line.split("\t")
        term, match = cols[0], cols[1] if len(cols) > 1 else "prefix"
        if match not in MATCHES:
            raise ValueError(f"unknown match {match!r} for {term!r}")
        terms.append((term, match))
    return terms


def term_regex(term: str, match: str) -> str:
    """One term as an RE2 alternative (pyarrow's regex engine): escaped, then any letters after it
    (prefix) or only a hyphenated ending and then no letter (word)."""
    t = "".join("\\" + c if not c.isalnum() and c != " " else c for c in term)
    if match == "prefix":
        return t + r"\pL*"
    return t + rf"(?:-\pL+)?(?:{NOT_LETTER}|$)"


def build_pattern(terms: list[tuple[str, str]]) -> str:
    """Matches a term at a word start. The character before the term is part of the match, so
    count_substring_regex counts each occurrence once."""
    return rf"(?:^|{NOT_LETTER})(?:" + "|".join(term_regex(t, m) for t, m in terms) + ")"


def count_hits(texts: pa.Array, pattern: str) -> pa.Array:
    return pc.count_substring_regex(texts, pattern)


def is_flagged(hits: int, chars: int, min_hits: int, min_density: float) -> bool:
    return hits >= min_hits and hits * 1000 >= min_density * max(chars, 1)


# ------------------------------------------------------------------------------------ worker side

_W: dict = {}


def init_measure(pattern: str, term_patterns: list[str], scores: str) -> None:
    _W.update(pattern=pattern, term_patterns=term_patterns, scores=Path(scores))


def measure_task(job: tuple[str, bool]) -> dict:
    path, sample_terms = job
    t = pq.read_table(path, columns=["id", "url", "chars", "news_alignment", "text"])
    hits = count_hits(t["text"], _W["pattern"])
    hosts = [host_of(u) for u in t["url"].to_pylist()]
    pq.write_table(pa.table({"id": t["id"], "host": pa.array(hosts, pa.string()), "chars": t["chars"],
                             "news_alignment": t["news_alignment"], "hits": pc.cast(hits, pa.int32())}),
                   _W["scores"] / Path(path).name, compression="zstd")
    grid = collections.Counter()
    blind = collections.defaultdict(list)
    ids, chars, align, texts, urls = (t[c].to_pylist() for c in ("id", "chars", "news_alignment", "text", "url"))
    for i, h in enumerate(hits.to_pylist()):
        a = align[i] or "-"
        grid[(a, "all")] += chars[i]
        for mh, md in GRID:
            if is_flagged(h, chars[i], mh, md):
                grid[(a, f"{mh}/{md}")] += chars[i]
        if is_flagged(h, chars[i], MIN_HITS, MIN_DENSITY):
            stratum = "flagged"
        elif h >= 1:
            stratum = "near"
        elif align[i]:
            stratum = "news-unflagged"
        else:
            continue
        blind[stratum].append((rank("blind:" + ids[i]), ids[i], urls[i], hosts[i], a, chars[i], h,
                               blind_excerpt(texts[i])))
    terms = collections.Counter()
    if sample_terms:
        for n, p in enumerate(_W["term_patterns"]):
            c = count_hits(t["text"], p)
            terms[n] = (pc.sum(pc.greater(c, 0)).as_py() or 0, pc.sum(c).as_py() or 0)
    return {"grid": grid, "terms": terms,
            "blind": {k: heapq.nsmallest(BLIND_PER_STRATUM, v) for k, v in blind.items()}}


# -------------------------------------------------------------------------------------- main side


def measure(args: argparse.Namespace) -> None:
    started = datetime.datetime.now()
    run_id = started.strftime("%Y-%m-%d-%H%M%S")
    work = DATA / "work/politics" / run_id
    results = REPO / "experiments/corpus-politics/results" / run_id
    for d in (work / "scores", results):
        d.mkdir(parents=True, exist_ok=True)
    terms = load_terms(Path(args.terms))
    pattern = build_pattern(terms)
    term_patterns = [build_pattern([t]) for t in terms]
    files = sorted((Path(args.input) / WEB).glob("*.parquet"))
    if args.limit:
        files = files[:args.limit]
    jobs = [(str(f), i % TERM_SAMPLE_EVERY == 0) for i, f in enumerate(files)]
    grid = collections.Counter()
    terms_count: dict[int, list[int]] = collections.defaultdict(lambda: [0, 0])
    blind = collections.defaultdict(list)
    t0 = time.time()
    with concurrent.futures.ProcessPoolExecutor(args.workers or os.cpu_count(), mp_context=multiprocessing.get_context("spawn"),
                                                initializer=init_measure, initargs=(pattern, term_patterns, str(work / "scores"))) as pool:
        for i, r in enumerate(pool.map(measure_task, jobs, chunksize=8), 1):
            grid.update(r["grid"])
            for n, (d, h) in r["terms"].items():
                terms_count[n][0] += d
                terms_count[n][1] += h
            for k, v in r["blind"].items():
                blind[k] += v
            if i % 1000 == 0:
                log(f"measure: {i}/{len(jobs)} files")
    elapsed = round(time.time() - t0, 1)
    blind = {k: sorted(v)[:BLIND_PER_STRATUM] for k, v in blind.items()}
    run_info = {"id": run_id, "label": args.label, "startedAt": started.isoformat(timespec="seconds"),
                "finishedAt": datetime.datetime.now().isoformat(timespec="seconds"),
                "input": str(Path(args.input) / WEB), "files": len(files), "workDir": str(work),
                "terms": {"path": str(Path(args.terms)), "count": len(terms),
                          "sha256": __import__("hashlib").sha256(Path(args.terms).read_bytes()).hexdigest()},
                "settings": {"default": [MIN_HITS, MIN_DENSITY], "grid": GRID, "term_sample_every": TERM_SAMPLE_EVERY},
                "timingsSeconds": {"measure": elapsed},
                "versions": {"python": sys.version.split()[0], "platform": platform.platform(), "pyarrow": pa.__version__},
                "git": git_info()}
    stats = {"grid": {f"{a}|{k}": v for (a, k), v in grid.items()},
             "terms": {terms[n][0]: {"docs": d, "hits": h} for n, (d, h) in sorted(terms_count.items())}}
    (results / "run.json").write_text(json.dumps(run_info, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (results / "stats.json").write_text(json.dumps(stats, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (results / "summary.md").write_text(measure_summary(run_info, grid, terms, terms_count), encoding="utf-8")
    write_blind(work, results, run_id, blind)
    log(f"done: {results}")


ALIGNMENTS = ["government", "critical", "changed", "public", "other", "-"]


def measure_summary(run_info: dict, grid: collections.Counter, terms: list, counts: dict) -> str:
    keys = [f"{h}/{d}" for h, d in GRID]
    md = [f"# Political text measurement {run_info['id']}", "", run_info["label"] or "", "",
          f"{run_info['terms']['count']} terms (sha256 {run_info['terms']['sha256'][:12]}…). A document is "
          "flagged at h/d when it has at least h term matches and at least d per 1000 characters. Share of "
          "each alignment's characters flagged; `-` is every web document not on the news list.", "",
          "| Alignment | Characters | " + " | ".join(keys) + " |", "|---|---|" + "---|" * len(keys)]
    tot = collections.Counter()
    for a in ALIGNMENTS:
        all_ = grid.get((a, "all"), 0)
        tot["all"] += all_
        cells = []
        for k in keys:
            v = grid.get((a, k), 0)
            tot[k] += v
            cells.append(f"{v / 1e6:,.1f}M ({pct(v, all_)})")
        md.append(f"| {a} | {all_ / 1e6:,.1f}M | " + " | ".join(cells) + " |")
    md.append(f"| all | {tot['all'] / 1e6:,.1f}M | " + " | ".join(f"{tot[k] / 1e6:,.1f}M ({pct(tot[k], tot['all'])})" for k in keys) + " |")
    md += ["", f"## Terms, in every {TERM_SAMPLE_EVERY}th file", "", "| Term | Documents | Matches |", "|---|---|---|"]
    for n, (d, h) in sorted(counts.items(), key=lambda x: -x[1][1]):
        md.append(f"| {terms[n][0]} | {d:,} | {h:,} |")
    md += ["", f"Timings (s): {json.dumps(run_info['timingsSeconds'])}"]
    return "\n".join(md) + "\n"


def write_blind(work: Path, results: Path, run_id: str, blind: dict) -> None:
    items = [(st, x) for st in sorted(blind) for x in blind[st]]
    random.Random(run_id).shuffle(items)
    md = [f"# Political text measurement {run_id}: blind reading", "",
          "Third-party text, kept outside the repo. Excerpts from flagged, near and unflagged news documents, "
          "mixed; the key is in key.json. Score each in scores.md before opening the key.", ""]
    key = []
    for n, (st, (_k, doc_id, url, host, align, chars, hits, ex)) in enumerate(items, 1):
        md += [f"## {n}", "", "```text", ex, "```", ""]
        key.append({"number": n, "stratum": st, "id": doc_id, "url": url, "host": host, "alignment": align,
                    "chars": chars, "hits": hits})
    (work / "blind.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    (work / "key.json").write_text(json.dumps(key, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    sc = [f"# Blind reading of political text measurement {run_id}", "",
          "Daily domestic politics, the main subject being Hungarian parties, politicians, government or "
          "elections: yes, partly, no. Scored before the key "
          f"(`{work}/key.json`) is opened.", "", "| # | Domestic politics | Note |", "|---|---|---|"]
    sc += [f"| {n} | | |" for n in range(1, len(items) + 1)]
    (results / "scores.md").write_text("\n".join(sc) + "\n", encoding="utf-8")


SIDES = ("government", "critical")
SIDES_PER_SIDE = 15


def sides(args: argparse.Namespace) -> None:
    """Blind reading of unflagged documents per side, for a measurement."""
    work = DATA / "work/politics" / args.measurement
    results = REPO / "experiments/corpus-politics/results" / args.measurement
    picks: dict[str, list] = {a: [] for a in SIDES}
    for f in sorted((work / "scores").glob("*.parquet")):
        sc = pq.read_table(f)
        for i, (doc_id, a, h, c) in enumerate(zip(*(sc[x].to_pylist() for x in ("id", "news_alignment", "hits", "chars")))):
            if a in picks and not is_flagged(h, c, MIN_HITS, MIN_DENSITY):
                picks[a].append((rank("sides:" + doc_id), doc_id, f.name, h, c))
    chosen = {a: sorted(v)[:SIDES_PER_SIDE] for a, v in picks.items()}
    by_file = collections.defaultdict(dict)
    for a, v in chosen.items():
        for r, doc_id, fname, h, c in v:
            by_file[fname][doc_id] = (a, r, h, c)
    items = []
    for fname, docs in by_file.items():
        t = pq.read_table(Path(args.input) / WEB / fname, columns=["id", "url", "text"])
        for doc_id, url, text in zip(*(t[x].to_pylist() for x in ("id", "url", "text"))):
            if doc_id in docs:
                a, r, h, c = docs[doc_id]
                items.append((a, doc_id, url, h, c, blind_excerpt(text)))
    random.Random("sides:" + args.measurement).shuffle(items)
    md = [f"# Political text measurement {args.measurement}: unflagged documents by side, blind", "",
          "Third-party text, kept outside the repo. The key is in sides-key.json.", ""]
    key = []
    for n, (a, doc_id, url, h, c, ex) in enumerate(items, 1):
        md += [f"## {n}", "", "```text", ex, "```", ""]
        key.append({"number": n, "alignment": a, "id": doc_id, "url": url, "hits": h, "chars": c})
    (work / "sides-blind.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    (work / "sides-key.json").write_text(json.dumps(key, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    sc = [f"# Blind reading of unflagged documents by side, measurement {args.measurement}", "",
          "Daily domestic politics: yes, partly, no. Scored before the key "
          f"(`{work}/sides-key.json`) is opened.", "", "| # | Domestic politics | Note |", "|---|---|---|"]
    sc += [f"| {n} | | |" for n in range(1, len(items) + 1)]
    (results / "sides-scores.md").write_text("\n".join(sc) + "\n", encoding="utf-8")
    log(f"done: {work / 'sides-blind.md'} ({len(items)} excerpts)")


def select_task(job: tuple[str, str, str, int, float]) -> dict:
    path, scores_dir, out_dir, min_hits, min_density = job
    t = pq.read_table(path)
    s = pq.read_table(Path(scores_dir) / Path(path).name)
    if t["id"].to_pylist() != s["id"].to_pylist():
        raise RuntimeError(f"{path}: score rows do not match")
    hits, chars, align = s["hits"].to_pylist(), s["chars"].to_pylist(), s["news_alignment"].to_pylist()
    keep = [not is_flagged(h, c, min_hits, min_density) for h, c in zip(hits, chars)]
    pq.write_table(t.filter(pa.array(keep)), Path(out_dir) / Path(path).name, compression="zstd")
    out = collections.Counter()
    for k, c, a in zip(keep, chars, align):
        out[(a or "-", "in")] += c
        out[(a or "-", "out" if k else "dropped")] += c
        out[("docs", "in")] += 1
        out[("docs", "out" if k else "dropped")] += 1
    return out


def select(args: argparse.Namespace) -> None:
    started = datetime.datetime.now()
    run_id = started.strftime("%Y-%m-%d-%H%M%S")
    results = REPO / "experiments/corpus-politics/results" / run_id
    out = Path(args.output)
    if out.exists() and any(out.iterdir()):
        sys.exit(f"{out} is not empty; move it away first")
    results.mkdir(parents=True, exist_ok=True)
    scores = DATA / "work/politics" / args.measurement / "scores"
    (out / WEB).mkdir(parents=True, exist_ok=True)
    files = sorted((Path(args.input) / WEB).glob("*.parquet"))
    if args.limit:
        files = files[:args.limit]
    t0 = time.time()
    tot = collections.Counter()
    with concurrent.futures.ProcessPoolExecutor(args.workers or os.cpu_count(), mp_context=multiprocessing.get_context("spawn")) as pool:
        for r in pool.map(select_task, [(str(f), str(scores), str(out / WEB), args.min_hits, args.min_density) for f in files], chunksize=8):
            tot.update(r)
    for src in EDITED:  # unchanged: hard links to the deduplicated files
        (out / src).mkdir(parents=True, exist_ok=True)
        for f in sorted((Path(args.input) / src).glob("*.parquet")):
            os.link(f, out / src / f.name)
    run_info = {"id": run_id, "label": args.label, "measurement": args.measurement,
                "startedAt": started.isoformat(timespec="seconds"), "finishedAt": datetime.datetime.now().isoformat(timespec="seconds"),
                "input": str(args.input), "output": str(out), "settings": {"min_hits": args.min_hits, "min_density": args.min_density},
                "timingsSeconds": {"select": round(time.time() - t0, 1)},
                "versions": {"python": sys.version.split()[0], "platform": platform.platform(), "pyarrow": pa.__version__},
                "git": git_info()}
    stats = {f"{a}|{k}": v for (a, k), v in tot.items()}
    (results / "run.json").write_text(json.dumps(run_info, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (results / "stats.json").write_text(json.dumps(stats, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    md = [f"# Political text selection {run_id}", "", args.label or "", "",
          f"Measurement {args.measurement}; flagged at {args.min_hits} matches and {args.min_density} per 1000 characters. "
          f"Web documents in {tot[('docs', 'in')]:,}, dropped {tot[('docs', 'dropped')]:,} ({pct(tot[('docs', 'dropped')], tot[('docs', 'in')])}).",
          "", "| Alignment | Characters in | Dropped | Share of all web characters, before | After |", "|---|---|---|---|---|"]
    all_in = sum(tot[(a, "in")] for a in ALIGNMENTS)
    all_out = sum(tot[(a, "out")] for a in ALIGNMENTS)
    for a in ALIGNMENTS:
        md.append(f"| {a} | {tot[(a, 'in')]:,} | {tot[(a, 'dropped')]:,} ({pct(tot[(a, 'dropped')], tot[(a, 'in')])}) | "
                  f"{pct(tot[(a, 'in')], all_in)} | {pct(tot[(a, 'out')], all_out)} |")
    md += [f"| all | {all_in:,} | {all_in - all_out:,} ({pct(all_in - all_out, all_in)}) | | |", "",
           f"Wikipedia and ParlaMint: unchanged, linked. Timings (s): {json.dumps(run_info['timingsSeconds'])}"]
    (results / "summary.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    log(f"done: {results}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(required=True)
    m = sub.add_parser("measure", help="count political terms per document, with a blind reading")
    m.add_argument("--input", default=str(DEDUP_V1))
    m.add_argument("--terms", default=str(TERMS))
    m.add_argument("--label", default="")
    m.add_argument("--limit", type=int, default=None, help="only the first N files (smoke test)")
    m.add_argument("--workers", type=int, default=None)
    m.set_defaults(func=measure)
    d = sub.add_parser("sides", help="blind reading of unflagged documents per side")
    d.add_argument("--measurement", required=True)
    d.add_argument("--input", default=str(DEDUP_V1))
    d.set_defaults(func=sides)
    s = sub.add_parser("select", help="drop flagged web documents, write the corpus")
    s.add_argument("--measurement", required=True)
    s.add_argument("--input", default=str(DEDUP_V1))
    s.add_argument("--output", default=str(OUTPUT))
    s.add_argument("--min-hits", type=int, default=MIN_HITS)
    s.add_argument("--min-density", type=float, default=MIN_DENSITY)
    s.add_argument("--label", default="")
    s.add_argument("--limit", type=int, default=None)
    s.add_argument("--workers", type=int, default=None)
    s.set_defaults(func=select)
    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
