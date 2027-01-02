# Közműfigyelő

**Magyar** | [English](README.en.md)

[![Ellenőrzés](https://github.com/pezso92/ha-kozmufigyelo/actions/workflows/validate.yml/badge.svg?branch=main)](https://github.com/pezso92/ha-kozmufigyelo/actions/workflows/validate.yml)
[![Home Assistant 2025.12+](https://img.shields.io/badge/Home%20Assistant-2025.12%2B-18BCF2?logo=homeassistant&logoColor=white)](https://www.home-assistant.io/)
[![Marketplace: egyedi tároló](https://img.shields.io/badge/Marketplace-egyedi%20t%C3%A1rol%C3%B3-41BDF5)](https://www.home-assistant.io/integrations/marketplace/)
[![Licenc: MIT](https://img.shields.io/badge/licenc-MIT-green)](LICENSE)

Értesítés a Home Assistantban, ha a vízszolgáltatód új közleményt ad ki a településedről. Jelenleg a **DPMV** (Dél-Pest Megyei Víziközmű Szolgáltató Zrt.) híroldalát figyeli.

[Telepítés](#telepítés) · [Beállítás](#beállítás) · [Értesítés](#értesítés-új-közleményről) · [Kártya](#dashboard-kártya) · [Korlátok](#korlátok)

> [!WARNING]
> A találat közlemény, nem igazolt vízszünet, és a találat hiánya sem jelenti, hogy nincs kimaradás. Fontos ügyben mindig a szolgáltató tájékoztatása az irányadó.

## Mit tud?

- **A településedre szűr.** A közlemények címében és előnézetében keres, és a gyakori ragozott alakokat is felismeri, például „Pécelen” vagy „délegyházi”. Az olyan utcanevek, mint a „Kerepesi út”, nem számítanak találatnak.
- **Új közleménykor jelez.** Eseményt küld, amelyre telefonos értesítést építhetsz.
- **A település nélküli közleményeket is mutatja.** Ilyen például egy általános vízkorlátozási felhívás. Külön szenzort kapnak, így nem keverednek a településed találataival.
- **Kész kártyát ad** a dashboardra, több településhez is.
- **Jelzi, ha a forrás hibás**, ilyenkor nem mutat félrevezető nullát.
- **Helyben szűr.** A település nevét nem küldi el a szolgáltatónak, és nem kell hozzá fiók vagy API-kulcs.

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
| Település neve | Válassz a listából, vagy írj be másikat. Az ékezet, valamint a kis- és nagybetű nem számít. A listán kívüli nevet megerősítés után veszi fel. |
| Vizsgált oldalak száma | 1–3 hírlistaoldal, alapértelmezetten 3. Egy oldalon jellemzően 10 közlemény van. |

Több települést is felvehetsz, mindegyik külön eszköz lesz. A bejegyzésnél lévő **fogaskerékkel** később módosíthatod az oldalak számát, és bekapcsolhatod az eseményt a település nélküli közleményekre is.

<details>
<summary><b>A DPMV ellátási területe (20 település)</b></summary>

Áporka, Délegyháza, Dunavarsány, Ecser, Felsőpakony, Gyál, Inárcs, Kerepes, Kiskunlacháza, Kistarcsa, Maglód, Majosháza, Ócsa, Pécel, Péteri, Szigethalom, Szigetszentmárton, Taksony, Üllő, Vecsés

Forrás: [DPMV, Szolgáltatási terület](https://dpmv.hu/tarsasagunkrol/szolgterulet), 2027. január 2-i állapot.

</details>

## Szenzorok

Az adatok 6 óránként frissülnek.

| Szenzor | Tartalom |
| --- | --- |
| Legutóbbi találat | A településedet megnevező legfrissebb közlemény címe. |
| Közleménytalálatok száma | Az illeszkedő közlemények száma a vizsgált oldalakon. Nem az aktív hibák száma. |
| Település nélküli közlemény | A legfrissebb olyan közlemény címe, amelyben az integráció nem ismert fel ellátott települést. Lehet vízkorlátozás, de nyitvatartás vagy számlázás is. |
| Utolsó sikeres frissítés | Az összes vizsgált oldal legutóbbi sikeres letöltésének ideje. |

A Legutóbbi találat és a Település nélküli közlemény attribútumai legfeljebb 20 közlemény címét, linkjét, közzétételi idejét és előnézetét tartalmazzák.

<details>
<summary><b>Mi történik, ha a forrás hibás?</b></summary>

- Az első oldal hibájánál a találati szenzorok elérhetetlenek, az utolsó sikeres frissítés ideje látható marad.
- Egy későbbi oldal hibájánál a korábban letöltött tartalmát használja. Ez a tár újraindításkor törlődik.
- Hiányos eredménynél a `complete` attribútum hamis, a `failed_pages` a hibás oldalakat sorolja fel, az `unreadable_notices` az olvashatatlan közleményeket számolja.
- Ha több az olvashatatlan közlemény, mint a kiolvasott, a frissítés hibás.

</details>

## Értesítés új közleményről

Az **Új közlemény** eseményentitás minden új, a településedre illeszkedő közleménynél egyszer jelez. Az első beolvasás csak megjegyzi a meglévő közleményeket. A telefonos értesítéshez cseréld ki az entitás és az értesítési művelet nevét a sajátodra:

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

Ha bekapcsoltad a település nélküli közleményeket is, ezeknél az `event_type` attribútum értéke `general_notice`, a településedre illeszkedőknél `new_notice`. A többi attribútum: `town`, `title`, `url`, `published_local`, `excerpt`.

<details>
<summary><b>Mikor jelez, és mikor nem?</b></summary>

- A jelzés akár 6 órát késhet.
- A leállás alatt megjelent közleményeket indulás után jelzi, ha még szerepelnek a vizsgált oldalakon.
- Hibás oldal vagy olvashatatlan közlemény után a helyreálló új találat még jelezhető, a régi közlemény nem számít újnak.
- Azonos link és változatlan közzétételi idő mellett a szöveg módosítása nem jelez újra.
- A már megjegyzett időhatárral azonos percben közzétett új hír kimaradhat.
- Ha a Home Assistant a jelzés és annak mentése között leáll, a jelzés megismétlődhet.
- Ha letiltod az eseményentitást, a letiltás alatt megjelent közleményeket később sem jelzi.
- Ha a helyi tárolás hibás, a `notice_storage_available` attribútum hamis. A szenzorok tovább frissülnek, a mentést a következő lekérdezés újrapróbálja. Ami közben eltűnik a forrásból, kimaradhat.

</details>

## Dashboard-kártya

A [kész kártya](examples/dashboard-card.yaml) magától megtalálja a beállított településeket, hivatkozással listázza a közleményeiket, és a hiányos vagy elérhetetlen forrásra is figyelmeztet.

1. A dashboard szerkesztésénél adj hozzá egy **Markdown** kártyát.
2. Válts kódszerkesztőre, és másold be a fájl tartalmát.
3. Igény szerint módosítsd a kártya első sorait:

| Beállítás | Jelentés |
| --- | --- |
| `towns` | Üresen minden település látszik. Szűréshez írd be a pontos neveket, például `['Szigethalom', 'Pécel']`. |
| `max_items` | Ennyi közlemény látszik településenként, legfeljebb 20. |
| `show_general` | `false` értékkel elrejti a település nélküli közleményeket. |

## Frissítés és visszaállítás

Frissítés előtt készíts Home Assistant biztonsági mentést. A 0.1.2 átalakította a települések azonosítóit, ezért a 0.1.1-re való egyszerű visszaváltás hibát okozhat. Visszaállításhoz a frissítés előtti mentést használd.

Ha korábban ugyanazt a települést ékezettel és ékezet nélkül is felvetted, mindkét bejegyzés megmarad. Az egyiket kézzel törölheted.

## Korlátok

- A teljes cikkeket, PDF-eket és képeket nem vizsgálja, csak a címet és a rövid előnézetet.
- A település nélküli közlemények között olyan is lehet, amely a listán kívüli települést vagy ritka ragozott alakot említ. Azt sem tudja az integráció, hogy érintenek-e téged.
- Nem minden ragozott alakot ismer fel.
- A régi közlemények is láthatók maradnak, amíg a vizsgált oldalakon szerepelnek.
- A közzétételi idő nem az esemény kezdete vagy vége.
- Egy felhasználói visszajelzés szerint a 0.1.1 verzióval, valódi Home Assistantban Pécelre 8 találat érkezett. Az újközlemény-eseményt eddig csak tesztoldalon ellenőriztük, valódi új közleménnyel még nem.
- A 0 találat elírást vagy a DPMV ellátási területén kívüli települést is jelenthet.

## Adatvédelem

Az integráció csak a DPMV nyilvános hírlistáját kéri le. A szolgáltató, mint minden weboldal, látja a kérést küldő IP-címet. A beállított település neve a Home Assistantban marad. A letölthető diagnosztikai fájl sem a település nevét, sem a közlemények szövegét nem tartalmazza.

## További szolgáltatók

Más víz-, áram- és gázszolgáltatók forrásait még vizsgáljuk, egyik sincs megvalósítva. A felmérés a [FORRASOK.md](FORRASOK.md) fájlban olvasható.

## Hibabejelentés és fejlesztés

Hibát és ötletet a [GitHub Issues](https://github.com/pezso92/ha-kozmufigyelo/issues) oldalon várunk. Csatold a bejegyzés menüjéből letölthető diagnosztikai fájlt. A település nevét csak akkor írd meg, ha a hibához kell, mert az oldal nyilvános.

```sh
python -m pip install homeassistant pytest pytest-asyncio ruff
ruff check custom_components tests
python -m pytest -q
```

A tesztek valódi Home Assistantot indítanak helyi tesztoldallal, az élő weboldalt nem érik el.

## Licenc

[MIT](LICENSE). A licenc a kódra vonatkozik, a DPMV közleményeinek tartalmára nem. Ez egy független projekt, a DPMV-vel nem áll kapcsolatban. Az ikon a projekt saját jelképe, nem a DPMV emblémája.
