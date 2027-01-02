# Közműfigyelő (Hungarian utility notices)

[Magyar](README.md) | **English**

[![Validate](https://github.com/pezso92/ha-kozmufigyelo/actions/workflows/validate.yml/badge.svg?branch=main)](https://github.com/pezso92/ha-kozmufigyelo/actions/workflows/validate.yml)
[![Home Assistant 2025.12+](https://img.shields.io/badge/Home%20Assistant-2025.12%2B-18BCF2?logo=homeassistant&logoColor=white)](https://www.home-assistant.io/)
[![Marketplace: custom repository](https://img.shields.io/badge/Marketplace-custom%20repository-41BDF5)](https://www.home-assistant.io/integrations/marketplace/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

Get notified in Home Assistant when your Hungarian water utility publishes a notice about your town. It currently follows the news page of **DPMV**, which serves towns in Pest County.

[Installation](#installation) · [Setup](#setup) · [Notifications](#notifications) · [Card](#dashboard-card) · [Limitations](#limitations)

> [!WARNING]
> A match is a published notice, not a confirmed outage. No match does not mean that there is no outage. Always rely on the provider's own information when it matters.

## Features

- **Filters by your town.** It searches notice titles and excerpts and recognizes common Hungarian endings, such as "Pécelen" or "délegyházi". Street names such as "Kerepesi út" do not count as matches.
- **Reports new notices.** It fires an event that you can turn into a phone notification.
- **Shows notices without a town too**, such as a general call to restrict water use. They have their own sensor, so they do not mix with your town's matches.
- **Includes a dashboard card** that works with several towns.
- **Tells you when the source fails** instead of showing a misleading zero.
- **Filters locally.** The town name is never sent to the provider, and no account or API key is needed.

## Installation

Home Assistant 2025.12 or newer is required.

### Marketplace (Home Assistant 2026.11 or newer)

1. Open **Settings → Marketplace** and select **Add from link** in the upper-right corner.
2. Connect your GitHub account if prompted. Enter `https://github.com/pezso92/ha-kozmufigyelo`. If needed, select **Integration** as the type, then add it.
3. Open the **Közműfigyelő** page, install it, then restart Home Assistant.

On older Home Assistant versions, you can use the manual installation below.

### Manual

1. Copy the `custom_components/kozmufigyelo` folder into the `custom_components` folder of your Home Assistant configuration directory. With Home Assistant Container, this is the directory mounted at `/config`.
2. Restart Home Assistant.

## Setup

**Settings → Devices & services → Add integration → Közműfigyelő**

| Field | Description |
| --- | --- |
| Town | Choose from the list or type another one. Accents and letter case do not matter. A name outside the list is added after you confirm it. |
| Number of pages to check | 1–3 listing pages, 3 by default. A page usually holds 10 notices. |

You can add several towns, and each becomes a separate device. Use the **gear icon** on an entry to change the number of pages or to turn on events for notices without a town.

<details>
<summary><b>DPMV service area (20 towns)</b></summary>

Áporka, Délegyháza, Dunavarsány, Ecser, Felsőpakony, Gyál, Inárcs, Kerepes, Kiskunlacháza, Kistarcsa, Maglód, Majosháza, Ócsa, Pécel, Péteri, Szigethalom, Szigetszentmárton, Taksony, Üllő, Vecsés

Source: [DPMV service area](https://dpmv.hu/tarsasagunkrol/szolgterulet) (in Hungarian), as of 2 January 2027.

</details>

## Sensors

Data is refreshed every 6 hours.

| Sensor | Content |
| --- | --- |
| Latest matching notice | Title of the newest notice that names your town. |
| Matching notices | Number of matching notices on the checked pages. This is not the number of active outages. |
| Notice without a town | Title of the newest notice in which the integration did not recognize a served town. It can be a water restriction, but also opening hours or billing. |
| Last successful refresh | Time when all checked pages were last downloaded successfully. |

The attributes of Latest matching notice and Notice without a town hold the title, link, publication time and excerpt of up to 20 notices.

<details>
<summary><b>What happens when the source fails?</b></summary>

- If the first page fails, the notice sensors become unavailable while the last successful refresh remains visible.
- If a later page fails, its previously downloaded contents are used. This cache does not survive a restart.
- For incomplete results `complete` is false, `failed_pages` lists the failed pages and `unreadable_notices` counts the notices that could not be read.
- The refresh fails when more notices are unreadable than readable.

</details>

## Notifications

The **New notice** event entity fires once for each new notice that matches your town. The first check only remembers the existing notices. For a phone notification, replace the entity and notify action names with your own:

```yaml
alias: New water utility notice
mode: queued
triggers:
  - trigger: state
    entity_id: event.dpmv_pecel_new_notice
    not_from: unavailable
    not_to:
      - unavailable
      - unknown
actions:
  - action: notify.mobile_app_my_phone
    data:
      title: "{{ trigger.to_state.attributes.title }}"
      message: "{{ trigger.to_state.attributes.excerpt or 'See the link for details.' }}"
      data:
        url: "{{ trigger.to_state.attributes.url }}"
        clickAction: "{{ trigger.to_state.attributes.url }}"
```

`mode: queued` makes sure that you are notified about each one when several notices appear at once.

If you turned on events for notices without a town, their `event_type` attribute is `general_notice`. It is `new_notice` for notices that match your town. The other attributes are `town`, `title`, `url`, `published_local` and `excerpt`.

<details>
<summary><b>When does it fire, and when does it not?</b></summary>

- Events can be up to 6 hours late.
- Notices published while Home Assistant was down are reported after startup if they are still on the checked pages.
- After a failed page or an unreadable notice, a recovered new match can still be reported. Old notices do not count as new.
- Editing the text of a notice with the same link and publication time does not report it again.
- A new notice published in the same minute as the remembered time limit can be missed.
- If Home Assistant stops between firing an event and saving that it fired, the event can be repeated.
- If you disable the event entity, notices published in the meantime are not reported later.
- If local storage fails, `notice_storage_available` becomes false. Sensors keep updating and saving is retried at the next poll. Notices that disappear from the source in the meantime may be missed.

</details>

## Dashboard card

The [ready-made card](examples/dashboard-card.yaml) finds your configured towns, lists their notices with links, and warns about an incomplete or unavailable source. Its texts are in Hungarian.

1. Edit your dashboard and add a **Markdown** card.
2. Switch to the code editor and paste the contents of the file.
3. Adjust the first lines of the card if needed:

| Setting | Meaning |
| --- | --- |
| `towns` | Empty shows every town. To filter, enter exact names, for example `['Szigethalom', 'Pécel']`. |
| `max_items` | Number of notices shown per town, up to 20. |
| `show_general` | Set to `false` to hide notices without a town. |

## Upgrade and rollback

Make a Home Assistant backup before upgrading. Version 0.1.2 changed the town identifiers, so simply switching back to 0.1.1 can cause an error. To roll back, restore the backup made before the upgrade.

If you previously added the same town both with and without accents, both entries remain. You can delete one manually.

## Limitations

- Full articles, PDFs and images are not checked, only titles and short excerpts.
- Notices without a town can include ones that name a place outside the list or use a rare word form. The integration cannot tell whether they affect you.
- Not every inflected form is recognized.
- Old notices stay visible while they are on the checked pages.
- The publication time is not the start or end of the event.
- A user reported 8 matches for Pécel in a real Home Assistant installation with version 0.1.1. The new notice event has only been checked with a test page so far, not with a real new notice.
- Zero matches may indicate a misspelling or a town outside the DPMV service area.

## Privacy

The integration only requests DPMV's public news listing. Like any website, the provider can see the IP address making the request. The configured town name stays in Home Assistant. The downloadable diagnostics file contains neither the town name nor the text of notices.

## Other providers

Sources of other water, electricity and gas providers are still being examined. None is implemented yet. See [FORRASOK.md](FORRASOK.md) (in Hungarian).

## Issues and development

Report problems and ideas on [GitHub Issues](https://github.com/pezso92/ha-kozmufigyelo/issues). Attach the diagnostics file that you can download from the menu of the entry. Only mention your town if the problem requires it, because the page is public.

```sh
python -m pip install homeassistant pytest pytest-asyncio ruff
ruff check custom_components tests
python -m pytest -q
```

The tests start a real Home Assistant core with a local test page. They do not access the live website.

## License

[MIT](LICENSE). The license covers the code, not the content of DPMV's notices. This is an independent project and is not affiliated with DPMV. The icon is the project's own and is not the DPMV emblem.
