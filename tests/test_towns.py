"""Check the town picker, notices without a town and diagnostics."""

import json

import pytest
from homeassistant.core import CoreState
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import entity_registry

from custom_components.kozmufigyelo.config_flow import KozmufigyeloFlow
from custom_components.kozmufigyelo.const import (
    CONF_GENERAL_EVENTS,
    CONF_PAGES,
    CONF_TOWN,
    DOMAIN,
)
from custom_components.kozmufigyelo.diagnostics import async_get_config_entry_diagnostics
from custom_components.kozmufigyelo.parser import Notice
from custom_components.kozmufigyelo.towns import DPMV_TOWNS, names_no_town, official_name

from .test_event import NEW, event_id, refresh, watch, with_new  # noqa: F401
from .test_integration import add_town, hass, state, website  # noqa: F401

GENERAL = ("Felhívás - Vízkorlátozás", "2026-12-30 11:00", "")


def test_service_area_spelling():
    assert len(DPMV_TOWNS) == len({official_name(town) for town in DPMV_TOWNS}) == 20
    assert official_name("  PECEL ") == "Pécel"
    assert official_name("Budapest") is None


@pytest.mark.parametrize(
    ("title", "excerpt", "general"),
    [
        ("Felhívás - Vízkorlátozás", "", True),
        ("Tájékoztatás", "Ügyfélszolgálat: 2360 Gyál, Kőrösi út 190.", True),
        ("Tájékoztatás - Délegyháza vízhiány", "", False),
        ("Értesítő", "A szigethalmi Felhasználókat", False),
        ("Értesítő - Nemlétezőfalva", "", False),
    ],
)
def test_notice_without_a_town(title, excerpt, general):
    notice = Notice(title, "https://dpmv.hu/hirek/x", "2026-12-30 11:00", excerpt)
    assert names_no_town(notice, "Nemlétezőfalva") is general


async def test_town_picker(hass, website):  # noqa: F811
    """Offer the served towns and store their official spelling."""
    flow = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    try:
        from probatio import to_field_list
    except ImportError:
        from voluptuous_serialize import convert as to_field_list
    fields = to_field_list(flow["data_schema"], custom_serializer=cv.custom_serializer)
    select = fields[0]["selector"]["select"]
    assert select["options"] == list(DPMV_TOWNS)
    assert select["custom_value"] is True
    entry = await add_town(hass, town=" pecel ")
    assert entry.data[CONF_TOWN] == "Pécel"
    assert entry.title == "DPMV – Pécel"


async def test_unknown_town_needs_confirmation(hass, website):  # noqa: F811
    flow = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(
        flow["flow_id"], {CONF_TOWN: "Pécell", CONF_PAGES: 2}
    )
    assert result["step_id"] == "unknown_town"
    assert result["description_placeholders"] == {"town": "Pécell"}
    assert not hass.config_entries.async_entries(DOMAIN)
    result = await hass.config_entries.flow.async_configure(flow["flow_id"], {})
    await hass.async_block_till_done()
    assert result["type"] == "create_entry"
    assert result["data"] == {CONF_TOWN: "Pécell", CONF_PAGES: 2}


async def test_invalid_town_keeps_the_form(hass, website):  # noqa: F811
    flow = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(
        flow["flow_id"], {CONF_TOWN: "x", CONF_PAGES: 2}
    )
    assert result["errors"] == {"base": "invalid_town"}
    assert KozmufigyeloFlow.VERSION == 2


async def test_general_sensor_is_separate(hass, website):  # noqa: F811
    entry = await add_town(hass)
    general = state(hass, entry, "general")
    assert general.state == "Tájékoztatás - Decemberi nyitvatartás"
    assert [n["title"] for n in general.attributes["notices"]] == [
        "Tájékoztatás - Decemberi nyitvatartás",
        "Felhívás - Vízkorlátozás",
    ]
    assert general.attributes["scope"] == "no_town_named"
    assert state(hass, entry, "latest").attributes["scope"] == "town"
    assert state(hass, entry, "count").state == "3"


async def test_general_events_are_optional(hass, website, watch):  # noqa: F811
    """They are off by default, and turning them on does not report old notices."""
    hass.set_state(CoreState.running)
    attach, received = watch
    entry = await add_town(hass)
    entity_id = event_id(hass, entry)
    assert not entity_id.startswith("event.none")
    await attach(entity_id)
    website["html"] = with_new(GENERAL)
    await refresh(hass, entry)
    assert received == []
    flow = await hass.config_entries.options.async_init(entry.entry_id)
    await hass.config_entries.options.async_configure(
        flow["flow_id"], {CONF_PAGES: 1, CONF_GENERAL_EVENTS: True}
    )
    await hass.async_block_till_done()
    assert received == []
    website["html"] = with_new(GENERAL, NEW, ("Hőségriadó", "2026-12-31 10:00", ""))
    await refresh(hass, entry)
    assert received == ["uj-1", "uj-2"]
    assert hass.states.get(entity_id).attributes["event_type"] == "general_notice"


async def test_turning_general_events_off_drops_queued_ones(hass, website, watch):  # noqa: F811
    """A general notice queued before the change must not fire after it."""
    attach, received = watch
    entry = await add_town(hass)
    hass.config_entries.async_update_entry(
        entry, options={CONF_PAGES: 1, CONF_GENERAL_EVENTS: True}
    )
    assert await hass.config_entries.async_reload(entry.entry_id)
    website["html"] = with_new(GENERAL, NEW)
    await refresh(hass, entry)
    # Home Assistant is not running yet, so both notices wait in the queue.
    assert hass.data[DOMAIN][entry.entry_id].notice_store.summary()["pending"] == 2
    await attach(event_id(hass, entry))
    hass.config_entries.async_update_entry(
        entry, options={CONF_PAGES: 1, CONF_GENERAL_EVENTS: False}
    )
    assert await hass.config_entries.async_reload(entry.entry_id)
    hass.set_state(CoreState.running)
    hass.bus.async_fire("homeassistant_started")
    await hass.async_block_till_done()
    assert received == ["uj-1"]
    assert not hass.data[DOMAIN][entry.entry_id].notice_store.has_pending


async def test_disabled_event_does_not_collect_notices(hass, website, watch):  # noqa: F811
    hass.set_state(CoreState.running)
    attach, received = watch
    entry = await add_town(hass)
    entity_id = event_id(hass, entry)
    registry = entity_registry.async_get(hass)
    registry.async_update_entity(entity_id, disabled_by=entity_registry.RegistryEntryDisabler.USER)
    assert await hass.config_entries.async_reload(entry.entry_id)
    website["html"] = with_new(NEW)
    await refresh(hass, entry)
    assert not hass.data[DOMAIN][entry.entry_id].notice_store.has_pending
    registry.async_update_entity(entity_id, disabled_by=None)
    await attach(entity_id)
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert received == []
    website["html"] = with_new(NEW, ("Értesítő - Pécel", "2026-12-31 10:00", ""))
    await refresh(hass, entry)
    assert received == ["uj-1"]


async def test_diagnostics_leave_out_the_town(hass, website):  # noqa: F811
    entry = await add_town(hass)
    website["status"] = 503
    await refresh(hass, entry)
    result = await async_get_config_entry_diagnostics(hass, entry)
    text = json.dumps(result, ensure_ascii=False)
    assert "Pécel" not in text and "hirek/" not in text
    assert result["settings"]["town_in_service_area"] is True
    assert result["source"]["last_update_success"] is False
    assert "503" in result["source"]["last_error"]
    assert result["results"] == {"listed": 8, "matching": 3, "without_town": 2}
    assert result["events"]["remembered"] == 7
