/**
 * Converts the hand-written dialogues into chat-format JSONL for fine-tuning.
 *
 * Reads sources/dialogues.md and sources/tool-dialogues.md, checks every dialogue against the marker
 * format (sources/FORMAT.md) and every tool call against sources/tools.json, and writes one JSON object
 * per dialogue: {id, title, source, tools, messages}. The messages follow FORMAT.md, "What the model
 * sees": the header lines become the system message, Hubi's text and tool calls an assistant message,
 * and tool results a user message wrapped in <tool_response>. The ChatML rendering and the token count
 * are done on the Python side, where the tokenizer is.
 *
 * A fixed set of dialogues is held out for validation: the first ones by the SHA-256 of their id, a
 * given number with tool calls and a given number without. Any error stops the run, and nothing is
 * written.
 *
 * From the repo root:
 *
 *   node dialogues/convert.ts                 # writes to ~/data/hubor/work/sft/<date-time>
 *   node dialogues/convert.ts --out <folder>
 *   node dialogues/convert.ts --check         # checks and counts only, writes nothing
 */

import { createHash } from "node:crypto";
import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { homedir } from "node:os";
import { join } from "node:path";
import { parseArgs } from "node:util";

const HERE = import.meta.dirname;
const REPO = join(HERE, "..");
const SOURCES = [
  { file: join(REPO, "sources", "dialogues.md"), name: "dialogues.md", prefix: "" },
  { file: join(REPO, "sources", "tool-dialogues.md"), name: "tool-dialogues.md", prefix: "T" },
];
const TOOLS_FILE = join(REPO, "sources", "tools.json");
const DEFAULT_OUT_ROOT = join(homedir(), "data", "hubor", "work", "sft");

export const TOOL_CALL_OPEN = "<tool_call>";
export const TOOL_CALL_CLOSE = "</tool_call>";
export const TOOL_RESPONSE_OPEN = "<tool_response>";
export const TOOL_RESPONSE_CLOSE = "</tool_response>";

const WEEKDAYS = ["vasárnap", "hétfő", "kedd", "szerda", "csütörtök", "péntek", "szombat"];
const HEADER_KEYS = ["partner", "time", "memories", "tools"] as const;
type HeaderKey = (typeof HEADER_KEYS)[number];

// --- types ------------------------------------------------------------------------------------------

export type Role = "system" | "user" | "assistant";

export interface Message {
  role: Role;
  content: string;
}

export interface Dialogue {
  id: string;
  title: string;
  source: string;
  /** Names of the tools called, in order of first use. */
  tools: string[];
  messages: Message[];
}

interface JsonSchema {
  type?: string;
  enum?: unknown[];
  minimum?: number;
  maximum?: number;
  properties?: Record<string, JsonSchema>;
  required?: string[];
  items?: JsonSchema;
}

export interface Tool {
  name: string;
  parameters: JsonSchema;
}

interface ToolCall {
  name: string;
  arguments: Record<string, unknown>;
}

type Item =
  | { kind: "user" | "hubi"; text: string; line: number }
  | { kind: "tool"; call: ToolCall; line: number }
  | { kind: "result"; value: unknown; line: number };

export class FormatError extends Error {}

// --- JSON -------------------------------------------------------------------------------------------

/** One-line JSON with ", " and ": " separators, the form the dialogues use. */
export function toJson(value: unknown): string {
  if (Array.isArray(value)) return "[" + value.map(toJson).join(", ") + "]";
  if (value !== null && typeof value === "object") {
    const parts = Object.entries(value).map(([k, v]) => JSON.stringify(k) + ": " + toJson(v));
    return "{" + parts.join(", ") + "}";
  }
  return JSON.stringify(value);
}

function typeOk(value: unknown, type: string): boolean {
  switch (type) {
    case "string":
      return typeof value === "string";
    case "integer":
      return Number.isInteger(value);
    case "number":
      return typeof value === "number";
    case "boolean":
      return typeof value === "boolean";
    case "array":
      return Array.isArray(value);
    case "object":
      return value !== null && typeof value === "object" && !Array.isArray(value);
    default:
      throw new FormatError(`unsupported schema type: ${type}`);
  }
}

