"""Run the integration in Home Assistant against a local web server."""

from pathlib import Path
from unittest.mock import patch

import pytest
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
    site = {"status": 200, "html": page(), "queries": []}

    async def handle(request):
        site["queries"].append(dict(request.query))
        return web.Response(status=site["status"], text=site["html"], content_type="text/html")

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
    await hass.config_entries.flow.async_configure(
        flow["flow_id"], {CONF_TOWN: town, CONF_PAGES: pages}
    )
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
