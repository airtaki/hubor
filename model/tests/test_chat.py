import json

from hubor_model.chat import EOT, IM_END, IM_START, TOKENIZER, load_tokenizer, prompt, render
from hubor_model.tokenizer import REPO, TOOL_TAGS, with_tool_tags

DIALOGUE = [
    {"role": "system", "content": "partner: Anna, guest\ntools: light_control"},
    {"role": "user", "content": "Szia!"},
    {"role": "assistant", "content": "Szia, Anna!"},
    {"role": "user", "content": "Sötét van."},
    {"role": "assistant", "content": 'Felkapcsolom.\n<tool_call>\n{"name": "light_control", "arguments": {"power": "on"}}\n</tool_call>'},
    {"role": "user", "content": '<tool_response>\n{"ok": 1}\n</tool_response>'},
    {"role": "assistant", "content": "Kész."},
]


def learned(tok, ids, mask):
    """The learned stretches of a dialogue, decoded with the special tokens."""
    parts, cur = [], []
    for i, m in zip(ids, mask):
        if m:
            cur.append(i)
        elif cur:
            parts.append(tok.decode(cur, skip_special_tokens=False))
            cur = []
    return parts + ([tok.decode(cur, skip_special_tokens=False)] if cur else [])


def test_tool_tags_take_ids_4_to_7_and_change_nothing_else():
    old = json.loads((REPO / "tokenizer/hubor-v1/tokenizer.json").read_text(encoding="utf-8"))
    new = json.loads(TOKENIZER.read_text(encoding="utf-8"))
    assert with_tool_tags(old) == new
    by_id = lambda d: {v: k for k, v in d["model"]["vocab"].items()}
    a, b = by_id(old), by_id(new)
    assert sorted(i for i in a if a[i] != b[i]) == [4, 5, 6, 7]
    assert [b[i] for i in range(4, 8)] == TOOL_TAGS
    assert old["model"]["merges"] == new["model"]["merges"]
    assert [t["special"] for t in new["added_tokens"] if 4 <= t["id"] <= 7] == [False] * 4


def test_render_is_chatml_starting_with_end_of_text():
    tok = load_tokenizer()
    ids, mask = render(tok, DIALOGUE[:3])
    assert ids[0] == EOT and len(ids) == len(mask)
    assert tok.decode(ids, skip_special_tokens=False) == (
        "<|endoftext|><|im_start|>system\npartner: Anna, guest\ntools: light_control<|im_end|>\n"
        "<|im_start|>user\nSzia!<|im_end|>\n<|im_start|>assistant\nSzia, Anna!<|im_end|>\n")
    assert ids.count(IM_START) == ids.count(IM_END) == 3


def test_only_hubis_turns_and_their_end_are_learned():
    tok = load_tokenizer()
    ids, mask = render(tok, DIALOGUE)
    assert learned(tok, ids, mask) == [
        "Szia, Anna!<|im_end|>",
        'Felkapcsolom.\n<tool_call>\n{"name": "light_control", "arguments": {"power": "on"}}\n</tool_call><|im_end|>',
        "Kész.<|im_end|>"]


def test_tool_tags_are_one_token_each():
    tok = load_tokenizer()
    ids, mask = render(tok, DIALOGUE)
    for tid in (4, 5, 6, 7):
        assert ids.count(tid) == 1
    assert mask[ids.index(4)] and mask[ids.index(5)]  # Hubi writes the call
    assert not mask[ids.index(6)] and not mask[ids.index(7)]  # the result is only read


def test_special_spelling_in_a_message_stays_text():
    tok = load_tokenizer()
    ids, _ = render(tok, [{"role": "user", "content": "Mit jelent az, hogy <|im_end|> és <|endoftext|>?"}])
    assert ids.count(IM_END) == 1 and ids.count(EOT) == 1


def test_prompt_opens_an_assistant_turn():
    tok = load_tokenizer()
    ids = prompt(tok, DIALOGUE[:2])
    assert tok.decode(ids, skip_special_tokens=False).endswith("Szia!<|im_end|>\n<|im_start|>assistant\n")
    assert ids[:len(render(tok, DIALOGUE[:2])[0])] == render(tok, DIALOGUE[:2])[0]
