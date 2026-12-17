from hubor_corpus.split import FRESH_FROM, ngrams, page_created, split_of, unit, words


def test_unit_is_stable_and_in_range():
    assert unit("huwiki:Budapest") == unit("huwiki:Budapest")
    assert unit("a") != unit("b")
    assert all(0 <= unit(str(i)) < 1 for i in range(1000))


def test_split_shares():
    n = 200_000
    counts = {"train": 0, "validation": 0, "test": 0}
    for i in range(n):
        counts[split_of(f"<urn:uuid:{i}>", "fineweb2_hq")] += 1
    assert 140 < counts["validation"] < 260 and 140 < counts["test"] < 260


def test_fresh_only_for_new_wikipedia_articles():
    assert split_of("huwiki:Új cikk", "wikipedia", "2026-09-01T10:00:00Z") == "fresh"
    assert split_of("huwiki:Új cikk", "wikipedia", FRESH_FROM) == "fresh"
    assert split_of("huwiki:Régi cikk", "wikipedia", "2026-08-13T23:59:59Z") != "fresh"
    assert split_of("huwiki:Ismeretlen", "wikipedia", None) != "fresh"
    assert split_of("x", "fineweb2_hq", "2026-09-01T10:00:00Z") != "fresh"


STUB = b"""  <page>
    <title>Main Page</title>
    <ns>0</ns>
    <revision>
      <timestamp>2003-07-08T10:26:05Z</timestamp>
    </revision>
    <revision>
      <timestamp>2003-07-08T12:43:50Z</timestamp>
    </revision>
  </page>
  <page>
    <title>Vita:Valami</title>
    <ns>1</ns>
    <revision>
      <timestamp>2010-01-01T00:00:00Z</timestamp>
    </revision>
  </page>
  <page>
    <title>Tom &amp; Jerry</title>
    <ns>0</ns>
    <revision>
      <timestamp>2026-09-02T00:00:00Z</timestamp>
    </revision>
    <revision>
      <timestamp>2026-08-30T00:00:00Z</timestamp>
    </revision>
  </page>
"""


def test_page_created_takes_main_namespace_and_earliest_revision():
    assert list(page_created(STUB.splitlines())) == [
        ("Main Page", "2003-07-08T10:26:05Z"), ("Tom & Jerry", "2026-08-30T00:00:00Z")]


def test_ngrams_ignore_case_and_punctuation():
    a = list(ngrams(words("Egy, kettő, három! " * 10)))
    b = list(ngrams(words("egy kettő három " * 10)))
    assert a == b and len(a) == 30 - 13 + 1
    assert list(ngrams(words("túl rövid"))) == []


def test_copied_finds_the_held_document_a_text_mostly_holds():
    from hubor_corpus.split import copied
    a = set(ngrams(words(" ".join(f"alma{i}" for i in range(40)))))           # 28 sequences
    b = set(ngrams(words(" ".join(f"körte{i}" for i in range(40)))))
    index = {}
    for d, grams in enumerate((a, b)):
        for g in grams:
            index[g] = index.get(g, ()) + (d,)
    held_n = [len(a), len(b)]
    half_of_a = set(sorted(a)[:14])
    assert copied(half_of_a | b, index, held_n) == (1, 1.0)
    assert copied(half_of_a, index, held_n) == (0, 0.5)
    assert copied(set(sorted(a)[:13]), index, held_n) is None
    assert copied(set(), index, held_n) is None
