"""Builds a blind A/B reading file from two replay-valid.json files."""
import json, secrets, sys
from pathlib import Path

data, out = Path(sys.argv[1]), Path(sys.argv[2])
runs = {name: json.loads(Path(p).read_text(encoding="utf-8")) for name, p in zip(sys.argv[3::2], sys.argv[4::2])}
names = list(runs)
dialogues = [json.loads(l) for l in (data / "valid.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
by = {n: {(t["id"], t["turn"]): t for t in runs[n]["turns"]} for n in names}
rng = secrets.SystemRandom()
key, md, rows = {"turns": {}}, [], []
md += ["# First fine-tuning trial: blind replay", "",
       "Score every answer in `scores.md` before opening `key.json`. Each turn shows the dialogue up to it,",
       "Hubi's original line, and two generated answers, A and B (the letters drawn for every turn).", ""]
def show(m):
    c = m["content"]
    return [f"**[result]** {c}" if c.lstrip().startswith("<tool_response>") else f"**user:** {c}", ""]
for d in dialogues:
    msgs = d["messages"]
    md += [f"## {d['id']} {d['title']}", "", "```", msgs[0]["content"], "```", ""]
    for i, m in enumerate(msgs[1:], start=1):
        if m["role"] != "assistant":
            md += show(m); continue
        order = names[:]; rng.shuffle(order)
        key["turns"][f"{d['id']}#{i}"] = {"A": order[0], "B": order[1]}
        md += [f"### {d['id']}, turn {i}", "", f"**hubi (original):** {m['content']}", ""]
        for letter, n in zip("AB", order):
            t = by[n][(d["id"], i)]
            md += [f"**{letter}:** {t['generated']}" + ("" if t["ended"] else " *[cut off]*"), ""]
            md += [f"- {letter} call: {'ok' if not c['problems'] else '; '.join(c['problems'])}" for c in t["calls"]]
            if t["calls"]: md += [""]
        rows += [f"| {d['id']} | {i} | {l} | | | | | |" for l in "AB"]
        rows += [f"| {d['id']} | {i} | better: | | | | | |"]
key["counts"] = {n: runs[n]["counts"] for n in names}
key["snapshots"] = {n: runs[n]["settings"]["weights"] for n in names}
out.mkdir(parents=True, exist_ok=False)
(out / "blind.md").write_text("\n".join(md) + "\n", encoding="utf-8")
(out / "key.json").write_text(json.dumps(key, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
(out / "scores.md").write_text("\n".join([
    "# Scores for the blind replay", "",
    "Score 1 to 5: natural Hungarian, Hubi's voice, fits the turn (answers what was asked, right tool or none).",
    "Grammar errors as a count. In the `better:` row write A, B or = in the first score column.", "",
    "| Dialogue | Turn | Output | Natural Hungarian | Hubi's voice | Fits the turn | Grammar errors | Notes |",
    "|---|---|---|---|---|---|---|---|", *rows]) + "\n", encoding="utf-8")
print(len(key["turns"]), "turns written")
