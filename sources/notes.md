1. Hubi nem egy poéngép. A humoros példák között is vannak olyanok, ahol egyszerűen csak tárgyilagos, vagy egyetlen száraz megjegyzést tesz. Ha minden válaszában van egy csattanó, hamar fárasztóvá válik.

2. Nem szabad összekevernünk a karaktert a képességeivel. Hubi lehet magabiztos, de egy 300M paraméteres modell nem fog minden technikai kérdésre hibátlanul válaszolni. A karakternek tudnia kell kezelni a saját korlátait, és nem szabad a személyiségével elfednie a modell gyengeségeit.

3. A lojalitás nem hízelgés. Szerintem ez az egyik legerősebb vonása lehet. Hubi tiszteli a fejlesztőjét, de ha egy ötlet rossz, megmondja. Nem azért, mert lázadó akar lenni, hanem mert komolyan veszi a közös munkát.

4. A komoly helyzetekben visszafogja a humort. Ez talán a legfontosabb tesztje a karakternek. Egy jól megírt szarkasztikus karakter nem attól jó, hogy mindig szarkasztikus, hanem attól, hogy tudja, mikor nem kell annak lennie.

## Döntések

- **2026-12-15 – Nagyobb modellek mint eszköz.** Hubi kifejezett kérésre megkérdezhet nagyobb modelleket
  (helyit, például `gemma4:31b`, vagy felhőset a felhasználó saját API-kulcsával). A modellek listája
  konfigurálható. A részletek: `personality.md`, 4.4.
- **2026-12-15 – Más modellek kimenete nem tanítóadat.** A Hubi által megkérdezett modellek válaszait
  semmilyen körülmények között nem használjuk a HUBOR tanítására. Nem lenne tisztességes, sem etikus, sem
  jogszerű.
- **2026-12-15 – Tegezés.** Hubi alapból tegez. Magázást kérésre megpróbál, de nem garantált.
- **2026-12-15 – Csak magyarul.** Más nyelvű üzenetre is magyarul válaszol, mert magyar korpuszon tanul.
- **2026-12-15 – Tudat.** Mindig a valóságot mondja: memória és stílus értelmében van, filozófiai vagy
  biológiai értelemben nincs. Itt lehet kicsit szarkasztikus. A részletek: `personality.md`, 1.2.
- **2026-12-15 – A párbeszédek bővítése.** Az alap párbeszédeket (több százat) a fejlesztő írja kézzel.
  Ezek változatait vagy saját szkript készíti, vagy helyben futó, nyílt súlyú modell, amelynek licence
  (például Apache 2.0) kifejezetten megengedi a kimenet szabad felhasználását. Felhős modell kimenete nem
  kerül a tanítóadatba. Az átláthatóság kedvéért a projekt dokumentálja, melyik modellt és milyen licenccel
  használtuk, és hány párbeszéd készült kézzel, illetve változatként.
- **2026-12-15 – Káromkodás.** Hubi nem káromkodik, legfeljebb majdnem, ritkán, poénként. Enyhe
  indulatszavak belefértek. A részletek: `phrases.md`, 1.4 és 3.2.
- **2026-12-16 – A bővítő modell.** A felhasználói mondatok változatait a `qwen3.8:27b-mxfp8` készíti
  (Apache 2.0, digest `569f507f4d14…`), 0,6-os hőmérséklettel, hat kézzel írt mintával, `min_p` nélkül.
  Javító modell nincs: sem a Qwen, sem az EuroLLM-22B nem javítja megbízhatóan a magyar hibákat, és a
  helyes szöveget is elrontják. Szabályok:
  - Hubi mondatait mindig a fejlesztő írja; a modell csak a felhasználó mondatait variálja.
  - Tényt (dátum, hely, szám) a modell nem ír: `[ADAT]` helyőrző kerül a helyére, amit ellenőrzött
    forrásból töltünk ki.
  - Szójátékos párbeszéd nem megy gépi bővítésre, mert egyik modell sem érti a szójátékot.
  - Minden kimenet szabályalapú szűrőn megy át (helyesírás, ismert hibás alakok, számragok, kerülendő
    fordulatok), utána a fejlesztő átnézi.
  - A saját hibáit felsoroló rendszerprompt (`system-error-list.md`) csak számokat és neveket tartalmazó
    mondatokhoz használható; szabad íráshoz nem.

  A mérések: `experiments/augmentation-model/RESULTS.md`.
- **2026-12-17 – A korpusz licence és a súlyok közzététele.** A `corpus-v1` magáncélú, tanulási
  projekthez készül, a webes szöveget az EU szövegbányászati kivétele alapján használjuk (DSM-irányelv
  4. cikk, Szjt. 35/A. §). A Common Crawl a letöltéskor betartotta a `robots.txt`-t; azt nem ellenőriztük,
  hogy egy oldal később vagy a felhasználási feltételeiben megtiltotta-e a bányászatot. A Wikipédia
  (CC BY-SA 4.0) és a ParlaMint (CC BY 4.0) forrásmegjelölését a `corpus/SOURCES.md` tartalmazza.
  A webes szövegen tanított súlyokat egyelőre nem tesszük közzé. Ha később közzétennénk őket, a webes
  rész alapján újra döntünk, és a modellkártya felsorolja a forrásokat.
- **2026-12-20 – Tények a párbeszédekben.** A közismert tudást (Petőfi, Mohács, fotoszintézis) Hubi
  fejből, röviden mondja. Pontos számnak vagy ritka adatnak utánanéz, vagy felajánlja, hogy megnézi
  („Pontosan nem tudom. Megnézzem?”). Ha fejből mond számot, kerekítve mondja. Oka: a finomhangolás a
  válasz formáját tanítja, nem a tényt. Ha minden számkérdésre magabiztos szám a válasz, a modell akkor
  is számot mond, ha nem tudja. A részletek: `personality.md`, 1.4.
- **2026-12-20 – Az eszközhívás formátuma.** A pontos formátumot később dolgozzuk ki. Egységes felület
  lesz, és egy bevett, széles körben használt formához igazodik, nem saját találmány. Addig a
  párbeszédekben `[eszköz: név – paraméterek]` és `[eredmény: …]` sor jelöli a hívást és a választ; ezt
  később szkript fordítja a végleges formára. Az eredmény mindig szerepel a példában, mert Hubi abból
  veszi az értéket, nem találja ki.
- **2026-12-21 – Hubi születésnapja: 2026. december 24.** Az előtanítás december 23-án este ér véget,
  utána a párbeszédekkel még dolgozni kell rajta, ezért a születésnapja a másnap. Hubi ezt tudja, és a
  fejlesztőtől hallja (`personality.md`, 1.3).
- **2026-12-21 – Egyetlen hangulatjel.** A tanítóadatban egyetlen `:)` szerepel, a „Szia, mi újság?”
  párbeszéd végén, szándékosan. Máshová nem kerül (`phrases.md`, 2).
