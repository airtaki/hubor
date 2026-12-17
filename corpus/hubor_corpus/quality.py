"""Quality selection of the corpus (phase 4.4 of PLAN.md).

    uv run python -I -m hubor_corpus.quality measure --label "..."
    uv run python -I -m hubor_corpus.quality select --measurement <run id> --label "..."

`measure` scores every cleaned FineWeb2-HQ document for spelling (Hunspell) and every host for signs
of machine translation, and writes excerpts of the largest suspect hosts and of documents around the
spelling threshold for review.

`select` drops documents by host (the reviewed list in corpus/lists/hosts.tsv and the suspect rule),
by spelling acceptance and by the old-spelling flag, writes the kept documents and the reason for
every dropped one, and prepares a blind reading. Method and results:
experiments/corpus-quality/RESULTS.md.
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
import urllib.parse
from pathlib import Path
import random
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq

from hubor_corpus.rules import WORD_RE, host_of

REPO = Path(__file__).resolve().parents[2]
DATA = Path.home() / "data/hubor"
CLEAN_V1 = DATA / "work/clean/v1"
HUNSPELL = DATA / "tools/hunspell/hu_HU"

LATIN_WORD_RE = re.compile(r"^[A-Za-zÀ-ɏ]+\.?$")
HYPHENS = "-–"
LANG_SUBDOMAIN_RE = re.compile(r"^(?:hu|hun|hu-hu|hungarian|magyar)\.")
HU_PATH_RE = re.compile(r"^/(?:hu|hu-hu|hun)(?:/|$)")
PATH_SPLIT_RE = re.compile(r"[^a-z]+")
EN_WORDS = frozenset("how to the and of for what is are with best vs your you can does why when do in on "
                     "an from about guide tips top ways benefits".split())
RU_WORDS = frozenset("kak dlja dlya chto ili pri ot vred lechenie simptomy prichiny kogda skolko mozhno "
                     "nado chem pochemu luchshie posle vo vremya bolit".split())
SUSPECT_MIN_DOCS = 20
SUSPECT_SLUG_SHARE = 0.30
MIN_JUDGED = 20
EXCERPT_HEAD = 500
EXCERPT_MID = 300
REVIEW_HOSTS = 200
BAND_SAMPLES = 15
HOST_LIST = REPO / "corpus/lists/hosts.tsv"
MIN_ACCEPTANCE = 0.60
HOST_DECISIONS = {"keep", "mt", "wiki-copy", "drop"}
BLIND_PER_STRATUM = 20
BLIND_HEAD = 1000
BLIND_MID = 500


def log(msg: str) -> None:
    print(f"[{datetime.datetime.now():%H:%M:%S}] {msg}", flush=True)


def rank(key: str) -> int:
    return int.from_bytes(hashlib.blake2b(key.encode(), digest_size=8).digest(), "big")


# ------------------------------------------------------------------------------------------ signals


def judged_words(line: str) -> list[tuple[str, bool]]:
    """The words the spelling measure judges, each with whether a period follows it.

    As in the corpus survey: words of one letter, capitalised words (mostly names) and words
    hyphenated to what comes before them (1990-ben, EU-ban) are left out; a word followed by a period
    is also accepted when Hunspell accepts it with the period, as it does abbreviations.
    """
    out = []
    for m in WORD_RE.finditer(line):
        w, start, end = m.group(), m.start(), m.end()
        if len(w) < 2 or w[0].isupper():
            continue
        if start >= 2 and line[start - 1] in HYPHENS and not line[start - 2].isspace():
            continue
        out.append((w, line[end:end + 1] == "."))
    return out


def is_lang_subdomain(host: str) -> bool:
    return bool(LANG_SUBDOMAIN_RE.match(host)) and not host.endswith(".hu")


def url_signals(url: str | None) -> tuple[bool, bool]:
    """(foreign words in the URL path, a /hu/ path on a domain outside .hu)."""
    if not url:
        return False, False
    try:
        parts = urllib.parse.urlsplit(url)
    except ValueError:
        return False, False
    path = parts.path.lower()
    toks = set(PATH_SPLIT_RE.split(path))
    foreign = len(toks & EN_WORDS) >= 2 or bool(toks & RU_WORDS)
    host = (parts.hostname or "")
    return foreign, bool(HU_PATH_RE.match(path)) and not host.endswith(".hu")


def excerpt(text: str) -> str:
    mid = len(text) // 2
    head = text[:EXCERPT_HEAD]
    if len(text) <= EXCERPT_HEAD + EXCERPT_MID:
        return text
    return head + "\n[…]\n" + text[mid:mid + EXCERPT_MID]


def load_host_list(path: Path) -> dict[str, str]:
    """host -> decision, from the reviewed list (comment lines and the header are skipped)."""
    out = {}
    for line in path.read_text(encoding="utf-8").split("\n"):
        if not line or line.startswith("#") or line.startswith("decision\t"):
            continue
        decision, host = line.split("\t")[:2]
        if decision not in HOST_DECISIONS:
            raise ValueError(f"unknown decision {decision!r} for {host}")
        out[host] = decision
    return out


# A page that says itself that it was machine translated (Microsoft support, Tripadvisor reviews, …).
# Found while reading the repeated paragraphs of step 4.5; see experiments/corpus-dedup/RESULTS.md.
MT_NOTICE_RE = re.compile(
    r"gépi fordítással (?:lett|készült)|gépi fordítás jognyilatkozata|értékelések gépi fordításai"
    r"|által készített fordításokat tartalmazhat|automatikusan (?:lett )?lefordít|gépi fordítást használ",
    re.IGNORECASE)


def drop_reason(decision: str | None, suspect: bool, judged: int, acceptance: float | None,
                old_spelling: bool, min_acceptance: float, mt_notice: bool = False) -> str | None:
    """Why a FineWeb2-HQ document is dropped, or None to keep it. Host reasons come first.

    A listed decision wins; a suspect host that is not listed as keep is dropped as suspected machine
    translation. Spelling is judged only with at least MIN_JUDGED judged words.
    """
    if decision in ("mt", "wiki-copy", "drop"):
        return {"mt": "mt", "wiki-copy": "wiki-copy", "drop": "host-drop"}[decision]
    if suspect and decision != "keep":
        return "mt-suspect"
    if mt_notice:
        return "mt-notice"
    if judged >= MIN_JUDGED and acceptance is not None and acceptance < min_acceptance:
        return "spelling"
    if old_spelling:
        return "old-spelling"
    return None


def blind_excerpt(text: str) -> str:
    if len(text) <= BLIND_HEAD + BLIND_MID:
        return text
    mid = len(text) // 2
    return text[:BLIND_HEAD] + "\n[…]\n" + text[mid:mid + BLIND_MID]


def stratum_of(reason: str | None) -> str:
    if reason in ("mt", "mt-suspect", "mt-notice"):
        return "dropped-mt"
    if reason == "spelling":
        return "dropped-spelling"
    return "kept" if reason is None else ""


# ------------------------------------------------------------------------------------ worker side

_W: dict[str, Any] = {}


def vocab_task(path: str) -> set[str]:
    words: set[str] = set()
    for text in pq.read_table(path, columns=["text"]).column("text").to_pylist():
        for line in text.split("\n"):
            for w, dot in judged_words(line):
                words.add(w)
                if dot:
                    words.add(w + ".")
    return words


def init_score(rejected_path: str, out_dir: str) -> None:
    _W["rejected"] = frozenset(Path(rejected_path).read_text(encoding="utf-8").split("\n"))
    _W["out"] = Path(out_dir)


def score_task(path: str) -> dict:
    rejected = _W["rejected"]
    table = pq.read_table(path, columns=["id", "url", "text", "chars", "quality_score"])
    rows = []
    hosts: dict[str, list] = {}
    samples: dict[str, list] = {}
    band: dict[str, list] = collections.defaultdict(list)
    hist_docs = [0] * 101
    hist_chars = [0] * 101
    few = [0, 0]
    for doc_id, url, text, chars, q in zip(*(table.column(c).to_pylist() for c in
                                             ("id", "url", "text", "chars", "quality_score"))):
        judged = accepted = 0
        for line in text.split("\n"):
            ws = judged_words(line)
            judged += len(ws)
            accepted += sum(1 for w, dot in ws if w not in rejected or (dot and w + "." not in rejected))
        acc = accepted / judged if judged else None
        host = host_of(url)
        foreign, hu_path = url_signals(url)
        rows.append({"id": doc_id, "host": host, "chars": chars, "judged": judged, "accepted": accepted,
                     "acceptance": acc, "foreign_slug": foreign, "hu_path": hu_path})
        h = hosts.setdefault(host, [0, 0, 0.0, 0, 0, 0, 0])
        h[0] += 1; h[1] += chars; h[2] += q or 0.0; h[3] += foreign; h[4] += hu_path
        h[5] += judged; h[6] += accepted
        k = rank(doc_id)
        s = samples.setdefault(host, [])
        if len(s) < 2 or k < s[-1][0]:
            s.append((k, url, chars, q, acc, excerpt(text)))
            s.sort()
            del s[2:]
        if judged >= MIN_JUDGED:
            b = int(acc * 100)
            hist_docs[b] += 1
            hist_chars[b] += chars
            for lo, hi in ((0.0, 0.6), (0.6, 0.7), (0.7, 0.8), (0.8, 0.9)):
                if lo <= acc < hi:
                    band[f"{lo:.1f}-{hi:.1f}"].append((k, doc_id, url, chars, acc, excerpt(text)))
        else:
            few[0] += 1
            few[1] += chars
    out = _W["out"] / "scores" / (Path(path).stem + ".parquet")
    out.parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(pa.Table.from_pylist(rows), out, compression="zstd")
    return {"hosts": hosts, "samples": samples, "hist_docs": hist_docs, "hist_chars": hist_chars,
            "few": few, "band": {k: heapq.nsmallest(BAND_SAMPLES, v) for k, v in band.items()}}


def init_select(host_list: dict, suspects: frozenset, scores_dir: str, out_dir: str, dropped_dir: str,
                min_acceptance: float) -> None:
    _W.update(host_list=host_list, suspects=suspects, scores=Path(scores_dir), out=Path(out_dir),
              dropped=Path(dropped_dir), min_acceptance=min_acceptance)


def select_task(path: str) -> dict:
    stem = Path(path).stem
    table = pq.read_table(path)
    scores = pq.read_table(_W["scores"] / f"{stem}.parquet")
    if table.column("id").to_pylist() != scores.column("id").to_pylist():
        raise RuntimeError(f"{stem}: score rows do not match the cleaned rows")
    hosts = scores.column("host").to_pylist()
    judged = scores.column("judged").to_pylist()
    acc = scores.column("acceptance").to_pylist()
    old = table.column("old_spelling").to_pylist()
    ids = table.column("id").to_pylist()
    chars = table.column("chars").to_pylist()
    texts = table.column("text").to_pylist()
    urls = table.column("url").to_pylist()
    keep_mask, dropped = [], []
    counts: dict[str, list[int]] = collections.defaultdict(lambda: [0, 0])
    blind: dict[str, list] = collections.defaultdict(list)
    for i, host in enumerate(hosts):
        reason = drop_reason(_W["host_list"].get(host), host in _W["suspects"], judged[i], acc[i], old[i],
                             _W["min_acceptance"], MT_NOTICE_RE.search(texts[i]) is not None)
        c = counts[reason or "kept"]
        c[0] += 1
        c[1] += chars[i]
        keep_mask.append(reason is None)
        if reason:
            dropped.append({"id": ids[i], "host": host, "chars": chars[i], "reason": reason})
        st = stratum_of(reason)
        if st:
            blind[st].append((rank("blind:" + ids[i]), ids[i], urls[i], host, reason, chars[i], acc[i],
                              blind_excerpt(texts[i])))
    kept = table.filter(pa.array(keep_mask)).append_column(
        "acceptance", pa.array([a for a, k in zip(acc, keep_mask) if k], pa.float64()))
    pq.write_table(kept, _W["out"] / f"{stem}.parquet", compression="zstd")
    pq.write_table(pa.Table.from_pylist(dropped, schema=pa.schema(
        [("id", pa.string()), ("host", pa.string()), ("chars", pa.int64()), ("reason", pa.string())])),
        _W["dropped"] / f"{stem}.parquet", compression="zstd")
    return {"counts": dict(counts),
            "blind": {k: heapq.nsmallest(BLIND_PER_STRATUM, v) for k, v in blind.items()}}


# -------------------------------------------------------------------------------------- main side


def hunspell_rejects(words: list[str], dictionary: Path, workers: int) -> set[str]:
    """Words Hunspell does not accept. Non-Latin words are rejected without asking it."""
    rejected = {w for w in words if not LATIN_WORD_RE.match(w)}
    latin = [w for w in words if w not in rejected]
    chunks = [latin[i:i + 50_000] for i in range(0, len(latin), 50_000)]

    def run(chunk: list[str]) -> set[str]:
        out = subprocess.run(["hunspell", "-i", "utf-8", "-d", str(dictionary), "-l"],
                             input="\n".join(chunk) + "\n", capture_output=True, text=True, check=True).stdout
        return set(out.split())

    done = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        for r in pool.map(run, chunks):
            rejected |= r
            done += 1
            if done % 50 == 0:
                log(f"hunspell: {done}/{len(chunks)} chunks")
    return rejected


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def measure(args: argparse.Namespace) -> None:
    started = datetime.datetime.now()
    run_id = started.strftime("%Y-%m-%d-%H%M%S")
    work = DATA / "work/quality" / run_id
    results = REPO / "experiments/corpus-quality/results" / run_id
    for d in (work, results):
        d.mkdir(parents=True, exist_ok=True)
    files = sorted((Path(args.input) / "fineweb2_hq").glob("*.parquet"))
    if args.limit:
        files = files[:args.limit]
    workers = args.workers or os.cpu_count() or 4
    ctx = multiprocessing.get_context("spawn")
    timings = {}

    t = time.time()
    vocab: set[str] = set()
    with concurrent.futures.ProcessPoolExecutor(workers, mp_context=ctx) as pool:
        for i, words in enumerate(pool.map(vocab_task, map(str, files), chunksize=4), 1):
            vocab |= words
            if i % 500 == 0:
                log(f"vocabulary: {i}/{len(files)} files, {len(vocab):,} words")
    timings["vocabulary"] = round(time.time() - t, 1)
    log(f"vocabulary: {len(vocab):,} distinct judged words")

    t = time.time()
    rejected = hunspell_rejects(sorted(vocab), Path(args.hunspell), workers)
    timings["hunspell"] = round(time.time() - t, 1)
    log(f"hunspell: {len(rejected):,} rejected")
    rejected_path = work / "rejected-words.txt"
    rejected_path.write_text("\n".join(sorted(rejected)), encoding="utf-8")
    n_vocab = len(vocab)
    del vocab

    t = time.time()
    hosts: dict[str, list] = {}
    samples: dict[str, list] = {}
    bands: dict[str, list] = collections.defaultdict(list)
    hist_docs = [0] * 101
    hist_chars = [0] * 101
    few = [0, 0]
    with concurrent.futures.ProcessPoolExecutor(workers, mp_context=ctx, initializer=init_score,
                                                initargs=(str(rejected_path), str(work))) as pool:
        for i, res in enumerate(pool.map(score_task, map(str, files), chunksize=4), 1):
            for host, v in res["hosts"].items():
                h = hosts.setdefault(host, [0, 0, 0.0, 0, 0, 0, 0])
                for j, x in enumerate(v):
                    h[j] += x
            for host, s in res["samples"].items():
                samples[host] = heapq.nsmallest(2, samples.get(host, []) + s)
            for k, v in res["band"].items():
                bands[k] = heapq.nsmallest(BAND_SAMPLES, bands[k] + v)
            for j in range(101):
                hist_docs[j] += res["hist_docs"][j]
                hist_chars[j] += res["hist_chars"][j]
            few[0] += res["few"][0]
            few[1] += res["few"][1]
            if i % 500 == 0:
                log(f"scores: {i}/{len(files)} files")
    timings["scores"] = round(time.time() - t, 1)

    # Hosts: the full table goes to the work folder; the summary keeps the totals.
    total_docs = sum(h[0] for h in hosts.values())
    total_chars = sum(h[1] for h in hosts.values())

    def suspect(host: str, h: list) -> str:
        if is_lang_subdomain(host):
            return "lang-subdomain"
        if h[0] >= SUSPECT_MIN_DOCS and h[3] / h[0] >= SUSPECT_SLUG_SHARE:
            return "foreign-slug"
        return ""

    table = []
    for host, h in hosts.items():
        table.append({"host": host, "docs": h[0], "chars": h[1], "mean_quality": h[2] / h[0],
                      "foreign_slug_share": h[3] / h[0], "hu_path_share": h[4] / h[0],
                      "acceptance": h[6] / h[5] if h[5] else None, "suspect": suspect(host, h)})
    table.sort(key=lambda r: -r["chars"])
    with open(work / "hosts.tsv", "w", encoding="utf-8") as f:
        f.write("host\tdocs\tchars\tmean_quality\tforeign_slug_share\thu_path_share\tacceptance\tsuspect\n")
        for r in table:
            acc = "" if r["acceptance"] is None else f"{r['acceptance']:.4f}"
            f.write(f"{r['host']}\t{r['docs']}\t{r['chars']}\t{r['mean_quality']:.3f}\t{r['foreign_slug_share']:.3f}\t"
                    f"{r['hu_path_share']:.3f}\t{acc}\t{r['suspect']}\n")

    sus = [r for r in table if r["suspect"]]
    sus_chars = sum(r["chars"] for r in sus)
    by_kind = collections.Counter()
    by_kind_docs = collections.Counter()
    for r in sus:
        by_kind[r["suspect"]] += r["chars"]
        by_kind_docs[r["suspect"]] += r["docs"]
    top = sus[:args.review_hosts]
    hu_path_chars = sum(r["chars"] for r in table if r["hu_path_share"] >= 0.5)
    wiki_chars = sum(r["chars"] for r in table if r["host"].endswith("wikipedia.org"))

    judged_docs = sum(hist_docs)
    cum = 0
    under = {}
    for j in range(101):
        cum += hist_docs[j]
        if j + 1 in (60, 70, 75, 80, 85, 90):
            under[j + 1] = {"docs": cum, "chars": sum(hist_chars[:j + 1])}
    median = None
    c = 0
    for j in range(101):
        c += hist_docs[j]
        if c >= judged_docs / 2:
            median = j
            break

    stats = {
        "files": len(files), "docs": total_docs, "chars": total_chars,
        "distinct_judged_words": n_vocab, "rejected_words": len(rejected),
        "docs_under_min_judged": {"docs": few[0], "chars": few[1], "min_judged": MIN_JUDGED},
        "acceptance_median_bin": median,
        "acceptance_under": under,
        "acceptance_hist_docs": hist_docs, "acceptance_hist_chars": hist_chars,
        "hosts": len(hosts),
        "suspect": {"hosts": len(sus), "chars": sus_chars, "docs": sum(r["docs"] for r in sus),
                    "by_kind_chars": dict(by_kind), "by_kind_docs": dict(by_kind_docs),
                    "top_review_hosts": len(top), "top_review_chars": sum(r["chars"] for r in top)},
        "hu_path_hosts_chars": hu_path_chars,
        "wikipedia_hosts_chars": wiki_chars,
    }
    run_info = {
        "id": run_id, "label": args.label, "startedAt": started.isoformat(timespec="seconds"),
        "finishedAt": datetime.datetime.now().isoformat(timespec="seconds"),
        "input": str(args.input), "files": len(files), "workDir": str(work), "timingsSeconds": timings,
        "settings": {"suspect_min_docs": SUSPECT_MIN_DOCS, "suspect_slug_share": SUSPECT_SLUG_SHARE,
                     "min_judged": MIN_JUDGED, "en_words": sorted(EN_WORDS), "ru_words": sorted(RU_WORDS)},
        "versions": {"python": sys.version.split()[0], "platform": platform.platform(), "pyarrow": pa.__version__,
                     "hunspell": subprocess.run(["hunspell", "-v"], capture_output=True, text=True).stdout.split("\n")[0]},
        "hunspellDictionary": {"aff": sha256(Path(args.hunspell + ".aff")), "dic": sha256(Path(args.hunspell + ".dic"))},
        "git": {"commit": subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO, capture_output=True, text=True).stdout.strip(),
                "dirty": bool(subprocess.run(["git", "status", "--porcelain"], cwd=REPO, capture_output=True, text=True).stdout.strip())},
    }
    (results / "run.json").write_text(json.dumps(run_info, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (results / "stats.json").write_text(json.dumps(stats, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (results / "summary.md").write_text(summary(run_info, stats, top), encoding="utf-8")
    write_review(work, run_id, top, samples, bands)
    log(f"done: {results}")


def pct(a: float, b: float) -> str:
    return f"{100 * a / b:.2f}%" if b else "–"


def summary(run_info: dict, s: dict, top: list) -> str:
    sus = s["suspect"]
    md = [f"# Corpus quality measurement {run_info['id']}", "", run_info["label"] or "", "",
          f"FineWeb2-HQ after cleaning: {s['docs']:,} documents, {s['chars']:,} characters, {s['hosts']:,} hosts.", "",
          "## Spelling", "",
          f"- Distinct judged words: {s['distinct_judged_words']:,}; rejected by Hunspell: {s['rejected_words']:,}.",
          f"- Documents with fewer than {s['docs_under_min_judged']['min_judged']} judged words (no score): "
          f"{s['docs_under_min_judged']['docs']:,}.",
          f"- Median document acceptance: {s['acceptance_median_bin']}%.", "",
          "| Acceptance under | Documents | Characters |", "|---|---|---|"]
    for k, v in s["acceptance_under"].items():
        md.append(f"| {k}% | {v['docs']:,} ({pct(v['docs'], s['docs'])}) | {v['chars']:,} ({pct(v['chars'], s['chars'])}) |")
    md += ["", "## Hosts", "",
           f"- Suspect hosts: {sus['hosts']:,}, {sus['docs']:,} documents, {sus['chars']:,} characters "
           f"({pct(sus['chars'], s['chars'])}).",
           *[f"  - {k}: {v:,} characters ({pct(v, s['chars'])}), {sus['by_kind_docs'][k]:,} documents"
             for k, v in sus["by_kind_chars"].items()],
           f"- The {sus['top_review_hosts']} largest suspect hosts: {sus['top_review_chars']:,} characters "
           f"({pct(sus['top_review_chars'], sus['chars'])} of the suspect characters).",
           f"- Hosts with most pages under a /hu/ path outside .hu: {s['hu_path_hosts_chars']:,} characters "
           f"({pct(s['hu_path_hosts_chars'], s['chars'])}).",
           f"- Wikipedia hosts: {s['wikipedia_hosts_chars']:,} characters ({pct(s['wikipedia_hosts_chars'], s['chars'])}).",
           "", "## The 40 largest suspect hosts", "",
           "| Host | Documents | Characters | Kind | Foreign URLs | Mean quality | Acceptance |", "|---|---|---|---|---|---|---|"]
    for r in top[:40]:
        acc = "–" if r["acceptance"] is None else f"{100 * r['acceptance']:.1f}%"
        md.append(f"| {r['host']} | {r['docs']:,} | {r['chars']:,} | {r['suspect']} | {100 * r['foreign_slug_share']:.0f}% | "
                  f"{r['mean_quality']:.2f} | {acc} |")
    md += ["", f"Timings (s): {json.dumps(run_info['timingsSeconds'])}"]
    return "\n".join(md) + "\n"


def write_review(work: Path, run_id: str, top: list, samples: dict, bands: dict) -> None:
    md = [f"# Quality measurement {run_id}: review excerpts", "",
          "Third-party text, kept outside the repo. Two documents per host, chosen by a hash of their id; "
          "each excerpt is the start of the document and a piece from its middle.", "",
          f"## The {len(top)} largest suspect hosts", ""]
    for i, r in enumerate(top, 1):
        md += [f"### {i}. {r['host']} ({r['docs']:,} documents, {r['chars']:,} characters, {r['suspect']}, "
               f"foreign URLs {100 * r['foreign_slug_share']:.0f}%)", ""]
        for _k, url, chars, q, acc, ex in samples.get(r["host"], []):
            a = "–" if acc is None else f"{100 * acc:.0f}%"
            md += [f"{url} ({chars:,} characters, quality {q:.2f}, acceptance {a})", "", "```text", ex, "```", ""]
    md += ["## Documents by spelling acceptance", ""]
    for band, items in sorted(bands.items()):
        md += [f"### Acceptance {band}", ""]
        for _k, doc_id, url, chars, acc, ex in items:
            md += [f"#### {doc_id} ({100 * acc:.1f}%, {chars:,} characters)", "", url or "", "", "```text", ex, "```", ""]
    (work / "review.md").write_text("\n".join(md) + "\n", encoding="utf-8")


def select(args: argparse.Namespace) -> None:
    started = datetime.datetime.now()
    run_id = started.strftime("%Y-%m-%d-%H%M%S")
    measured = DATA / "work/quality" / args.measurement
    work = DATA / "work/quality" / run_id
    results = REPO / "experiments/corpus-quality/results" / run_id
    out = Path(args.output)
    if out.exists() and any(out.iterdir()):
        sys.exit(f"{out} exists and is not empty")
    for d in (work / "dropped", results, out):
        d.mkdir(parents=True, exist_ok=True)
    files = sorted((Path(args.input) / "fineweb2_hq").glob("*.parquet"))
    if args.limit:
        files = files[:args.limit]
    host_list = load_host_list(Path(args.hosts))
    suspects = frozenset(line.split("\t")[0] for line in
                         (measured / "hosts.tsv").read_text(encoding="utf-8").split("\n")[1:]
                         if line and line.split("\t")[7])
    unknown = [h for h in host_list if h not in suspects]
    log(f"host list: {len(host_list)} hosts ({len(unknown)} not suspect); suspect hosts: {len(suspects):,}")
    workers = args.workers or os.cpu_count() or 4
    ctx = multiprocessing.get_context("spawn")

    t = time.time()
    counts: dict[str, list[int]] = collections.defaultdict(lambda: [0, 0])
    blind: dict[str, list] = collections.defaultdict(list)
    with concurrent.futures.ProcessPoolExecutor(workers, mp_context=ctx, initializer=init_select, initargs=(
            host_list, suspects, str(measured / "scores"), str(out), str(work / "dropped"),
            args.min_acceptance)) as pool:
        for i, res in enumerate(pool.map(select_task, map(str, files), chunksize=4), 1):
            for k, (d, c) in res["counts"].items():
                counts[k][0] += d
                counts[k][1] += c
            for k, v in res["blind"].items():
                blind[k] = heapq.nsmallest(BLIND_PER_STRATUM, blind[k] + v)
            if i % 500 == 0:
                log(f"select: {i}/{len(files)} files")
    elapsed = round(time.time() - t, 1)

    total = [sum(v[0] for v in counts.values()), sum(v[1] for v in counts.values())]
    stats = {"files": len(files), "docs": total[0], "chars": total[1],
             "by_reason": {k: {"docs": v[0], "chars": v[1]} for k, v in sorted(counts.items())}}
    run_info = {
        "id": run_id, "label": args.label, "startedAt": started.isoformat(timespec="seconds"),
        "finishedAt": datetime.datetime.now().isoformat(timespec="seconds"),
        "input": str(args.input), "measurement": args.measurement, "output": str(out), "workDir": str(work),
        "files": len(files), "timingsSeconds": {"select": elapsed},
        "settings": {"min_acceptance": args.min_acceptance, "min_judged": MIN_JUDGED,
                     "blind_per_stratum": BLIND_PER_STRATUM},
        "hostList": {"path": str(Path(args.hosts).relative_to(REPO)) if Path(args.hosts).is_relative_to(REPO)
                     else args.hosts, "sha256": sha256(Path(args.hosts)), "hosts": len(host_list),
                     "not_suspect": unknown},
        "versions": {"python": sys.version.split()[0], "platform": platform.platform(), "pyarrow": pa.__version__},
        "git": {"commit": subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO, capture_output=True, text=True).stdout.strip(),
                "dirty": bool(subprocess.run(["git", "status", "--porcelain"], cwd=REPO, capture_output=True, text=True).stdout.strip())},
    }
    (results / "run.json").write_text(json.dumps(run_info, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (results / "stats.json").write_text(json.dumps(stats, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (results / "summary.md").write_text(select_summary(run_info, stats), encoding="utf-8")
    write_blind(work, results, run_id, blind)
    log(f"done: {results}")


REASONS = [("kept", "Kept"), ("mt", "Host list: machine translation"),
           ("mt-suspect", "Suspect host, not listed as keep"),
           ("mt-notice", "The page says it is machine translated"), ("wiki-copy", "Host list: Wikipedia copy"),
           ("host-drop", "Host list: other"), ("spelling", "Spelling acceptance under the threshold"),
           ("old-spelling", "Old spelling")]


def select_summary(run_info: dict, s: dict) -> str:
    st = run_info["settings"]
    md = [f"# Corpus quality selection {run_info['id']}", "", run_info["label"] or "", "",
          f"FineWeb2-HQ in: {s['docs']:,} documents, {s['chars']:,} characters. Measurement "
          f"{run_info['measurement']}; host list sha256 {run_info['hostList']['sha256'][:12]}… "
          f"({run_info['hostList']['hosts']} hosts); spelling threshold {st['min_acceptance']:.0%} "
          f"(documents with at least {st['min_judged']} judged words).", "",
          "| | Documents | Characters |", "|---|---|---|"]
    for key, name in REASONS:
        v = s["by_reason"].get(key, {"docs": 0, "chars": 0})
        md.append(f"| {name} | {v['docs']:,} ({pct(v['docs'], s['docs'])}) | {v['chars']:,} ({pct(v['chars'], s['chars'])}) |")
    md += ["", f"Timings (s): {json.dumps(run_info['timingsSeconds'])}"]
    return "\n".join(md) + "\n"


def write_blind(work: Path, results: Path, run_id: str, blind: dict) -> None:
    items = [(st, x) for st in sorted(blind) for x in blind[st]]
    random.Random(run_id).shuffle(items)
    md = [f"# Quality selection {run_id}: blind reading", "",
          "Third-party text, kept outside the repo. Excerpts from dropped and kept documents, mixed; the "
          "key is in key.json. Score each in scores.md before opening the key.", ""]
    key = []
    for n, (st, (_k, doc_id, url, host, reason, chars, acc, ex)) in enumerate(items, 1):
        md += [f"## {n}", "", "```text", ex, "```", ""]
        key.append({"number": n, "stratum": st, "reason": reason, "id": doc_id, "url": url, "host": host,
                    "chars": chars, "acceptance": acc})
    (work / "blind.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    (work / "key.json").write_text(json.dumps(key, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    sc = [f"# Blind reading of quality selection {run_id}", "",
          "Quality: good, borderline, junk. Machine translation: yes, unsure, no. Scored before the key "
          f"(`{work}/key.json`) is opened.", "",
          "| # | Quality | Machine translation | Note |", "|---|---|---|---|"]
    sc += [f"| {n} | | | |" for n in range(1, len(items) + 1)]
    (results / "scores.md").write_text("\n".join(sc) + "\n", encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(required=True)
    m = sub.add_parser("measure", help="score documents and hosts")
    m.add_argument("--input", default=str(CLEAN_V1))
    m.add_argument("--hunspell", default=str(HUNSPELL))
    m.add_argument("--label", default="")
    m.add_argument("--limit", type=int, default=None, help="only the first N files (for a smoke test)")
    m.add_argument("--review-hosts", type=int, default=REVIEW_HOSTS)
    m.add_argument("--workers", type=int, default=None)
    m.set_defaults(func=measure)
    s = sub.add_parser("select", help="drop documents by host, spelling and old spelling")
    s.add_argument("--measurement", required=True, help="run id of the measure run whose scores to use")
    s.add_argument("--input", default=str(CLEAN_V1))
    s.add_argument("--hosts", default=str(HOST_LIST))
    s.add_argument("--min-acceptance", type=float, default=MIN_ACCEPTANCE)
    s.add_argument("--output", default=str(DATA / "work/quality/v1/fineweb2_hq"))
    s.add_argument("--label", default="")
    s.add_argument("--limit", type=int, default=None, help="only the first N files (for a smoke test)")
    s.add_argument("--workers", type=int, default=None)
    s.set_defaults(func=select)
    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
