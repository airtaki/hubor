from hubor_model.tokenizer import SPECIAL, new_tokenizer, train_tokenizer

TEXTS = [
    "A házaitokban megértették, hogy a legeslegnagyobb kertben is van hely.",
    "Budapesten 2026. december 17-én 1 234 567 forintot fizettek ki.",
    "Őszülő hajú öregember ült a hűtőszekrény mellett, és ÁRVÍZTŰRŐ TÜKÖRFÚRÓGÉPET keresett.",
    "Az országgyűlési képviselők tanácskozásokon vettek részt.\n\nÚj bekezdés: www.parlament.hu",
] * 50


def tiny():
    return train_tokenizer(iter([TEXTS]), 400)


def test_special_tokens_come_first():
    tok = tiny()
    assert len(SPECIAL) == 64
    assert [tok.token_to_id(s) for s in SPECIAL] == list(range(64))
    assert tok.token_to_id("<|im_start|>") == 2 and tok.token_to_id("<|im_end|>") == 3


def test_decoding_gives_back_the_text_exactly():
    tok = tiny()
    for text in TEXTS[:4] + ["  két szóköz,\ttab és ünnepi 🎄 emoji, 中文, Ελληνικά", "", "\n"]:
        assert tok.decode(tok.encode(text).ids) == text


def test_unseen_characters_are_bytes_not_unknown():
    tok = tiny()
    ids = tok.encode("ꙮ").ids
    assert ids and all(i >= 64 for i in ids)


def test_special_tokens_are_kept_whole_in_text():
    tok = tiny()
    ids = tok.encode("<|im_start|>user\nSzia!<|im_end|>").ids
    assert ids[0] == 2 and 3 in ids


def test_pre_tokenizer_splits_like_llama_3():
    pieces = [p for p, _ in new_tokenizer().pre_tokenizer.pre_tokenize_str("Az 1234567 házban, 3,14-et.")]
    # Byte level shows a space as Ġ and á as two byte symbols. A word keeps the one non-letter before
    # it (its space, or the hyphen of "-et"); numbers come in groups of up to three digits.
    assert pieces == ["Az", "Ġ", "123", "456", "7", "ĠhÃ¡zban", ",", "Ġ", "3", ",", "14", "-et", "."]


def test_no_normalizer():
    assert new_tokenizer().normalizer is None
