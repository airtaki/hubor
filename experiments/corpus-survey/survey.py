"""Corpus survey, phase 4.2 of PLAN.md.

Measures the downloaded samples of every corpus source (see corpus/SOURCES.md): size, encoding errors,
spelling, mixed languages, boilerplate, swearing, news sites by political alignment, quality scores,
duplicate clusters and personal data. Trains a provisional BPE only to estimate tokens per word, and
draws documents for blind reading.

Cheap measurements run over every document of the downloaded files; Hunspell, repeated lines, the BPE
and the blind reading use a fixed random sample per source.

Run from the repo root:

    uv run python -I experiments/corpus-survey/survey.py --label "..."

Numbers go to experiments/corpus-survey/results/<id>/ (run.json, stats.json, summary.md, scores.md).
The blind documents and their key hold third-party text, so they go outside the repo, to
~/data/hubor/work/corpus-survey/<id>/ (blind.md, key.json).
"""

from __future__ import annotations

import argparse
import bz2
import collections
import concurrent.futures
import datetime
import hashlib
import io
import json
import multiprocessing
import os
import platform
import random
import re
import subprocess
import sys
import time
import unicodedata
import urllib.parse
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Iterable, Iterator, NamedTuple

import mwparserfromhell
import pyarrow
import pyarrow.parquet as pq
import tokenizers
import zstandard
from tokenizers import Tokenizer, models, normalizers, pre_tokenizers, trainers

REPO = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent

SOURCES = ("fineweb2", "fineweb2_hq", "hplt3_bin10", "wikipedia")
FILES = {
    "fineweb2": "fineweb-2/data/hun_Latn/train/000_00000.parquet",
    "fineweb2_hq": "fineweb2-hq/hun_Latn/000_00000.parquet",
    "hplt3_bin10": "hplt3/hun_Latn-10_1.jsonl.zst",
    "wikipedia": "wikipedia/huwiki-latest-pages-articles.xml.bz2",
}
# Whole-source sizes from the publishers, for extrapolation (corpus/SOURCES.md).
TOTALS = {
    "fineweb2": {"documents": 49_935_986, "words": 30_919_839_164},
    "fineweb2_hq": {"documents": 4_527_332},
    "hplt3": {"documents": 75_122_917, "characters": 295_708_473_656},
}

WORD_RE = re.compile(r"[^\W\d_]+")
# Words Hunspell can judge: Latin letters, including accented ones, and an optional final period for
# abbreviations (the dictionary knows "stb.", "kb.", "II."). Anything else counts as not Hungarian.
LATIN_WORD_RE = re.compile(r"^[A-Za-zÀ-ɏ]+\.?$")
HYPHENS = "-–"
LATIN1_RE = re.compile(r"[õûÕÛ]")
CIRCUMFLEX_RE = re.compile(r"[ôÔ]")
DOUBLE_ACUTE_RE = re.compile(r"[őűŐŰ]")
_CP1252_TAIL = " -¿‘-„†-•…‰ŠšŒœŽžŸ"
MOJIBAKE_RE = re.compile(f"Ã[{_CP1252_TAIL}]|Å[{_CP1252_TAIL}]|â€")
CZ_WORD_RE = re.compile(r"\b\w*cz\w*\b", re.IGNORECASE)
EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]*\w")
PHONE_RE = re.compile(r"(?<!\d)(?:\+36|06)[\s/-]?\(?\d{1,2}\)?[\s/-]?\d{3}[\s-]?\d{3,4}(?!\d)")
BOILER_RE = re.compile(
    r"\b(?:süti\w*|cookie\w*|adatvédelmi|minden jog fenntartva|kosárba|kosár|bejelentkezés|"
    r"regisztráció|hírlevél\w*|feliratkoz\w*|elfogadom|copyright)\b",
    re.IGNORECASE,
)
SPACE_RE = re.compile(r"\s+")
REGISTERS = ("MT", "LY", "SP", "ID", "NA", "HI", "IN", "OP", "IP")
REPEATED_MIN_DOCS = 5
LOW_ACCEPTANCE_LINE_WORDS = 5
LOW_ACCEPTANCE = 0.5
BPE_TRAIN_CHARS = 5_000
BPE_VOCAB = 32_000
BLIND_EXCERPT = 1_500
# Words with cz as a share of all words; names such as Rácz or Lőrincz keep it low in modern text.
CZ_FREQUENT = 0.01


class Doc(NamedTuple):
    """Cheap per-document measurements, made on every document."""

    group: str
    chars: int
    words: int
    lines: int
    latin1: int
    latin1_dominant: bool
    circumflex: int
    circumflex_dominant: bool
    mojibake: int
    replacement: int
    non_nfc: bool
    cz_words: int
    cz_frequent: bool
    strong: int
    slur: int
    mild: int
    emails: int
    phones: int
    boiler_lines: int
    alignment: str
    cluster: int
    score: float | None
    foreign_segments: float | None
    pii: bool | None


# ---------------------------------------------------------------------------------------------- lists


def load_profanity(path: Path) -> dict[str, re.Pattern[str]]:
    by_tier: dict[str, list[str]] = collections.defaultdict(list)
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        tier, pattern, *_ = line.split("\t")
        by_tier[tier].append(f"(?:{pattern})")
    return {tier: re.compile("|".join(p), re.IGNORECASE) for tier, p in by_tier.items()}


def load_news(path: Path) -> dict[str, str]:
    out = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        domain, alignment, changed, *_ = line.split("\t") + ["", ""]
        out[domain.strip().lower()] = "changed" if changed.strip() else alignment.strip()
    return out


def host_of(url: str | None) -> str:
    if not url:
        return ""
    try:
        host = urllib.parse.urlsplit(url).hostname or ""
    except ValueError:
        return ""
    for prefix in ("www.", "m.", "mobil."):
        if host.startswith(prefix):
            host = host[len(prefix):]
    return host


