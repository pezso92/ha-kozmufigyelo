"""Check new notice events in Home Assistant."""


from unittest.mock import patch

import pytest
from homeassistant.components.homeassistant.triggers import state as state_trigger
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import CoreState
from homeassistant.helpers import device_registry, entity_registry
from homeassistant.helpers.storage import Store
from homeassistant.util.file import WriteError

from custom_components.kozmufigyelo.const import DOMAIN

from .listing import ROWS, box, page
from .test_integration import add_town, hass, state, website  # noqa: F401

NEW = ("Értesítő - Pécel", "2026-12-30 10:00", "Új")


def event_id(hass, entry):  # noqa: F811
    """Return the entity ID of the town's event."""
    registry = entity_registry.async_get(hass)
    return registry.async_get_entity_id("event", DOMAIN, f"{entry.entry_id}_new_notice")


def with_new(*rows):
    """Build a page where new items have their own links and come first."""
    html = page()
    for number, row in enumerate(rows):
        item = page([row]).split("<main>")[1].split("</main>")[0]
        html = html.replace("<main>", "<main>" + item.replace("hir-0", f"uj-{number}"), 1)
    return html


async def refresh(hass, entry):  # noqa: F811
    """Poll the source once."""
    await hass.data[DOMAIN][entry.entry_id].async_refresh()
    await hass.async_block_till_done()


@pytest.fixture
async def watch(hass):  # noqa: F811
    """Attach the documented automation trigger and collect what it receives."""
    received = []

    async def attach(entity_id):
        config = state_trigger.TRIGGER_STATE_SCHEMA(
            {
                "platform": "state",
                "entity_id": [entity_id],
                "not_from": ["unavailable"],
                "not_to": ["unavailable", "unknown"],
            }
        )

        async def action(variables, context=None):
            received.append(variables["trigger"]["to_state"].attributes["url"][-4:])

        return await state_trigger.async_attach_trigger(
            hass, config, action, {"trigger_data": {}, "variables": {}}
        )

    return attach, received


async def test_reports_each_new_matching_notice_once(hass, website, watch):  # noqa: F811
    hass.set_state(CoreState.running)
    attach, received = watch
    entry = await add_town(hass)
    entity_id = event_id(hass, entry)
    assert hass.states.get(entity_id).state == "unknown"
    await attach(entity_id)
    other = ("Értesítő - Gyál", "2026-12-30 11:00", "")
    website["html"] = with_new(
        NEW, other, ("Értesítő - Pécel", "2026-12-31 10:00", "Még újabb")
    )
    await refresh(hass, entry)
    assert received == ["uj-0", "uj-2"]
    attributes = hass.states.get(entity_id).attributes
    assert attributes["event_type"] == "new_notice"
    assert attributes["town"] == "Pécel"
    assert attributes["title"] == "Értesítő - Pécel"
    assert attributes["published_local"] == "2026-12-31 10:00"
    assert attributes["excerpt"] == "Még újabb"
    await refresh(hass, entry)
    website["status"] = 503
    await refresh(hass, entry)
    assert hass.states.get(entity_id).state != "unavailable"
    website["status"] = 200
    await refresh(hass, entry)
    assert received == ["uj-0", "uj-2"]


async def test_restart_reports_missed_notices(hass, website, watch):  # noqa: F811
    attach, received = watch
    entry = await add_town(hass)
    assert await hass.config_entries.async_unload(entry.entry_id)
    website["html"] = with_new(NEW)
    # Automations listen only after startup, so the event must wait for it.
    hass.set_state(CoreState.starting)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    entity_id = event_id(hass, entry)
    await attach(entity_id)
    assert received == []
    hass.set_state(CoreState.running)
    hass.bus.async_fire("homeassistant_started")
    await hass.async_block_till_done()
    assert received == ["uj-0"]
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert received == ["uj-0"]


async def test_recovered_page_is_not_new(hass, website, watch):  # noqa: F811
    hass.set_state(CoreState.running)
    attach, received = watch
    website["status_by_page"][2] = 503
    website["html_by_page"][2] = page(
        [("Értesítő - Pécel", "2026-07-01 10:00", "Régi")]
    ).replace("hir-0", "regi")
    entry = await add_town(hass, pages=2)
    await attach(event_id(hass, entry))
    website["status_by_page"] = {}
    await refresh(hass, entry)
    assert received == []


async def test_removing_the_town_deletes_its_storage(hass, website):  # noqa: F811
    entry = await add_town(hass)
    store = Store(hass, 1, f"{DOMAIN}.{entry.entry_id}")
    assert (await store.async_load())["floor"] == ROWS[-1][1]
    await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert await Store(hass, 1, f"{DOMAIN}.{entry.entry_id}").async_load() is None


