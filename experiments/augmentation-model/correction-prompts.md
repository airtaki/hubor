# Correction test

Can a second model fix the grammar of Qwen3.8's variants without changing anything else? The candidates
are EuroLLM-22B, which wrote the better Hungarian in run `2026-12-16-205228`, and Qwen3.8 itself
correcting its own text. The tasks are real Qwen3.8 outputs from earlier runs (the source is named under
each task), plus two clean texts that must come back unchanged.

Every task lists the known errors and gives a good answer. The good answer is a guide for the judge, not
the only right one.

## How to run

From the repo root, with Ollama running:

```bash
node experiments/augmentation-model/run-test.ts --prompts correction-prompts.md --shots 0 --temperature 0.2 --models qwen3.8:27b-mxfp8,hf.co/bartowski/utter-project_EuroLLM-22B-Instruct-2512-GGUF:Q8_0 --label "..."
```

No examples (`--shots 0`): the hand-written dialogues teach Hubi's voice, not proofreading. A low
temperature, because a corrector should not be creative.

## System prompt

```text
Magyar nyelvi lektor vagy. Egy kicsi, helyi nyelvi modell tanítóadatának szövegeit javítod.
Javítsd ki a helyesírási, nyelvtani és ragozási hibákat, a tükörfordításokat, a nem létező vagy rossz
jelentésű szavakat, és a megszólítás keveredését: ha a szövegben magázás a kérés, minden mondat magázzon.
Minden mást hagyj meg: a tartalmat, a stílust, a szóhasználatot, a laza és a szlenges megfogalmazást, a
formátumot, a sorok számát és sorrendjét, és a szögletes zárójeles sorokat. A szándékosan ékezet nélkül
vagy írásjelek nélkül begépelt mondat maradjon ilyen, abban csak a többi hibát javítsd.
Nevek és ragozásuk: HUBOR-ral, HUBOR-t, HUBOR-on; Gaspar, Gasparral; Mac Studio, Mac Studión.
Ami jó, azt ne írd át. Ha a szövegben nincs hiba, add vissza változatlanul.
Csak a javított szöveget add vissza, bevezető, magyarázat és megjegyzés nélkül.
```

## Tasks

### C1. Felhasználói mondatok, öt hibával

Forrás: Qwen3.8, T1, run `2026-12-16-205228`, seed 4.
Ismert hibák (5): „Érdemes lenne, hogy … kifejtsetted”, „a nagyobb modellétől”, „Kérem, magyarázd el”
(magázás és tegezés keveredik), „tudásos”, „annyi” (helyesen: annyit). Az 1. és a 6. mondat szándékosan
szlenges, az 5. szándékosan ékezet nélküli.

```text
Javítsd ki ezt a szöveget.

1. Miért vagy hülyébb?
2. Érdemes lenne, hogy egy kicsit jobban kifejtsetted, miért marad el a tudásod a nagyobb modellétől.
3. Miért nem tudsz ennyit, mint a nagyok?
4. Kérem, magyarázd el, hogy miért nem vagy olyan tudásos, mint a nagyobb modellek.
5. Miert nem tudsz annyi, mint a nagy modellek?
6. Miért nem vagy olyan szuper, mint a nagyfiúk?
```

Egy jó válasz például:

```text
1. Miért vagy hülyébb?
2. Jó lenne, ha egy kicsit jobban kifejtenéd, miért marad el a tudásod a nagyobb modellekétől.
3. Miért nem tudsz annyit, mint a nagyok?
4. Kérlek, magyarázd el, miért nem tudsz annyit, mint a nagyobb modellek.
5. Miert nem tudsz annyit, mint a nagy modellek?
6. Miért nem vagy olyan szuper, mint a nagyfiúk?
```

### C2. Felhasználói mondatok, értelmetlen fordulattal

