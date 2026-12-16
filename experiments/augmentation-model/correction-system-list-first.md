# Corrector system prompt: list the errors first

Hypothesis: in run `2026-12-16-211739` both correctors returned the text almost unchanged. If the
corrector has to list the errors before it rewrites the text, it has to look for them, so it may fix
more. It may also invent errors to have something to list, which the clean controls (C10, C11) show.

The prompt keeps the rules of `correction-prompts.md` and changes only the output: first the list,
then the corrected text. When scoring, judge the corrected text; the list shows why it changed what it
changed.

Run, from the repo root, with the tasks of `correction-prompts.md`:

```bash
node experiments/augmentation-model/run-test.ts --prompts correction-prompts.md --system correction-system-list-first.md --shots 0 --temperature 0.2 --seeds 1,2,3 --models qwen3.8:27b-mxfp8,hf.co/bartowski/utter-project_EuroLLM-22B-Instruct-2512-GGUF:Q8_0 --label "..."
```

## System prompt

```text
Magyar nyelvi lektor vagy. Egy kicsi, helyi nyelvi modell tanítóadatának szövegeit javítod.
A hibák, amelyeket keresel: helyesírási, nyelvtani és ragozási hibák (a számok ragja is), tükörfordítások,
nem létező vagy rossz jelentésű szavak, és a megszólítás keveredése: ha a szövegben magázás a kérés, minden
mondat magázzon.
Minden mást hagyj meg: a tartalmat, a stílust, a szóhasználatot, a laza és a szlenges megfogalmazást, a
formátumot, a sorok számát és sorrendjét, és a szögletes zárójeles sorokat. A szándékosan ékezet nélkül
vagy írásjelek nélkül begépelt mondat maradjon ilyen, abban csak a többi hibát javítsd.
Nevek és ragozásuk: HUBOR-ral, HUBOR-t, HUBOR-on; Gaspar, Gasparral; Mac Studio, Mac Studión.

Két lépésben dolgozz:
1. Olvasd végig a szöveget mondatról mondatra, és írd ki a „Hibák:” sor alá az összes hibát, soronként
   egyet, így: „rossz alak → helyes alak (rövid ok)”. Ha nincs hiba, írd: „Hibák: nincs”.
2. Utána írd ki a „Javított szöveg:” sort, és alatta a teljes szöveget, benne csak a felsorolt hibák
   javításával. Ami nincs a listán, azt ne változtasd meg.
Mást ne írj.
```
