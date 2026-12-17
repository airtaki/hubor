"""Text rules of the cleaning step (phase 4.3 of PLAN.md).

Every source goes through `clean_text` in the same order: Unicode, mojibake check, encoding repair,
boilerplate and JSON lines, personal data, swearing density, flags and length. The rules and their reasons are
in experiments/corpus-clean/RESULTS.md.
"""

from __future__ import annotations

import collections
import re
import sys
import unicodedata
import urllib.parse
from dataclasses import dataclass, field
from pathlib import Path

LISTS = Path(__file__).resolve().parent.parent / "lists"

WORD_RE = re.compile(r"[^\W\d_]+")
SPACES_RE = re.compile(r"[ ]{2,}")
LATIN1_RE = re.compile(r"[õûÕÛ]")
DOUBLE_ACUTE_RE = re.compile(r"[őűŐŰ]")
LATIN1_REPAIR = str.maketrans("õûÕÛ", "őűŐŰ")
# The second byte of a UTF-8 letter read as Windows-1252: U+00A0 to U+00BF and the 0x80-0x9F block.
_CP1252_TAIL = "\u00a0-\u00bf\u20ac\u201a\u0192\u201e\u2026\u2020\u2021\u02c6\u2030\u0160\u2039\u0152\u017d\u2018\u2019\u201c\u201d\u2022\u2013\u2014\u02dc\u2122\u0161\u203a\u0153\u017e\u0178"
MOJIBAKE_RE = re.compile(f"Ã[{_CP1252_TAIL}]|Å[{_CP1252_TAIL}]|â€")
CZ_WORD_RE = re.compile(r"\b\w*cz\w*\b", re.IGNORECASE)
EMAIL_RE = re.compile(r"(?<![\w.+-])[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
EMAIL_PLACEHOLDER = "email@example.com"
# Edit links left on headings of Wikipedia pages copied to the web: "Története[szerkesztés]".
# Data left in the page text by scripts, such as hvg.hu's recommendation boxes: a line that opens a
# JSON object or array, or holds at least five "key": value pairs.
JSON_PAIR_RE = re.compile(r'"\s*:\s*["\[{0-9tfn-]')
JSON_MIN_PAIRS = 5
WIKI_EDIT_RE = re.compile(r"\s*\[\s*szerkesztés(?:\s*\|\s*forrásszöveg szerkesztése)?\s*\]\s*$", re.MULTILINE)
# Hungarian numbers with an international or trunk prefix: +36 / 0036 / 06, an area code (1 for
# Budapest, two digits elsewhere and for mobiles), then six or seven digits in groups.
PHONE_RE = re.compile(
    r"(?<![\w+.])(?:\+36|0036|06)[ /-]*\(?(?:1|[2-9]\d)\)?[ /-]*\d{3}[ -]?\d{3,4}(?![\w])"
)
PHONE_PLACEHOLDER = "06 XX XXX XXXX"

MAX_REPLACEMENT = 3
MAX_MOJIBAKE = 3
MIN_CHARS = 200
CZ_SHARE = 0.01


def _unicode_table() -> dict[int, str | None]:
    """Control, format, private-use and surrogate characters go; spaces become plain spaces."""
    table: dict[int, str | None] = {}
    for cp in range(sys.maxunicode + 1):
        if cp == 0x0A:
            continue
        cat = unicodedata.category(chr(cp))
        if cp == 0x09 or cat == "Zs":
            table[cp] = " "
        elif cat in ("Zl", "Zp"):
            table[cp] = "\n"
        elif cat in ("Cc", "Cf", "Co", "Cs"):
            table[cp] = None
    table[0x20] = " "
    return table


_TABLE: dict[int, str | None] | None = None


def normalize_unicode(text: str) -> str:
    """NFC, invisible characters removed, spaces collapsed, line ends stripped, one blank line at most."""
    global _TABLE
    if _TABLE is None:
        _TABLE = _unicode_table()
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = unicodedata.normalize("NFC", text).translate(_TABLE)
    lines = [SPACES_RE.sub(" ", line).strip() for line in text.split("\n")]
    out: list[str] = []
    for line in lines:
        if line or (out and out[-1]):
            out.append(line)
    return "\n".join(out).strip()


def repair_latin1(text: str) -> tuple[str, bool]:
    """õ, û for ő, ű, but only where they outnumber ő, ű (a document typed in Latin-1)."""
    bad = len(LATIN1_RE.findall(text))
    if bad and bad > len(DOUBLE_ACUTE_RE.findall(text)):
        return text.translate(LATIN1_REPAIR), True
    return text, False


def is_json_line(line: str) -> bool:
    return line.startswith(('[{"', '{"')) or len(JSON_PAIR_RE.findall(line)) >= JSON_MIN_PAIRS


def line_key(line: str) -> str:
    return " ".join(line.lower().split())


def mask_personal(text: str) -> tuple[str, int, int]:
    """E-mail addresses and Hungarian phone numbers replaced by fixed stand-ins."""
    emails = 0

    def email(m: re.Match[str]) -> str:
        nonlocal emails
        if m.group(0).lower() == EMAIL_PLACEHOLDER:
            return m.group(0)
        emails += 1
        return EMAIL_PLACEHOLDER

    text = EMAIL_RE.sub(email, text)
    text, phones = PHONE_RE.subn(PHONE_PLACEHOLDER, text)
    return text, emails, phones


# ------------------------------------------------------------------------------------------- lists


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


def load_boilerplate(path: Path) -> frozenset[str]:
    """Line keys marked `drop` in the reviewed list (decision, documents, hosts, line)."""
    if not path.exists():
        return frozenset()
    keys = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        decision, _docs, _hosts, text = line.split("\t", 3)
        if decision.strip() == "drop":
            keys.add(line_key(text))
    return frozenset(keys)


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
    """News alignment of a host or its parent domain; readers' forums and blogs are not news."""
    if host.startswith(("forum.", "blog.")):
        return ""
    parts = host.split(".")
    for i in range(len(parts) - 1):
        hit = news.get(".".join(parts[i:]))
        if hit:
            return hit
    return ""


# ---------------------------------------------------------------------------------------- cleaning


@dataclass
class Settings:
    swear_min_hits: int = 5
    swear_share: float = 0.01
    min_chars: int = MIN_CHARS


@dataclass
class Rules:
    profanity: dict[str, re.Pattern[str]]
    news: dict[str, str]
    boilerplate: frozenset[str]
    settings: Settings = field(default_factory=Settings)

    @classmethod
    def load(cls, settings: Settings | None = None, lists: Path = LISTS) -> Rules:
        return cls(
            profanity=load_profanity(lists / "profanity.tsv"),
            news=load_news(lists / "news-domains.tsv"),
            boilerplate=load_boilerplate(lists / "boilerplate-lines.tsv"),
            settings=settings or Settings(),
        )


@dataclass
class Result:
    text: str | None
    dropped: str = ""
    counts: collections.Counter = field(default_factory=collections.Counter)
    removed_lines: list[str] = field(default_factory=list)
    flags: dict = field(default_factory=dict)


def clean_text(text: str, rules: Rules, url: str | None = None, web: bool = True) -> Result:
    """One document through every rule. `text` is None in the result when the document is dropped.

    Two rules are for web text only. The encoding repair would turn the Estonian õ of Wikipedia
    (Emajõgi) into ő, and the swearing density rule, aimed at spam, would drop articles on books,
    names and history; for edited sources (`web` off: Wikipedia, ParlaMint) the hits are only counted.
    """
    r = Result(text=None)
    c = r.counts
    text = normalize_unicode(text)
    if text.count("�") >= MAX_REPLACEMENT:
        r.dropped = "replacement_chars"
        return r
    if len(MOJIBAKE_RE.findall(text)) >= MAX_MOJIBAKE:
        r.dropped = "mojibake"
        return r

    repaired = False
    if web:
        text, repaired = repair_latin1(text)
    c["encoding_repaired"] += repaired
    text, edits = WIKI_EDIT_RE.subn("", text)
    c["wiki_edit_links"] += edits

    kept = []
    for line in text.split("\n"):
        if line and is_json_line(line):
            c["json_lines"] += 1
            c["json_chars"] += len(line) + 1
        elif line and line_key(line) in rules.boilerplate:
            c["boilerplate_lines"] += 1
            c["boilerplate_chars"] += len(line) + 1
            r.removed_lines.append(line)
        else:
            kept.append(line)
    if c["boilerplate_lines"] or c["json_lines"]:
        text = normalize_unicode("\n".join(kept))

    text, emails, phones = mask_personal(text)
    c["emails_masked"] += emails
    c["phones_masked"] += phones

    words = len(WORD_RE.findall(text))
    hits = sum(1 for tier in ("strong", "slur") if tier in rules.profanity
               for _ in rules.profanity[tier].finditer(text))
    c["swear_hits"] += hits
    s = rules.settings
    if web and hits >= s.swear_min_hits and hits >= s.swear_share * words:
        r.dropped = "swearing"
        return r

    if len(text) < s.min_chars:
        r.dropped = "short"
        return r

    host = host_of(url)
    cz = len(CZ_WORD_RE.findall(text))
    r.flags = {
        "old_spelling": cz >= max(3, CZ_SHARE * words),
        "news_alignment": alignment_of(host, rules.news) or None,
        "encoding_repaired": bool(repaired),
    }
    r.text = text
    return r