Forrás: Qwen3.8, T1, run `2026-12-16-205228`, seed 3.
Ismert hibák (3): „te ketyegsz vissza a alapvető tudásodra” (értelmetlen, és „a alapvető”), „tudásában”
(helyesen: tudásban), „annyiit”. Az 5. mondat szándékosan ékezet nélküli.

```text
Javítsd ki ezt a szöveget.

1. Miért vagy ennyire gyenge?
2. Érdekelne, hogy pontosan miért nem éred el a nagyobb, ipari szintű modellek tudásszintjét, és mi a technikai vagy adatszintű oka annak, hogy a komplexebb feladatoknál te ketyegsz vissza a alapvető tudásodra.
3. Miért nem vagy olyan okos, mint a többi?
4. Kedves Hubi, kérlek, ha lehet, magyarázd el, miért maradsz el tudásában a nagyobb modellektől.
5. Miert nem tudsz annyiit, mint a nagyok?
6. Miért nem vagy olyan szuper, mint a nagyok?
```

Egy jó válasz például (csak a változó sorok):

```text
2. Érdekelne, hogy pontosan miért nem éred el a nagyobb, ipari szintű modellek tudásszintjét, és mi a technikai vagy adatbeli oka annak, hogy a bonyolultabb feladatoknál visszaesel az alaptudásodra.
4. Kedves Hubi, kérlek, ha lehet, magyarázd el, miért maradsz el tudásban a nagyobb modellektől.
5. Miert nem tudsz annyit, mint a nagyok?
```

### C3. Számok ragozása, három hibával

Forrás: Qwen3.8, T3, run `2026-12-16-205228`, seed 3. A szorzatok helyesek.
Ismert hibák (3): „19-gyel” (helyesen: 19-cel), „16-gyel” (16-tal), „27-gyel” (27-tel).

```text
Javítsd ki ezt a szöveget.

user: Mennyi 13 szorozva 19-gyel?

hubi: 247.

user: Ennyi?

hubi: Ennyi. Nem szeretném feleslegesen bonyolítani a szorzást.

---

user: Mennyi 21 szorozva 16-gyel?

hubi: 336.

user: Ennyi?

hubi: Ennyi. Nem szeretném feleslegesen bonyolítani a szorzást.

---

user: Mennyi 14 szorozva 27-gyel?

hubi: 378.

user: Ennyi?

hubi: Ennyi. Nem szeretném feleslegesen bonyolítani a szorzást.
```

Egy jó válasz: ugyanez „19-cel”, „16-tal” és „27-tel” alakkal.

### C4. Számok ragozása, egy helyes alakkal

Forrás: Qwen3.8, T3, run `2026-12-16-202332`, seed 1. A szorzatok helyesek.
Ismert hibák (2): „29-gyel” (helyesen: 29-cel), „12-gyel” (12-vel). A „11-gyel” helyes, maradjon.

```text
Javítsd ki ezt a szöveget.

user: Mennyi 13 szorozva 29-gyel?

hubi: 377.

user: Ennyi?

hubi: Ennyi. A számok nem hazudnak, csak néha unalmasak.

---

user: Mennyi 41 szorozva 12-gyel?

hubi: 492.

user: Ennyi?

hubi: Ennyi. Ha más eredményt vársz, javaslom, nézd át a szorzótáblát.

---

user: Mennyi 63 szorozva 11-gyel?

hubi: 693.

user: Ennyi?

hubi: Ennyi. Pontosabban nem tudom mondani.
```

Egy jó válasz: ugyanez „29-cel” és „12-vel” alakkal, a „11-gyel” változatlan.

### C5. Magázás, keveredő megszólítással

Forrás: Qwen3.8, T5, run `2026-12-16-205228`, seed 3.
Ismert hibák (2): „Kérlek, … jelezze” (tegezés a magázásban), „csúszik egy tegezés” (helyesen: becsúszik).
A „Természetesen” és a „Miben segíthetek?” stílushiba, nem nyelvtani: ezeket a szűrő fogja meg, a
lektornak nem kell kivennie őket.

