"""DPMV notice integration."""

import asyncio
import logging
from datetime import timedelta

import aiohttp
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .const import CONF_PAGES, CONF_TOWN, DOMAIN
from .new_notices import find_new
from .parser import matches, parse_listing
from .source_health import collect_pages

PLATFORMS = ["sensor", "event"]
STORAGE_VERSION = 1
MAX_BYTES = 1_500_000
_LOGGER = logging.getLogger(__name__)
EXPECTED_ERRORS = (aiohttp.ClientError, TimeoutError, ValueError, UnicodeError)


def _store(hass: HomeAssistant, entry: ConfigEntry) -> Store:
    """Return the storage that remembers which notices were already seen."""
    return Store(hass, STORAGE_VERSION, f"{DOMAIN}.{entry.entry_id}")


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up monitoring for one town."""
    session = async_get_clientsession(hass)
    cache = {}
    reported_failures = {}
    reported_invalid = 0
    store = _store(hass, entry)
    seen_state = await store.async_load()

    async def fetch_page(page):
        async with asyncio.timeout(25):
            async with session.get(
                "https://dpmv.hu/hirek", params={"oldal": page}, allow_redirects=False
            ) as response:
                if response.status != 200:
                    raise ValueError(f"HTTP {response.status}")
                body = bytearray()
                async for chunk in response.content.iter_chunked(65536):
                    body.extend(chunk)
                    if len(body) > MAX_BYTES:
                        raise ValueError("response too large")
                html = body.decode("utf-8-sig")
        return await hass.async_add_executor_job(parse_listing, html)

    async def update():
        nonlocal reported_failures, reported_invalid, seen_state
        try:
            all_notices, failures, invalid = await collect_pages(
                entry.data[CONF_PAGES], fetch_page, EXPECTED_ERRORS, cache
            )
        except EXPECTED_ERRORS as err:
            raise UpdateFailed(f"DPMV first page unavailable: {err}") from err
        if failures != reported_failures:
            if failures:
                _LOGGER.warning("DPMV listing incomplete; page errors: %s", failures)
            elif reported_failures:
                _LOGGER.info("DPMV listing pages are available again")
            reported_failures = failures
        if invalid and invalid != reported_invalid:
            _LOGGER.warning("%s DPMV notices could not be read and were skipped", invalid)
        reported_invalid = invalid
        selected = sorted(
            (n for n in all_notices if matches(n, entry.data[CONF_TOWN])),
            key=lambda n: n.published,
            reverse=True,
        )
        # All towns' notices are remembered, so better matching never turns old ones into new.
        new_state, new = find_new(seen_state, cache[1].notices, all_notices, bool(failures))
        if new_state != seen_state:
            seen_state = new_state
            await store.async_save(seen_state)
        coordinator.new_notices.extend(n for n in new if matches(n, entry.data[CONF_TOWN]))
        previous = coordinator.data or {}
        complete = not failures and not invalid
        return {
            "notices": selected,
            "invalid": invalid,
            "checked": dt_util.utcnow() if not failures else previous.get("checked"),
            "failed_pages": sorted(failures),
            "complete": complete,
        }

    coordinator = DataUpdateCoordinator(
        hass,
        logger=_LOGGER,
        name=f"Közműfigyelő {entry.data[CONF_TOWN]}",
        update_method=update,
        update_interval=timedelta(hours=6),
    )
    # The event entity empties this list.
    coordinator.new_notices = []
    await coordinator.async_config_entry_first_refresh()
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload an entry."""
    if await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        hass.data[DOMAIN].pop(entry.entry_id, None)
        return True
    return False


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Delete the stored state of a removed town."""
    await _store(hass, entry).async_remove()
