"""Run the integration in Home Assistant against a local web server."""

from pathlib import Path
from unittest.mock import patch

import pytest
import yaml
from aiohttp import ClientSession, web
from aiohttp.test_utils import TestServer
from homeassistant import config_entries, loader
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import (
    area_registry,
    device_registry,
    entity_registry,
    frame,
    issue_registry,
)
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.template import Template

from custom_components.kozmufigyelo.config_flow import pages_fields
from custom_components.kozmufigyelo.const import CONF_PAGES, CONF_TOWN, DOMAIN

from .listing import box, page


@pytest.fixture
async def hass(tmp_path, caplog):
    """Load the custom integration into an isolated Home Assistant instance."""
    component_dir = tmp_path / "custom_components"
    component_dir.mkdir()
    source = Path(__file__).resolve().parents[1] / "custom_components" / DOMAIN
    (component_dir / DOMAIN).symlink_to(source, target_is_directory=True)
    instance = HomeAssistant(str(tmp_path))
    frame.async_setup(instance)
    loader.async_setup(instance)
    instance.config_entries = config_entries.ConfigEntries(instance, {})
    # Newer Home Assistant versions create the device registry in a separate step.
    if setup_device_registry := getattr(device_registry, "async_setup", None):
        setup_device_registry(instance)
    await instance.config_entries.async_initialize()
    for registry in (area_registry, device_registry, entity_registry, issue_registry):
        await registry.async_load(instance)
    yield instance
    await instance.async_stop(force=True)
    # Home Assistant logs each deprecated call once, in whichever test makes it first.
    reports = [record.getMessage() for record in caplog.get_records("call")]
    assert not [report for report in reports if "Detected that custom integration" in report]


@pytest.fixture
async def website():
    """Serve listing pages locally. Tests change the response through the dictionary."""
    site = {"status": 200, "html": page(), "queries": [], "status_by_page": {}, "html_by_page": {}}

    async def handle(request):
        site["queries"].append(dict(request.query))
        page_number = int(request.query["oldal"])
        return web.Response(
            status=site["status_by_page"].get(page_number, site["status"]),
            text=site["html_by_page"].get(page_number, site["html"]),
            content_type="text/html",
        )

    app = web.Application()
    app.router.add_get("/hirek", handle)
    async with TestServer(app) as server, ClientSession() as session:

        class LocalSession:
            def get(self, url, **kwargs):
                assert url == "https://dpmv.hu/hirek"
                return session.get(server.make_url("/hirek"), **kwargs)

        with patch(
            "custom_components.kozmufigyelo.async_get_clientsession", return_value=LocalSession()
        ):
            yield site


async def add_town(hass, town="Pécel", pages=1):
    """Add a town through the config flow and return its entry."""
    flow = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(
        flow["flow_id"], {CONF_TOWN: town, CONF_PAGES: pages}
    )
    if result["type"] == "form":
        assert result["step_id"] == "unknown_town"
        await hass.config_entries.flow.async_configure(flow["flow_id"], {})
    await hass.async_block_till_done()
    return hass.config_entries.async_entries(DOMAIN)[0]


def state(hass, entry, kind):
    """Return the state of one of the entry's sensors."""
    registry = entity_registry.async_get(hass)
    entity_id = registry.async_get_entity_id("sensor", DOMAIN, f"{entry.entry_id}_{kind}")
    return hass.states.get(entity_id)


async def test_setup_entities_and_unload(hass, website):
    entry = await add_town(hass, pages=3)
    assert entry.state is ConfigEntryState.LOADED
    # The town name stays local. Only page numbers are sent.
    assert website["queries"] == [{"oldal": "1"}, {"oldal": "2"}, {"oldal": "3"}]
    assert state(hass, entry, "count").state == "3"
    latest = state(hass, entry, "latest")
    assert latest.state == "Értesítő - Pécel"
    assert latest.attributes["unreadable_notices"] == 0
    assert [n["title"] for n in latest.attributes["notices"]] == [
        "Értesítő - Pécel",
        "Ivóvízhálózat tisztítás Pécelen",
        "Értesítő - Pécel",
    ]
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_source_error_is_not_zero_notices(hass, website):
    entry = await add_town(hass)
    website["status"] = 503
    await hass.data[DOMAIN][entry.entry_id].async_refresh()
    await hass.async_block_till_done()
    assert state(hass, entry, "count").state == "unavailable"