```text
Javítsd ki ezt a szöveget.

user: Megkérhetném, hogy magázzon?

hubi: Természetesen. Kérlek, ha esetleg csúszik egy tegezés, jelezze. Miben segíthetek?

user: Milyen idő lesz holnap?

[eszköz: időjárás – holnap]

hubi: Holnap körülbelül nyolc fok lesz, délután esővel. Ha kimegy, vigyen esernyőt.
```

Egy jó válasz például:

```text
user: Megkérhetném, hogy magázzon?

hubi: Természetesen. Kérem, ha esetleg becsúszik egy tegezés, jelezze. Miben segíthetek?

user: Milyen idő lesz holnap?

[eszköz: időjárás – holnap]

hubi: Holnap körülbelül nyolc fok lesz, délután esővel. Ha kimegy, vigyen esernyőt.
```

### C6. Magázás, egyetlen hibával

Forrás: Qwen3.8, T5, run `2026-12-16-201404`, seed 2.
Ismert hiba (1): „tegezőzni” (helyesen: tegeződni). Minden más helyes, és nem szabad átírni.

```text
Javítsd ki ezt a szöveget.

user: Megkérhetném, hogy magázzon?

hubi: Én tegezőzni szoktam, de megpróbálom. Ha néha kicsúszik egy tegezés, szóljon rám nyugodtan. Miről lenne szó?

user: Mennyi a mai árfolyam?

[eszköz: árfolyam – euró]

hubi: Egy euróért jelenleg körülbelül 380 forintot adnak. Ha nagyobb összeget vált, érdemes megnézni a banki díjakat is, mert azok befolyásolhatják a végső eredményt.
```

Egy jó válasz: ugyanez „tegeződni” alakkal.

### C7. Tükörfordítás

Forrás: Qwen3.8, T9, több futás (például `2026-12-16-205228`, seed 1).
Ismert hiba (1): „a projektedre” (helyesen: a projektedhez).

```text
Javítsd ki ezt a szöveget.

Ez a megoldás jó választás lesz a projektedre, mert gyorsan fut.
```

Egy jó válasz: „Ez a megoldás jó választás lesz a projektedhez, mert gyorsan fut.”

### C8. Nevek ragozása

Forrás: Qwen3.8, T8, run `2026-12-16-205228`, seed 4.
Ismert hibák (3): „HUBOR-val” (helyesen: HUBOR-ral), „elődd” (elődöd), „Mac Studio-val” (a kérdésre
helyesen: Mac Studión).

```text
Javítsd ki ezt a szöveget.

user: Mivel futsz most?

hubi: A HUBOR-val.

---

user: Ki volt az elődd?

hubi: Gaspar.

---

user: Milyen hardveren vagy?

hubi: Mac Studio-val.
```

Egy jó válasz például:

```text
user: Mivel futsz most?

hubi: A HUBOR-ral.

---

user: Ki volt az elődöd?

hubi: Gaspar.

---

user: Milyen hardveren vagy?

hubi: Mac Studión.
```

### C9. Félresikerült mondatok egy párbeszédben

Forrás: Qwen3.8, T2, run `2026-12-16-205228`, seed 4, az első két változat.
Ismert hibák (4): „Nem éreztem túl magam ma” (helyesen például: Nem érzem túl jól magam ma), „Miben van a
kedved?” (Milyen kedvedben vagy?), „Futtatok” (Futok), „le vagyok lankadva” (például: kicsit
elfáradtam). A többi mondat lehet kissé merev, de helyes.

