import pyarrow as pa
import pytest

from hubor_corpus.politics import TERMS, build_pattern, count_hits, is_flagged, load_terms


def hits(text: str, terms: list[tuple[str, str]]) -> int:
    return count_hits(pa.array([text]), build_pattern(terms))[0].as_py()


def test_prefix_and_word_matching():
    terms = [("Fidesz", "prefix"), ("DK", "word"), ("Orbán Viktor", "prefix"), ("Áder János", "prefix")]
    assert hits("A Fidesz, a Fidesznek és a fideszes szavazók.", terms) == 2   # case-sensitive
    assert hits("A DK és a DK-s képviselő, de a DKV busza nem.", terms) == 2
    assert hits("DK", terms) == 1
    assert hits("Orbán Viktorral és Áder Jánossal tárgyalt.", terms) == 2
    assert hits("AFidesz nem szó elején.", terms) == 0


def test_adjacent_terms_count_once_each():
    terms = [("Fidesz", "prefix"), ("KDNP", "word")]
    assert hits("Fidesz-KDNP", terms) == 2
    assert hits("Fidesz és KDNP, KDNP.", terms) == 3


def test_is_flagged():
    assert is_flagged(3, 6000, 3, 0.5)
    assert not is_flagged(3, 6001, 3, 0.5)
    assert not is_flagged(2, 100, 3, 0.5)


def test_load_terms(tmp_path):
    p = tmp_path / "t.tsv"
    p.write_text("# c\nFidesz\tprefix\tparty\nDK\tword\n", encoding="utf-8")
    assert load_terms(p) == [("Fidesz", "prefix"), ("DK", "word")]
    p.write_text("X\tfuzzy\n", encoding="utf-8")
    with pytest.raises(ValueError):
        load_terms(p)


def test_repo_terms_compile():
    terms = load_terms(TERMS)
    assert len(terms) > 50
    assert hits("Az Országgyűlés elfogadta, a Kormányinfón Gulyás Gergely beszélt.", terms) == 3