/** Returns the problems with a value against a (small subset of) JSON Schema. */
export function schemaProblems(value: unknown, schema: JsonSchema, path: string): string[] {
  const problems: string[] = [];
  if (schema.type && !typeOk(value, schema.type)) return [`${path}: not ${schema.type}`];
  if (schema.enum && !schema.enum.includes(value)) problems.push(`${path}: ${toJson(value)} is not one of ${toJson(schema.enum)}`);
  if (typeof value === "number") {
    if (schema.minimum !== undefined && value < schema.minimum) problems.push(`${path}: below ${schema.minimum}`);
    if (schema.maximum !== undefined && value > schema.maximum) problems.push(`${path}: above ${schema.maximum}`);
  }
  if (schema.type === "object" && value !== null && typeof value === "object") {
    const obj = value as Record<string, unknown>;
    const props = schema.properties ?? {};
    for (const key of schema.required ?? []) if (!(key in obj)) problems.push(`${path}: missing ${key}`);
    for (const [key, v] of Object.entries(obj)) {
      const sub = props[key];
      if (!sub) problems.push(`${path}: unknown parameter ${key}`);
      else problems.push(...schemaProblems(v, sub, `${path}.${key}`));
    }
  }
  if (schema.type === "array" && Array.isArray(value) && schema.items) {
    value.forEach((v, i) => problems.push(...schemaProblems(v, schema.items as JsonSchema, `${path}[${i}]`)));
  }
  return problems;
}

export function loadTools(text: string): Tool[] {
  const raw = JSON.parse(text) as { function: Tool }[];
  return raw.map((t) => ({ name: t.function.name, parameters: t.function.parameters }));
}

// --- parsing ----------------------------------------------------------------------------------------

function checkHeader(key: HeaderKey, value: string, tools: Tool[]): void {
  if (!value) throw new FormatError(`empty [${key}]`);
  if (key === "partner" && !/^(?:[^,]+, )?(?:developer|guest)$/.test(value)) {
    throw new FormatError(`bad [partner: ${value}]`);
  }
  if (key === "time") {
    const m = /^(\d{4})-(\d{2})-(\d{2}) (\d{2}):(\d{2}), (\S+)$/.exec(value);
    if (!m) throw new FormatError(`bad [time: ${value}]`);
    const date = new Date(Date.UTC(Number(m[1]), Number(m[2]) - 1, Number(m[3])));
    if (date.getUTCMonth() !== Number(m[2]) - 1 || Number(m[4]) > 23 || Number(m[5]) > 59) {
      throw new FormatError(`bad [time: ${value}]`);
    }
    const weekday = WEEKDAYS[date.getUTCDay()];
    if (m[6] !== weekday) throw new FormatError(`[time: ${value}]: that day is ${weekday}`);
  }
  if (key === "tools") {
    for (const name of value.split(", ")) {
      if (!tools.some((t) => t.name === name)) throw new FormatError(`[tools]: unknown tool ${name}`);
    }
  }
}

function parseCall(json: string, tools: Tool[]): ToolCall {
  let value: unknown;
  try {
    value = JSON.parse(json);
  } catch {
    throw new FormatError(`[tool] is not JSON: ${json}`);
  }
  const call = value as ToolCall;
  const keys = value !== null && typeof value === "object" ? Object.keys(value) : [];
  if (keys.join(",") !== "name,arguments" || typeof call.name !== "string") {
    throw new FormatError(`[tool] needs exactly "name" and "arguments": ${json}`);
  }
  const tool = tools.find((t) => t.name === call.name);
  if (!tool) throw new FormatError(`unknown tool: ${call.name}`);
  const problems = schemaProblems(call.arguments, tool.parameters, call.name);
  if (problems.length) throw new FormatError(problems.join("; "));
  return call;
}

function parseResult(json: string): unknown {
  try {
    const value: unknown = JSON.parse(json);
    if (value === null || typeof value !== "object") throw new Error();
    return value;
  } catch {
    throw new FormatError(`[result] is not a JSON object or array: ${json}`);
  }
}