def alignment_of(host: str, news: dict[str, str]) -> str:
    if host.startswith(("forum.", "blog.")):
        return ""
    parts = host.split(".")
    for i in range(len(parts) - 1):
        hit = news.get(".".join(parts[i:]))
        if hit:
            return hit
    return ""


# ------------------------------------------------------------------------------------ worker state

_W: dict[str, Any] = {}


def init_worker(profanity_path: str, news_path: str, hq_ids: frozenset[str], rejected: frozenset[str]):
    _W["profanity"] = load_profanity(Path(profanity_path))
    _W["news"] = load_news(Path(news_path))
    _W["hq_ids"] = hq_ids
    _W["rejected"] = rejected


def measure(text: str, url: str | None, group: str, cluster: int, score: float | None,
            foreign_segments: float | None, pii: bool | None) -> tuple[Doc, str]:
    prof = _W["profanity"]
    lines = text.split("\n")
    host = host_of(url)
    words = len(WORD_RE.findall(text))
    latin1 = len(LATIN1_RE.findall(text))
    circumflex = len(CIRCUMFLEX_RE.findall(text))
    o_u_double = len(DOUBLE_ACUTE_RE.findall(text))
    cz_words = len(CZ_WORD_RE.findall(text))
    doc = Doc(
        group=group,
        chars=len(text),
        words=words,
        lines=sum(1 for line in lines if line.strip()),
        latin1=latin1,
        latin1_dominant=latin1 > o_u_double,
        circumflex=circumflex,
        circumflex_dominant=circumflex > o_u_double,
        mojibake=len(MOJIBAKE_RE.findall(text)),
        replacement=text.count("�"),
        non_nfc=not unicodedata.is_normalized("NFC", text),
        cz_words=cz_words,
        cz_frequent=cz_words >= max(3, CZ_FREQUENT * words),
        strong=len(prof["strong"].findall(text)),
        slur=len(prof["slur"].findall(text)),
        mild=len(prof["mild"].findall(text)),
        emails=len(EMAIL_RE.findall(text)),
        phones=len(PHONE_RE.findall(text)),
        boiler_lines=sum(1 for line in lines if BOILER_RE.search(line)),
        alignment=alignment_of(host, _W["news"]),
        cluster=cluster,
        score=score,
        foreign_segments=foreign_segments,
        pii=pii,
    )
    return doc, host


# ------------------------------------------------------------------------------------- full pass


def parquet_task(args: tuple[str, str, list[int], dict[int, list[int]]]):
    """Measure some row groups of a Parquet file; return their docs, hosts and sampled documents."""
    source, path, row_groups, wanted = args
    f = pq.ParquetFile(path)
    columns = ["id", "text", "url", "minhash_cluster_size"]
    if source == "fineweb2_hq":
        columns.append("quality_score")
    docs, hosts, sample = [], collections.Counter(), []
    for rg in row_groups:
        table = f.read_row_group(rg, columns=columns).to_pydict()
        keep = set(wanted.get(rg, ()))
        for i, text in enumerate(table["text"]):
            doc_id, url = table["id"][i], table["url"][i]
            if source == "fineweb2":
                group = "in_hq_shard" if doc_id in _W["hq_ids"] else "rest"
                score = None
            else:
                group, score = "all", table["quality_score"][i]
            doc, host = measure(text, url, group, table["minhash_cluster_size"][i], score, None, None)
            docs.append(doc)
            hosts[host] += 1
            if i in keep:
                sample.append({"id": doc_id, "url": url, "text": text, "group": group, "score": score})
    return docs, hosts, sample


def hplt_task(batch: list[dict]):
    docs, hosts = [], collections.Counter()
    for d in batch:
        doc, host = measure(d["text"], d["url"], d["group"], d["cluster"], d["mt"], d["foreign"], d["pii"])
        docs.append(doc)
        hosts[host] += 1
    return docs, hosts


def hplt_record(d: dict) -> dict:
    wr = d.get("web-register") or {}
    core = {k: wr.get(k, 0.0) for k in REGISTERS}
    top = max(core, key=core.get)
    group = top if core[top] >= 0.5 else "none"
    segs = d.get("seg_langs") or []
    foreign = (sum(1 for s in segs if s != "hun_Latn") / len(segs)) if segs else 0.0
    return {
        "id": d["id"], "url": d.get("u"), "text": d["text"], "group": group,
        "cluster": int(d.get("cluster_size") or 0), "mt": float(core["MT"]),
        "foreign": foreign, "pii": bool(d.get("pii")),
        "registers": {k: round(v, 3) for k, v in core.items()},
    }


def iter_hplt(path: Path, limit: int | None) -> Iterator[dict]:
    with path.open("rb") as fh:
        reader = io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(fh), encoding="utf-8")
        for i, line in enumerate(reader):
            if limit is not None and i >= limit:
                return
            yield hplt_record(json.loads(line))


def iter_wiki_pages(path: Path, limit: int | None) -> Iterator[tuple[str, str]]:
    """Yield (title, wikitext) for every article: main namespace, not a redirect."""
    count = 0
    with bz2.open(path, "rb") as fh:
        title = ns = text = None
        redirect = False
        for event, elem in ET.iterparse(fh, events=("end",)):
            tag = elem.tag.rsplit("}", 1)[-1]
            if tag == "title":
                title = elem.text
            elif tag == "ns":
                ns = elem.text
            elif tag == "redirect":
                redirect = True
            elif tag == "text":
                text = elem.text or ""
            elif tag == "page":
                if ns == "0" and not redirect and title:
                    yield title, text or ""
                    count += 1
                    if limit is not None and count >= limit:
                        return
                title = ns = text = None
                redirect = False
                elem.clear()


WIKI_DROP_LINKS = ("fájl:", "kép:", "file:", "image:", "kategória:", "category:", "média:", "media:")
WIKI_DROP_TAGS = {"ref", "gallery", "references", "math", "timeline", "imagemap", "score", "table"}


