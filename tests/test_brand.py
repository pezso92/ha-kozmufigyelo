"""Check the local brand images and entity icons."""

import struct
from pathlib import Path

import pytest
from homeassistant.helpers import entity_registry

from custom_components.kozmufigyelo.const import DOMAIN

from .test_integration import add_town, hass, state, website  # noqa: F401


@pytest.mark.parametrize(("filename", "size"), [("icon.png", 256), ("icon@2x.png", 512)])
def test_brand_icon_png(filename, size):
    """Check that the bundled brand images are square PNGs."""
    path = Path(__file__).parents[1] / "custom_components/kozmufigyelo/brand" / filename
    header = path.read_bytes()[:24]
    assert header[:8] == b"\x89PNG\r\n\x1a\n"
    assert header[12:16] == b"IHDR"
    assert struct.unpack(">II", header[16:24]) == (size, size)


async def test_entity_icons(hass, website):  # noqa: F811
    """Check the icons exposed by the sensor and event entities."""
    entry = await add_town(hass)
    assert state(hass, entry, "latest").attributes["icon"] == "mdi:clipboard-text-search-outline"
    assert state(hass, entry, "count").attributes["icon"] == "mdi:counter"
    assert state(hass, entry, "checked").attributes["icon"] == "mdi:clock-check-outline"
    registry = entity_registry.async_get(hass)
    event_id = registry.async_get_entity_id("event", DOMAIN, f"{entry.entry_id}_new_notice")
    assert hass.states.get(event_id).attributes["icon"] == "mdi:bell-ring-outline"