async def test_unreadable_notice_is_reported_once(hass, website, caplog):
    website["html"] = page(extra=box("Értesítő - Pécel", "2026.12.30.", "x"))
    entry = await add_town(hass)
    assert state(hass, entry, "latest").attributes["unreadable_notices"] == 1
    await hass.data[DOMAIN][entry.entry_id].async_refresh()
    await hass.async_block_till_done()
    assert caplog.text.count("could not be read and were skipped") == 1


async def test_failed_first_refresh_is_retried(hass, website):
    website["html"] = "<html>maintenance</html>"
    entry = await add_town(hass)
    assert entry.state is ConfigEntryState.SETUP_RETRY



async def test_partial_failure_retains_page_and_last_full_success(hass, website, caplog):
    website["html_by_page"][2] = page(
        [("Értesítő - Pécel", "2026-12-10 10:00", "" )],
    ).replace("hir-0", "other")
    entry = await add_town(hass, pages=2)
    coordinator = hass.data[DOMAIN][entry.entry_id]
    before_count = state(hass, entry, "count").state
    before_checked = state(hass, entry, "checked").state
    website["status_by_page"][2] = 503
    await coordinator.async_refresh()
    await hass.async_block_till_done()
    assert state(hass, entry, "count").state == before_count
    assert state(hass, entry, "latest").attributes["complete"] is False
    assert state(hass, entry, "latest").attributes["failed_pages"] == [2]
    assert state(hass, entry, "checked").state == before_checked
    await coordinator.async_refresh()
    await hass.async_block_till_done()
    assert caplog.text.count("DPMV listing incomplete; page errors") == 1
    assert "HTTP 503" in caplog.text
    website["status_by_page"][1] = 503
    await coordinator.async_refresh()
    await hass.async_block_till_done()
    assert state(hass, entry, "count").state == "unavailable"
    assert state(hass, entry, "checked").state == before_checked
    assert state(hass, entry, "checked").attributes["source_available"] is False
    website["status_by_page"] = {}
    await coordinator.async_refresh()
    await hass.async_block_till_done()
    assert state(hass, entry, "count").state == before_count
    assert state(hass, entry, "latest").attributes["complete"] is True


async def test_partial_on_first_refresh_has_no_full_success_timestamp(hass, website):
    website["status_by_page"][2] = 503
    entry = await add_town(hass, pages=2)
    assert state(hass, entry, "latest").attributes["complete"] is False
    assert state(hass, entry, "checked").state == "unknown"


async def test_unreadable_notice_still_updates_success_timestamp(hass, website):
    website["html"] = page(extra=box("Értesítő - Pécel", "2026.12.30.", "x"))
    entry = await add_town(hass)
    assert state(hass, entry, "checked").state != "unknown"
    assert state(hass, entry, "latest").attributes["complete"] is False
    assert state(hass, entry, "latest").attributes["unreadable_notices"] == 1


async def test_options_change_pages_without_removing_entry_or_notice_state(hass, website):
    """Changing the page count reloads the same entry and preserves its notice history."""
    entry = await add_town(hass, pages=1)
    original_id = entry.entry_id
    original_unique_id = entry.unique_id
    initial_state = hass.data[DOMAIN][original_id].notice_store._state
    assert initial_state is not None
    website["queries"].clear()

    flow = await hass.config_entries.options.async_init(original_id)
    assert flow["step_id"] == "init"
    assert flow["data_schema"]({})[CONF_PAGES] == 1
    await hass.config_entries.options.async_configure(flow["flow_id"], {CONF_PAGES: 3})
    await hass.async_block_till_done()

    assert entry.entry_id == original_id
    assert entry.unique_id == original_unique_id
    assert entry.options[CONF_PAGES] == 3
    assert entry.state is ConfigEntryState.LOADED
    assert website["queries"] == [{"oldal": "1"}, {"oldal": "2"}, {"oldal": "3"}]
    assert state(hass, entry, "latest").attributes["pages_checked"] == 3
    assert hass.data[DOMAIN][original_id].notice_store._state == initial_state