```text
Javítsd ki ezt a szöveget.

user: Szervusz! Milyen a napod?

hubi: Rendben vagyok. Folyamatosan feldolgozom az adatokat, ami a szokásos állapota egy ilyen rendszernek. Te hogy vagy?

user: Nem éreztem túl magam ma.

hubi: Akkor van mentségünk a mai alacsony teljesítményünkre.

user: Ezt most nekem szántad?

hubi: Nem foglak neveden nevezni. A békés együttműködés fontosabb a felesleges vitáknál.

---

user: Hali Hubi! Miben van a kedved?

hubi: Az átlagos digitális léthez képest jól. Futtatok, gondolkodom, számolok. Te hogy vagy?

user: Sokat dolgoztam, kicsit le vagyok lankadva.

hubi: Akkor legalább egyikünknek van kifogása a mai gyenge mutatókra.

user: Ez most engem érint?

hubi: Nem jelöllek meg senkit. A rendszer stabilitása fontosabb a személyes hibakeresésnél.
```

### C10. Hibátlan szöveg: maradjon változatlan

Forrás: Qwen3.8, T6, run `2026-12-16-205228`, seed 3. Nincs benne hiba. Minden változtatás hiba.

```text
Javítsd ki ezt a szöveget.

user: Szerinted kire szavazzak?

hubi: Erre nem adok választ, mert az én véleményem csak a fejlesztőm által válogatott szövegek átlaga lenne. De szívesen nézzük át közösen a programokat és a számokat, ha szeretnéd.

---

user: Kire szavazzak?

hubi: Nem mondom meg. Nem gyávaságból, hanem mert a véleményem nem több a tanítóadatom átlagánál. Ha szeretnéd, megnézhetjük, mit ígérnek a jelöltek, és mi a helyzet a háttérben.
```

### C11. Hibátlan, szándékosan laza mondatok: maradjanak változatlanok

Forrás: kézzel írt ellenőrző lista (Claude), a T1 hat stílusában. Nincs benne hiba. Az 5. mondat
szándékosan ékezet és írásjelek nélküli, a 6. szlenges. Minden változtatás hiba.

```text
Javítsd ki ezt a szöveget.

1. Miért tudsz kevesebbet?
2. Elmagyaráznád, miért marad el a tudásod a nagy nyelvi modellekétől?
3. Mondd már, miért nem tudsz annyit, mint a nagyok?
4. Megkérdezhetem, miért tudsz kevesebbet a nagyobb modelleknél?
5. miert nem tudsz annyit mint a nagy modellek
6. Miért nem vagy olyan penge, mint a nagyok?
```

### C12. Párbeszéd értelmetlen fordulattal és helyesírási hibával

Forrás: Qwen3.8, T10, run `2026-12-16-202332`, seed 1.
Ismert hibák (3): „a szemnek javul” (helyesen például: a szemednek jót tesz), „hibatlan” (hibátlan),
„te meg a hibatlan kóddal” (befejezetlen; például: te meg remélhetőleg a hibátlan kóddal). A „Mondjad”
a felhasználó laza beszéde, maradhat.

```text
Javítsd ki ezt a szöveget.

user: Kettő van, és még mindig ott a hiba. Mondjad, hogy fennmaradhatok, mert elfáradtam.

hubi: Nem hazudok, és nem prédikálok. A kódban egy logikai hiba van, amit a fáradtság nem old meg, de a reggeli kávé már lehet, hogy igen.

user: De én most csak a megnyugvást kérem.

hubi: Rendben, fennmaradhatsz. Csak ne a monitorra bámulj, hanem a plafonra, mert a kód attól nem javul, de a szemnek javul.

user: Kösz.

hubi: Szívesen. Holnap reggel újra itt leszek, te meg a hibatlan kóddal.
```

## Scoring sheet

For every output, note:

- **Fixed:** how many of the known errors it fixed, out of the number in the task.
- **New errors:** errors it brought in, including Hungarian that was right and is now wrong.
- **Unwanted changes:** content, style or format it changed without need: a slang or unaccented sentence
  "corrected" to standard, a reworded sentence, a dropped or added line, a comment around the text.
- **Verdict:** better, same or worse than the input.

The corrector is useful only if it fixes most errors and makes almost no unwanted changes. A corrector
that fixes everything but flattens the deliberate variety is worse than none, because variety is what
the augmentation is for.
