# Közműfigyelő

**Állapot: 0.1.0 kísérleti fejlesztői előzetes.**

Home Assistant egyedi integráció a DPMV nyilvános híroldalának település szerinti figyelésére. A találat **közlemény**, nem igazolt vízszünet. Magyar és angol fordításokat tartalmaz. Önállóan működik, nem módosít másik integrációt.

## Telepítés

1. Készíts mentést a Home Assistant konfigurációjáról.
2. A csomagból a `custom_components/kozmufigyelo` mappát másold a Home Assistant konfigurációs könyvtárába, a `/config/custom_components/kozmufigyelo` útvonalra. Home Assistant Container esetén a `/config` a konténerbe csatolt konfigurációs könyvtár.
3. Indítsd újra a Home Assistantot.
4. **Beállítások → Eszközök és szolgáltatások → Integráció hozzáadása → Közműfigyelő**. Add meg a település nevét (pl. Szigethalom), és a vizsgált hírlistaoldalak számát (1–3).
5. A létrejövő eszközön megtalálható a legutóbbi találat, a megvizsgált oldalakon talált közlemények száma és az utolsó sikeres frissítés ideje. A legutóbbi találat attribútumai tartalmazzák a címeket, közzétételi időpontokat, előnézeteket és linkeket, legfeljebb 20 találatig.

Frissítés hatóránként. Az első oldal hibája esetén a találati entitások elérhetetlenné válnak; ez nem jelent nulla találatot. Ha csak egy későbbi oldal hibázik, az elérhető oldalak eredménye részleges: az entitások `complete` attribútuma hamis, a `failed_pages` felsorolja a hibás oldalakat. A találatok száma ilyenkor csak az elért oldalakra vonatkozik. Az utolsó teljes sikeres frissítés ideje hiba esetén is megmarad a futó integrációban; újraindítás után az első teljes frissítésig ismeretlen lehet. Az integráció a megadott települést helyben hasonlítja össze a letöltött oldalakkal; a településnevet nem küldi a DPMV-nek lekérdezési paraméterként.

## Korlátok

- Ez előzetes fejlesztői kiadás; valódi Home Assistant-példányon és közvetlen élő HTTP-lekéréssel még nem teszteltük.
- Csak a kiválasztott legfeljebb három hírlistaoldalt vizsgálja, a teljes cikkeket, PDF-eket és képeket nem. A település nevének a címben vagy a rövid előnézetben külön szóként kell szerepelnie; ragozott melléknévi alakok (pl. „szigethalmi”) nem garantáltak. Ékezet és kis-/nagybetű figyelmen kívül marad.
- Közlemények között nem csak vízhiány szerepelhet; a régi bejegyzések is láthatók maradhatnak. A szám nem aktív hibák száma, és a találat nélküli eredmény nem bizonyítja, hogy nincs kimaradás.
- A közzétételi idő a forrás helyi ideje, nem az esemény kezdete vagy vége. Nincs automatikus időpontkinyerés, naptár, értesítés vagy címre vonatkozó egyezés.
- Az E.ON, MVM, OPUS, Fővárosi Vízművek és FGSZ forrása nincs implementálva. Szolgáltatói adatokat külső API-nak feltételezni csak további technikai és feltételvizsgálat után lehet.
- Ez nem hivatalos DPMV-termék; a weboldal szerkezete változhat, egyes közlemények csak más csatornán jelenhetnek meg.

## Teszt

A projekt gyökeréből: `python3 -m unittest discover -s tests -v`. A tesztek szintetikus példákon ellenőrzik a kinyerést és a hibás forrást; nem helyettesítik a Home Assistanton végzett integrációs tesztet.
