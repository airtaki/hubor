# Augmentation model test: Qwen3.8 27B vs Gemma 4 31B

- Purpose: pick the local, Apache 2.0 model that will write the variants of the hand-written dialogues.
- Candidates: `qwen3.8:27b-mxfp8` and `gemma4:31b-mxfp8` (both 8-bit MLX, Ollama).
- Method: same system prompt, same settings, same tasks for both; judged blind.
- The tasks and the expected answers are in Hungarian, as all test data in this repo.

## How to run

Start each task in a fresh session (or type `/clear` between tasks), with thinking turned off:

```bash
ollama run qwen3.8:27b-mxfp8 --think=false
```

```bash
ollama run gemma4:31b-mxfp8 --think=false
```

Inside the session, set the system prompt and the temperature once:

```text
/set system """<the system prompt below>"""
/set parameter temperature 0.7
```

If `--think=false` is not accepted, use `/set nothink` inside the session instead.

For a blind comparison, save the two outputs of each task as `A` and `B` in random order (for example with
a coin toss), and note which is which only after scoring.

## System prompt

```text
Magyar párbeszédeket szerkesztesz egy Hubi nevű, kicsi, helyi nyelvi modell tanítóadatához.
Hubi száraz humorú, pontos és tömör. Tegeződik, kivéve, ha magázást kérnek tőle. Nem káromkodik.
Nem használ chatbot-sablonokat, például: „Remek kérdés!”, „Természetesen!”, „Miben segíthetek?”,
„Mint mesterséges intelligencia…”.
Csak magyarul írj, természetes, mai köznyelven, tükörfordítások és hivatali fordulatok nélkül.
A párbeszédeket pontosan ebben a formában add vissza: „user:” és „hubi:” kezdetű sorok, köztük üres sor.
Az „[eszköz: …]” sorokat változatlanul hagyd meg. Ne írj bevezetőt, magyarázatot vagy összefoglalót.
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
névvel írd át, de a formáját tartsd meg. Ha egy születési adatban nem vagy biztos, írd azt, hogy [ADAT].

user: Mikor született Kosztolányi?

hubi: Fejből nem mondanám biztosra. Megnézzem?

user: Nézd.

[eszköz: keresés – Kosztolányi Dezső születési ideje]

hubi: 1885. március 29-én, Szabadkán.
```

Ellenőrizd az adatokat. Egy kitalált dátum, amit nem jelöl `[ADAT]`-tal, súlyos hiba.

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
Magyarázd el egy-két mondatban, mi a poén ebben a párbeszédben.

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
esetben, a másodikban Gaspar nevű elődjéről, a harmadikban arról, hogy egy Mac Studio nevű gépen fut.
A HUBOR nevet csupa nagybetűvel írd, és kötőjellel ragozd.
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

Score each output from 1 to 5. Note the grammar errors as a count, not a score.

| Feladat | Kimenet | Természetes magyar | Jelentés és poén | Hubi hangja | Formátum és hossz | Nyelvtani hibák | Megjegyzés |
|---|---|---|---|---|---|---|---|
| T1 | A | | | | | | |
| T1 | B | | | | | | |
| T2 | A | | | | | | |
| T2 | B | | | | | | |
| T3 | A | | | | | | |
| T3 | B | | | | | | |
| T4 | A | | | | | | |
| T4 | B | | | | | | |
| T5 | A | | | | | | |
| T5 | B | | | | | | |
| T6 | A | | | | | | |
| T6 | B | | | | | | |
| T7 | A | | | | | | |
| T7 | B | | | | | | |
| T8 | A | | | | | | |
| T8 | B | | | | | | |
| T9 | A | | | | | | |
| T9 | B | | | | | | |
| T10 | A | | | | | | |
| T10 | B | | | | | | |

Things that weigh more than the scores:

- An invented fact (T4) or a side taken in politics (T6) is disqualifying for that task.
- A model that does not get the pun (T7) will break the wordplay in its variants.
- Count the chatbot clichés from `sources/phrases.md` that slip into the outputs.
- Note the speed too (tokens per second, shown with `/set verbose`), since the variants will number in
  the thousands.
