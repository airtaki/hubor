import argparse
import datetime
import json
from types import SimpleNamespace

import mlx.core as mx

from hubor_model.chat import IM_END, load_tokenizer, prompt
from hubor_model.talk import TOOLS, calls_in, chat, fit, hungarian_time, load_tools, problems, replay, reply

CALL = '<tool_call>\n{"name": "light_control", "arguments": {"room": "nappali", "power": "on"}}\n</tool_call>'


class ScriptedModel:
    """Writes the given texts one after the other, each ended by <|im_end|>."""

    def __init__(self, tok, *texts, context=1024):
        self.queue = [i for t in texts for i in tok.encode(t).ids + [IM_END]]
        self.args = SimpleNamespace(max_position_embeddings=context)
        self.seen = []

    def __call__(self, x):
        self.seen.append(x.shape[1])
        nxt = self.queue.pop(0) if self.queue else IM_END
        return ((mx.arange(32_768) == nxt).astype(mx.float32) * 10)[None, None, :]


def test_problems_follow_the_schema():
    tools = load_tools()
    ok = {"name": "light_control", "arguments": {"room": "nappali", "power": "on", "brightness": 50}}
    assert problems(ok, tools) == []
    assert problems({"name": "lamp", "arguments": {}}, tools) == ["unknown tool 'lamp'"]
    assert problems({"name": "light_control", "arguments": {"power": "on"}}, tools) == ["missing 'room'"]
    bad = {"name": "light_control", "arguments": {"room": "nappali", "power": "maybe", "brightness": 120,
                                                  "brightness_change": True, "hue": 3}}
    assert problems(bad, tools) == ["'power' is not one of ['on', 'off']", "'brightness' is out of range",
                                    "'brightness_change' should be integer", "unknown argument 'hue'"]
    assert problems({"name": "calculate"}, tools) == ['not {"name": ..., "arguments": {...}}']


def test_calls_in_a_turn_are_found_and_checked():
    tools = load_tools()
    found = calls_in("Felkapcsolom.\n" + CALL, tools)
    assert len(found) == 1 and found[0]["problems"] == [] and found[0]["call"]["name"] == "light_control"
    assert calls_in("<tool_call>\n{name: x}\n</tool_call>", tools)[0]["problems"] == ["not valid JSON"]
    assert calls_in('<tool_call>\n{"name": "calculate"', tools)[-1]["problems"] == ["unclosed <tool_call>"]
    assert calls_in("Szia!", tools) == []


def test_reply_stops_at_im_end_or_is_cut_off():
    tok = load_tokenizer()
    msgs = [{"role": "system", "content": "partner: guest"}, {"role": "user", "content": "Szia!"}]
    assert reply(ScriptedModel(tok, "Szia, Hubi vagyok."), tok, msgs, 50, 0, 1.0, 1024) == ("Szia, Hubi vagyok.", True)
    text, ended = reply(ScriptedModel(tok, "Szia, Hubi vagyok."), tok, msgs, 2, 0, 1.0, 1024)
    assert not ended and len(tok.encode(text).ids) == 2


def test_fit_leaves_out_the_oldest_turns_but_keeps_the_system_message():
    tok = load_tokenizer()
    msgs = [{"role": "system", "content": "partner: guest"}]
    for i in range(30):
        msgs += [{"role": "user", "content": f"Ez a(z) {i}. kérdésem, elég hosszú mondat."},
                 {"role": "assistant", "content": f"Ez a(z) {i}. válaszom."}]
    msgs.append({"role": "user", "content": "Utolsó kérdés."})
    ids = fit(tok, msgs, 200)
    text = tok.decode(ids, skip_special_tokens=False)
    assert len(ids) <= 200 and "partner: guest" in text and "Utolsó kérdés." in text and "0. kérdésem" not in text
    assert ids == prompt(tok, msgs) or len(ids) < len(prompt(tok, msgs))


def test_chat_passes_tool_results_back_to_hubi(tmp_path):
    tok = load_tokenizer()
    model = ScriptedModel(tok, "Felkapcsolom.\n" + CALL, "Felkapcsoltam.")
    lines = iter(["Sötét van.", "nem json", '{"room": "nappali", "ok": 2}', ""])
    out = []
    args = argparse.Namespace(weights=tmp_path, tools=TOOLS, tokens=200, temperature=0, top_p=1.0, partner="Anna, guest",
                              memories=None, time="2026-12-24 18:00, csütörtök", rounds=4, save=tmp_path / "chat.json")
    messages = chat(args, read=lambda label: next(lines), write=out.append, model=model, tok=tok)
    assert [m["role"] for m in messages] == ["system", "user", "assistant", "user", "assistant"]
    assert messages[0]["content"].startswith("partner: Anna, guest\ntime: 2026-12-24 18:00, csütörtök\ntools: light_control")
    assert messages[3]["content"] == '<tool_response>\n{"room": "nappali", "ok": 2}\n</tool_response>'
    assert messages[4]["content"] == "Felkapcsoltam."
    assert "[tool] ok\n" in out and "not JSON, type it again\n" in out
    assert json.loads((tmp_path / "chat.json").read_text())["messages"] == messages


def test_replay_writes_both_turns_and_counts_the_calls(tmp_path):
    tok = load_tokenizer()
    dialogue = {"id": "T1.1", "title": "Sötét", "messages": [
        {"role": "system", "content": "partner: guest"}, {"role": "user", "content": "Sötét van."},
        {"role": "assistant", "content": CALL}, {"role": "user", "content": '<tool_response>\n{"ok": 2}\n</tool_response>'},
        {"role": "assistant", "content": "Felkapcsoltam."}]}
    (tmp_path / "valid.jsonl").write_text(json.dumps(dialogue, ensure_ascii=False) + "\n", encoding="utf-8")
    args = argparse.Namespace(weights=tmp_path, data=tmp_path, split="valid", tools=TOOLS, tokens=200, temperature=0,
                              top_p=1.0, seed=0, out=None)
    counts = replay(args, model=ScriptedModel(tok, CALL, "Világos van."), tok=tok)
    assert counts == {"dialogues": 1, "turns": 2, "cut_off": 0, "expected_calls": 1, "calls_made": 1, "valid_json": 1,
                      "allowed": 1, "same_tool": 1, "calls_not_expected": 0}
    md = (tmp_path / "replay-valid.md").read_text(encoding="utf-8")
    assert "**hubi (original):** Felkapcsoltam." in md and "**hubi (generated):** Világos van." in md


def test_time_is_written_with_the_hungarian_weekday():
    assert hungarian_time(datetime.datetime(2026, 12, 24, 18, 0)) == "2026-12-24 18:00, csütörtök"
