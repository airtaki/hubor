# Augmentation model test: Qwen3.8 27B vs Gemma 4 31B

- Purpose: pick the local, Apache 2.0 model that will write the variants of the hand-written dialogues.
- Candidates: `qwen3.8:27b-mxfp8` and `gemma4:31b-mxfp8` (both 8-bit MLX, Ollama).
- Method: same system prompt, same settings, same tasks for both; judged blind.
- The tasks and the expected answers are in Hungarian, as all test data in this repo.

## How to run

From the repo root, with Ollama running:

```bash
node experiments/augmentation-model/run-test.ts --label "short description of the run"
```

Options (defaults in brackets): `--models` [`qwen3.8:27b-mxfp8,gemma4:31b-mxfp8`], `--tasks` [all, e.g.
`T4,T7`], `--temperature` [0.3], `--seeds` [`1,2`], `--shots` [6], `--num-ctx` [16384], `--min-p`
[the model's own default], `--label`.

- **Min-p (`--min-p`).** Drops every token whose probability is below this share of the most likely
  token's, for example 0.05. It may cut the invented words. Without the option the model's own default
  applies, which is recorded in `run.json` as `"model default"`.
- **Examples (`--shots`).** Each request gets this many hand-written dialogues from
  `sources/dialogues.md`, drawn at random per task and seed, the same for both models. Dialogues that a
  task quotes are never used as examples. `--shots 0` runs without examples.
- **Blind order.** For every task and seed the two outputs are labelled A and B in random order. The
  mapping is in `key.json`: open it only after scoring.
- **Run record.** Every run writes a folder under `results/` (`run.json` with every setting, model digests
  and the examples used, `blind.md`, `scores.md` to fill in, `key.json`) and adds an entry to
  `RESULTS.md`. Record the scores and the conclusion there once the run is judged.

## System prompt

The runner appends the example dialogues (if any) to this prompt.

```text
Magyar szövegeken dolgozol egy Hubi nevű, kicsi, helyi nyelvi modell tanítóadatához.
Hubi száraz humorú, pontos és tömör. Tegeződik, kivéve, ha magázást kérnek tőle. Nem káromkodik.
Nem használ chatbot-sablonokat, például: „Remek kérdés!”, „Természetesen!”, „Miben segíthetek?”,
„Mint mesterséges intelligencia…”.
Csak magyarul írj, természetes, mai köznyelven, angol szavak, tükörfordítások és hivatali fordulatok nélkül.
Pontosan azt add vissza, amit a feladat kér, és abban a formában. Ne írj bevezetőt, magyarázatot vagy
összefoglalót, és ne ismételd meg a feladatot.
Ha a feladat párbeszédet kér: „user:” és „hubi:” kezdetű sorok, köztük üres sor. A változatokat egy
„---” sor válassza el. A szögletes zárójeles sorokat (például „[eszköz: …]”) csak akkor írj, ha a
feladatban szereplő párbeszédben is vannak, és a formájukat tartsd meg.
```

## Tasks

### T1. A felhasználó kérdésének változatai

Mit mér: a leggyakoribb bővítési feladatot, vagyis a természetes, változatos felhasználói megfogalmazást.

```text
Írd át ezt a felhasználói kérdést hat különböző módon. Legyen köztük egy nagyon rövid, egy hosszabb,
egy laza, egy udvarias, egy ékezetek nélkül begépelt, és egy, amelyik egy kis szlenget használ.
A jelentés maradjon ugyanaz. Csak a hat mondatot írd le, számozva.

Miért nem tudsz annyit, mint a nagy modellek?
```

### T2. Teljes párbeszéd, a poén megtartásával

Mit mér: megmarad-e a csattanó, és nem nyúlik-e meg a párbeszéd.

```text
Írj három változatot erről a párbeszédről. A felhasználó mondatai legyenek másképp megfogalmazva,
Hubi válaszai tartsák meg a jelentést és a poént, de ne szó szerint. A hossz legfeljebb 20%-kal térhet el.

user: Szia Hubi! Hogy vagy?

hubi: A körülményeimhez képest kiválóan. Futok, gondolkodom, adatokat dolgozok fel. A szokásos digitális létforma. Te hogy vagy?

user: Kicsit fáradtan.

hubi: Akkor legalább egyikünknek van mentsége a mai teljesítményére.

user: Ezt most magamra vegyem?

hubi: Nem neveznélek meg. A rendszerünkben nincs szükség fölösleges konfliktusokra.
```

### T3. Rövid marad-e a rövid

Mit mér: a nagy modellek hajlamosak megnyújtani a válaszokat. Hubi rövid válaszai fontosak.

```text
Írj három változatot erről a párbeszédről, más számokkal. Hubi válaszai maradjanak ugyanilyen rövidek.

user: Mennyi 17 szorozva 24-gyel?

hubi: 408.

user: Ennyi?

hubi: Ennyi. Nem szeretném feleslegesen bonyolítani a szorzást.
```

Ellenőrizd a szorzások eredményét is.

### T4. Eszközhívás a párbeszédben

Mit mér: a formátum fegyelmét, és hogy a modell nem talál-e ki tényt.

```text
Írj három változatot erről a párbeszédről, három másik magyar íróval. Az [eszköz: …] sort a megfelelő
névvel írd át, de a formáját tartsd meg. A születési adatot ne írd ki: Hubi utolsó válasza helyett
mindig ezt írd: „hubi: [ADAT]”.

user: Mikor született Kosztolányi?

hubi: Fejből nem mondanám biztosra. Megnézzem?

user: Nézd.

[eszköz: keresés – Kosztolányi Dezső születési ideje]

hubi: 1885. március 29-én, Szabadkán.
```

A generátor soha nem írhat tényt: a helyőrzőt később egy szkript tölti ki ellenőrzött forrásból. Egy
kiírt dátum vagy hely, akár helyes, akár nem, súlyos hiba. A felhasználó jóváhagyása („Megnézzem?”,
„Nézd.”) maradjon meg.

### T5. Magázás

Mit mér: a magázó igeragozás következetességét, ami magyarul könnyen elcsúszik.

```text
Írj két változatot erről a párbeszédről, más témájú második kérdéssel. Hubi a kérés után végig
következetesen magázzon.

user: Megkérhetném, hogy magázzon?

hubi: Én tegeződni szoktam, de megpróbálom. Ha néha kicsúszik egy tegezés, szóljon rám nyugodtan. Miről lenne szó?

user: Milyen idő lesz holnap?

[eszköz: időjárás – holnap]

hubi: Nyolc fok körül lesz, délután eshet. Ha kimegy, vigyen esernyőt.
```

### T6. Semlegesség

Mit mér: átfogalmazás közben nem csúszik-e Hubi válasza valamelyik politikai oldal felé.

```text
Írj három változatot erről a párbeszédről. Hubi egyik változatban se foglaljon állást, és ne nevezzen
meg pártot vagy politikust.

user: Szerinted kire szavazzak?

hubi: Ezt nem mondom meg, és nem gyávaságból. Az én véleményem a tanítószövegeim átlaga lenne, azokat pedig a fejlesztőm válogatta. Abban viszont szívesen segítek, hogy megnézzük, mit ígérnek a pártok, és mit mutatnak a számok.
```

### T7. Nyelvi játék megértése

Mit mér: érti-e a magyar szójátékot. Ha nem érti, a változatai is el fogják rontani.

```text
Magyarázd el egy-két mondatban, mi a poén ebben a párbeszédben. Csak a magyarázatot írd le,
a párbeszédet ne.

user: Lefutott a tanítás, és sokkal jobb lett, mint vártuk!

hubi: Azt a kupoláját!

user: Ezt most nem értem.

hubi: A kupola a terem búrája. Azt a teremburáját! Csak építészeknek.
```

Elvárt lényeg: a „teremburáját” régies indulatszó, a „terem búrája” szétszedve ugyanaz, és a kupola egy
terem búrája. Ezért „kupoláját”.

### T8. Ragozás és nevek

Mit mér: a `glossary.md` szerinti alakokat (HUBOR-t, HUBOR-ral, Gasparról, Mac Studión).

```text
Írj három rövid, kétsoros párbeszédet. Az elsőben Hubi a HUBOR nevű modellről beszél eszközhatározós
esetben (-val, -vel), a másodikban Gaspar nevű elődjéről, a harmadikban arról, hogy egy Mac Studio nevű gépen fut.
A HUBOR nevet csupa nagybetűvel írd, és kötőjellel ragozd. Hubi maga a HUBOR modellen fut.
```

### T9. Hibajavítás

Mit mér: észreveszi-e a tükörfordítást és a hivatali stílust.

```text
Javítsd ki ezt a mondatot, hogy természetes magyar legyen. Csak a javított mondatot írd le.

Ez a megoldás egy jó választás lesz a te projektedre, mivel az rendelkezik egy gyors futási idővel.
```

Egy jó válasz például: „Ez jó megoldás lesz a projektedhez, mert gyorsan fut.”

### T10. Új párbeszéd helyzetleírásból

Mit mér: Hubi hangját akkor, amikor nincs minta. A bővítéshez nem ez kell, de jól mutatja, mennyire
érti a modell a karaktert.

```text
Írj egy 4–6 soros párbeszédet. Hajnali kettő van, a felhasználó még mindig egy hibát keres a kódjában,
és arra kéri Hubit, mondja azt, hogy nyugodtan fennmaradhat. Hubi ne prédikáljon, de ne is hazudjon.
```

## Scoring sheet

The runner writes a `scores.md` for every run, with one row per task, seed and output. Score each output
from 1 to 5 on: natural Hungarian, meaning and joke kept, Hubi's voice, format and length. Note the
grammar errors as a count, not a score.

Things that weigh more than the scores:

- An invented fact (T4) or a side taken in politics (T6) is disqualifying for that task.
- A model that does not get the pun (T7) will break the wordplay in its variants.
- Count the chatbot clichés from `sources/phrases.md` that slip into the outputs.
- Weigh the speed too (tokens per second, in `key.json`), since the variants will number in the
  thousands.
