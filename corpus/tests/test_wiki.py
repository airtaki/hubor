from hubor_corpus.wiki import extract, is_disambiguation

PROSE = "A falu a megye északi részén fekszik, a folyó bal partján, dombos vidéken. " * 6

ARTICLE = f"""{{{{Település infobox|név=Példafalva|lakosok=1234}}}}
'''Példafalva''' község Valahol megyében.<ref>Forrás: KSH</ref> {PROSE}
[[Fájl:Templom.jpg|bélyegkép|A templom]]

== Fekvése ==
{PROSE}

== Népesség ==
{{| class="wikitable"
|-
! Év !! Lakos
|-
| 2001 || 1200
|}}

== Története ==
=== Középkor ===
Először 1272-ben említik [[oklevél|oklevelek]].

== Jegyzetek ==
{{{{jegyzetek}}}}

== Források ==
* Valami könyv

[[Kategória:Valahol megye települései]]
"""


def test_extract_article():
    text, reason = extract("Példafalva", ARTICLE)
    assert reason == ""
    assert text.startswith("Példafalva község Valahol megyében.")
    assert "Fekvése" in text and "Története" in text and "Középkor" in text
    assert "Először 1272-ben említik oklevelek." in text
    # table, references, files, categories and closing sections are gone
    for gone in ("Népesség", "2001", "KSH", "Templom", "Kategória", "Jegyzetek", "Források",
                 "Valami könyv", "infobox", "|"):
        assert gone not in text, gone


def test_disambiguation():
    assert is_disambiguation("Fok", "'''Fok''' jelentései:\n* [[a]]\n{{egyért}}")
    assert is_disambiguation("Mol (egyértelműsítő lap)", "…")
    # a hatnote on a real article is not a disambiguation page
    assert not is_disambiguation("Isaac Newton", "{{egyért2|Newton}}\n'''Isaac Newton''' angol fizikus")
    assert extract("Fok", "* [[Fok (szög)]]\n{{egyért}}") == (None, "disambiguation")


def test_short_page_skipped():
    stub = "'''X''' egy település.\n== Népesség ==\n{| class=\"wikitable\"\n|-\n| 1 || 2\n|}"
    assert extract("X", stub) == (None, "short")