interface Raw {
  id: string;
  title: string;
  headers: Partial<Record<HeaderKey, string>>;
  items: Item[];
}

/**
 * Splits a dialogue file into dialogues. Only "### n.n. Title" headings start one; a "## " heading or a
 * "---" line ends it. Text between the heading and the first marker is a note and is dropped. A turn
 * runs until the next marker line or heading, so it may span several lines; inside a ``` fence every
 * line belongs to the turn.
 */
function split(text: string, prefix: string, tools: Tool[]): Raw[] {
  const out: Raw[] = [];
  let cur: Raw | null = null;
  let turn: { kind: "user" | "hubi"; lines: string[]; line: number } | null = null;
  let fence = false;

  const closeTurn = () => {
    if (!cur || !turn) return;
    const text = turn.lines.join("\n").trim();
    if (!text) throw new FormatError(`empty ${turn.kind} turn`);
    cur.items.push({ kind: turn.kind, text, line: turn.line });
    turn = null;
  };

  const lines = text.split("\n");
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i] as string;
    const n = i + 1;
    try {
      if (fence) {
        if (!turn) throw new FormatError("code block outside a turn");
        turn.lines.push(line);
        if (line.trimStart().startsWith("```")) fence = false;
        continue;
      }
      const heading = /^### (\d+\.\d+)\. (.+)$/.exec(line);
      if (heading || line.startsWith("## ") || line.trim() === "---") {
        closeTurn();
        cur = null;
        if (heading) {
          cur = { id: prefix + heading[1], title: (heading[2] as string).trim(), headers: {}, items: [] };
          out.push(cur);
        }
        continue;
      }
      if (!cur) continue;
      const header = /^\[(partner|time|memories|tools): (.*)\]$/.exec(line);
      const marker = /^(user|hubi): ?(.*)$/.exec(line);
      if (header) {
        closeTurn();
        if (cur.items.length) throw new FormatError("header line after the first turn");
        const key = header[1] as HeaderKey;
        if (cur.headers[key] !== undefined) throw new FormatError(`second [${key}]`);
        const value = (header[2] as string).trim();
        checkHeader(key, value, tools);
        cur.headers[key] = value;
      } else if (marker) {
        closeTurn();
        turn = { kind: marker[1] === "user" ? "user" : "hubi", lines: [marker[2] as string], line: n };
        if ((marker[2] as string).trimStart().startsWith("```")) fence = true;
      } else if (line.startsWith("[tool] ")) {
        closeTurn();
        cur.items.push({ kind: "tool", call: parseCall(line.slice(7).trim(), tools), line: n });
      } else if (line.startsWith("[result] ")) {
        closeTurn();
        cur.items.push({ kind: "result", value: parseResult(line.slice(9).trim()), line: n });
      } else if (/^\[[a-z]+[:\]]/.test(line)) {
        throw new FormatError(`unknown marker: ${line}`);
      } else if (turn) {
        turn.lines.push(line);
        if (line.trimStart().startsWith("```")) fence = true;
      } else if (line.trim() && (cur.items.length || Object.keys(cur.headers).length)) {
        throw new FormatError(`stray line: ${line}`);
      }
      // otherwise: a blank line, or a note before the first marker
    } catch (e) {
      if (e instanceof FormatError) throw new FormatError(`line ${n}: ${e.message}`);
      throw e;
    }
  }
  closeTurn();
  if (fence) throw new FormatError("unclosed code block at the end of the file");
  return out;
}

function systemMessage(headers: Raw["headers"], tools: Tool[]): string {
  const lines: string[] = [];
  for (const key of ["partner", "time", "memories"] as const) {
    if (headers[key] !== undefined) lines.push(`${key}: ${headers[key]}`);
  }
  lines.push(`tools: ${headers.tools ?? tools.map((t) => t.name).join(", ")}`);
  return lines.join("\n");
}

