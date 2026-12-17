from hubor_corpus.rules import (
    EMAIL_PLACEHOLDER, PHONE_PLACEHOLDER, Rules, Settings, clean_text, line_key, load_profanity,
    LISTS, mask_personal, normalize_unicode, repair_latin1,
)

LONG = "Ez egy hosszabb, rendes magyar mondat, amely a minimális hosszhoz kell. " * 4


def rules(boilerplate=frozenset(), **settings):
    r = Rules.load(Settings(**settings))
    r.boilerplate = frozenset(line_key(x) for x in boilerplate)
    return r


def test_normalize_unicode():
    raw = "Árvíz  türö​\r\n\n\n\n\tsor  vége  \x07"
    assert normalize_unicode(raw) == "Árvíz türö\n\nsor vége"


def test_normalize_keeps_one_blank_line():
    assert normalize_unicode("a\n\n\n\nb\n \nc") == "a\n\nb\n\nc"


def test_repair_latin1_only_when_dominant():
    assert repair_latin1("Õ is tõle kérdezte, mûködik-e") == ("Ő is tőle kérdezte, működik-e", True)
    # French names in a text with plenty of ő, ű stay as they are
    text = "Molière és Ségur egy õsz délután a főúton egyűtt őrült ügyben"
    assert repair_latin1(text) == (text, False)


def test_mask_personal():
    text = ("Írjon a kovacs.janos@pelda.hu címre, vagy hívjon: +36 30 123 4567, 06-1/234-5678, "
            "0036 20 765 4321. Rendelésszám: 1234567, év: 2024, ár: 0630 Ft.")
    masked, emails, phones = mask_personal(text)
    assert emails == 1 and phones == 3
    assert EMAIL_PLACEHOLDER in masked and "kovacs" not in masked
    assert masked.count(PHONE_PLACEHOLDER) == 3
    assert "1234567" in masked and "2024" in masked


def test_mask_leaves_placeholder_email_uncounted():
    assert mask_personal(f"Írjon: {EMAIL_PLACEHOLDER}")[1] == 0


def test_boilerplate_lines_removed():
    text = LONG + "\nElfogadom\n" + LONG + "\n  minden jog   fenntartva  "
    r = clean_text(text, rules({"Elfogadom", "Minden jog fenntartva"}))
    assert r.text is not None
    assert "Elfogadom" not in r.text and "fenntartva" not in r.text
    assert r.counts["boilerplate_lines"] == 2


def test_swearing_density_drops_spam_only():
    prof = load_profanity(LISTS / "profanity.tsv")
    assert prof["strong"].search("kurva")
    spam = ("kurva " * 10) + LONG
    assert clean_text(spam, rules()).dropped == "swearing"
    # one hit in a long text stays
    assert clean_text("Azt mondta, kurva hideg van. " + LONG * 3, rules()).text is not None


def test_short_and_broken_documents():
    assert clean_text("Rövid.", rules()).dropped == "short"
    assert clean_text(LONG + "���", rules()).dropped == "replacement_chars"
    assert clean_text(LONG + " Ã© Ã¡ Å‘", rules()).dropped == "mojibake"


def test_flags():
    old = "Kovács Ferencz és Széchenyi gróf a vaczkort, a czipőt meg a czélt említette. " + LONG
    r = clean_text(old, rules(), "https://www.index.hu/belfold/cikk")
    assert r.flags["old_spelling"] is True
    assert r.flags["news_alignment"]
    assert clean_text(LONG, rules(), "https://forum.index.hu/x").flags["news_alignment"] is None


def test_wiki_edit_links_removed():
    text = "Története[szerkesztés]\n" + LONG + "\nJegyzetek [szerkesztés | forrásszöveg szerkesztése]\n" + LONG
    r = clean_text(text, rules())
    assert r.text.startswith("Története\n") and "\nJegyzetek\n" in r.text
    assert r.counts["wiki_edit_links"] == 2


def test_mojibake_not_scandinavian_names():
    assert clean_text("Årsta Holmar és Åbo, Ålesund. " + LONG, rules()).text is not None
    assert clean_text("Ã©ves Å‘sz Ã¡rvÃ­z " + LONG, rules()).dropped == "mojibake"


def test_edited_sources_skip_web_rules():
    spam = ("kurva " * 10) + LONG
    r = clean_text(spam, rules(), web=False)
    assert r.text is not None and r.counts["swear_hits"] == 10
    estonian = "Az Emajõgi a Võrts-tóból ered. " + LONG
    assert clean_text(estonian, rules(), web=False).text.startswith("Az Emajõgi a Võrts")


def test_json_lines_removed():
    blob = '[{"available":true,"c_guid":"1b88","c_author":"MTI","category":"itthon","description":"x"}]'
    pairs = 'var cfg = {"a": 1, "b": "x", "c": true, "d": null, "e": [1]};'
    r = clean_text(blob + "\n" + LONG + "\n" + pairs, rules())
    assert r.text == LONG.strip() and r.counts["json_lines"] == 2
    # prose with a quotation and a colon stays
    prose = 'Azt mondta: "ez jó", és "az is": igen. ' + LONG
    assert clean_text(prose, rules()).counts["json_lines"] == 0
