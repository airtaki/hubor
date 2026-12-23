import mlx.core as mx
from tokenizers import Tokenizer

from hubor_model.chat import UNUSED
from hubor_model.data import EOT
from hubor_model.generate import DEFAULT_TOKENIZER, generate, sample_next, text_pieces


def test_temperature_zero_takes_the_most_likely_token():
    assert sample_next(mx.array([0.1, 2.0, 1.9, -3.0]), 0, 0.95) == 1


def test_top_p_never_samples_outside_the_nucleus():
    logits = mx.log(mx.array([0.2, 0.5, 0.05, 0.25]))  # sorted: 1 (0.5), 3 (0.25), 0 (0.2), 2 (0.05)
    mx.random.seed(0)
    seen = {sample_next(logits, 1.0, 0.7) for _ in range(300)}
    assert seen == {1, 3}  # 0.5 + 0.25 covers 0.7; token 0 and 2 are cut


def test_banned_ids_are_never_sampled():
    logits = mx.zeros(32_768)
    logits[mx.array(UNUSED)] = 20.0  # the unused ids would be by far the most likely
    mx.random.seed(0)
    seen = {sample_next(logits, 1.0, 1.0, UNUSED) for _ in range(200)} | {sample_next(logits, 0, 0.9, UNUSED)}
    assert not seen & set(UNUSED)
    assert {0, 2, 3, 4, 5, 6, 7}.isdisjoint(UNUSED)  # end of text and the chat tokens stay possible


def test_generation_stops_at_end_of_text_and_keeps_to_the_context():
    vocab, lengths = 10, []

    def counting_model(x):  # predicts last + 1, and end-of-text after 5
        lengths.append(x.shape[1])
        last = int(x[0, -1].item())
        nxt = last + 1 if last < 5 else EOT
        return mx.eye(vocab)[nxt][None, None, :] * 10

    assert list(generate(counting_model, [3], 50, 0, 1.0, context=2, banned=())) == [4, 5]
    assert max(lengths) <= 2


def test_text_pieces_wait_for_a_split_character():
    tok = Tokenizer.from_file(str(DEFAULT_TOKENIZER))
    text = "Szép 🙂 nap"
    ids = tok.encode(text).ids
    pieces = list(text_pieces(tok, iter(ids)))
    assert "".join(pieces) == text
    assert not any("\ufffd" in p for p in pieces)
    assert len(pieces) < len(ids)  # the emoji's bytes came as one piece
