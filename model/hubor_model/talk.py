"""Talk with a fine-tuned Hubi, or replay the held-out dialogues with it.

    uv run python -I -m hubor_model.talk chat --weights <snapshot> --partner "Taki, developer"
    uv run python -I -m hubor_model.talk replay --weights <snapshot> --data ~/data/hubor/work/sft/<run>

`--weights` is a folder `finetune.py` wrote (`epoch-<n>`). Until Hubi's agent exists, you play it:

- **chat:** the system message is built from `--partner`, `--memories`, the time (now, unless `--time`
  gives one) and the tool names of `sources/tools.json`. You type a line, Hubi answers and stops at
  `<|im_end|>`. When it calls a tool, the call is printed with what is wrong with it, if anything, and
  you type the result as JSON (an empty line sends `{"error": "nincs eredmény"}`); Hubi goes on from
  there. An empty line or Ctrl-D at your turn ends the chat; `--save` keeps the dialogue as JSON.
- **replay:** for every held-out dialogue, Hubi writes each of its turns again from the real dialogue
  before it. The original and the new turn are written side by side to a Markdown file for reading, and
  a JSON file counts the tool calls: whether the JSON is valid, whether the tool and its arguments are
  allowed, whether it is the tool of the original, and calls made where the original made none.

When the dialogue is longer than the context, the oldest turns after the system message are left out.
There is no key/value cache: every new token runs the whole text again.
"""

from __future__ import annotations

import argparse
import datetime
import json
import re
import sys
from collections.abc import Callable
from pathlib import Path

import mlx.core as mx
from tokenizers import Tokenizer

from .chat import EOT, IM_END, UNUSED, load_tokenizer, prompt
from .generate import load_model, sample_next, text_pieces

REPO = Path(__file__).resolve().parents[2]
TOOLS = REPO / "sources/tools.json"
WEEKDAYS = ["hétfő", "kedd", "szerda", "csütörtök", "péntek", "szombat", "vasárnap"]
CALL = re.compile(r"<tool_call>\n?(.*?)\n?</tool_call>", re.S)
NO_RESULT = {"error": "nincs eredmény"}
TYPES = {"string": str, "integer": int, "number": (int, float), "boolean": bool, "array": list, "object": dict}


# ---------------------------------------------------------------- tool calls
def load_tools(path: Path = TOOLS) -> dict[str, dict]:
    """Tool name to its parameter schema."""
    return {t["function"]["name"]: t["function"]["parameters"] for t in json.loads(path.read_text(encoding="utf-8"))}


def problems(call: object, tools: dict[str, dict]) -> list[str]:
    """What is wrong with a parsed call: an unknown tool, a missing, unknown or ill-typed argument."""
    if not isinstance(call, dict) or set(call) != {"name", "arguments"} or not isinstance(call["arguments"], dict):
        return ['not {"name": ..., "arguments": {...}}']
    if call["name"] not in tools:
        return [f"unknown tool {call['name']!r}"]
    schema, args, out = tools[call["name"]], call["arguments"], []
    props = schema.get("properties", {})
    out += [f"missing {k!r}" for k in schema.get("required", []) if k not in args]
    for k, v in args.items():
        spec = props.get(k)
        if spec is None:
            out.append(f"unknown argument {k!r}")
            continue
        want = TYPES.get(spec.get("type"), object)
        if not isinstance(v, want) or (isinstance(v, bool) and spec.get("type") in ("integer", "number")):
            out.append(f"{k!r} should be {spec.get('type')}")
        elif "enum" in spec and v not in spec["enum"]:
            out.append(f"{k!r} is not one of {spec['enum']}")
        elif isinstance(v, (int, float)) and not isinstance(v, bool) and (
                v < spec.get("minimum", v) or v > spec.get("maximum", v)):
            out.append(f"{k!r} is out of range")
    return out


def calls_in(text: str, tools: dict[str, dict]) -> list[dict]:
    """The tool calls of a turn: the raw text, the parsed call (or None) and its problems."""
    found = []
    for m in CALL.finditer(text):
        try:
            call = json.loads(m.group(1))
        except json.JSONDecodeError:
            found.append({"raw": m.group(1), "call": None, "problems": ["not valid JSON"]})
            continue
        found.append({"raw": m.group(1), "call": call, "problems": problems(call, tools)})
    if text.count("<tool_call>") != len(found):
        found.append({"raw": text[text.rfind("<tool_call>"):], "call": None, "problems": ["unclosed <tool_call>"]})
    return found