function callBlock(call: ToolCall): string {
  return `${TOOL_CALL_OPEN}\n${toJson(call)}\n${TOOL_CALL_CLOSE}`;
}

function resultBlock(value: unknown): string {
  return `${TOOL_RESPONSE_OPEN}\n${toJson(value)}\n${TOOL_RESPONSE_CLOSE}`;
}

/**
 * Turns the items of a dialogue into chat messages. Hubi's text and the calls that follow it are one
 * assistant message; the results of those calls are one user message. Calls and results may alternate.
 */
function toMessages(raw: Raw, tools: Tool[]): { messages: Message[]; used: string[] } {
  const messages: Message[] = [{ role: "system", content: systemMessage(raw.headers, tools) }];
  const allowed = raw.headers.tools?.split(", ");
  const used: string[] = [];
  let assistant: { text: string; calls: ToolCall[] } | null = null;
  let results: unknown[] = [];

  const last = () => messages[messages.length - 1] as Message;
  const flushAssistant = () => {
    if (!assistant) return;
    const parts = [assistant.text, ...assistant.calls.map(callBlock)].filter((p) => p);
    messages.push({ role: "assistant", content: parts.join("\n") });
  };

  for (const item of raw.items) {
    const where = `line ${item.line}`;
    if (item.kind === "tool") {
      if (results.length) throw new FormatError(`${where}: a call between results`);
      if (allowed && !allowed.includes(item.call.name)) {
        throw new FormatError(`${where}: ${item.call.name} is not in [tools]`);
      }
      assistant ??= { text: "", calls: [] };
      assistant.calls.push(item.call);
      if (!used.includes(item.call.name)) used.push(item.call.name);
      continue;
    }
    if (item.kind === "result") {
      const pending = assistant?.calls.length ?? 0;
      if (results.length >= pending) throw new FormatError(`${where}: a result without a call`);
      results.push(item.value);
      if (results.length === pending) {
        flushAssistant();
        messages.push({ role: "user", content: results.map(resultBlock).join("\n") });
        assistant = null;
        results = [];
      }
      continue;
    }
    if (results.length || assistant?.calls.length) throw new FormatError(`${where}: a turn before all results came`);
    if (item.kind === "hubi") {
      if (assistant) throw new FormatError(`${where}: two hubi turns in a row`);
      assistant = { text: item.text, calls: [] };
    } else {
      flushAssistant();
      assistant = null;
      if (last().role === "user") throw new FormatError(`${where}: a user turn where Hubi should speak`);
      messages.push({ role: "user", content: item.text });
    }
  }
  if (assistant?.calls.length) throw new FormatError("the dialogue ends with a call and no result");
  flushAssistant();
  if (last().role !== "assistant") throw new FormatError("the dialogue does not end with Hubi");
  if (messages.length < 3) throw new FormatError("no turns");
  return { messages, used };
}

/** Parses one dialogue file. Errors name the file, the dialogue and the line. */
export function parseFile(text: string, name: string, prefix: string, tools: Tool[]): Dialogue[] {
  let raws: Raw[];
  try {
    raws = split(text, prefix, tools);
  } catch (e) {
    if (e instanceof FormatError) throw new FormatError(`${name}: ${e.message}`);
    throw e;
  }
  return raws.map((raw) => {
    try {
      const { messages, used } = toMessages(raw, tools);
      return { id: raw.id, title: raw.title, source: name, tools: used, messages };
    } catch (e) {
      if (e instanceof FormatError) throw new FormatError(`${name}, ${raw.id} ${raw.title}: ${e.message}`);
      throw e;
    }
  });
}

/** The held-out ids: the first ones by SHA-256 of the id, separately with and without tool calls. */
export function pickValid(dialogues: Dialogue[], withTools: number, withoutTools: number): string[] {
  const hash = (id: string) => createHash("sha256").update(id).digest("hex");
  const ranked = [...dialogues].sort((a, b) => (hash(a.id) < hash(b.id) ? -1 : 1));
  const tool = ranked.filter((d) => d.tools.length).slice(0, withTools);
  const other = ranked.filter((d) => !d.tools.length).slice(0, withoutTools);
  if (tool.length < withTools || other.length < withoutTools) throw new FormatError("not enough dialogues to hold out");
  return [...tool, ...other].map((d) => d.id);
}

