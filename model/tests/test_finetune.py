import argparse
import json

import mlx.core as mx
import pytest

from tokenizers import Tokenizer

from hubor_model.chat import NEW_TOKENS, PAD, PLAIN_TOKENIZER, TOKENIZER, load_tokenizer, render
from hubor_model.finetune import Trainer, encode, evaluate, init_new_tokens, load_base, lr_at, make_batch, max_cosine, run
from hubor_model.generate import load_model
from hubor_model.generate import load_tokenizer as generate_tokenizer
from hubor_model.model import Model, ModelArgs


def tiny_model() -> Model:
    mx.random.seed(0)
    return Model(ModelArgs(vocab_size=32_768, hidden_size=64, num_hidden_layers=2, num_attention_heads=4,
                           num_key_value_heads=2, max_position_embeddings=256))


def dialogue(i: int, answer: str = "Szia! Hubi vagyok.") -> dict:
    return {"id": f"1.{i}", "title": "Köszönés", "messages": [
        {"role": "system", "content": "partner: guest"}, {"role": "user", "content": "Szia!"},
        {"role": "assistant", "content": answer}]}


def test_learning_rate_warms_up_then_decays_to_zero():
    assert lr_at(0, 1.0, 4, 20) == 0.25
    assert lr_at(3, 1.0, 4, 20) == 1.0
    assert lr_at(12, 1.0, 4, 20) == pytest.approx(0.5)
    assert lr_at(20, 1.0, 4, 20) == pytest.approx(0.0)


def test_batches_are_padded_and_shifted_and_weighted_by_the_mask():
    tok = load_tokenizer()
    items = encode(tok, [dialogue(1), dialogue(2, "Szia!")], 256)
    x, y, w = make_batch(items, 256)
    assert x.shape == y.shape == w.shape == (2, 64)
    for row, (_, ids, mask) in enumerate(items):
        n = len(ids) - 1
        assert x[row, :n].tolist() == ids[:-1] and y[row, :n].tolist() == ids[1:]
        assert w[row, :n].tolist() == [float(m) for m in mask[1:]]
        assert x[row, n:].tolist() == [PAD] * (64 - n) and w[row, n:].sum().item() == 0


def test_a_dialogue_longer_than_the_context_stops_the_run():
    tok = load_tokenizer()
    with pytest.raises(SystemExit, match="1.1"):
        encode(tok, [dialogue(1, "Hosszú válasz. " * 40)], 64)


def test_training_lowers_the_loss_on_hubis_turns():
    tok = load_tokenizer()
    items = encode(tok, [dialogue(i) for i in range(4)], 256)
    trainer = Trainer(tiny_model(), 3e-3, 0.0)
    before = evaluate(trainer.sync(), items, 4, 256)["loss"]
    for _ in range(20):
        trainer.step(*make_batch(items, 256), 3e-3)
    assert evaluate(trainer.sync(), items, 4, 256)["loss"] < before / 2


def write_data(folder, n_train=6, n_valid=2):
    folder.mkdir()
    for name, ids in (("train", range(n_train)), ("valid", range(100, 100 + n_valid))):
        (folder / f"{name}.jsonl").write_text("".join(json.dumps(dialogue(i), ensure_ascii=False) + "\n" for i in ids),
                                              encoding="utf-8")
    (folder / "manifest.json").write_text('{"counts": {}}\n', encoding="utf-8")


