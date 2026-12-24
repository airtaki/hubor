"""Tests for the pure parts of score.py: run with `uv run pytest experiments/compare-bpc`."""

import importlib.util
import sys
from pathlib import Path

spec = importlib.util.spec_from_file_location("score", Path(__file__).with_name("score.py"))
score = importlib.util.module_from_spec(spec)
sys.modules["score"] = score  # dataclasses look the module up here
spec.loader.exec_module(score)


def test_split_gives_the_text_back():
    text = ("Első sor, elég hosszú ahhoz, hogy számítson.\n" * 200) + "szó " * 3000 + "x" * 9000
    pieces = score.split(text, 1000)
    assert "".join(pieces) == text
    assert all(0 < len(p) <= 1000 for p in pieces)


def test_split_prefers_a_line_break_then_a_space():
    text = "a" * 700 + "\n" + "b b " * 200
    assert score.split(text, 1000)[0] == "a" * 700 + "\n"
    text = "a" * 600 + " " + "b" * 900
    assert score.split(text, 1000)[0] == "a" * 600 + " "
    assert score.split("c" * 2500, 1000) == ["c" * 1000, "c" * 1000, "c" * 500]


def test_split_ignores_a_break_in_the_first_half():
    text = "a" * 100 + "\n" + "b" * 1500
    assert score.split(text, 1000)[0] == text[:1000]


def test_short_and_empty_texts():
    assert score.split("rövid", 1000) == ["rövid"]
    assert score.split("", 1000) == []


def test_summarize_leaves_out_a_failed_piece_for_every_model():
    def piece(s, i, chars, bits, ok=True):
        return (s, "d", i), {"set": s, "id": "d", "piece": i, "chars": chars, "tokens": chars // 4,
                             "ok": ok, "bits": bits if ok else None}

    a = dict([piece("fresh", 0, 100, 100.0), piece("fresh", 1, 100, 80.0)])
    b = dict([piece("fresh", 0, 100, 50.0), piece("fresh", 1, 100, 0, ok=False)])
    out = score.summarize({"a": a, "b": b})
    assert out["pieces"] == 1 and out["left_out"] == 1
    assert out["models"]["a"]["sets"]["fresh"]["bits_per_char"] == 1.0
    assert out["models"]["b"]["sets"]["fresh"]["bits_per_char"] == 0.5
    assert out["models"]["b"]["failed_round_trip"] == 1
