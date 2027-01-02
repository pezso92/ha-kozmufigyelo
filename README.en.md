# Közműfigyelő (Hungarian utility notices)

[Magyar](README.md) | **English**

[![Validate](https://github.com/pezso92/ha-kozmufigyelo/actions/workflows/validate.yml/badge.svg?branch=main)](https://github.com/pezso92/ha-kozmufigyelo/actions/workflows/validate.yml)
[![Home Assistant 2025.12+](https://img.shields.io/badge/Home%20Assistant-2025.12%2B-18BCF2?logo=homeassistant&logoColor=white)](https://www.home-assistant.io/)
[![Marketplace: custom repository](https://img.shields.io/badge/Marketplace-custom%20repository-41BDF5)](https://www.home-assistant.io/integrations/marketplace/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

Public notices from Hungarian utility providers in Home Assistant, filtered by town. It currently follows the news page of **DPMV**, a water utility serving towns in Pest County.

> [!WARNING]
> **Important information (0.1.2).** A match is a published notice, not a confirmed outage. No match does not mean that there is no outage. Always rely on the provider's own information when it matters.

## Features

- **Town filter:** looks for the town in notice titles and short excerpts.
- **Hungarian word forms:** recognizes common endings, such as "Pécelen", "délegyházi" and "szigethalmi". Street names such as "Kerepesi út" do not count as matches.
- **Ready for notifications:** fires an event for each new notice, for use in automations.
- **Several towns:** each one is added as a separate device.
- **Source health:** if the first page fails, notice sensors become unavailable while the last full download time remains visible.
- **Local filtering:** the town name is never sent to the provider.
- **No external dependencies**, account or API key.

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
| Town | For example `Szigethalom`. Accents and letter case do not matter. |
| Number of pages to check | 1–3 listing pages, 3 by default. A page usually holds 10 notices. |

You can change the number of pages later using the **gear icon** on the town entry. The town and remembered notices are preserved.

## Personal dashboard card

The [Markdown card example](examples/dashboard-card.yaml) discovers configured Közműfigyelő towns and lists recent matching notices with links. Add a Markdown card to your dashboard and paste the file into its code editor.

The empty `towns` list shows all configured towns. Enter exact town names to filter the card and omit older duplicate entries if desired. Set `max_items` to the number of notices to show per town, up to 20.

The card warns about unavailable entities and incomplete listings. A notice does not confirm an outage.

New entries treat accented and unaccented town names as equivalent. If both were added previously, both entries remain. You can remove one manually if needed.

**Upgrade and rollback**

Version 0.1.2 migrates town identifiers in place. Simply switching back to 0.1.1 can cause a migration error. Make a Home Assistant backup before upgrading and restore the pre-upgrade backup if you need to roll back.

## Sensors

| Sensor | Content |
| --- | --- |
| Latest matching notice | Title of the newest matching notice. Its attributes hold the title, link, publication time and excerpt of up to 20 notices. |
| Matching notices | Number of matching notices on the checked pages. This is not the number of active outages. |
| Last successful refresh | Time of the last successful poll. |

Data is refreshed every 6 hours.

When a later page fails, its most recently fetched contents are retained in memory. Results are incomplete when pages fail or notices cannot be parsed: `complete` is false and `failed_pages` lists failed pages. `checked` is the time all pages were last fetched successfully; it does not guarantee all notices were readable. The page cache and timestamp do not survive restart.

## New notice event

The **New notice** event entity fires once for each new notice that matches the town. Attributes: `town`, `title`, `url`, `published_local`, `excerpt`.

- The first check fires nothing. It only remembers the existing notices.
- The remembered state survives restarts. Notices published while Home Assistant was down are reported after startup if they are still on the checked pages.
- An old notice that appears when a failed page recovers is not reported as new.
- Failed pages or unreadable notices hold the event threshold in place, so a recovered match can still be reported.
- Events can be up to 6 hours late. Editing the text of a notice with the same URL and publication time does not report it again.
- Notices dated at or below the stored threshold do not trigger events. A new notice published in the same minute as the threshold can be missed.
- Detected matches are saved in a persistent queue and removed after firing. If Home Assistant stops between firing and saving the removal, that event can be repeated.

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

If local storage fails, notice sensors keep updating. The `notice_storage_available` attribute becomes false and event storage is retried at the next poll. Notices that disappear from the source during a storage outage may be missed.

## Icons

Közműfigyelő uses an original eye-in-a-drop icon. The local integration icon is supported from Home Assistant 2026.3. Sensors and the event use distinct Material Design icons. The icon represents this project and is not the official DPMV emblem.

## Example card

Replace the entity ID with your own.

```yaml
type: markdown
title: Water utility notices
content: |-
  {% set items = state_attr('sensor.dpmv_pecel_latest_matching_notice', 'notices') %}
  {% if state_attr('sensor.dpmv_pecel_latest_matching_notice', 'complete') == false %}
  ⚠️ The results are incomplete or contain cached data.
  {% endif %}
  {% if items is none %}The source is unavailable.
  {% elif not items %}No match on the checked pages.
  {% else %}{% for n in items[:5] %}
  - [{{ n.title }}]({{ n.url }}) ({{ n.published_local }})
  {% endfor %}{% endif %}
```

## Limitations

- Full articles, PDFs and images are not checked, only titles and short excerpts.
- General notices without a town name, such as a call to restrict water use, are not reported.
- Not every inflected form is recognized.
- Old notices stay visible while they are on the checked pages.
- The publication time is not the start or end of the event.
- A notice that cannot be read is skipped, logged as a warning and counted in the `unreadable_notices` attribute. The refresh fails when more notices are unreadable than readable.
- A user reported 8 matches for Pécel in a real Home Assistant installation with version 0.1.1. Live new-notice event delivery has not yet been verified.
- Zero matches may indicate a misspelling or a town outside the DPMV service area. The integration does not verify service coverage.

## Privacy

The integration only requests DPMV's public news listing. Like any website, the provider can see the IP address making the request. The configured town name stays in Home Assistant.

## Other providers

Sources of other water, electricity and gas providers are still being examined. None is implemented yet. See [FORRASOK.md](FORRASOK.md) (in Hungarian).

## Issues and development

Report problems and ideas on [GitHub Issues](https://github.com/pezso92/ha-kozmufigyelo/issues). Include your Home Assistant version, the town name and the related log entry.

```sh
python -m pip install homeassistant pytest pytest-asyncio ruff
ruff check custom_components tests
python -m pytest -q
```

The tests start a real Home Assistant core with a local test page. They do not access the live website.

## License

[MIT](LICENSE). The license covers the code, not the content of DPMV's notices. This is an independent project and is not affiliated with DPMV.
