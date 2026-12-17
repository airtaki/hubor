"""Plain text from Hungarian Wikipedia wikitext (phase 4.3).

Keeps the prose of an article: lead and sections with their headings. Removes tables, references,
templates, files and categories, the closing reference and navigation sections, and headings left
without text. Disambiguation pages and articles with too little prose are skipped.
"""

from __future__ import annotations

import bz2
import re
import xml.etree.ElementTree as ET
from collections.abc import Iterator
from pathlib import Path

import mwparserfromhell
from mwparserfromhell.nodes import Heading, Tag, Template, Wikilink
from mwparserfromhell.wikicode import Wikicode

DROP_LINK_PREFIXES = ("fájl:", "kép:", "file:", "image:", "kategória:", "category:", "média:", "media:")
DROP_TAGS = {"ref", "references", "gallery", "math", "chem", "ce", "timeline", "imagemap", "score",
             "table", "graph", "mapframe", "maplink", "templatedata", "syntaxhighlight", "source"}
# Closing sections of references, links and pictures; dropped with their subsections.
DROP_SECTIONS = {
    "jegyzetek", "jegyzet", "források", "forrás", "további információk", "további információ",
    "kapcsolódó szócikkek", "kapcsolódó szócikk", "kapcsolódó cikkek", "kapcsolódó lapok",
    "külső hivatkozások", "külső hivatkozás", "hivatkozások", "irodalom", "további irodalom",
    "felhasznált irodalom", "szakirodalom", "bibliográfia", "fordítás", "lásd még", "megjegyzések",
    "képek", "képgaléria", "galéria",
}
DISAMBIGUATION_TEMPLATES = {"egyért"}
MIN_PROSE_CHARS = 300

EMPTY_PARENS_RE = re.compile(r"\(\s*[,;:–-]?\s*\)")
SPACE_PUNCT_RE = re.compile(r"\s+([,.;:!?])")
COMMA_PERIOD_RE = re.compile(r",\s*\.")
SPACES_RE = re.compile(r"[ \t]{2,}")


def is_disambiguation(title: str, wikitext: str) -> bool:
    if title.endswith("(egyértelműsítő lap)"):
        return True
    for m in re.finditer(r"\{\{\s*([^|}\n]+)", wikitext):
        if m.group(1).strip().lower() in DISAMBIGUATION_TEMPLATES:
            return True
    return False


def _remove(code: Wikicode, node) -> None:
    try:
        code.remove(node)
    except ValueError:
        pass  # already gone with a parent


def _tidy(text: str) -> str:
    lines = []
    for line in text.split("\n"):
        line = EMPTY_PARENS_RE.sub("", line)
        line = COMMA_PERIOD_RE.sub(".", line)
        line = SPACE_PUNCT_RE.sub(r"\1", line)
        line = SPACES_RE.sub(" ", line).strip()
        if line.startswith(("thumb|", "bélyegkép|", "miniatűr|")):
            continue
        if line and any(ch.isalnum() for ch in line):
            lines.append(line)
    return "\n".join(lines)


def extract(title: str, wikitext: str) -> tuple[str | None, str]:
    """Plain text of an article, or None with the reason it was skipped."""
    if is_disambiguation(title, wikitext):
        return None, "disambiguation"
    code = mwparserfromhell.parse(wikitext)
    for node in code.filter(recursive=True, forcetype=(Template, Tag, Wikilink)):
        if isinstance(node, Template):
            _remove(code, node)
        elif isinstance(node, Tag):
            if str(node.tag).strip().lower() in DROP_TAGS:
                _remove(code, node)
        elif str(node.title).strip().lower().startswith(DROP_LINK_PREFIXES):
            _remove(code, node)

    # Sections in document order: (level, title, body). The lead has level 1 and no title.
    sections: list[list] = [[1, "", []]]
    for node in code.nodes:
        if isinstance(node, Heading):
            sections.append([node.level, node.title.strip_code().strip(), []])
        else:
            sections[-1][2].append(node)
    bodies = []
    skip_below = None
    for level, head, nodes in sections:
        if skip_below is not None and level > skip_below:
            continue
        skip_below = None
        if head.lower().rstrip(":") in DROP_SECTIONS:
            skip_below = level
            continue
        body = _tidy(Wikicode(nodes).strip_code(normalize=True, collapse=True, keep_template_params=False))
        bodies.append((level, head, body))

    # A heading stays when its section or one of its subsections has text.
    out: list[str] = []
    prose = 0
    for i, (level, head, body) in enumerate(bodies):
        has_text = bool(body)
        if not has_text and head:
            for lvl2, _, body2 in bodies[i + 1:]:
                if lvl2 <= level:
                    break
                if body2:
                    has_text = True
                    break
        if not has_text:
            continue
        if head:
            out.append(_tidy(head))
        if body:
            out.append(body)
            prose += len(body)
    if prose < MIN_PROSE_CHARS:
        return None, "short"
    return "\n".join(x for x in out if x), ""


def iter_pages(path: Path, limit: int | None = None) -> Iterator[tuple[str, str]]:
    """(title, wikitext) of main-namespace pages that are not redirects."""
    count = 0
    with bz2.open(path, "rb") as f:
        title = ns = text = None
        redirect = False
        for _event, elem in ET.iterparse(f, events=("end",)):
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
