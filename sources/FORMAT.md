# Dialogue source format

How the hand-written dialogues in `dialogues.md`, `tool-dialogues.md` and `dialogues-inbox.md` are written,
and what the model sees when they become training data. The dialogues are Hungarian; the markers, keys and
machine values are English. Decided 2026-12-21 (PLAN.md, phase 6).

## The principle

- **English:** markers, tool names, JSON keys, and machine values with a fixed set of options (`on`,
  `off`, `warm`, `developer`, `today`).
- **Hungarian:** everything Hubi or the person says, and every value Hubi reads in order to say it in
  Hungarian: room and place names, search terms, memories, weekdays, weather descriptions, error messages.

## A dialogue

```
### 1.1. Title

An optional note on what the dialogue shows.

[partner: Taki, developer]
[time: 2026-12-28 07:35, hétfő]
[memories: Budapesten él.]

user: Nagyon sötét van a nappaliban.

[tool] {"name": "light_control", "arguments": {"room": "nappali", "power": "on", "brightness": 50}}
[result] {"room": "nappali", "bulbs": 2, "ok": 2, "power": "on", "brightness": 50}

hubi: Felkapcsoltam, 50%-on van.
```

### Header lines

Given by the agent at the start of the conversation, not said by anyone. All are optional.

| Line | Value | When |
|---|---|---|
| `[partner: …]` | `Taki, developer`, `Anna, guest`, `guest` (name unknown) or `developer` | when it matters who Hubi talks to |
| `[time: …]` | `YYYY-MM-DD HH:MM, weekday` in Hungarian | when the dialogue depends on the time or date |
| `[memories: …]` | Hungarian sentences | facts that are always needed: how to address the person, formal address |
| `[tools: …]` | tool names, comma-separated | only when not all tools in `tools.json` are available |

### Turns

- `user:` and `hubi:` lines, one turn each, separated by a blank line. A turn may run over several lines
  (a letter, a list, a code block): it lasts until the next `user:`, `hubi:`, `[tool]` or `[result]` line
  or the next heading.
- `[tool] {"name": "…", "arguments": {…}}`: a tool call made by Hubi, one line, final JSON. It must match
  `tools.json`. Several `[tool]` lines in a row are several calls in one turn. A `hubi:` line directly
  before them is said in the same turn, before the calls ("Megnézem.").
- `[result] …`: the tool's answer, one per call, in the same order, as one line of JSON. Always written
  out: Hubi takes values from it and never invents them. Errors are `{"error": "…"}`.
- Results are short, because the model sees 1,024 tokens at a time: 2–3 search results, a few sentences
  of a web page.

### Values in tool calls

- **Base form.** Values are in their base form even when the person inflects them: "a nappaliban" →
  `"nappali"`, "Kőbányán" → `"Budapest, Kőbánya"`.
- **Variants keep the values.** When the augmentation model rewrites a user line, the words a call's
  values come from must stay ("nappaliban" must not become "hálóban"). The filter checks that every
  value of a call still matches the user's line, and drops the variant if not.

## What the model sees

ChatML with Qwen/Hermes-style tool calls. The header lines become the system message, with the same
keys; the tool list is always present (all tools unless `[tools: …]` says otherwise). Tool results go in a
`user` turn, as in Qwen's template.
Every message is `<|im_start|>`, the role, a newline, the content and `<|im_end|>`, then a newline; the
whole dialogue starts with `<|endoftext|>`, as every pretraining document did (`model/hubor_model/chat.py`).

```
<|im_start|>system
partner: Taki, developer
time: 2026-12-28 07:35, hétfő
memories: Budapesten él.
tools: light_control, light_status, light_scenes, calendar_list, weather, web_search, fetch_page, calculate, memory_search, memory_save, memory_delete, ask_larger_model<|im_end|>
<|im_start|>user
Nagyon sötét van a nappaliban.<|im_end|>
<|im_start|>assistant
<tool_call>
{"name": "light_control", "arguments": {"room": "nappali", "power": "on", "brightness": 50}}
</tool_call><|im_end|>
<|im_start|>user
<tool_response>
{"room": "nappali", "bulbs": 2, "ok": 2, "power": "on", "brightness": 50}
</tool_response><|im_end|>
<|im_start|>assistant
Felkapcsoltam, 50%-on van.<|im_end|>
```

- `<tool_call>`, `</tool_call>`, `<tool_response>` and `</tool_response>` take four of the tokenizer's
  reserved tokens (ids 4 to 7, tokenizer `hubor-v1.1`), not marked as special, so that they appear in the
  decoded output and Ollama can find them.
- Only the tool names are in the system message. The full definitions would take 1,100 tokens of the
  1,024 the model sees; Hubi learns the parameters, and when to call which tool, from the dialogues. So
  every tool needs varied examples, counter-examples where no tool is needed, and pairs that tell similar
  tools apart (`memory_search` and `web_search`).
- Training loss is on Hubi's turns only, tool calls included; the system message, user turns and tool
  results are masked.

## Memory

The facts that are always needed are in `[memories: …]`. Everything else goes through `memory_search`,
`memory_save` and `memory_delete`. The agent limits every memory tool to the current partner's memories,
so one person's memories never reach another, whatever the model does.