def test_a_run_saves_every_epoch_as_a_snapshot_generate_loads(tmp_path):
    base = tmp_path / "base"
    base.mkdir()
    m = tiny_model()
    m.save_weights(str(base / "model.safetensors"))
    (base / "config.json").write_text(json.dumps(m.args.hf_config()), encoding="utf-8")
    write_data(tmp_path / "sft")
    args = argparse.Namespace(data=tmp_path / "sft", base=base, out=tmp_path / "ft", tokenizer=TOKENIZER, epochs=2,
                              lr=1e-3, warmup=0.25, batch=4, weight_decay=0.0, seed=0, label="test",
                              new_tokens="spelling")
    summary = run(args)
    assert [e["epoch"] for e in summary["epochs"]] == [0, 1, 2]
    assert summary["best_epoch"] in (1, 2)
    record = json.loads((tmp_path / "ft/run.json").read_text())
    assert record["total_steps"] == 4 and record["data"]["valid_dialogues"] == 2
    assert set(record["new_tokens"]["spelling"]) == {"<|im_start|>", "<|im_end|>", "<tool_call>", "</tool_call>",
                                                     "<tool_response>", "</tool_response>"}
    for epoch in (1, 2):
        snap = tmp_path / f"ft/epoch-{epoch}"
        loaded = load_model(snap)
        assert loaded.args.vocab_size == 32_768
        assert generate_tokenizer(snap, None).token_to_id("<tool_call>") == 4
    with pytest.raises(SystemExit):
        run(args)  # the folder has a run already


def test_base_can_be_a_pretraining_checkpoint(tmp_path):
    m = tiny_model()
    ckpt = tmp_path / "run/checkpoints/step-10"
    ckpt.mkdir(parents=True)
    m.save_weights(str(ckpt / "master.safetensors"))
    (ckpt / "state.json").write_text('{"step": 10, "tokens": 640, "batches": {"epoch": 1}}', encoding="utf-8")
    (tmp_path / "run/run.json").write_text(json.dumps({"model": m.args.hf_config()}), encoding="utf-8")
    loaded, about = load_base(ckpt)
    assert about["kind"] == "checkpoint" and about["step"] == 10 and "batches" not in about
    assert loaded.model.embed_tokens.weight.dtype == mx.float32
    assert mx.array_equal(loaded.lm_head.weight, m.lm_head.weight).item()


def test_new_tokens_start_from_the_mean_of_their_spelling():
    m = tiny_model()
    idx = mx.array(NEW_TOKENS)
    # as after pretraining: input rows decayed to zero, output rows all the same
    emb, out = mx.array(m.model.embed_tokens.weight), mx.array(m.lm_head.weight)
    emb[idx] = 0
    out[idx] = out[100]
    m.model.embed_tokens.weight, m.lm_head.weight = emb, out
    others_before = (mx.array(m.model.embed_tokens.weight[64:]), mx.array(m.lm_head.weight[64:]))
    plain = Tokenizer.from_file(str(PLAIN_TOKENIZER))
    plain.encode_special_tokens = True
    report = init_new_tokens(m, load_tokenizer(), plain)
    assert report["before"]["output_max_cosine"] > 0.999 and report["before"]["embedding_norms"] == [0.0] * 6
    pieces = report["spelling"]["</tool_call>"]
    assert pieces[:2] == plain.encode("</").ids and len(pieces) > 2
    assert mx.allclose(m.lm_head.weight[5], others_before[1][mx.array(pieces) - 64].mean(axis=0)).item()
    assert min(report["after"]["embedding_norms"]) > 0
    assert report["after"]["output_max_cosine"] < 0.999
    assert max_cosine(m.lm_head.weight[mx.array([4, 5])]) < 0.999  # opening and closing tag differ
    assert mx.array_equal(m.model.embed_tokens.weight[64:], others_before[0]).item()
    assert mx.array_equal(m.lm_head.weight[64:], others_before[1]).item()


def test_noise_sets_the_opening_and_closing_tags_apart():
    m = tiny_model()
    plain = Tokenizer.from_file(str(PLAIN_TOKENIZER))
    plain.encode_special_tokens = True
    others = mx.array(m.lm_head.weight[64:])
    mx.random.seed(1)
    report = init_new_tokens(m, load_tokenizer(), plain, noise=True)
    assert report["after"]["output_max_cosine"] < 0.8
    assert mx.array_equal(m.lm_head.weight[64:], others).item()
    ordinary = mx.linalg.norm(others, axis=1).mean().item()
    assert all(n > 0.8 * ordinary for n in mx.linalg.norm(m.lm_head.weight[mx.array(NEW_TOKENS)], axis=1).tolist())
