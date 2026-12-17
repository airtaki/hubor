from hubor_corpus.build import order_key, shard_bounds, unglue


def test_unglue_adds_the_missing_space():
    assert unglue("köszöntöm alelnök urat is.De hadd kezdjem") == ("köszöntöm alelnök urat is. De hadd kezdjem", 1)
    assert unglue("7,2 millió forintot.A Magyarországon? Igen!Így") == ("7,2 millió forintot. A Magyarországon? Igen! Így", 2)
    assert unglue("Ez rendben. Ez is.") == ("Ez rendben. Ez is.", 0)


def test_unglue_leaves_abbreviations_and_capitals():
    for s in ["az E.ON tulajdonlása", "a U.S. Army", "www.parlament.hu oldalon", "T/623. számú", "1.A pont", "is.de"]:
        assert unglue(s) == (s, 0)


def test_order_key_is_stable():
    assert order_key("huwiki:Budapest") == order_key("huwiki:Budapest") != order_key("huwiki:Debrecen")


def test_shard_bounds():
    assert shard_bounds([4, 4, 4, 4, 4], 10) == [(0, 2), (2, 4), (4, 5)]
    assert shard_bounds([25, 1, 1], 10) == [(0, 1), (1, 3)]
    assert shard_bounds([], 10) == []
