# HUBOR: összefoglaló

Lezárva 2026. december 24-én. Az angol változat: [SUMMARY.md](SUMMARY.md).

## A kérdés és a válasz

A HUBOR azt akarta kideríteni, mennyire lehet jó egyetlen dologban, a magyar nyelvben egy kis
nyelvi modell, amelyet a nulláról, egyetlen Mac Studión tanítunk. A válasz egy 336 millió paraméteres,
6,7 milliárd tokenen tanított modellre:

- **Jól beszél magyarul.** A toldalékok, az egyeztetés, a szórend és az írásjelek helyesek, a
  folytatott szövegben és a beszélgetésben egyaránt: az első finomhangolás vak visszajátszásában 64
  generált válaszban 2 nyelvtani hiba volt.
- **Nem gondolkodik.** Elveszíti a fonalat, a felhasználó nevében beszél, tényeket talál ki, és egyetlen
  helyes eszközhívást sem tesz. A nyelvtan olcsón jött, az értelem nem.

A projekt célja, egy jól beszélő magyar modell, teljesült. A rá épülő ágens, Hubi, nem készült el: 336
millió paraméter és 241 párbeszéd nem elég egy olyan karakterhez, amely követi a beszélgetést és
eszközöket használ.

## Mi készült el

| Rész | Eredmény | Hol van |
|---|---|---|
| Hubi karaktere | személyiség, kifejezések, szójegyzék, helyzetek, 241 kézzel írt párbeszéd (200 beszélgetés, 41 eszközhasználati; 44 párbeszédben 59 eszközhívás) | `sources/` |
| Számítási keret | az M5 Max (64 GB) a 336M modellt másodpercenként 16 300 tokennel tanítja: 6,7 milliárd token nagyjából 5 nap | `experiments/compute-budget/` |
| Korpusz (`corpus-v1`) | 12,5 milliárd karakter, 1,72 milliárd szó, 2,88 milliárd token: FineWeb2-HQ webes szöveg (3,5 millió dokumentum), Wikipédia (395 ezer cikk), ParlaMint (565 ülés); tisztítva, szűrve, duplikátumok nélkül, a napi belpolitikai hírek nélkül | `corpus/`, `experiments/corpus-*/` |
| Tokenizáló (`hubor-v1`) | bájtszintű BPE, 32 768 token; négyórás tanítás után a 16k-s változattal zajon belül egyenlő (0,0019 bit karakterenként), és 10%-kal több szöveg fér el vele | `tokenizer/`, `experiments/tokenizer/` |
| Modell | kézzel írt, Llama-felépítésű dekóder MLX-ben: 337,7 millió paraméter, 24 réteg, 1024-es szélesség, 1024 tokenes kontextus | `model/` |
| Előtanítás | 6,70 milliárd token 114,8 óra alatt (2026. december 19–23.), megállás nélkül; **0,937 bit karakterenként** a félretett szövegeken (web 0,982, Wikipédia 0,912, ParlaMint 0,815) | `experiments/pretrain-336m/` |
| Finomhangolás | három próba a párbeszédeken; a félretett veszteség 3,75-ről 2,46 natra csökkent tokenenként; a beszélgetés- és eszközformátum működik, a tartalom nem | `experiments/sft-trial/` |
| Nagy modellek segítőként | a Qwen3.8 27B, a Gemma 4 31B és az EuroLLM 22B vak tesztje párbeszéd-változatok írására és magyar szöveg javítására | `experiments/augmentation-model/` |

## A finomhangolás számokban

A 12 félretett párbeszéd (Hubi 32 megszólalása) vak visszajátszása, válaszonként 1-től 5-ig pontozva:

| | Természetes magyar | Hubi hangja | Illik a helyzethez | Nyelvtani hibák | Helyes eszközhívások |
|---|---|---|---|---|---|
| első próba, két változat | 3,03 és 3,06 | 1,62 és 1,66 | 1,53 és 1,56 | 0 és 2 | 5-ből 0 |

A nyelvi pontszámot a tartalom húzza le, nem a nyelvtan: gördülékeny mondatok, amelyek nem a kérdésre
felelnek. A harmadik próba után minden megjelenő hívásban jó sorrendben van a két címke, és a JSON is
érvényes, de a hívások rossz helyen jönnek, ismeretlen eszközzel vagy egy másik eszköz paramétereivel,
és az 5 várt hívásból egy sem lett helyes.

## Mit tanultunk

1. **A nyelvtan az olcsó rész.** Egy 336M-es modell paraméterenként nagyjából 20 tokenből teljesen
   megtanulja a magyar alaktant. A szerepek szétválasztásához, a témánál maradáshoz és ahhoz, hogy mikor
   kell eszközt hívni, sokkal nagyobb modell vagy sokkal több példa kell.