async def test_normalized_town_cannot_be_added_twice(hass, website):
    """Accent and case variants refer to the same entry."""
    entry = await add_town(hass, town="Pécel")
    flow = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(
        flow["flow_id"], {CONF_TOWN: "pecel", CONF_PAGES: 1}
    )
    assert result["type"] == "abort"
    assert result["reason"] == "already_configured"
    assert hass.config_entries.async_entries(DOMAIN) == [entry]


async def test_migrate_legacy_town_id_preserves_state(hass, website):
    """A legacy entry is migrated in place with its entity and notice history."""
    entry = await add_town(hass, town="Pécel")
    original_id = entry.entry_id
    original_state = hass.data[DOMAIN][original_id].notice_store._state
    original_entity = state(hass, entry, "count").entity_id
    assert await hass.config_entries.async_unload(original_id)
    hass.config_entries.async_update_entry(entry, unique_id="dpmv_pécel", version=1)
    assert await hass.config_entries.async_setup(original_id)
    await hass.async_block_till_done()
    assert entry.version == 2
    assert entry.unique_id == "dpmv_pecel"
    assert entry.entry_id == original_id
    assert state(hass, entry, "count").entity_id == original_entity
    assert hass.data[DOMAIN][original_id].notice_store._state == original_state
    assert not hass.data[DOMAIN][original_id].notice_store.has_pending


async def test_migrate_colliding_legacy_entries_keeps_both(hass, website, caplog):
    """Existing duplicate towns remain usable when their IDs normalize to the same value."""
    first = await add_town(hass, town="Pécel")
    await add_town(hass, town="Másik")
    second = next(entry for entry in hass.config_entries.async_entries(DOMAIN) if entry != first)
    first_id, second_id = first.entry_id, second.entry_id
    original_states = [hass.data[DOMAIN][i].notice_store._state for i in (first_id, second_id)]
    for entry in (first, second):
        assert await hass.config_entries.async_unload(entry.entry_id)
    hass.config_entries.async_update_entry(first, unique_id="dpmv_pécel", version=1)
    hass.config_entries.async_update_entry(
        second, unique_id="dpmv_pecel", version=1, data={**second.data, CONF_TOWN: "pecel"}
    )
    for entry in (first, second):
        assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert first.unique_id == "dpmv_pécel"
    assert second.unique_id == "dpmv_pecel"
    assert first.version == second.version == 2
    assert "keeping the existing ID" in caplog.text
    for entry_id, original_state in zip((first_id, second_id), original_states, strict=True):
        assert hass.data[DOMAIN][entry_id].notice_store._state == original_state
        assert not hass.data[DOMAIN][entry_id].notice_store.has_pending


def test_page_selector_shows_number_box_and_rejects_fractional_values():
    """The form exposes a numeric box and accepts only whole page counts."""
    import voluptuous as vol

    try:
        from probatio import to_field_list
    except ImportError:
        from voluptuous_serialize import convert as to_field_list

    schema = vol.Schema(pages_fields(3))
    fields = to_field_list(schema, custom_serializer=cv.custom_serializer)
    assert fields[0]["selector"]["number"]["mode"] == "box"
    assert fields[0]["default"] == 3
    for value in (1, 2, 3):
        assert schema({CONF_PAGES: value})[CONF_PAGES] == value
    for value in (0, 4, 1.5, "x"):
        with pytest.raises(vol.Invalid):
            schema({CONF_PAGES: value})


async def test_dashboard_card_filters_towns_and_warns_on_failure(hass, website):
    """Render the example using real HA template functions and integration entities."""
    await add_town(hass, town="Pécel")
    await add_town(hass, town="Szigethalom")
    path = Path(__file__).resolve().parents[1] / "examples" / "dashboard-card.yaml"
    card = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert card["type"] == "markdown"
    content = card["content"].replace("{% set towns = [] %}", "{% set towns = ['Pécel'] %}")
    rendered = Template(content, hass).async_render(parse_result=False, strict=True)
    assert "## 💧 Pécel" in rendered
    assert rendered.count("## 💧") == 1
    assert rendered.count("Felhívás - Vízkorlátozás") == 1
    assert "https://dpmv.hu/hirek/" in rendered
    website["status"] = 503
    for coordinator in hass.data[DOMAIN].values():
        await coordinator.async_refresh()
    await hass.async_block_till_done()
    rendered = Template(content, hass).async_render(parse_result=False, strict=True)
    assert "elérhetetlenek" in rendered
    assert "Nincs megjeleníthető" not in rendered
