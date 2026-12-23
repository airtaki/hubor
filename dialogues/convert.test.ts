// Tests for convert.ts. Run from the repo root: node --test dialogues/

import assert from "node:assert/strict";
import { test } from "node:test";
import { FormatError, loadTools, parseFile, pickValid, toJson } from "./convert.ts";
import type { Dialogue } from "./convert.ts";

const TOOLS = loadTools(
  JSON.stringify([
    {
      type: "function",
      function: {
        name: "light_control",
        parameters: {
          type: "object",
          properties: {
            room: { type: "string" },
            power: { type: "string", enum: ["on", "off"] },
            brightness: { type: "integer", minimum: 1, maximum: 100 },
          },
          required: ["room"],
        },
      },
    },
    {
      type: "function",
      function: {
        name: "calculate",
        parameters: { type: "object", properties: { expression: { type: "string" } }, required: ["expression"] },
      },
    },
  ]),
);

const parse = (text: string, prefix = "") => parseFile(text, "test.md", prefix, TOOLS);
const one = (text: string) => {
  const ds = parse(text);
  assert.equal(ds.length, 1);
  return ds[0] as Dialogue;
};

test("plain dialogue: system message, roles, note dropped", () => {
  const d = one(`## 1. Chapter

### 1.1. Hello

A note about the dialogue.

[partner: Taki, developer]
[time: 2026-12-28 07:35, hétfő]

user: Szia!

hubi: Szia, Taki!
`);
  assert.equal(d.id, "1.1");
  assert.equal(d.title, "Hello");
  assert.deepEqual(d.tools, []);
  assert.deepEqual(d.messages, [
    { role: "system", content: "partner: Taki, developer\ntime: 2026-12-28 07:35, hétfő\ntools: light_control, calculate" },
    { role: "user", content: "Szia!" },
    { role: "assistant", content: "Szia, Taki!" },
  ]);
});

test("a turn may span several lines, code blocks included", () => {
  const d = one(`### 3.1. Code

user: Nézd meg ezt.

hubi: Itt a javítás:
\`\`\`ts
const a = 1;

user: ez a kódban van
\`\`\`
Így jó lesz.
`);
  assert.equal(d.messages.length, 3);
  assert.equal(
    d.messages[2]?.content,
    "Itt a javítás:\n```ts\nconst a = 1;\n\nuser: ez a kódban van\n```\nÍgy jó lesz.",
  );
});

test("text before calls is one assistant message; results are one user message", () => {
  const d = one(`### 1.2. Two calls

user: Kapcsold fel a konyhában és a nappaliban.

hubi: Rendben.
[tool] {"name": "light_control", "arguments": {"room": "konyha", "power": "on"}}
[tool] {"name": "light_control", "arguments": {"room": "nappali", "power": "on"}}
[result] {"room": "konyha", "ok": 2}
[result] {"room": "nappali", "ok": 3}

hubi: Mindkettő ég.
`, );
  assert.deepEqual(d.tools, ["light_control"]);
  assert.equal(
    d.messages[2]?.content,
    'Rendben.\n<tool_call>\n{"name": "light_control", "arguments": {"room": "konyha", "power": "on"}}\n</tool_call>\n' +
      '<tool_call>\n{"name": "light_control", "arguments": {"room": "nappali", "power": "on"}}\n</tool_call>',
  );
  assert.deepEqual(d.messages[3], {
    role: "user",
    content:
      '<tool_response>\n{"room": "konyha", "ok": 2}\n</tool_response>\n<tool_response>\n{"room": "nappali", "ok": 3}\n</tool_response>',
  });
  assert.deepEqual(d.messages[4], { role: "assistant", content: "Mindkettő ég." });
});

test("alternating calls and results become separate assistant and user messages", () => {
  const d = one(`### 5.1. Steps

user: Mennyi?

[tool] {"name": "calculate", "arguments": {"expression": "2^10"}}
[result] {"result": 1024}
[tool] {"name": "calculate", "arguments": {"expression": "1024 / 2"}}
[result] {"result": 512}

hubi: 512.
`);
  assert.deepEqual(
    d.messages.map((m) => m.role),
    ["system", "user", "assistant", "user", "assistant", "user", "assistant"],
  );
  assert.equal(d.messages[4]?.content, '<tool_call>\n{"name": "calculate", "arguments": {"expression": "1024 / 2"}}\n</tool_call>');
});

test("JSON is written in one form whatever the source spacing", () => {
  const d = one(`### 5.2. Spacing

user: Mennyi?

[tool] {"name":"calculate","arguments":{"expression":"1+1"}}
[result] {"result":2}

hubi: Kettő.
`);
  assert.match(d.messages[2]?.content ?? "", /\{"name": "calculate", "arguments": \{"expression": "1\+1"\}\}/);
  assert.equal(toJson({ a: [1, "b"], c: null }), '{"a": [1, "b"], "c": null}');
});

