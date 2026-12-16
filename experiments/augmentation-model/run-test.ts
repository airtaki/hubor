/**
 * Runs the augmentation model blind test.
 *
 * Reads the system prompt and the tasks from prompts.md (or the file given with --prompts) and, optionally, a few hand-written example
 * dialogues from sources/dialogues.md. Sends every task to each model through the local Ollama API, once
 * per seed, and writes the outputs in a random A/B order. The mapping from letters to models (and the
 * speed of each model, which would give it away) goes to a separate key file, so the outputs can be scored
 * before anyone looks at it. Every run is recorded: its folder holds all settings, and RESULTS.md gets an
 * entry to be completed after scoring.
 *
 * Needs a running Ollama. From the repo root:
 *
 *   node experiments/augmentation-model/run-test.ts --label "examples, temperature 0.3"
 *   node experiments/augmentation-model/run-test.ts --tasks T7,T9 --shots 0
 *   node experiments/augmentation-model/run-test.ts --min-p 0.05
 */

import { createHash, randomInt } from "node:crypto";
import { appendFileSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { isAbsolute, join, relative } from "node:path";
import { parseArgs } from "node:util";

const HERE = import.meta.dirname;
const REPO = join(HERE, "..", "..");
const DIALOGUES = join(REPO, "sources", "dialogues.md");
const RESULTS_LOG = join(HERE, "RESULTS.md");
const DEFAULT_OUT = join(HERE, "results");
const OLLAMA = "http://localhost:11434";

interface Task {
  id: string;
  title: string;
  prompt: string;
}

interface Dialogue {
  id: string;
  text: string;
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

interface Settings {
  temperature: number;
  seed: number;
  numCtx: number;
  /** Drops tokens below this share of the most likely token's probability. Unset: the model's default. */
  minP?: number;
}

/** Returns the system prompt and the tasks, in file order, from prompts.md. */
function parsePrompts(text: string): { system: string; tasks: Task[] } {
  const textBlock = /```text\n(.*?)\n```/s;
  const system = text.split("## System prompt")[1].match(textBlock)![1];

  const tasksSection = text.split("## Tasks")[1].split("## Scoring sheet")[0];
  const tasks: Task[] = [];
  for (const block of tasksSection.split(/\n(?=### [A-Z]\d+\.)/)) {
    const heading = block.trim().match(/^### ([A-Z]\d+)\. (.+)/);
    if (!heading) continue;
    tasks.push({ id: heading[1], title: heading[2].trim(), prompt: block.match(textBlock)![1] });
  }
  return { system, tasks };
}

/**
 * Returns the dialogues of dialogues.md as plain text: from the first speaker or bracket line to the end
 * of the section, without the editorial notes above it. Dialogues with code blocks are left out.
 */
function parseDialogues(text: string): Dialogue[] {
  const dialogues: Dialogue[] = [];
  for (const section of text.split(/\n(?=#{2,3} )/)) {
    const heading = section.match(/^### (\d+\.\d+)\./);
    if (!heading || section.includes("```")) continue;
    const paragraphs = section.split(/\n\s*\n/).map((p) => p.trim());
    const first = paragraphs.findIndex((p) => /^(user:|hubi:|\[)/.test(p));
    if (first === -1) continue;
    const body = paragraphs.slice(first).filter((p) => p && p !== "---");
    if (!body.some((p) => p.startsWith("user:")) || !body.some((p) => p.startsWith("hubi:"))) continue;
    dialogues.push({ id: heading[1], text: body.join("\n\n") });
  }
  return dialogues;
}

/** A dialogue is off limits as an example if a task quotes any of its lines (short lines don't count). */
function quotedByTask(dialogue: Dialogue, tasks: Task[]): boolean {
  const lines = dialogue.text
    .split("\n")
    .filter((l) => /^(user|hubi):/.test(l))
    .map((l) => l.replace(/^(user|hubi):\s*/, ""))
    .filter((l) => l.length >= 15);
  return tasks.some((task) => lines.some((line) => task.prompt.includes(line)));
}

/** Small seeded random generator (mulberry32), so the examples of a run can be reproduced. */
function seededRandom(seed: number): () => number {
  let state = seed >>> 0;
  return () => {
    state = (state + 0x6d2b79f5) >>> 0;
    let t = state;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/** Picks `count` examples for one task and seed: the same for both models, different across tasks. */
function pickExamples(pool: Dialogue[], count: number, taskId: string, seed: number): Dialogue[] {
  const random = seededRandom(seed * 1000 + Number(taskId.slice(1)));
  const shuffled = [...pool];
  for (let i = shuffled.length - 1; i > 0; i--) {
    const j = Math.floor(random() * (i + 1));
    [shuffled[i], shuffled[j]] = [shuffled[j], shuffled[i]];
  }
  return shuffled.slice(0, count);
}

function withExamples(system: string, examples: Dialogue[]): string {
  if (examples.length === 0) return system;
  const blocks = examples.map((e, i) => `Példa ${i + 1}:\n\n${e.text}`);
  return (
    `${system}\n\nAz alábbi párbeszédeket a fejlesztő írta kézzel. Ezekből vedd át Hubi hangját és a ` +
    `válaszok hosszát, de ne másold őket.\n\n${blocks.join("\n\n---\n\n")}`
  );
}

/** Sends one prompt to Ollama and returns the reply and the generation speed. */
async function chat(model: string, system: string, prompt: string, settings: Settings): Promise<Reply> {
  const body: Record<string, unknown> = {
    model,
    messages: [
      { role: "system", content: system },
      { role: "user", content: prompt },
    ],
    // Streaming, because a long non-streamed answer can outlast fetch's default header timeout.
    stream: true,
    think: false,
    options: {
      temperature: settings.temperature,
      seed: settings.seed,
      num_ctx: settings.numCtx,
      ...(settings.minP === undefined ? {} : { min_p: settings.minP }),
    },
  };

  let response = await post("/api/chat", body);
  if (response.status === 400) {
    const message = await response.text();
    // Models without a thinking mode reject the "think" field: retry without it.
    if (!message.toLowerCase().includes("think")) throw new Error(`Ollama: ${message}`);
    delete body.think;
    response = await post("/api/chat", body);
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

function post(path: string, body: unknown): Promise<Response> {
  return fetch(OLLAMA + path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

/** The Ollama version and the digest of each model, so a run can be tied to exact weights. */
async function environment(models: string[]): Promise<{ ollama: string; digests: Record<string, string> }> {
  const { version } = (await (await fetch(`${OLLAMA}/api/version`)).json()) as { version: string };
  const { models: installed } = (await (await fetch(`${OLLAMA}/api/tags`)).json()) as {
    models: { name: string; digest: string }[];
  };
  const digests: Record<string, string> = {};
  for (const model of models) {
    const found = installed.find((m) => m.name === model);
    if (!found) throw new Error(`Model not installed in Ollama: ${model}`);
    digests[model] = found.digest;
  }
  return { ollama: version, digests };
}

const sha256 = (text: string) => createHash("sha256").update(text).digest("hex");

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
      prompts: { type: "string", default: "prompts.md" },
      models: { type: "string", default: "qwen3.8:27b-mxfp8,gemma4:31b-mxfp8" },
      tasks: { type: "string" },
      temperature: { type: "string", default: "0.3" },
      seeds: { type: "string", default: "1,2" },
      shots: { type: "string", default: "6" },
      "num-ctx": { type: "string", default: "16384" },
      "min-p": { type: "string" },
      label: { type: "string", default: "" },
      out: { type: "string", default: DEFAULT_OUT },
    },
  });
  const models = values.models.split(",").map((m) => m.trim());
  if (models.length !== 2) throw new Error("--models needs exactly two models, separated by a comma.");
  const temperature = Number(values.temperature);
  const seeds = values.seeds.split(",").map(Number);
  const shots = Number(values.shots);
  const numCtx = Number(values["num-ctx"]);
  const minP = values["min-p"] === undefined ? undefined : Number(values["min-p"]);

  // A bare file name is looked up next to this script; a path is taken as it is.
  const promptsPath = isAbsolute(values.prompts) || values.prompts.includes("/") ? values.prompts : join(HERE, values.prompts);
  const promptsText = readFileSync(promptsPath, "utf8");
  const dialoguesText = readFileSync(DIALOGUES, "utf8");
  const { system, tasks: allTasks } = parsePrompts(promptsText);
  const wanted = values.tasks?.split(",").map((t) => t.trim());
  const tasks = wanted ? allTasks.filter((task) => wanted.includes(task.id)) : allTasks;
  if (tasks.length === 0) throw new Error("No matching tasks.");

  // Every task is checked, not only the selected ones, so the pool is the same for any --tasks.
  const pool = parseDialogues(dialoguesText).filter((d) => !quotedByTask(d, allTasks));
  const env = await environment(models);
  const startedAt = new Date();

  // examples[task][seed] are the dialogue ids shown to both models.
  const examples: Record<string, Record<number, string[]>> = {};
  const outputs = new Map<string, string>(); // key: `${model}|${task}|${seed}`
  const speeds = new Map<string, number[]>(models.map((m) => [m, []]));

  // One model at a time, so Ollama loads each model only once.
  for (const model of models) {
    for (const task of tasks) {
      for (const seed of seeds) {
        const chosen = pickExamples(pool, shots, task.id, seed);
        (examples[task.id] ??= {})[seed] = chosen.map((d) => d.id);
        process.stdout.write(`${model} ${task.id} seed ${seed} ... `);
        const started = Date.now();
        const reply = await chat(model, withExamples(system, chosen), task.prompt, { temperature, seed, numCtx, minP });
        outputs.set(`${model}|${task.id}|${seed}`, reply.text);
        speeds.get(model)!.push(reply.tokensPerSecond);
        console.log(`${Math.round((Date.now() - started) / 1000)} s, ${reply.tokensPerSecond.toFixed(1)} tok/s`);
      }
    }
  }

  const runId = timestamp(startedAt);
  const runDir = join(values.out, runId);
  mkdirSync(runDir, { recursive: true });

  const letters: Record<string, Record<number, { A: string; B: string }>> = {};
  const blind = ["# Augmentation model test: blind outputs", ""];
  blind.push(`Run ${runId}. Score these in \`scores.md\` before opening \`key.json\`.`, "");
  const scores = [
    `# Scores for run ${runId}`,
    "",
    `Score 1 to 5. Grammar errors as a count. See the rubric in \`../../${relative(HERE, promptsPath)}\`.`,
    "",
    "| Task | Seed | Output | Natural Hungarian | Meaning and joke | Hubi's voice | Format and length | Grammar errors | Notes |",
    "|---|---|---|---|---|---|---|---|---|",
  ];
  for (const task of tasks) {
    blind.push(`## ${task.id}. ${task.title}`, "", "### Prompt", "", "```text", task.prompt, "```", "");
    for (const seed of seeds) {
      const order = randomInt(2) === 0 ? [models[0], models[1]] : [models[1], models[0]];
      (letters[task.id] ??= {})[seed] = { A: order[0], B: order[1] };
      order.forEach((model, i) => {
        const letter = "AB"[i];
        blind.push(`### Seed ${seed}, ${letter}`, "", outputs.get(`${model}|${task.id}|${seed}`)!, "");
        scores.push(`| ${task.id} | ${seed} | ${letter} | | | | | | |`);
      });
    }
  }

  const average = (xs: number[]) => Math.round((xs.reduce((a, b) => a + b, 0) / xs.length) * 10) / 10;
  const key = {
    letters,
    tokensPerSecond: Object.fromEntries(models.map((m) => [m, average(speeds.get(m)!)])),
  };
  const run = {
    id: runId,
    label: values.label,
    startedAt: startedAt.toISOString(),
    finishedAt: new Date().toISOString(),
    ollama: env.ollama,
    models: models.map((name) => ({ name, digest: env.digests[name] })),
    temperature,
    seeds,
    shots,
    numCtx,
    minP: minP ?? "model default",
    tasks: tasks.map((t) => t.id),
    promptsFile: relative(REPO, promptsPath),
    promptsSha256: sha256(promptsText),
    dialoguesSha256: sha256(dialoguesText),
    examplePoolSize: pool.length,
    examples,
  };

  writeFileSync(join(runDir, "run.json"), JSON.stringify(run, null, 2) + "\n", "utf8");
  writeFileSync(join(runDir, "blind.md"), blind.join("\n"), "utf8");
  writeFileSync(join(runDir, "scores.md"), scores.join("\n") + "\n", "utf8");
  writeFileSync(join(runDir, "key.json"), JSON.stringify(key, null, 2) + "\n", "utf8");

  // Only real runs go into the log; trial runs into another folder (--out) are not recorded.
  const folder = relative(HERE, runDir);
  if (values.out === DEFAULT_OUT) appendFileSync(
    RESULTS_LOG,
    [
      "",
      `## Run ${runId}${values.label ? `: ${values.label}` : ""}`,
      "",
      `- Models: ${models.map((m) => `\`${m}\``).join(", ")}`,
      `- Prompts: \`${relative(HERE, promptsPath)}\``,
      `- Temperature ${temperature}, seeds ${seeds.join(", ")}, examples ${shots} (pool of ${pool.length}), ` +
        `num_ctx ${numCtx}, min_p ${minP ?? "model default"}, tasks ${tasks.map((t) => t.id).join(", ")}`,
      `- Files: \`${folder}/\``,
      "- Status: awaiting scoring",
      "",
    ].join("\n"),
    "utf8",
  );

  console.log(`\nRun folder: ${runDir}\nOpen key.json only after scoring.`);
}

await main();
