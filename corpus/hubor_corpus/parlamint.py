"""ParlaMint-HU sitting days as plain text (phase 4.3).

One document per sitting day from the corpus's plain-text files: speeches as paragraphs, in order,
without speaker names. Transcribers' notes in double brackets are removed; they also hold the
passages spoken in other languages (German, Bulgarian, Rusyn and others, by advocates of the
nationalities). Speeches whose metadata `Lang` is not Hungarian would be left out, but in release 4.1
every speech is marked Hungarian.
"""

from __future__ import annotations

import csv
import re
from pathlib import Path

NOTE_RE = re.compile(r"\[\[.*?\]\]", re.DOTALL)
HUNGARIAN = "magyar"


def sitting_files(root: Path) -> list[Path]:
    """The plain-text files of every sitting day, sorted by name (that is, by date)."""
    return sorted(p for p in (root / "ParlaMint-HU.txt").glob("*/*.txt"))


def read_sitting(path: Path) -> tuple[dict, dict]:
    """The sitting day as a document, and counts of what was left out."""
    meta_path = path.with_name(path.stem + "-meta.tsv")
    lang: dict[str, str] = {}
    date = ""
    with meta_path.open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
            lang[row["ID"]] = row["Lang"]
            date = date or row["Date"]
    counts = {"speeches": 0, "foreign_speeches": 0, "foreign_chars": 0, "note_chars": 0}
    paragraphs = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        speech_id, _, text = line.partition("\t")
        if lang.get(speech_id, HUNGARIAN) != HUNGARIAN:
            counts["foreign_speeches"] += 1
            counts["foreign_chars"] += len(text)
            continue
        counts["speeches"] += 1
        notes = sum(len(m.group(0)) for m in NOTE_RE.finditer(text))
        counts["note_chars"] += notes
        text = " ".join(NOTE_RE.sub(" ", text).split())
        if text:
            paragraphs.append(text)
    doc = {"id": path.stem, "url": None, "date": date, "text": "\n".join(paragraphs)}
    return doc, counts
