# Decisions

Technical and project decisions, oldest first. Decisions about Hubi's character are in
`sources/notes.md` (in Hungarian); measurements are in each experiment's `RESULTS.md`.

- **2026-12-15 – Output of other models is not training data.** The answers of the models Hubi asks are
  never used to train HUBOR, under any circumstances. It would be neither fair, nor ethical, nor lawful.
- **2026-12-15 – Expanding the dialogues.** The base dialogues (several hundred) are written by
  hand. Their variants are made either by our own script or by an open-weight model running locally,
  whose licence (for example Apache 2.0) explicitly allows free use of its output. Output of cloud models
  never goes into the training data. For transparency, the project records which model was used under
  which licence, and how many dialogues were written by hand and how many are variants.
- **2026-12-16 – The augmentation model.** User-line variants are made by `qwen3.8:27b-mxfp8`
  (Apache 2.0, digest `569f507f4d14…`) at temperature 0.6, with six hand-written examples and no `min_p`.
  There is no correction model: neither Qwen nor EuroLLM-22B corrects Hungarian errors reliably, and both
  spoil correct text. Rules:
  - Hubi's lines are always written by hand; the model varies only the user's lines.
  - The model writes no facts (dates, places, numbers): an `[ADAT]` placeholder takes their place and is
    filled from a checked source. The placeholder stays Hungarian, because it is part of the Hungarian
    prompt measured in the experiment.
  - Dialogues built on wordplay are not augmented, because no model understands the wordplay.
  - Every output goes through a rule-based filter (spelling, known wrong forms, number suffixes, phrases
    to avoid), then a manual review.
  - The system prompt listing the model's own errors (`system-error-list.md`) is used only for sentences
    with numbers and names, not for free writing.

  Measurements: `experiments/augmentation-model/RESULTS.md`.
- **2026-12-17 – Corpus licence and publishing the weights.** `corpus-v1` is made for a private learning
  project; web text is used under the EU text and data mining exception (DSM Directive Article 4,
  Hungarian Copyright Act 35/A §). Common Crawl honoured `robots.txt` when crawling; whether a page later,
  or in its terms of use, forbade mining was not checked. The attribution for Wikipedia (CC BY-SA 4.0) and
  ParlaMint (CC BY 4.0) is in `corpus/SOURCES.md`. Weights trained on the web text are not published for
  now. If they are published later, the web part is decided again, and the model card lists the sources.
- **2026-12-20 – Tool calls follow an established convention.** One interface, following a widely used
  format rather than one of our own. The tool's result is always in the example, because Hubi takes
  values from it and never invents them.
- **2026-12-21 – The tool-call and memory format.** Two layers, both established practice:
  - **Outside**, the OpenAI-compatible interface: tools defined in JSON Schema (`sources/tools.json`),
    a call is `name` and `arguments`, a result is a message with the `tool` role. The agent sees only
    this.
  - **In the model's text**, the Qwen/Hermes form: ChatML roles, the call as JSON between `<tool_call>`
    and `</tool_call>`, the result as JSON between `<tool_response>` and `</tool_response>`, in a `user`
    turn as in Qwen's template. The four tags take four reserved tokens, not marked as special.
  - **One departure:** the full tool definitions are not put in the system message. Measured with the
    HUBOR tokenizer, eight definitions take 1,100 tokens, and the model sees 1,024. The system message
    lists only the names (about 80 tokens for twelve tools); Hubi learns the parameters, and when to call which tool,
    from the dialogues. A new tool or parameter means an entry in `tools.json`, a few dialogues and a new
    fine-tuning run; the format does not change.
  - **The system message** says who Hubi talks to, the exact time, the memories that are always needed
    and the available tools. So the time comes from the system, not from a tool.
  - **Memory:** the always-needed facts in the system message, everything else through
    `memory_search`, `memory_save` and `memory_delete`. The agent limits them to the current partner's
    memories.
  - **Still to check:** that Ollama recognises the `<tool_call>` prefix in HUBOR's own template
    (phase 7, export check).

  The format in detail: `sources/FORMAT.md`.
- **2026-12-21 – Values in tool calls.** Values are in their base form ("a nappaliban" → `"nappali"`),
  and dialogue variants must keep the words the values come from; the filter drops a variant that does
  not. Details: `sources/FORMAT.md`.
- **2026-12-22 – The light tools follow Wizsla.** Hubi controls the lights through Wizsla, the local REST
  API for the WiZ bulbs, by way of the agent. It sees rooms and scenes, never single bulbs. Three tools:
  `light_control` to switch and adjust, `light_status` to ask what is on, `light_scenes` to list the
  scenes.
  - **The agent translates.** It finds the Wizsla room by its Hungarian name, ignoring case and accents
    (`"étkező"` → `dining-room`); `"all"` addresses every room. `warm`, `neutral` and `cold` become about
    2700, 4000 and 6000 K, `warmer` and `colder` a 500 K step; colour names become `#RRGGBB`; a scene is
    passed by name.
  - **Short results, not Wizsla's per-bulb answer.** `light_control` returns the room, how many bulbs it
    has, how many did it, the counts that went wrong (`offline`, `unsupported`, `failed`) only when not
    zero, and the new state. `light_status` returns the rooms that are on, with their state, and the
    names of the rooms that are off: 78 tokens for the four rooms, against 174 for a full entry per
    room.
  - **Errors in Hungarian, with what Hubi needs to go on.** An unknown room returns the list of rooms; an
    unknown scene returns at most three closest names, because the full list of 35 scenes takes 187
    tokens. `light_scenes` gives the full list when the user asks for it. A brightness below 10 % returns
    an error from the agent, so Hubi learns to explain the limit instead of the call failing silently.
  - **The agent uses a key at Wizsla's `control` level:** no tool can manage keys, rooms or bulbs.
  - **In the dialogues,** rooms and scenes may be others than the real ones, so that Hubi learns to take
    them from the result, not from memory.
- **2026-12-22 – Languages in the repository.** English for everything that is machinery: code,
  documentation, the markers in the dialogue sources (`[partner: …]`, `[tool]`, `[result]`), tool names,
  JSON keys, and machine values with a fixed set of options (`on`, `today`, `developer`). Hungarian for
  Hubi's character (`personality.md`, `notes.md`), the language notes (`phrases.md`, `glossary.md`), the
  dialogues, and every value Hubi reads in order to say it in Hungarian.
- **2026-12-23 – `calculate` takes durations.** A small model cannot convert times reliably in its head
  (3:03:35 − 1:59:30 means converting to seconds and back), so the agent's calculator reads durations:
  `h:mm:ss`, or `m:ss` when there are two parts (a running pace). A duration minus or plus a duration,
  or times or divided by a number, comes back as `h:mm:ss` (`"3:03:35 - 1:59:30"` → `"1:04:05"`); a
  duration divided by a duration is a number. A power is written with `^` (`"2^10"`). Hubi only copies
  values: from a memory or a search result into the call, and from the result into its answer.