async def test_pending_event_survives_reload_before_start(hass, website, watch):  # noqa: F811
    """A notice detected before startup is delivered after a reload."""
    hass.set_state(CoreState.starting)
    attach, received = watch
    entry = await add_town(hass)
    website["html"] = with_new(NEW)
    await refresh(hass, entry)
    stored = await Store(hass, 1, f"{DOMAIN}.{entry.entry_id}").async_load()
    assert len(stored["pending"]) == 1
    assert received == []

    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    await attach(event_id(hass, entry))
    assert received == []
    hass.set_state(CoreState.running)
    hass.bus.async_fire("homeassistant_started")
    await hass.async_block_till_done()
    assert received == ["uj-0"]
    stored = await Store(hass, 1, f"{DOMAIN}.{entry.entry_id}").async_load()
    assert stored["pending"] == []


async def test_runtime_reload_reports_pending_notice(hass, website, watch):  # noqa: F811
    """A reload must write the initial entity state before firing."""
    hass.set_state(CoreState.running)
    attach, received = watch
    entry = await add_town(hass)
    await attach(event_id(hass, entry))
    website["html"] = with_new(NEW)
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert received == ["uj-0"]


async def test_setup_retry_reports_pending_notice(hass, website, watch):  # noqa: F811
    """A successful setup retry must trigger the documented automation."""
    hass.set_state(CoreState.running)
    attach, received = watch
    entry = await add_town(hass)
    await attach(event_id(hass, entry))
    assert await hass.config_entries.async_unload(entry.entry_id)
    website["status"] = 503
    assert not await hass.config_entries.async_setup(entry.entry_id)
    website["status"] = 200
    website["html"] = with_new(NEW)
    # The scheduled retry uses the entry's locked setup, even in SETUP_RETRY.
    assert entry.state is ConfigEntryState.SETUP_RETRY
    entry.async_cancel_retry_setup()
    await entry.async_setup_locked(hass)
    assert entry.state is ConfigEntryState.LOADED
    await hass.async_block_till_done()
    assert received == ["uj-0"]


async def test_write_failure_keeps_sensors_and_retries(hass, website, watch):  # noqa: F811
    """A full disk must not mark the source or the sensors unavailable."""
    hass.set_state(CoreState.running)
    attach, received = watch
    entry = await add_town(hass)
    await attach(event_id(hass, entry))
    website["html"] = with_new(NEW)
    with patch(
        "homeassistant.helpers.storage.write_utf8_file_atomic", side_effect=WriteError("disk full")
    ):
        await refresh(hass, entry)
    latest = state(hass, entry, "latest")
    assert latest.state == NEW[0]
    assert latest.attributes["notice_storage_available"] is False
    assert received == []

    await refresh(hass, entry)
    assert state(hass, entry, "latest").attributes["notice_storage_available"] is True
    assert received == ["uj-0"]


async def test_initial_write_failure_still_sets_up_sensors(hass, website):  # noqa: F811
    """A new town can load while the event store is temporarily unavailable."""
    with patch(
        "homeassistant.helpers.storage.write_utf8_file_atomic", side_effect=WriteError("disk full")
    ):
        entry = await add_town(hass)
    assert state(hass, entry, "count").state == "3"
    assert state(hass, entry, "latest").attributes["notice_storage_available"] is False
    await refresh(hass, entry)
    assert state(hass, entry, "latest").attributes["notice_storage_available"] is True


async def test_event_has_the_town_device_name(hass, website):  # noqa: F811
    """The event must create a named device even when its platform loads first."""
    entry = await add_town(hass)
    registry = entity_registry.async_get(hass)
    entity = registry.async_get(event_id(hass, entry))
    device = device_registry.async_get(hass).async_get(entity.device_id)
    assert device.name == "DPMV – Pécel"
    assert device.manufacturer == "DPMV"


async def test_unreadable_notice_is_reported_after_recovery(hass, website, watch):  # noqa: F811
    """An unreadable box must not move the threshold past a hidden notice."""
    hass.set_state(CoreState.running)
    attach, received = watch

    def listing(*boxes):
        return "<html><body>" + "".join(boxes) + "</body></html>"

    website["html"] = listing(
        box("Értesítő - Gyál", "2026-12-10 10:00", "", "old-1"),
        box("Értesítő - Gyál", "2026-12-08 10:00", "", "old-2"),
    )
    entry = await add_town(hass)
    await attach(event_id(hass, entry))
    newer = (
        box("Értesítő - Gyál", "2026-12-12 10:00", "", "new-1"),
        box("Értesítő - Gyál", "2026-12-11 10:00", "", "new-2"),
    )
    website["html"] = listing(*newer, box("Értesítő - Pécel", "hibás dátum", "", "uj-0"))
    await refresh(hass, entry)
    store = Store(hass, 1, f"{DOMAIN}.{entry.entry_id}")
    assert (await store.async_load())["floor"] == "2026-12-08 10:00"
    assert received == []

    website["html"] = listing(*newer, box("Értesítő - Pécel", "2026-12-09 10:00", "", "uj-0"))
    await refresh(hass, entry)
    assert received == ["uj-0"]
    await refresh(hass, entry)
    assert received == ["uj-0"]
