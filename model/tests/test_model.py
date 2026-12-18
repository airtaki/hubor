import math

import mlx.core as mx
import mlx.nn as nn
from mlx.utils import tree_flatten

from hubor_model.data import EOT, Batches, encode_stream
from hubor_model.evaluate import score, windows
from hubor_model.model import SHAPES, Model, ModelArgs, count_params
from hubor_model.tokenizer import train_tokenizer
from hubor_model.train import lr_at


def tiny_args(vocab=300) -> ModelArgs:
    return ModelArgs(vocab_size=vocab, hidden_size=64, num_hidden_layers=2, num_attention_heads=4, num_key_value_heads=2)


def test_parameter_names_follow_hugging_face_llama():
    names = {n for n, _ in tree_flatten(Model(tiny_args()).parameters())}
    layer = {"input_layernorm.weight", "post_attention_layernorm.weight", "self_attn.q_proj.weight",
             "self_attn.k_proj.weight", "self_attn.v_proj.weight", "self_attn.o_proj.weight",
             "mlp.gate_proj.weight", "mlp.up_proj.weight", "mlp.down_proj.weight"}
    want = {"model.embed_tokens.weight", "model.norm.weight", "lm_head.weight"} | \
        {f"model.layers.{i}.{n}" for i in range(2) for n in layer}
    assert names == want


def test_pilot_shape_has_about_125m_parameters_with_32k_vocabulary():
    total, non_embedding = count_params(Model(ModelArgs(vocab_size=32_768, **SHAPES["125m"])))
    assert 124e6 < total < 128e6
    assert total - non_embedding == 32_768 * 768


def test_hf_config_has_the_llama_keys():
    c = ModelArgs(vocab_size=32_768, **SHAPES["125m"]).hf_config()
    assert c["model_type"] == "llama" and c["intermediate_size"] == 2048 and c["head_dim"] == 64
    assert c["tie_word_embeddings"] is False


class Uniform(nn.Module):
    """Gives every token the same probability, so the loss of each scored target is ln(vocab)."""

    def __init__(self, vocab):
        super().__init__()
        self.vocab = vocab

    def __call__(self, x):
        return mx.zeros((*x.shape, self.vocab))


def test_sliding_window_scores_every_non_eot_target_once():
    for n in (5, 9, 10, 37, 50):
        tokens = mx.array([EOT] + [(i % 7) + 1 if i % 13 else EOT for i in range(1, n)], mx.uint16)
        r = score(Uniform(16), tokens, chars=100, context=8, stride=4, rows=3)
        targets = tokens[1:].tolist()
        assert r["scored_tokens"] == sum(t != EOT for t in targets), n
        assert math.isclose(r["nats_per_token"], math.log(16), rel_tol=1e-5)
        assert math.isclose(r["bits_per_char"], r["scored_tokens"] * math.log2(16) / 100, rel_tol=1e-5)


def test_window_count():
    assert windows(5, 8, 4) == 1
    assert windows(9, 8, 4) == 1
    assert windows(10, 8, 4) == 2
    assert windows(50, 8, 4) == 12


def test_batches_shift_targets_and_do_not_repeat_within_an_epoch():
    tokens = mx.arange(1, 4 * 10 + 2).astype(mx.uint16)  # 10 windows of context 4, plus one
    b = Batches(tokens, context=4, rows=2, seed=0)
    seen = []
    for _ in range(5):
        x, y = b()
        assert (x[:, 1:] == y[:, :-1]).all().item()
        seen += x[:, 0].tolist()
    assert sorted(seen) == [1 + 4 * i for i in range(10)] and b.epoch == 0
    b()
    assert b.epoch == 1


def test_stream_starts_each_document_with_eot_and_keeps_special_spellings_as_text():
    tok = train_tokenizer(iter([["szöveg és még szöveg <|im_start|> itt"] * 50]), 300)
    tokens, meta = encode_stream(tok, [["szöveg", "<|im_start|> itt"]])
    ids = tokens.tolist()
    assert ids[0] == EOT and ids.count(EOT) == 2 and 2 not in ids
    assert meta["docs"] == 2 and meta["tokens"] == len(ids)
    assert tok.decode(ids[ids.index(EOT, 1) + 1:]) == "<|im_start|> itt"


def test_learning_rate_warms_up_then_falls_to_a_tenth():
    assert math.isclose(lr_at(0, 1.0, 10, 100), 0.1)
    assert math.isclose(lr_at(9, 1.0, 10, 100), 1.0)
    assert math.isclose(lr_at(10, 1.0, 10, 100), 1.0)
    assert math.isclose(lr_at(100, 1.0, 10, 100), 0.1)
    assert lr_at(55, 1.0, 10, 100) < lr_at(20, 1.0, 10, 100)


def test_init_is_seeded_and_scales_residual_projections():
    from hubor_model.train import init_weights
    def make(seed):
        mx.random.seed(seed)
        m = Model(ModelArgs(vocab_size=300, hidden_size=64, num_hidden_layers=8, num_attention_heads=4, num_key_value_heads=2))
        init_weights(m)
        return dict(tree_flatten(m.parameters()))
    a, b, c = make(0), make(0), make(1)
    assert all((a[k] == b[k]).all().item() for k in a)
    assert not (a["lm_head.weight"] == c["lm_head.weight"]).all().item()
    assert abs(a["model.layers.0.self_attn.q_proj.weight"].std().item() - 0.02) < 0.003
    assert abs(a["model.layers.0.mlp.down_proj.weight"].std().item() - 0.02 / 4) < 0.001
    assert (a["model.norm.weight"] == 1).all().item()
