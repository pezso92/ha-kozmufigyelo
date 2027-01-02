# Közműfigyelő

**Magyar** | [English](README.en.md)

[![Ellenőrzés](https://github.com/pezso92/ha-kozmufigyelo/actions/workflows/validate.yml/badge.svg?branch=main)](https://github.com/pezso92/ha-kozmufigyelo/actions/workflows/validate.yml)
[![Home Assistant 2025.12+](https://img.shields.io/badge/Home%20Assistant-2025.12%2B-18BCF2?logo=homeassistant&logoColor=white)](https://www.home-assistant.io/)
[![Marketplace: egyedi tároló](https://img.shields.io/badge/Marketplace-egyedi%20t%C3%A1rol%C3%B3-41BDF5)](https://www.home-assistant.io/integrations/marketplace/)
[![Licenc: MIT](https://img.shields.io/badge/licenc-MIT-green)](LICENSE)

Magyar közműszolgáltatók nyilvános közleményei a Home Assistantban, településre szűrve. Jelenleg a **DPMV** (Dél-Pest Megyei Víziközmű Szolgáltató Zrt.) híroldalát figyeli.

> [!WARNING]
> **Fontos tudnivaló (0.1.2).** A találat közlemény, nem igazolt vízszünet, és a találat hiánya sem jelenti, hogy nincs kimaradás. Fontos ügyben mindig a szolgáltató tájékoztatása az irányadó.

## Mit tud?

- **Településfigyelés:** a közlemények címében és rövid előnézetében keresi a megadott települést.
- **Magyar ragozás:** a gyakori alakokat is felismeri, például „Pécelen”, „délegyházi”, „szigethalmi”. Az olyan utcanevek, mint a „Kerepesi út”, nem számítanak találatnak.
- **Értesíthető:** új közleménykor eseményt küld, amelyre automatizmust építhetsz.
- **Több település:** mindegyik külön eszközként vehető fel.
- **Hibajelzés:** az első oldal hibájánál a találati szenzorok elérhetetlenek, a korábbi teljes letöltés időpontja látható marad.
- **Helyi szűrés:** a település nevét nem küldi el a szolgáltatónak.
- **Nincs külső függőség**, fiók vagy API-kulcs.

## Telepítés

Home Assistant 2025.12 vagy újabb szükséges.

### Marketplace (Home Assistant 2026.11 vagy újabb)

1. Nyisd meg a **Beállítások → Marketplace** oldalt, majd válaszd a jobb felső sarokban a **Hozzáadás linkről** (Add from link) lehetőséget.
2. Csatlakoztasd a GitHub-fiókodat, ha a Home Assistant kéri. Add meg a `https://github.com/pezso92/ha-kozmufigyelo` címet. Ha szükséges, válaszd az **Integráció** típust, majd add hozzá.
3. Nyisd meg a **Közműfigyelő** adatlapját, telepítsd, majd indítsd újra a Home Assistantot.

Korábbi Home Assistant-verzión a kézi telepítés is használható.

### Kézi telepítés

1. Másold a `custom_components/kozmufigyelo` mappát a Home Assistant konfigurációs könyvtárának `custom_components` mappájába. Home Assistant Container esetén ez a `/config` alá csatolt könyvtár.
2. Indítsd újra a Home Assistantot.

## Beállítás

**Beállítások → Eszközök és szolgáltatások → Integráció hozzáadása → Közműfigyelő**

| Mező | Leírás |
| --- | --- |
| Település neve | Például `Szigethalom`. Az ékezet, valamint a kis- és nagybetű nem számít. |
| Vizsgált oldalak száma | 1–3 hírlistaoldal, alapértelmezetten 3. Egy oldalon jellemzően 10 közlemény van. |

A vizsgált oldalak számát később a település bejegyzésénél lévő **fogaskerék** ikonnal módosíthatod. A település és a megjegyzett közlemények megmaradnak.

## Saját dashboard-kártya

A [Markdown-kártya mintája](examples/dashboard-card.yaml) automatikusan megkeresi a Közműfigyelő településeit, és hivatkozással listázza a legutóbbi találatokat. A dashboard szerkesztésénél adj hozzá egy Markdown-kártyát, majd a kódszerkesztőbe másold a fájl tartalmát.

A mintában a `towns` üres listája minden beállított települést megjelenít. Írj bele pontos településneveket a szűréshez, például `['Szigethalom', 'Pécel']`. Így egy korábbi, azonos településhez tartozó duplikátumot is kihagyhatsz. A `max_items` értéke a településenként megjelenített találatok számát szabályozza, legfeljebb 20-ig.

Az integráció elérhetetlenségre és hiányos listára is figyelmeztet. A kártya közleményeket mutat, a szolgáltatáskiesést nem igazolja.

Az új beállításoknál az ékezetes és ékezet nélküli településnév azonosnak számít. Ha korábban mindkettőt felvetted, mindkét bejegyzés megmarad. Az egyiket szükség esetén kézzel távolíthatod el.

**Frissítés és visszaállítás**

A 0.1.2 a településazonosítókat a helyükön migrálja. A 0.1.1-re történő egyszerű visszaváltás migrációs hibát okozhat. Frissítés előtt készíts Home Assistant biztonsági mentést. Visszaállításhoz a frissítés előtti mentést használd.

## Szenzorok

| Szenzor | Tartalom |
| --- | --- |
| Legutóbbi találat | A legfrissebb illeszkedő közlemény címe. Attribútumai legfeljebb 20 közlemény címét, linkjét, közzétételi idejét és előnézetét tartalmazzák. |
| Közleménytalálatok száma | Az illeszkedő közlemények száma a vizsgált oldalakon. Nem az aktív hibák száma. |
| Utolsó sikeres frissítés | A legutóbbi sikeres lekérdezés ideje. |

Az adatok 6 óránként frissülnek.

Ha egy későbbi oldal nem érhető el, a korábban letöltött oldalt a futás idejére megőrzi. Az eredmény ilyenkor vagy kihagyott közlemény esetén hiányos: `complete: false`; a `failed_pages` a hibás oldalakat sorolja fel. A `checked` az összes oldal legutóbbi sikeres letöltésének ideje, nem garantálja minden közlemény olvashatóságát. Újraindítás után az ideiglenes oldaltár és az időpont törlődik.

## Új közlemény esemény

Az **Új közlemény** eseményentitás minden új, a településre illeszkedő közleménynél egyszer jelez. Attribútumai: `town`, `title`, `url`, `published_local`, `excerpt`.

- Az első beolvasás nem küld eseményt, csak megjegyzi a már meglévő közleményeket.
- A megjegyzett állapot túléli az újraindítást. A leállás alatt megjelent közleményeket indulás után jelzi, ha még szerepelnek a vizsgált oldalakon.
- Egy helyreállt oldalról előkerülő régi közlemény nem számít újnak.
- Hibás oldal vagy olvashatatlan közlemény esetén az események időhatára nem lép előre. Így a később helyreálló találat még jelezhető.
- A jelzés akár 6 órát késhet. Azonos URL és változatlan közzétételi idő mellett a szöveg módosítása nem jelez újra.
- A küszöbbel azonos vagy annál régebbi időbélyegű közlemény nem vált ki eseményt. Az azonos percben közzétett új hír így kimaradhat.
- A felismert találatok tartós várólistára kerülnek, és az esemény elküldése után törlődnek róla. Ha a HA a jelzés és a törlés között leáll, az adott jelzés megismétlődhet.

```yaml
alias: Új vízszolgáltatói közlemény
mode: queued
triggers:
  - trigger: state
    entity_id: event.dpmv_pecel_uj_kozlemeny
    not_from: unavailable
    not_to:
      - unavailable
      - unknown
actions:
  - action: notify.mobile_app_telefonom
    data:
      title: "{{ trigger.to_state.attributes.title }}"
      message: "{{ trigger.to_state.attributes.excerpt or 'Részletek a linken.' }}"
      data:
        url: "{{ trigger.to_state.attributes.url }}"
        clickAction: "{{ trigger.to_state.attributes.url }}"
```

A `mode: queued` azért kell, hogy egyszerre több új közleménynél mindegyikről kapj értesítést.

Ha a helyi tárolás hibás, a találati szenzorok tovább frissülnek. A `notice_storage_available` attribútum ilyenkor hamis, az események mentését a következő lekérdezés újrapróbálja. A lemezhiba alatt a forrásból eltűnő hírek kimaradhatnak.

## Ikonok

A Közműfigyelő saját, cseppbe rajzolt szem ikont használ. A helyi integrációikon Home Assistant 2026.3-tól jelenik meg. A szenzorok és az esemény külön Material Design ikonokat kapnak. Az ikon a projekt jelképe, nem a DPMV hivatalos emblémája.

## Példakártya

Az entitásazonosítót cseréld a sajátodra.

```yaml
type: markdown
title: Vízszolgáltatói közlemények
content: |-
  {% set items = state_attr('sensor.dpmv_pecel_legutobbi_talalat', 'notices') %}
  {% if state_attr('sensor.dpmv_pecel_legutobbi_talalat', 'complete') == false %}
  ⚠️ Az eredmény hiányos vagy részben korábbi adatokat tartalmaz.
  {% endif %}
  {% if items is none %}A forrás most nem elérhető.
  {% elif not items %}Nincs találat a vizsgált oldalakon.
  {% else %}{% for n in items[:5] %}
  - [{{ n.title }}]({{ n.url }}) ({{ n.published_local }})
  {% endfor %}{% endif %}
```

## Korlátok

- A teljes cikkeket, PDF-eket és képeket nem vizsgálja, csak a címet és a rövid előnézetet.
- A településnevet nem tartalmazó, általános közleményekre, például egy vízkorlátozási felhívásra, nem jelez.
- Nem minden ragozott alakot ismer fel.
- A régi közlemények is láthatók maradnak, amíg a vizsgált oldalakon szerepelnek.
- A közzétételi idő nem az esemény kezdete vagy vége.
- Ha egy közlemény nem olvasható ki, kihagyja, a naplóban figyelmeztet, és az `unreadable_notices` attribútumban megszámolja. Ha több az olvashatatlan közlemény, mint a kiolvasott, a frissítés hibás.
- Egy felhasználói visszajelzés szerint a 0.1.1 verzióval, valódi Home Assistantban Pécelre 8 találat érkezett. Az éles újközlemény-esemény még nincs igazolva.
- A 0 találat elírást vagy a DPMV ellátási területén kívüli települést is jelenthet. Az integráció nem ellenőrzi a szolgáltatási területet.

## Adatvédelem

Az integráció csak a DPMV nyilvános hírlistáját kéri le. A szolgáltató, mint minden weboldal, látja a kérést küldő IP-címet. A beállított település neve a Home Assistantban marad.

## További szolgáltatók

Más víz-, áram- és gázszolgáltatók forrásait még vizsgáljuk, egyik sincs megvalósítva. A felmérés a [FORRASOK.md](FORRASOK.md) fájlban olvasható.

## Hibabejelentés és fejlesztés

Hibát és ötletet a [GitHub Issues](https://github.com/pezso92/ha-kozmufigyelo/issues) oldalon várunk. Írd meg a Home Assistant verzióját, a település nevét és a kapcsolódó naplóbejegyzést.

```sh
python -m pip install homeassistant pytest pytest-asyncio ruff
ruff check custom_components tests
python -m pytest -q
```

A tesztek valódi Home Assistantot indítanak helyi tesztoldallal, az élő weboldalt nem érik el.

## Licenc

[MIT](LICENSE). A licenc a kódra vonatkozik, a DPMV közleményeinek tartalmára nem. Ez egy független projekt, a DPMV-vel nem áll kapcsolatban.