// --- main -------------------------------------------------------------------------------------------

function stamp(): string {
  const d = new Date();
  const p = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}-${p(d.getHours())}${p(d.getMinutes())}${p(d.getSeconds())}`;
}

function sha256(text: string): string {
  return createHash("sha256").update(text).digest("hex");
}

function main(): void {
  const { values } = parseArgs({
    options: {
      out: { type: "string" },
      check: { type: "boolean", default: false },
      "valid-tools": { type: "string", default: "4" },
      "valid-other": { type: "string", default: "8" },
    },
  });
  const toolsText = readFileSync(TOOLS_FILE, "utf8");
  const tools = loadTools(toolsText);
  const texts = SOURCES.map((s) => ({ ...s, text: readFileSync(s.file, "utf8") }));

  let dialogues: Dialogue[];
  try {
    dialogues = texts.flatMap((s) => parseFile(s.text, s.name, s.prefix, tools));
  } catch (e) {
    if (e instanceof FormatError) {
      console.error(`error: ${e.message}`);
      process.exit(1);
    }
    throw e;
  }
  const ids = dialogues.map((d) => d.id);
  const twice = ids.filter((id, i) => ids.indexOf(id) !== i);
  if (twice.length) {
    console.error(`error: duplicate ids: ${twice.join(", ")}`);
    process.exit(1);
  }

  const valid = pickValid(dialogues, Number(values["valid-tools"]), Number(values["valid-other"]));
  const train = dialogues.filter((d) => !valid.includes(d.id));
  const held = dialogues.filter((d) => valid.includes(d.id));
  const calls: Record<string, number> = {};
  for (const d of dialogues) {
    for (const m of d.messages) {
      if (m.role !== "assistant") continue;
      for (const match of m.content.matchAll(/<tool_call>\n(\{.*\})\n<\/tool_call>/g)) {
        const name = (JSON.parse(match[1] as string) as ToolCall).name;
        calls[name] = (calls[name] ?? 0) + 1;
      }
    }
  }
  const counts = {
    dialogues: dialogues.length,
    by_source: Object.fromEntries(SOURCES.map((s) => [s.name, dialogues.filter((d) => d.source === s.name).length])),
    with_tools: dialogues.filter((d) => d.tools.length).length,
    train: train.length,
    valid: held.length,
    messages: dialogues.reduce((n, d) => n + d.messages.length, 0),
    calls,
  };
  console.log(JSON.stringify(counts, null, 2));
  console.log(`held out: ${valid.join(", ")}`);
  if (values.check) return;

  const out = values.out ?? join(DEFAULT_OUT_ROOT, stamp());
  if (existsSync(join(out, "train.jsonl"))) {
    console.error(`error: ${out} already holds a conversion`);
    process.exit(1);
  }
  mkdirSync(out, { recursive: true });
  const jsonl = (ds: Dialogue[]) => ds.map((d) => JSON.stringify(d)).join("\n") + "\n";
  writeFileSync(join(out, "train.jsonl"), jsonl(train));
  writeFileSync(join(out, "valid.jsonl"), jsonl(held));
  const manifest = {
    created: new Date().toISOString(),
    sources: Object.fromEntries([...texts.map((s) => [`sources/${s.name}`, sha256(s.text)]), ["sources/tools.json", sha256(toolsText)]]),
    tool_tags: [TOOL_CALL_OPEN, TOOL_CALL_CLOSE, TOOL_RESPONSE_OPEN, TOOL_RESPONSE_CLOSE],
    valid_rule: `first ${values["valid-tools"]} with tool calls and ${values["valid-other"]} without, by SHA-256 of the id`,
    valid_ids: valid,
    counts,
  };
  writeFileSync(join(out, "manifest.json"), JSON.stringify(manifest, null, 2) + "\n");
  console.log(`written to ${out}`);
}

if (import.meta.main) main();