def wiki_to_text(item: tuple[str, str]) -> tuple[str, str, int]:
    """Plain text from wikitext, good enough for a survey (the real extraction is phase 4.3)."""
    title, wikitext = item
    code = mwparserfromhell.parse(wikitext)
    for link in code.filter_wikilinks(recursive=True):
        if str(link.title).strip().lower().startswith(WIKI_DROP_LINKS):
            try:
                code.remove(link)
            except ValueError:
                pass
    for tag in code.filter_tags(recursive=True):
        if str(tag.tag).strip().lower() in WIKI_DROP_TAGS:
            try:
                code.remove(tag)
            except ValueError:
                pass
    text = code.strip_code(normalize=True, collapse=True, keep_template_params=False)
    lines = [line.strip() for line in text.split("\n")]
    text = "\n".join(line for line in lines if line and not line.startswith(("thumb|", "bélyegkép|")))
    return title, text, len(wikitext)


def wiki_task(batch: list[tuple[str, str]]):
    docs, sample = [], []
    for title, wikitext in batch:
        title, text, _ = wiki_to_text((title, wikitext))
        doc, _host = measure(text, None, "all", 0, None, None, None)
        docs.append(doc)
        sample.append({"id": title, "url": "https://hu.wikipedia.org/wiki/" + urllib.parse.quote(title.replace(" ", "_")),
                       "text": text, "group": "all", "score": None})
    return docs, sample


def batched(it: Iterable, n: int) -> Iterator[list]:
    batch = []
    for x in it:
        batch.append(x)
        if len(batch) == n:
            yield batch
            batch = []
    if batch:
        yield batch


def reservoir(it: Iterable, k: int, rng: random.Random, sink: list) -> Iterator:
    """Pass items through while keeping a uniform random sample of k of them in sink."""
    for n, x in enumerate(it):
        if n < k:
            sink.append(x)
        else:
            j = rng.randrange(n + 1)
            if j < k:
                sink[j] = x
        yield x


# ------------------------------------------------------------------------------- sample analysis


