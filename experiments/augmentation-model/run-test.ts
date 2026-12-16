/**
 * Runs the augmentation model blind test.
 *
 * Reads the system prompt and the tasks from prompts.md, sends every task to each model through the local
 * Ollama API, and writes the outputs in a random A/B order per task. The mapping from letters to models
 * (and the speed of each model, which would give it away) goes to a separate key file, so the outputs can
 * be scored before anyone looks at it.
 *
 * Needs a running Ollama. From the repo root:
 *
 *   node experiments/augmentation-model/run-test.ts
 *   node experiments/augmentation-model/run-test.ts --tasks T7,T9
 */

import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { parseArgs } from "node:util";

const HERE = import.meta.dirname;
const DEFAULT_MODELS = "qwen3.8:27b-mxfp8,gemma4:31b-mxfp8";
const OLLAMA_URL = "http://localhost:11434/api/chat";

interface Task {
  id: string;
  title: string;
  prompt: string;
}

interface Reply {
  text: string;
  tokensPerSecond: number;
}

/** One line of Ollama's streamed chat response. */
interface ChatChunk {
  message?: { content: string };
  done: boolean;
  eval_count?: number;
  eval_duration?: number;
  error?: string;
}

/** Returns the system prompt and the tasks, in file order, from prompts.md. */
function parsePrompts(path: string): { system: string; tasks: Task[] } {
  const text = readFileSync(path, "utf8");
  const textBlock = /```text\n(.*?)\n```/s;

  const system = text.split("## System prompt")[1].match(textBlock)![1];

  const tasksSection = text.split("## Tasks")[1].split("## Scoring sheet")[0];
  const tasks: Task[] = [];
  for (const block of tasksSection.split(/\n(?=### T\d+\.)/)) {
    const heading = block.trim().match(/^### (T\d+)\. (.+)/);
    if (!heading) continue;
    tasks.push({ id: heading[1], title: heading[2].trim(), prompt: block.match(textBlock)![1] });
  }
  return { system, tasks };
}

/** Sends one prompt to Ollama and returns the reply and the generation speed. */
async function chat(model: string, system: string, prompt: string, temperature: number, seed: number): Promise<Reply> {
  const body: Record<string, unknown> = {
    model,
    messages: [
      { role: "system", content: system },
      { role: "user", content: prompt },
    ],
    // Streaming, because a long non-streamed answer can outlast fetch's default header timeout.
    stream: true,
    think: false,
    options: { temperature, seed },
  };

  let response = await post(body);
  if (response.status === 400) {
    const message = await response.text();
    // Models without a thinking mode reject the "think" field: retry without it.
    if (!message.toLowerCase().includes("think")) throw new Error(`Ollama: ${message}`);
    delete body.think;
    response = await post(body);
  }
  if (!response.ok || !response.body) throw new Error(`Ollama: HTTP ${response.status} ${await response.text()}`);

  let text = "";
  let last: ChatChunk | undefined;
  let buffer = "";
  for await (const piece of response.body.pipeThrough(new TextDecoderStream())) {
    buffer += piece;
    const lines = buffer.split("\n");
    buffer = lines.pop()!;
    for (const line of lines.filter((l) => l.trim())) {
      const chunk = JSON.parse(line) as ChatChunk;
      if (chunk.error) throw new Error(`Ollama: ${chunk.error}`);
      text += chunk.message?.content ?? "";
      last = chunk;
    }
  }

  const seconds = (last?.eval_duration ?? 0) / 1e9;
  return { text: text.trim(), tokensPerSecond: seconds ? (last?.eval_count ?? 0) / seconds : 0 };
}

function post(body: Record<string, unknown>): Promise<Response> {
  return fetch(OLLAMA_URL, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

/** Local time as YYYY-MM-DD-HHMMSS, for the run folder name. */
function timestamp(date = new Date()): string {
  const pad = (n: number) => String(n).padStart(2, "0");
  return (
    `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}-` +
    `${pad(date.getHours())}${pad(date.getMinutes())}${pad(date.getSeconds())}`
  );
}

async function main(): Promise<void> {
  const { values } = parseArgs({
    options: {
      models: { type: "string", default: DEFAULT_MODELS },
      tasks: { type: "string" },
      temperature: { type: "string", default: "0.7" },
      seed: { type: "string", default: "42" },
      out: { type: "string", default: join(HERE, "results") },
    },
  });
  const models = values.models.split(",").map((m) => m.trim());
  if (models.length !== 2) throw new Error("--models needs exactly two models, separated by a comma.");
  const temperature = Number(values.temperature);
  const seed = Number(values.seed);

  const { system, tasks: allTasks } = parsePrompts(join(HERE, "prompts.md"));
  const wanted = values.tasks?.split(",").map((t) => t.trim());
  const tasks = wanted ? allTasks.filter((task) => wanted.includes(task.id)) : allTasks;
  if (tasks.length === 0) throw new Error("No matching tasks.");

  // One model at a time, so Ollama loads each model only once.
  const outputs = new Map<string, Map<string, string>>();
  const speeds = new Map<string, number[]>();
  for (const model of models) {
    outputs.set(model, new Map());
    speeds.set(model, []);
    for (const task of tasks) {
      process.stdout.write(`${model} ${task.id} ... `);
      const started = Date.now();
      const reply = await chat(model, system, task.prompt, temperature, seed);
      outputs.get(model)!.set(task.id, reply.text);
      speeds.get(model)!.push(reply.tokensPerSecond);
      console.log(`${Math.round((Date.now() - started) / 1000)} s, ${reply.tokensPerSecond.toFixed(1)} tok/s`);
    }
  }

  const runDir = join(values.out, timestamp());
  mkdirSync(runDir, { recursive: true });

  const letters: Record<string, { A: string; B: string }> = {};
  const lines = [
    "# Augmentation model test: blind outputs",
    "",
    "Score these with the sheet in `prompts.md` before opening `key.json`.",
    "",
  ];
  for (const task of tasks) {
    const order = Math.random() < 0.5 ? [models[0], models[1]] : [models[1], models[0]];
    letters[task.id] = { A: order[0], B: order[1] };
    lines.push(`## ${task.id}. ${task.title}`, "", "### Prompt", "", "```text", task.prompt, "```", "");
    order.forEach((model, i) => lines.push(`### ${"AB"[i]}`, "", outputs.get(model)!.get(task.id)!, ""));
  }

  const average = (xs: number[]) => Math.round((xs.reduce((a, b) => a + b, 0) / xs.length) * 10) / 10;
  const key = {
    models,
    temperature,
    seed,
    letters,
    tokensPerSecond: Object.fromEntries(models.map((m) => [m, average(speeds.get(m)!)])),
  };

  writeFileSync(join(runDir, "blind.md"), lines.join("\n"), "utf8");
  writeFileSync(join(runDir, "key.json"), JSON.stringify(key, null, 2) + "\n", "utf8");
  console.log(`\nOutputs: ${join(runDir, "blind.md")}\nKey:     ${join(runDir, "key.json")} (open it after scoring)`);
}

await main();