2. **Az előtanításban soha nem látott tokeneknek kezdőérték kell.** A súlycsökkentés (weight decay)
   nullára zsugorította a bemeneti soraikat, a 63 nem használt kimeneti sort pedig egyetlen vektorba húzta
   össze, így a `<tool_call>`, a `</tool_call>` és az `<|im_end|>` nem különült el. Ha a betűzésük
   átlagából és egy véletlen részből indulnak, a formátum rendbe jön; egy új előtanításban ki kell őket
   hagyni a súlycsökkentésből.
3. **241 párbeszéden két-három menet után jön a túltanulás.** A negyedik menetre a tanító veszteség a
   félretett veszteség ötödére esik. Azt, hogy mikor és milyen paraméterekkel kell eszközt hívni, 59
   példából nem lehet megtanulni.
4. **A késői munkát a lecsengés végzi.** A bemelegítés–állandó–lecsengés ütemezésben a lépések utolsó
   15%-a, csökkenő tanulási rátával, 0,10 bitet hozott karakterenként; az állandó szakasz utolsó milliárd
   tokenje 0,004-et.
5. **A nagy többnyelvű modellek sem írnak megbízhatóan magyarul.** A Gemma 4 minden hőmérsékleten
   nem létező szavakat gyárt, a Qwen3.8 tükörfordításokat és rossz számtoldalékokat ír, és egyik sem javít
   megbízhatóan magyar szöveget. A legfontosabb hibákat (számtoldalékok, ismert rossz alakok) szabályok
   jobban kiszűrik, mint egy modell.
6. **Megéri előre leírni, mit várunk.** A várakozások nagyjából fele nem jött be, mindkét irányban, és
   minden tévedés rámutatott valamire: a címkék összeomlására, a lecsengés értékére, a tartalom
   veszteségének nagyságára.

## A nagy modellekkel szemben

A 10. fázis első része azt mérte, mennyire jól jósolja meg egy modell a magyar szöveget, bit/karakterben
(a kisebb a jobb). A mérés olyan Wikipédia-cikkeken készült, amelyek minden összevetett modellnél
újabbak, valamint félretett webes, wikipédiás és ParlaMint-szövegen (`experiments/compare-bpc/RESULTS.md`):

| Modell | Friss Wikipédia | Web | ParlaMint |
|---|---|---|---|
| Gemma 4 31B (alapmodell, 8 bites) | **0,670** | **0,775** | **0,715** |
| Gemma 4 12B (alapmodell) | 0,843 | 0,921 | 0,839 |
| HUBOR 336M | 0,873 | 0,980 | 0,820 |
| Qwen3.8 27B (chatre tanított, 8 bites) | 0,962 | 1,103 | 1,054 |
| HUBOR 125M | 1,089 | 1,160 | 0,974 |

- A HUBOR nagyjából olyan jól olvas magyarul, mint a Gemma 4 12B, egy 35-ször nagyobb modell, a
  parlamenti beszédeken pedig jobb is nála. A Qwen3.8 27B-t mindenhol megveri, bár a Qwennek nincs
  alapmodellje, és a chatre tanítás itt hátrányt jelent neki. A Gemma 4 31B egyértelműen jobb, 0,2
  bit/karakterrel.
- A 2026. december 17-i két hipotézis közül Claude-é (a nagy modellek összességében jobbak) a legjobb
  nagy modellre igaz, a fejlesztőé a gyengébbekkel szemben áll meg.
- Nincs jele annak, hogy a nagy modellek olvasták volna a tesztszöveget, és a 8 bites kvantálás nem
  okoz mérhető veszteséget.
- Ez az olvasást méri, nem az írást. Azt, hogy a HUBOR saját magyarsága helyesebb-e egy nagy
  modellénél (a 10. fázis második része, az írt válaszok vak értékelése), nem mértük meg.

## Mi maradt nyitva

- A 10. fázis második része, az írt válaszok vak összevetése egy nagy modellével, nem készült el.
- A karakterteszt (2. fázis), az ágens (6. fázis), az Ollama-export (7. fázis) és a változatok szűrője
  (1. fázis) nem készült el.
- A `corpus-v1` ismert hibája (wikijelölés a Wikipédia-dokumentumok 1,83%-ában) javítatlan maradt, mert
  nem jött második előtanítás.
- A súlyok nem nyilvánosak, a 2026. december 17-i döntés szerint.

## Hol vannak az adatok

A kód, a források, az eredmények és a naplók ebben a tárolóban vannak. A korpusz, a tokenfolyamok, a
mentések és a finomhangolt változatok rajta kívül, a `~/data/hubor/` alatt: az alapmodell a
`work/pretrain/336m-v1/` mappában (`snapshots/final`, `checkpoints/step-102234`, `decay-start`), a
finomhangolási futások a `work/finetune/` mappában.
