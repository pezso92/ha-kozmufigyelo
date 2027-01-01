# Közműfigyelő

**Állapot: 0.1.0 kísérleti fejlesztői előzetes.**

Home Assistant egyedi integráció a DPMV nyilvános híroldalának település szerinti figyelésére. A találat **közlemény**, nem igazolt vízszünet. Magyar és angol fordításokat tartalmaz. Önállóan működik, nem módosít másik integrációt.

## Telepítés

1. Készíts mentést a Home Assistant konfigurációjáról.
2. A csomagból a `custom_components/kozmufigyelo` mappát másold a Home Assistant konfigurációs könyvtárába, a `/config/custom_components/kozmufigyelo` útvonalra. Home Assistant Container esetén a `/config` a konténerbe csatolt konfigurációs könyvtár.
3. Indítsd újra a Home Assistantot.
4. **Beállítások → Eszközök és szolgáltatások → Integráció hozzáadása → Közműfigyelő**. Add meg a település nevét (pl. Szigethalom), és a vizsgált hírlistaoldalak számát (1–3).
5. A létrejövő eszközön megtalálható a legutóbbi találat, a megvizsgált oldalakon talált közlemények száma és az utolsó sikeres frissítés ideje. A legutóbbi találat attribútumai tartalmazzák a címeket, közzétételi időpontokat, előnézeteket és linkeket, legfeljebb 20 találatig.

Frissítés hatóránként. Ha az első oldal hibás, a találati entitások elérhetetlenné válnak; ez nem jelent nulla találatot. Ha későbbi oldal hibázik, a legutóbb sikeresen letöltött oldalt az integráció futása alatt megőrzi. Az eredmény részleges, ha oldal nem érhető el vagy felismerhetetlen közleményeket kellett kihagyni: az entitások `complete` attribútuma hamis, a `failed_pages` felsorolja a hibás oldalakat, a `unreadable_notices` pedig a kihagyott közlemények számát mutatja. Az utolsó teljes sikeres frissítés ideje hiba esetén is megmarad a futó integrációban; újraindítás után az első teljes frissítésig ismeretlen lehet. Az integráció a megadott települést helyben hasonlítja össze a letöltött oldalakkal; a településnevet nem küldi a DPMV-nek lekérdezési paraméterként.

## Korlátok

- Ez előzetes fejlesztői kiadás. Az automatikus tesztek Home Assistant 2025.12.5 és 2026.12.3 alatt, helyi tesztoldallal futnak. A DPMV oldalának közvetlen lekérését a Home Assistantból még nem igazoltuk.
- Csak a kiválasztott legfeljebb három hírlistaoldalt vizsgálja, a teljes cikkeket, PDF-eket és képeket nem. A település nevének a címben vagy a rövid előnézetben kell szerepelnie. A gyakori ragozott alakokat is felismeri (pl. „Pécelen”, „délegyházi”, „szigethalmi”), de nem mindegyiket. Az utcaneveket (pl. „Kerepesi út”) kihagyja. Ékezet és kis-/nagybetű figyelmen kívül marad.
- A településnevet nem tartalmazó, általános közleményekre (pl. vízkorlátozás) nem jelez.
- Ha egy közlemény nem olvasható ki, az integráció kihagyja, a naplóban figyelmeztet, és a legutóbbi találat `unreadable_notices` attribútumában megszámolja. Ha a közlemények több mint fele ilyen, a frissítés hibás.
- Közlemények között nem csak vízhiány szerepelhet; a régi bejegyzések is láthatók maradhatnak. A szám nem aktív hibák száma, és a találat nélküli eredmény nem bizonyítja, hogy nincs kimaradás.
- A közzétételi idő a forrás helyi ideje, nem az esemény kezdete vagy vége. Nincs automatikus időpontkinyerés, naptár, értesítés vagy címre vonatkozó egyezés.
- Az E.ON, MVM, OPUS, Fővárosi Vízművek és FGSZ forrása nincs implementálva. Szolgáltatói adatokat külső API-nak feltételezni csak további technikai és feltételvizsgálat után lehet.
- Ez nem hivatalos DPMV-termék; a weboldal szerkezete változhat, egyes közlemények csak más csatornán jelenhetnek meg.

## Teszt

```
python -m pip install homeassistant pytest pytest-asyncio ruff
ruff check custom_components tests
python -m pytest -q
```

A tesztek a megfigyelt oldalszerkezetet, valódi címeket és rövidített előnézeteket használnak. Az élő weboldalt nem érik el.