def judged_words(line: str) -> list[tuple[str, bool]]:
    """The words the spelling measure judges, each with whether a period follows it.

    Left out: words of one letter; capitalised words, which are mostly names; and words hyphenated to
    what comes before them (1990-ben, II-ben, EU-ban, Rákóczi-féle), which are suffixes or compound
    tails that Hunspell cannot judge alone. A word followed by a period also counts as accepted when
    Hunspell accepts it with the period, as it does abbreviations.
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


def words_task(texts: list[str]) -> collections.Counter:
    c: collections.Counter = collections.Counter()
    for t in texts:
        c.update(w for w in WORD_RE.findall(t) if len(w) >= 2)
        for line in t.split("\n"):
            c.update(w + "." for w, dot in judged_words(line) if dot)
    return c


def hunspell_rejects(words: list[str], dictionary: str) -> set[str]:
    """Words Hunspell does not accept. Non-Latin words are rejected without asking it."""
    rejected = {w for w in words if not LATIN_WORD_RE.match(w)}
    latin = [w for w in words if w not in rejected]
    chunks = [latin[i:i + 50_000] for i in range(0, len(latin), 50_000)]

    def run(chunk: list[str]) -> set[str]:
        out = subprocess.run(
            ["hunspell", "-i", "utf-8", "-d", dictionary, "-l"],
            input="\n".join(chunk) + "\n", capture_output=True, text=True, check=True,
        ).stdout
        return set(out.split())

    with concurrent.futures.ThreadPoolExecutor(max_workers=os.cpu_count()) as pool:
        for r in pool.map(run, chunks):
            rejected |= r
    return rejected


def line_key(line: str) -> str:
    return SPACE_RE.sub(" ", line.strip().lower())


def sample_task(texts: list[str]):
    """Spelling and line measurements for sampled documents."""
    rejected = _W["rejected"]
    out = []
    for text in texts:
        total = accepted = raw_total = raw_accepted = 0
        low_chars = 0
        keys = []
        for line in text.split("\n"):
            raw = [w for w in WORD_RE.findall(line) if len(w) >= 2]
            raw_total += len(raw)
            raw_accepted += sum(1 for w in raw if w not in rejected)
            ws = judged_words(line)
            ok = sum(1 for w, dot in ws if w not in rejected or (dot and w + "." not in rejected))
            total += len(ws)
            accepted += ok
            if len(ws) >= LOW_ACCEPTANCE_LINE_WORDS and ok / len(ws) < LOW_ACCEPTANCE:
                low_chars += len(line)
            key = line_key(line)
            if len(key) >= 10:
                h = hashlib.blake2b(key.encode(), digest_size=8).hexdigest()
                keys.append((h, len(line), key[:120]))
        out.append({"tokens": total, "accepted": accepted, "raw_tokens": raw_total, "raw_accepted": raw_accepted,
                    "low_chars": low_chars, "lines": keys})
    return out


# ------------------------------------------------------------------------------------ statistics


def pct(values: list[float], q: float) -> float | None:
    if not values:
        return None
    s = sorted(values)
    return s[min(len(s) - 1, int(q * len(s)))]


def share(n: int, d: int) -> float | None:
    return n / d if d else None


def cheap_stats(docs: list[Doc]) -> dict:
    n = len(docs)
    if not n:
        return {"documents": 0}
    chars = [d.chars for d in docs]
    words = sum(d.words for d in docs)
    lines = sum(d.lines for d in docs)
    clusters = [d.cluster for d in docs if d.cluster > 0]
    align = collections.Counter(d.alignment for d in docs if d.alignment)
    align_chars = collections.Counter()
    for d in docs:
        if d.alignment:
            align_chars[d.alignment] += d.chars
    total_chars = sum(chars)
    out = {
        "documents": n,
        "characters": total_chars,
        "words": words,
        "chars_per_doc": {"mean": total_chars / n, "p10": pct(chars, 0.1), "median": pct(chars, 0.5),
                          "p90": pct(chars, 0.9)},
        "docs_with": {
            "latin1_o_u": share(sum(d.latin1 > 0 for d in docs), n),
            "latin1_o_u_dominant": share(sum(d.latin1_dominant for d in docs), n),
            "circumflex_o": share(sum(d.circumflex > 0 for d in docs), n),
            "circumflex_o_dominant": share(sum(d.circumflex_dominant for d in docs), n),
            "mojibake": share(sum(d.mojibake > 0 for d in docs), n),
            "replacement_char": share(sum(d.replacement > 0 for d in docs), n),
            "non_nfc": share(sum(d.non_nfc for d in docs), n),
            "cz_frequent": share(sum(d.cz_frequent for d in docs), n),
            "strong_swearing": share(sum(d.strong > 0 for d in docs), n),
            "slur": share(sum(d.slur > 0 for d in docs), n),
            "mild_swearing": share(sum(d.mild > 0 for d in docs), n),
            "email": share(sum(d.emails > 0 for d in docs), n),
            "phone": share(sum(d.phones > 0 for d in docs), n),
        },
        "per_million_words": {
            "strong_swearing": share(sum(d.strong for d in docs) * 1e6, words),
            "slur": share(sum(d.slur for d in docs) * 1e6, words),
            "mild_swearing": share(sum(d.mild for d in docs) * 1e6, words),
        },
        "boilerplate_keyword_lines": share(sum(d.boiler_lines for d in docs), lines),
        "news_docs": {k: share(v, n) for k, v in sorted(align.items())},
        "news_chars": {k: share(v, total_chars) for k, v in sorted(align_chars.items())},
    }
    if clusters:
        out["cluster_size"] = {"size_1": share(sum(c == 1 for c in clusters), len(clusters)),
                               "median": pct(clusters, 0.5), "p90": pct(clusters, 0.9), "max": max(clusters)}
    scores = [d.score for d in docs if d.score is not None]
    if scores:
        out["score"] = {"p10": pct(scores, 0.1), "median": pct(scores, 0.5), "p90": pct(scores, 0.9)}
    foreign = [d.foreign_segments for d in docs if d.foreign_segments is not None]
    if foreign:
        out["foreign_segment_share_mean"] = sum(foreign) / len(foreign)
        out["docs_with_pii_field"] = share(sum(bool(d.pii) for d in docs), n)
    return out


def sample_stats(rows: list[dict]) -> dict:
    if not rows:
        return {}
    tokens = sum(r["tokens"] for r in rows)
    acc = [r["accepted"] / r["tokens"] for r in rows if r["tokens"]]
    chars = sum(r["chars"] for r in rows)
    df: collections.Counter = collections.Counter()
    for r in rows:
        df.update({h for h, _, _ in r["lines"]})
    repeated_chars = sum(length for r in rows for h, length, _ in r["lines"] if df[h] >= REPEATED_MIN_DOCS)
    return {
        "documents": len(rows),
        "hunspell_accepted_tokens": share(sum(r["accepted"] for r in rows), tokens),
        "hunspell_accepted_tokens_all_words": share(sum(r["raw_accepted"] for r in rows),
                                                    sum(r["raw_tokens"] for r in rows)),
        "hunspell_doc_acceptance": {"p10": pct(acc, 0.1), "p25": pct(acc, 0.25), "median": pct(acc, 0.5)},
        "docs_below_80_percent": share(sum(a < 0.8 for a in acc), len(acc)),
        "low_acceptance_line_chars": share(sum(r["low_chars"] for r in rows), chars),
        "repeated_line_chars": share(repeated_chars, chars),
    }


def top_repeated(rows: list[dict], k: int = 15) -> list[tuple[int, str]]:
    df: collections.Counter = collections.Counter()
    text: dict[str, str] = {}
    for r in rows:
        for h, _, key in r["lines"]:
            text.setdefault(h, key)
        df.update({h for h, _, _ in r["lines"]})
    return [(n, text[h][:80]) for h, n in df.most_common(k) if n >= REPEATED_MIN_DOCS]


def train_bpe(samples: dict[str, list[dict]]) -> tuple[Tokenizer, dict]:
    """A provisional byte-level BPE on even-numbered sample documents, only to estimate tokens per word."""
    tok = Tokenizer(models.BPE())
    tok.normalizer = normalizers.NFC()
    tok.pre_tokenizer = pre_tokenizers.ByteLevel(add_prefix_space=False)
    trainer = trainers.BpeTrainer(vocab_size=BPE_VOCAB, min_frequency=2, show_progress=False,
                                  initial_alphabet=pre_tokenizers.ByteLevel.alphabet())
    train = [d["text"][:BPE_TRAIN_CHARS] for src in SOURCES for d in samples[src][0::2]]
    tok.train_from_iterator(train, trainer=trainer)
    result = {}
    for src in SOURCES:
        held = [d["text"] for d in samples[src][1::2]]
        n_tokens = sum(len(e.ids) for i in range(0, len(held), 500) for e in tok.encode_batch(held[i:i + 500]))
        n_words = sum(len(WORD_RE.findall(t)) for t in held)
        n_chars = sum(len(t) for t in held)
        result[src] = {"documents": len(held), "tokens_per_word": share(n_tokens, n_words),
                       "chars_per_token": share(n_chars, n_tokens)}
    return tok, {"vocab_size": tok.get_vocab_size(), "train_documents": len(train),
                 "train_chars_per_doc_cap": BPE_TRAIN_CHARS, "train_chars": sum(map(len, train)),
                 "by_source": result}


# --------------------------------------------------------------------------------------- report


def fmt(x: Any, digits: int = 1, percent: bool = False) -> str:
    if x is None:
        return "–"
    if percent:
        return f"{100 * x:.{digits}f}%"
    if isinstance(x, float):
        return f"{x:,.{digits}f}"
    return f"{x:,}"


def table(headers: list[str], rows: list[list[str]]) -> str:
    out = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    out += ["| " + " | ".join(r) + " |" for r in rows]
    return "\n".join(out)


def write_summary(path: Path, run: dict, stats: dict) -> None:
    S = stats["sources"]
    cols = list(S)
    md = [f"# Corpus survey {run['id']}", "", run["label"], "",
          "Cheap measurements over every document of the downloaded files (Wikipedia: over the sample); "
          "spelling, repeated lines and tokens over the sample. Percentages are shares of documents "
          "unless the row says otherwise.", ""]

    def row(name, f):
        return [name] + [f(c) for c in cols]

    def g(c, *ks):
        return _get(S[c], ks)
    md += ["## Size", "", table(["Measure"] + cols, [
        row("Documents", lambda c: fmt(g(c, "all", "documents"))),
        row("Characters", lambda c: fmt(g(c, "all", "characters"))),
        row("Words", lambda c: fmt(g(c, "all", "words"))),
        row("Characters per document, median", lambda c: fmt(g(c, "all", "chars_per_doc", "median"))),
        row("Characters per document, p10–p90",
            lambda c: f"{fmt(g(c, 'all', 'chars_per_doc', 'p10'))}–{fmt(g(c, 'all', 'chars_per_doc', 'p90'))}"),
        row("Tokens per word (provisional BPE)", lambda c: fmt(_get(stats, ("bpe", "by_source", c, "tokens_per_word")), 2)),
        row("Characters per token", lambda c: fmt(_get(stats, ("bpe", "by_source", c, "chars_per_token")), 2)),
    ]), ""]
    pr = lambda c, *ks: fmt(g(c, *ks), 2, percent=True)
    md += ["## Encoding and spelling", "",
           "Hunspell judges lower-case words; capitalised words (mostly names) and suffixes hyphenated to a "
           "number or abbreviation (1990-ben) are left out, and abbreviations count with their period. The "
           "first runs counted every word; that measure stays as its own row.", "",
           table(["Measure"] + cols, [
        row("Any õ or û", lambda c: pr(c, "all", "docs_with", "latin1_o_u")),
        row("More õ, û than ő, ű (broken encoding)", lambda c: pr(c, "all", "docs_with", "latin1_o_u_dominant")),
        row("Any ô", lambda c: pr(c, "all", "docs_with", "circumflex_o")),
        row("More ô than ő, ű", lambda c: pr(c, "all", "docs_with", "circumflex_o_dominant")),
        row("Mojibake (Ã©, Å‘…)", lambda c: pr(c, "all", "docs_with", "mojibake")),
        row("Replacement character", lambda c: pr(c, "all", "docs_with", "replacement_char")),
        row("Not NFC", lambda c: pr(c, "all", "docs_with", "non_nfc")),
        row("1%+ of words with cz (old spelling?)", lambda c: pr(c, "all", "docs_with", "cz_frequent")),
        row("Hunspell: accepted word tokens", lambda c: pr(c, "sample", "hunspell_accepted_tokens")),
        row("Hunspell: accepted, all words (first measure)",
            lambda c: pr(c, "sample", "hunspell_accepted_tokens_all_words")),
        row("Hunspell: document median", lambda c: pr(c, "sample", "hunspell_doc_acceptance", "median")),
        row("Hunspell: document p10", lambda c: pr(c, "sample", "hunspell_doc_acceptance", "p10")),
        row("Documents under 80% accepted", lambda c: pr(c, "sample", "docs_below_80_percent")),
        row("Characters in low-acceptance lines", lambda c: pr(c, "sample", "low_acceptance_line_chars")),
        row("Characters in repeated lines", lambda c: pr(c, "sample", "repeated_line_chars")),
        row("Lines with boilerplate keywords", lambda c: pr(c, "all", "boilerplate_keyword_lines")),
    ]), ""]
    md += ["## Swearing and personal data", "", table(["Measure"] + cols, [
        row("Strong swearing", lambda c: pr(c, "all", "docs_with", "strong_swearing")),
        row("Slurs", lambda c: pr(c, "all", "docs_with", "slur")),
        row("Mild swearing", lambda c: pr(c, "all", "docs_with", "mild_swearing")),
        row("Strong swearing per million words", lambda c: fmt(g(c, "all", "per_million_words", "strong_swearing"))),
        row("E-mail address", lambda c: pr(c, "all", "docs_with", "email")),
        row("Phone number", lambda c: pr(c, "all", "docs_with", "phone")),
    ]), ""]
    aligns = ["government", "critical", "changed", "public", "other"]
    md += ["## News sites", "", table(["Alignment"] + cols,
           [[a] + [f"{pr(c, 'all', 'news_docs', a)} of docs, {pr(c, 'all', 'news_chars', a)} of chars" for c in cols]
            for a in aligns]), ""]
    for c in cols:
        hosts = S[c].get("top_hosts")
        if hosts:
            md += [f"Top hosts in {c}: " + ", ".join(f"{h} {n:,}" + (f" ({a})" if a else "") for h, n, a in hosts), ""]
    md += ["## Groups", ""]
    for c in cols:
        groups = S[c].get("groups", {})
        if len(groups) < 2:
            continue
        gnames = sorted(groups) if c == "fineweb2_hq" else sorted(groups, key=lambda k: -groups[k]["all"]["documents"])
        gg = lambda name, *ks: _get(groups[name], ks)
        md += [f"### {c}", "", table(["Measure"] + gnames, [
            ["Documents"] + [fmt(gg(n, "all", "documents")) for n in gnames],
            ["Characters per document, median"] + [fmt(gg(n, "all", "chars_per_doc", "median")) for n in gnames],
            ["Hunspell: accepted word tokens"] + [fmt(gg(n, "sample", "hunspell_accepted_tokens"), 2, True) for n in gnames],
            ["Hunspell: document median"] + [fmt(gg(n, "sample", "hunspell_doc_acceptance", "median"), 2, True) for n in gnames],
            ["Characters in repeated lines"] + [fmt(gg(n, "sample", "repeated_line_chars"), 2, True) for n in gnames],
            ["Strong swearing"] + [fmt(gg(n, "all", "docs_with", "strong_swearing"), 2, True) for n in gnames],
            ["More õ, û than ő, ű"] + [fmt(gg(n, "all", "docs_with", "latin1_o_u_dominant"), 2, True) for n in gnames],
            ["News, any alignment"] + [fmt(sum((gg(n, "all", "news_docs") or {}).values()) or None, 2, True) for n in gnames],
            ["Sample documents"] + [fmt(gg(n, "sample", "documents")) for n in gnames],
        ]), ""]
    md += ["## Duplicate clusters", "", table(["Measure"] + cols, [
        row("Cluster size 1", lambda c: pr(c, "all", "cluster_size", "size_1")),
        row("Median", lambda c: fmt(g(c, "all", "cluster_size", "median"))),
        row("p90", lambda c: fmt(g(c, "all", "cluster_size", "p90"))),
        row("Max", lambda c: fmt(g(c, "all", "cluster_size", "max"))),
    ]), ""]
    md += ["## Most repeated lines in the sample", ""]
    for c in cols:
        rep = S[c].get("top_repeated_lines") or []
        md += [f"- **{c}:** " + ("; ".join(f"“{t}” ({n})" for n, t in rep[:10]) or "none")]
    md += ["", "## Extrapolation", "", table(["Source", "Estimate"], [[k, v] for k, v in stats["extrapolation"].items()]), ""]
    path.write_text("\n".join(md) + "\n", encoding="utf-8")


def _get(d: Any, keys: Iterable) -> Any:
    for k in keys:
        if not isinstance(d, dict) or k not in d:
            return None
        d = d[k]
    return d


# ----------------------------------------------------------------------------------------- main


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def git_state() -> dict:
    def git(*a):
        return subprocess.run(["git", *a], cwd=REPO, capture_output=True, text=True).stdout.strip()
    return {"commit": git("rev-parse", "HEAD"), "dirty": bool(git("status", "--porcelain"))}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--raw", type=Path, default=Path.home() / "data/hubor/raw")
    ap.add_argument("--work", type=Path, default=Path.home() / "data/hubor/work/corpus-survey")
    ap.add_argument("--hunspell", default=str(Path.home() / "data/hubor/tools/hunspell/hu_HU"))
    ap.add_argument("--sample", type=int, default=20_000, help="sampled documents per source")
    ap.add_argument("--blind", type=int, default=20, help="blind documents per source")
    ap.add_argument("--blind-mt", type=int, default=10, help="extra blind HPLT documents labelled MT")
    ap.add_argument("--limit", type=int, default=None, help="documents per source, for a smoke test")
    ap.add_argument("--seed", type=int, default=20261217)
    ap.add_argument("--workers", type=int, default=os.cpu_count())
    ap.add_argument("--label", required=True)
    ap.add_argument("--out", type=Path, default=HERE / "results")
    args = ap.parse_args()

    started = datetime.datetime.now()
    run_id = started.strftime("%Y-%m-%d-%H%M%S")
    out_dir, work_dir = args.out / run_id, args.work / run_id
    out_dir.mkdir(parents=True)
    work_dir.mkdir(parents=True)
    profanity_path = REPO / "corpus/lists/profanity.tsv"
    news_path = REPO / "corpus/lists/news-domains.tsv"
    news = load_news(news_path)
    rng = random.Random(args.seed)
    t0 = time.time()
    timings = {}

    def log(msg: str) -> None:
        print(f"[{time.time() - t0:7.1f}s] {msg}", flush=True)

    raw = {k: args.raw / v for k, v in FILES.items()}
    hq_ids = frozenset(pq.read_table(raw["fineweb2_hq"], columns=["id"]).column("id").to_pylist())
    log(f"{len(hq_ids):,} FineWeb2-HQ ids loaded")

    docs: dict[str, list[Doc]] = {s: [] for s in SOURCES}
    hosts: dict[str, collections.Counter] = {s: collections.Counter() for s in SOURCES}
    samples: dict[str, list[dict]] = {s: [] for s in SOURCES}
    hplt_mt_pool: list[dict] = []
    wiki_articles = wiki_wikitext_chars = 0

    ctx = multiprocessing.get_context("spawn")
    with ctx.Pool(args.workers, initializer=init_worker,
                  initargs=(str(profanity_path), str(news_path), hq_ids, frozenset())) as pool:
        # Parquet sources: choose the sample up front, measure row groups in parallel.
        for src in ("fineweb2", "fineweb2_hq"):
            t = time.time()
            meta = pq.ParquetFile(raw[src]).metadata
            sizes = [meta.row_group(i).num_rows for i in range(meta.num_row_groups)]
            n_rows = sum(sizes)
            if args.limit is not None:
                keep_rgs, acc = [], 0
                for i, s in enumerate(sizes):
                    if acc >= args.limit:
                        break
                    keep_rgs.append(i)
                    acc += s
                n_rows = acc
            else:
                keep_rgs = list(range(len(sizes)))
            picks = sorted(rng.sample(range(n_rows), min(args.sample, n_rows)))
            starts, acc = [], 0
            for s in sizes:
                starts.append(acc)
                acc += s
            wanted: dict[int, list[int]] = collections.defaultdict(list)
            rg = 0
            for p in picks:
                while starts[rg] + sizes[rg] <= p:
                    rg += 1
                wanted[rg].append(p - starts[rg])
            tasks = [(src, str(raw[src]), keep_rgs[i:i + 8], {r: wanted[r] for r in keep_rgs[i:i + 8] if r in wanted})
                     for i in range(0, len(keep_rgs), 8)]
            for d, h, s in pool.imap_unordered(parquet_task, tasks):
                docs[src] += d
                hosts[src].update(h)
                samples[src] += s
            samples[src].sort(key=lambda x: x["id"])
            rng.shuffle(samples[src])
            timings[src] = time.time() - t
            log(f"{src}: {len(docs[src]):,} documents, {len(samples[src]):,} sampled")

        # HPLT: decompress here, measure in parallel, keep a reservoir sample.
        t = time.time()
        mt_rng = random.Random(args.seed + 1)

        def hplt_stream():
            for rec in reservoir(iter_hplt(raw["hplt3_bin10"], args.limit), args.sample, rng, samples["hplt3_bin10"]):
                if rec["mt"] >= 0.5:
                    hplt_mt_pool.append({"id": rec["id"]})
                yield rec

        for d, h in pool.imap_unordered(hplt_task, batched(hplt_stream(), 500)):
            docs["hplt3_bin10"] += d
            hosts["hplt3_bin10"].update(h)
        timings["hplt3_bin10"] = time.time() - t
        log(f"hplt3_bin10: {len(docs['hplt3_bin10']):,} documents, {len(samples['hplt3_bin10']):,} sampled")

        # Wikipedia: count every article, convert and measure only the sample.
        t = time.time()
        wiki_sample: list[tuple[str, str]] = []
        for title, text in reservoir(iter_wiki_pages(raw["wikipedia"], args.limit), args.sample, rng, wiki_sample):
            wiki_articles += 1
            wiki_wikitext_chars += len(text)
        log(f"wikipedia: {wiki_articles:,} articles read, converting {len(wiki_sample):,}")
        sample_wikitext_chars = sum(len(t) for _, t in wiki_sample)
        for d, s in pool.imap_unordered(wiki_task, batched(wiki_sample, 200)):
            docs["wikipedia"] += d
            samples["wikipedia"] += s
        samples["wikipedia"].sort(key=lambda x: x["id"])
        rng.shuffle(samples["wikipedia"])
        timings["wikipedia"] = time.time() - t
        log(f"wikipedia: {len(docs['wikipedia']):,} sampled articles measured")

        # Words of every sample, judged by Hunspell once per distinct word.
        t = time.time()
        vocab: collections.Counter = collections.Counter()
        all_texts = [d["text"] for src in SOURCES for d in samples[src]]
        for c in pool.imap_unordered(words_task, batched(all_texts, 200)):
            vocab.update(c)
        rejected = hunspell_rejects(list(vocab), args.hunspell)
        timings["hunspell"] = time.time() - t
        log(f"hunspell: {len(vocab):,} distinct words, {len(rejected):,} rejected")

    sample_rows: dict[str, list[dict]] = {}
    with ctx.Pool(args.workers, initializer=init_worker,
                  initargs=(str(profanity_path), str(news_path), frozenset(), frozenset(rejected))) as pool:
        for src in SOURCES:
            texts = [d["text"] for d in samples[src]]
            rows = [r for part in pool.imap(sample_task, batched(texts, 200)) for r in part]
            for r, d in zip(rows, samples[src]):
                r["chars"] = len(d["text"])
                r["group"] = d["group"]
                r["score"] = d.get("score")
            sample_rows[src] = rows
    log("sample measurements done")

    t = time.time()
    _tok, bpe = train_bpe(samples)
    timings["bpe"] = time.time() - t
    log(f"bpe: vocabulary {bpe['vocab_size']:,}")

    # Statistics, by source and by group.
    stats: dict[str, Any] = {"sources": {}, "bpe": bpe}
    for src in SOURCES:
        groups = collections.defaultdict(list)
        for d in docs[src]:
            groups[d.group].append(d)
        srows = collections.defaultdict(list)
        for r in sample_rows[src]:
            srows[r["group"]].append(r)
        if src == "fineweb2_hq":
            # Quality-score quartiles instead of a single group.
            cuts = [pct([d.score for d in docs[src]], q) for q in (0.25, 0.5, 0.75)]

            def quart(x):
                return f"q{1 + sum(x >= c for c in cuts)}"
            groups = collections.defaultdict(list)
            for d in docs[src]:
                groups[quart(d.score)].append(d)
            srows = collections.defaultdict(list)
            for r in sample_rows[src]:
                srows[quart(r["score"])].append(r)
        entry = {
            "all": cheap_stats(docs[src]),
            "sample": sample_stats(sample_rows[src]),
            "groups": {g: {"all": cheap_stats(v), "sample": sample_stats(srows.get(g, []))} for g, v in groups.items()},
            "top_hosts": [(h, n, alignment_of(h, news)) for h, n in hosts[src].most_common(25) if h],
            "top_repeated_lines": top_repeated(sample_rows[src]),
        }
        stats["sources"][src] = entry

    # Extrapolation to whole sources.
    tpw = {s: _get(bpe, ("by_source", s, "tokens_per_word")) or 0 for s in SOURCES}
    cpt = {s: _get(bpe, ("by_source", s, "chars_per_token")) or 0 for s in SOURCES}
    hq_all = stats["sources"]["fineweb2_hq"]["all"]
    wiki_ratio = (sum(d.chars for d in docs["wikipedia"]) / sample_wikitext_chars) if sample_wikitext_chars else 0
    wiki_chars = wiki_wikitext_chars * wiki_ratio
    stats["extrapolation"] = {
        "fineweb2": f"{TOTALS['fineweb2']['words'] / 1e9:.1f}B words (FineWeb's word count) × {tpw['fineweb2']:.2f} "
                    f"≈ {TOTALS['fineweb2']['words'] * tpw['fineweb2'] / 1e9:.1f}B tokens",
        "fineweb2_hq": f"{hq_all['words'] / hq_all['documents'] * TOTALS['fineweb2_hq']['documents'] / 1e9:.2f}B words "
                       f"≈ {hq_all['words'] / hq_all['documents'] * TOTALS['fineweb2_hq']['documents'] * tpw['fineweb2_hq'] / 1e9:.1f}B tokens",
        "hplt3 (all bins)": f"{TOTALS['hplt3']['characters'] / 1e9:.0f}B characters / {cpt['hplt3_bin10']:.2f} "
                            f"≈ {TOTALS['hplt3']['characters'] / cpt['hplt3_bin10'] / 1e9:.0f}B tokens if all bins tokenize like bin 10"
                            if cpt["hplt3_bin10"] else "–",
        "hplt3 bin 10 (this file)": f"{stats['sources']['hplt3_bin10']['all']['characters'] / 1e9:.2f}B characters "
                                    f"≈ {stats['sources']['hplt3_bin10']['all']['characters'] / cpt['hplt3_bin10'] / 1e9:.2f}B tokens"
                                    if cpt["hplt3_bin10"] else "–",
        "wikipedia": f"{wiki_articles:,} articles, {wiki_wikitext_chars / 1e9:.2f}B wikitext characters × {wiki_ratio:.2f} "
                     f"plain-text ratio ≈ {wiki_chars / 1e9:.2f}B characters ≈ "
                     f"{wiki_chars / cpt['wikipedia'] / 1e9:.2f}B tokens" if cpt["wikipedia"] else "–",
    }

    # Blind reading: documents from every source, shuffled; the key stays outside the repo.
    blind_rng = random.Random(args.seed + 2)
    picked = []
    for src in SOURCES:
        for d in blind_rng.sample(samples[src], min(args.blind, len(samples[src]))):
            picked.append((src, "random", d))
    mt_ids = {x["id"] for x in hplt_mt_pool}
    taken = {d["id"] for s, _, d in picked if s == "hplt3_bin10"}
    mt_candidates = [d for d in samples["hplt3_bin10"]
                     if d["id"] in mt_ids and d["id"] not in taken]
    for d in blind_rng.sample(mt_candidates, min(args.blind_mt, len(mt_candidates))):
        picked.append(("hplt3_bin10", "mt_label", d))
    blind_rng.shuffle(picked)
    blind_md = [f"# Corpus survey {run_id}: blind reading", "",
                "Score these in `scores.md` in the repo's run folder before opening `key.json`. "
                f"Each excerpt is the first {BLIND_EXCERPT:,} characters of a document.", ""]
    key = []
    for i, (src, stratum, d) in enumerate(picked, 1):
        excerpt = d["text"][:BLIND_EXCERPT]
        more = len(d["text"]) - len(excerpt)
        blind_md += [f"## {i}", "", f"{len(d['text']):,} characters" + (f", {more:,} not shown" if more else ""), "",
                     "```text", excerpt.replace("```", "ˋˋˋ"), "```", ""]
        key.append({"number": i, "source": src, "stratum": stratum, "id": d["id"], "url": d.get("url"),
                    "group": d.get("group"), "score": d.get("score"), "chars": len(d["text"]),
                    "registers": d.get("registers")})
    (work_dir / "blind.md").write_text("\n".join(blind_md), encoding="utf-8")
    (work_dir / "key.json").write_text(json.dumps(key, ensure_ascii=False, indent=1), encoding="utf-8")
    scores = [f"# Scores for corpus survey {run_id}", "",
              f"The excerpts are in `{work_dir}/blind.md`. Quality: good (natural, useful Hungarian), "
              "borderline (usable but flawed: lists, boilerplate, clumsy), junk (spam, menus, broken). "
              "Machine translation: yes, no or unsure.", "",
              table(["#", "Quality", "Machine translation", "Notes"], [[str(k["number"]), "", "", ""] for k in key])]
    (out_dir / "scores.md").write_text("\n".join(scores) + "\n", encoding="utf-8")

    finished = datetime.datetime.now()
    run = {
        "id": run_id,
        "label": args.label,
        "startedAt": started.isoformat(timespec="seconds"),
        "finishedAt": finished.isoformat(timespec="seconds"),
        "args": {k: str(v) for k, v in vars(args).items()},
        "workDir": str(work_dir),
        "git": git_state(),
        "versions": {
            "python": sys.version.split()[0], "platform": platform.platform(),
            "pyarrow": pyarrow.__version__, "zstandard": zstandard.__version__,
            "mwparserfromhell": mwparserfromhell.__version__, "tokenizers": tokenizers.__version__,
            "hunspell": subprocess.run(["hunspell", "-v"], capture_output=True, text=True).stdout.split("\n")[0],
        },
        "hunspellDictionary": {"aff": sha256(Path(args.hunspell + ".aff")), "dic": sha256(Path(args.hunspell + ".dic"))},
        "lists": {"profanity.tsv": sha256(profanity_path), "news-domains.tsv": sha256(news_path)},
        "sourceFiles": {k: {"path": str(v), "bytes": v.stat().st_size} for k, v in raw.items()},
        "settings": {"repeatedMinDocs": REPEATED_MIN_DOCS, "lowAcceptance": LOW_ACCEPTANCE,
                     "lowAcceptanceLineWords": LOW_ACCEPTANCE_LINE_WORDS, "bpeVocab": BPE_VOCAB,
                     "bpeTrainCharsPerDoc": BPE_TRAIN_CHARS, "blindExcerpt": BLIND_EXCERPT},
        "timingsSeconds": {k: round(v, 1) for k, v in timings.items()},
        "blindDocuments": len(key),
    }
    (out_dir / "run.json").write_text(json.dumps(run, ensure_ascii=False, indent=2), encoding="utf-8")
    (out_dir / "stats.json").write_text(json.dumps(stats, ensure_ascii=False, indent=1), encoding="utf-8")
    write_summary(out_dir / "summary.md", run, stats)
    log(f"done: {out_dir}")


if __name__ == "__main__":
    main()
