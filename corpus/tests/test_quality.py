from hubor_corpus.quality import is_lang_subdomain, judged_words, url_signals


def test_judged_words():
    line = "Kovács János 1990-ben az EU-ban stb. dolgozott, a Rákóczi-féle x könyvet olvasta."
    assert judged_words(line) == [("az", False), ("stb", True), ("dolgozott", False),
                                  ("könyvet", False), ("olvasta", True)]


def test_lang_subdomain():
    assert is_lang_subdomain("hu.topwar.ru") and is_lang_subdomain("hun.caryhairbows.com")
    assert not is_lang_subdomain("hu.example.hu") and not is_lang_subdomain("index.hu")
    assert not is_lang_subdomain("hungary.example.com")


def test_url_signals():
    assert url_signals("https://x.com/kak-prinimat-piracetam.html") == (True, False)
    assert url_signals("https://x.com/how-to-choose-the-best-bike") == (True, False)
    assert url_signals("https://x.com/hu/hogyan-valasszunk-biciklit") == (False, True)
    assert url_signals("https://x.hu/hu/hogyan") == (False, False)
    assert url_signals("https://index.hu/belfold/2020/01/01/the") == (False, False)


def test_drop_reason():
    from hubor_corpus.quality import drop_reason
    assert drop_reason("mt", True, 100, 0.99, False, 0.6) == "mt"
    assert drop_reason("wiki-copy", True, 100, 0.99, False, 0.6) == "wiki-copy"
    assert drop_reason("drop", True, 100, 0.99, False, 0.6) == "host-drop"
    assert drop_reason(None, True, 100, 0.99, False, 0.6) == "mt-suspect"
    assert drop_reason("keep", True, 100, 0.99, False, 0.6) is None
    assert drop_reason("keep", True, 100, 0.50, False, 0.6) == "spelling"
    assert drop_reason(None, False, 100, 0.59, False, 0.6) == "spelling"
    assert drop_reason(None, False, 100, 0.60, False, 0.6) is None
    assert drop_reason(None, False, 19, 0.10, False, 0.6) is None
    assert drop_reason(None, False, 100, None, True, 0.6) == "old-spelling"
    assert drop_reason(None, False, 100, 0.99, False, 0.6) is None
    assert drop_reason(None, False, 100, 0.99, False, 0.6, True) == "mt-notice"
    assert drop_reason("mt", False, 100, 0.99, False, 0.6, True) == "mt"


def test_mt_notice():
    from hubor_corpus.quality import MT_NOTICE_RE
    assert MT_NOTICE_RE.search("Megjegyzés: Ez az oldal gépi fordítással lett lefordítva, ezért hibás lehet.")
    assert MT_NOTICE_RE.search("A szolgáltatás a Google által készített fordításokat tartalmazhat.")
    assert not MT_NOTICE_RE.search("A gépi fordítás minősége sokat javult az elmúlt években.")


def test_load_host_list(tmp_path):
    import pytest
    from hubor_corpus.quality import load_host_list
    p = tmp_path / "hosts.tsv"
    p.write_text("# comment\ndecision\thost\tdocs\nkeep\ta.com\t1\nmt\thu.b.com\t2\n", encoding="utf-8")
    assert load_host_list(p) == {"a.com": "keep", "hu.b.com": "mt"}
    p.write_text("maybe\tc.com\t1\n", encoding="utf-8")
    with pytest.raises(ValueError):
        load_host_list(p)