test("[tools] limits the list and the calls", () => {
  const d = one(`### 9.1. Limited

[tools: calculate]

user: Szia!

hubi: Szia!
`);
  assert.equal(d.messages[0]?.content, "tools: calculate");
  assert.throws(
    () =>
      parse(`### 9.2. Not allowed

[tools: calculate]

user: Kapcsold fel.

[tool] {"name": "light_control", "arguments": {"room": "konyha"}}
[result] {"ok": 1}

hubi: Kész.
`),
    /not in \[tools\]/,
  );
});

test("ids get the prefix; chapters and rules lines end a dialogue", () => {
  const ds = parse(
    `### 1.1. A

user: a

hubi: b

---

## Szabályok

- user: this is not a turn

### 1.2. B

user: c

hubi: d
`,
    "T",
  );
  assert.deepEqual(
    ds.map((d) => d.id),
    ["T1.1", "T1.2"],
  );
  assert.equal(ds[0]?.messages.length, 3);
});

const bad: [string, string, RegExp][] = [
  ["unknown tool", '[tool] {"name": "fly", "arguments": {}}\n[result] {"ok": 1}', /unknown tool: fly/],
  ["missing parameter", '[tool] {"name": "light_control", "arguments": {}}\n[result] {"ok": 1}', /missing room/],
  ["extra parameter", '[tool] {"name": "light_control", "arguments": {"room": "a", "x": 1}}\n[result] {"ok": 1}', /unknown parameter x/],
  ["enum", '[tool] {"name": "light_control", "arguments": {"room": "a", "power": "half"}}\n[result] {"ok": 1}', /not one of/],
  ["minimum", '[tool] {"name": "light_control", "arguments": {"room": "a", "brightness": 0}}\n[result] {"ok": 1}', /below 1/],
  ["type", '[tool] {"name": "light_control", "arguments": {"room": "a", "brightness": "50"}}\n[result] {"ok": 1}', /not integer/],
  ["missing result", '[tool] {"name": "light_control", "arguments": {"room": "a"}}', /before all results|call and no result/],
  ["result without call", '[result] {"ok": 1}', /result without a call/],
  ["result not JSON", '[tool] {"name": "light_control", "arguments": {"room": "a"}}\n[result] ok', /not a JSON/],
];
for (const [name, lines, pattern] of bad) {
  test(`error: ${name}`, () => {
    assert.throws(() => parse(`### 1.1. Bad\n\nuser: Kérlek.\n\n${lines}\n\nhubi: Kész.\n`), pattern);
  });
}

test("error: structure", () => {
  const cases: [string, RegExp][] = [
    ["user: a\n\nhubi: b\n\nuser: c\n", /does not end with Hubi/],
    ["user: a\n\nhubi: b\n\nhubi: c\n", /two hubi turns/],
    ["user: a\n\nuser: b\n\nhubi: c\n", /user turn where Hubi should speak/],
    ["[time: 2026-12-28 07:35, kedd]\n\nuser: a\n\nhubi: b\n", /that day is hétfő/],
    ["[partner: Taki]\n\nuser: a\n\nhubi: b\n", /bad \[partner/],
    ["user: a\n\n[partner: guest]\n\nhubi: b\n", /header line after the first turn/],
    ["[mood: happy]\n\nuser: a\n\nhubi: b\n", /unknown marker/],
    ["[partner: guest]\n\nstray\n\nuser: a\n\nhubi: b\n", /stray line/],
  ];
  for (const [body, pattern] of cases) {
    assert.throws(() => parse(`### 1.1. Bad\n\n${body}`), (e: unknown) => e instanceof FormatError && pattern.test(e.message));
  }
});

test("errors name the file, the dialogue and the line", () => {
  assert.throws(
    () => parse(`### 1.1. Bad\n\nuser: a\n\n[tool] {"name": "fly", "arguments": {}}\n`),
    /^Error: test\.md: line 5: unknown tool: fly$|test\.md: line 5: unknown tool: fly/,
  );
});

test("the held-out set is fixed and split by tool use", () => {
  const mk = (id: string, tools: string[]): Dialogue => ({ id, title: id, source: "x", tools, messages: [] });
  const ds = [...Array.from({ length: 10 }, (_, i) => mk(`${i + 1}.1`, [])), ...Array.from({ length: 5 }, (_, i) => mk(`T${i + 1}.1`, ["calculate"]))];
  const a = pickValid(ds, 2, 3);
  assert.deepEqual(a, pickValid([...ds].reverse(), 2, 3));
  assert.equal(a.filter((id) => id.startsWith("T")).length, 2);
  assert.equal(a.length, 5);
});