def result_block(value: object) -> str:
    return "<tool_response>\n" + json.dumps(value, ensure_ascii=False, separators=(", ", ": ")) + "\n</tool_response>"


# ---------------------------------------------------------------- generation
def fit(tok: Tokenizer, messages: list[dict], room: int) -> list[int]:
    """The prompt for the next assistant turn, leaving out the oldest turns until it fits in `room`."""
    kept = list(messages)
    ids = prompt(tok, kept)
    while len(ids) > room and len(kept) > 2:
        del kept[1]  # the system message stays
        ids = prompt(tok, kept)
    return ids[-room:]


def reply(model: Callable[[mx.array], mx.array], tok: Tokenizer, messages: list[dict], max_tokens: int,
          temperature: float, top_p: float, context: int, show: Callable[[str], None] | None = None) -> tuple[str, bool]:
    """Hubi's next turn, and whether it ended with `<|im_end|>` (not cut off by `max_tokens`)."""
    ids = fit(tok, messages, max(context // 2, context - max_tokens))  # room for the answer
    new: list[int] = []

    def tokens():
        for _ in range(max_tokens):
            nxt = sample_next(model(mx.array([(ids + new)[-context:]]))[0, -1], temperature, top_p, UNUSED)
            if nxt in (IM_END, EOT):
                return
            new.append(nxt)
            yield nxt

    for piece in text_pieces(tok, tokens()):
        if show:
            show(piece)
    ended = len(new) < max_tokens
    return tok.decode(new, skip_special_tokens=False), ended


def hungarian_time(now: datetime.datetime) -> str:
    return f"{now:%Y-%m-%d %H:%M}, {WEEKDAYS[now.weekday()]}"


def system_message(partner: str, tools: list[str], time: str | None = None, memories: str | None = None) -> dict:
    lines = [f"partner: {partner}"]
    if time:
        lines.append(f"time: {time}")
    if memories:
        lines.append(f"memories: {memories}")
    lines.append(f"tools: {', '.join(tools)}")
    return {"role": "system", "content": "\n".join(lines)}


# ---------------------------------------------------------------- chat
def chat(args: argparse.Namespace, read: Callable[[str], str | None] = None,
         write: Callable[[str], None] = None, model=None, tok: Tokenizer | None = None) -> list[dict]:
    """The chat loop. `read` and `write` are input and output (the terminal by default)."""
    def stdin_read(label: str) -> str | None:
        try:
            return input(label)
        except EOFError:
            return None

    read = read or stdin_read
    write = write or (lambda s: print(s, end="", flush=True))
    model = model or load_model(args.weights)
    tok = tok or load_tokenizer(args.weights / "tokenizer.json")
    tools = load_tools(args.tools)
    context = model.args.max_position_embeddings
    time = args.time or hungarian_time(datetime.datetime.now())
    messages = [system_message(args.partner, list(tools), time, args.memories)]
    write(messages[0]["content"] + "\n\n")
    while True:
        line = read("user: ")
        if not line or not line.strip():
            break
        messages.append({"role": "user", "content": line.strip()})
        for _ in range(args.rounds):
            write("hubi: ")
            text, ended = reply(model, tok, messages, args.tokens, args.temperature, args.top_p, context, write)
            write("\n" if ended else " [cut off]\n")
            messages.append({"role": "assistant", "content": text})
            found = calls_in(text, tools)
            if not found:
                break
            results = []
            for c in found:
                write(f"[tool] {'ok' if not c['problems'] else '; '.join(c['problems'])}\n")
                while True:
                    answer = read("[result] ")
                    if not answer or not answer.strip():
                        results.append(NO_RESULT)
                        break
                    try:
                        results.append(json.loads(answer))
                        break
                    except json.JSONDecodeError:
                        write("not JSON, type it again\n")
            messages.append({"role": "user", "content": "\n".join(result_block(r) for r in results)})
        write("\n")
    if args.save:
        args.save.write_text(json.dumps({"weights": str(args.weights), "messages": messages}, ensure_ascii=False,
                                        indent=2) + "\n", encoding="utf-8")
    return messages


# ---------------------------------------------------------------- replay
def first_tool(text: str) -> str | None:
    m = CALL.search(text)
    try:
        return json.loads(m.group(1)).get("name") if m else None
    except (json.JSONDecodeError, AttributeError):
        return None


def replay(args: argparse.Namespace, model=None, tok: Tokenizer | None = None) -> dict:
    if args.seed is not None:
        mx.random.seed(args.seed)
    model = model or load_model(args.weights)
    tok = tok or load_tokenizer(args.weights / "tokenizer.json")
    tools = load_tools(args.tools)
    context = model.args.max_position_embeddings
    dialogues = [json.loads(line) for line in (args.data / f"{args.split}.jsonl").read_text(encoding="utf-8").splitlines()
                 if line.strip()]
    counts = {"dialogues": len(dialogues), "turns": 0, "cut_off": 0, "expected_calls": 0, "calls_made": 0,
              "valid_json": 0, "allowed": 0, "same_tool": 0, "calls_not_expected": 0}
    md = [f"# Replay of `{args.split}` with `{args.weights}`", "",
          f"Temperature {args.temperature}, top-p {args.top_p}, seed {args.seed}, at most {args.tokens} tokens a turn.", ""]
    turns = []
    for d in dialogues:
        msgs = d["messages"]
        md += [f"## {d['id']} {d['title']}", "", "```", msgs[0]["content"], "```", ""]
        for i, m in enumerate(msgs[1:], start=1):
            if m["role"] == "user":
                md += [f"**user:** {m['content']}", ""]
                continue
            text, ended = reply(model, tok, msgs[:i], args.tokens, args.temperature, args.top_p, context)
            want, got = calls_in(m["content"], tools), calls_in(text, tools)
            counts["turns"] += 1
            counts["cut_off"] += not ended
            counts["expected_calls"] += len(want)
            counts["calls_made"] += len(got)
            counts["valid_json"] += sum(c["call"] is not None for c in got)
            counts["allowed"] += sum(not c["problems"] for c in got)
            counts["calls_not_expected"] += len(got) if not want else 0
            same = bool(want and got and first_tool(text) == first_tool(m["content"]))
            counts["same_tool"] += same
            turns.append({"id": d["id"], "turn": i, "original": m["content"], "generated": text, "ended": ended,
                          "calls": [{"raw": c["raw"], "problems": c["problems"]} for c in got], "same_tool": same})
            md += [f"**hubi (original):** {m['content']}", "", f"**hubi (generated):** {text}"
                   + ("" if ended else " *[cut off]*"), ""]
            md += [f"- call: {'ok' if not c['problems'] else '; '.join(c['problems'])}" for c in got] + ([""] if got else [])
    out = args.out or args.weights / f"replay-{args.split}"
    out.with_suffix(".md").write_text("\n".join(md) + "\n", encoding="utf-8")
    out.with_suffix(".json").write_text(json.dumps({"settings": {k: str(v) if isinstance(v, Path) else v
                                                                 for k, v in vars(args).items() if k != "func"},
                                                    "counts": counts, "turns": turns}, ensure_ascii=False, indent=2)
                                        + "\n", encoding="utf-8")
    print(json.dumps(counts, indent=2))
    print(f"written to {out.with_suffix('.md')}")
    return counts


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(required=True)
    for name, func in (("chat", chat), ("replay", replay)):
        p = sub.add_parser(name)
        p.add_argument("--weights", type=Path, required=True, help="a snapshot folder of finetune.py")
        p.add_argument("--tools", type=Path, default=TOOLS)
        p.add_argument("--tokens", type=int, default=256, help="at most this many tokens a turn")
        p.add_argument("--temperature", type=float, default=0.7)
        p.add_argument("--top-p", type=float, default=0.9)
        p.set_defaults(func=func)
        if name == "chat":
            p.add_argument("--partner", default="Taki, developer")
            p.add_argument("--memories")
            p.add_argument("--time", help='e.g. "2026-12-24 18:00, csütörtök"; default: now')
            p.add_argument("--rounds", type=int, default=4, help="at most this many tool rounds a turn")
            p.add_argument("--seed", type=int)
            p.add_argument("--save", type=Path, help="write the dialogue here as JSON")
        else:
            p.add_argument("--data", type=Path, required=True, help="a folder of dialogues/convert.ts")
            p.add_argument("--split", default="valid", choices=["valid", "train"])
            p.add_argument("--seed", type=int, default=0)
            p.add_argument("--out", type=Path, help="file name without suffix; default: replay-<split> in --weights")
    args = ap.parse_args()
    if args.func is chat and args.seed is not None:
        mx.random.seed(args.seed)
    args.func(args)


if __name__ == "__main__":
    main()
