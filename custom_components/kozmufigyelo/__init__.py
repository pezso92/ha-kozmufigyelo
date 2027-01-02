"""DPMV notice integration."""

import asyncio
import logging
from datetime import timedelta

import aiohttp
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .const import CONF_TOWN, DOMAIN, configured_pages, general_events
from .event import EVENT_NEW_NOTICE
from .identity import town_unique_id
from .notice_store import NoticeStore
from .parser import matches, parse_listing
from .source_health import collect_pages
from .towns import names_no_town

PLATFORMS = ["sensor", "event"]
STORAGE_VERSION = 1
MAX_BYTES = 1_500_000
_LOGGER = logging.getLogger(__name__)
EXPECTED_ERRORS = (aiohttp.ClientError, TimeoutError, ValueError, UnicodeError)


async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Migrate town IDs without changing entry IDs or deleting collisions."""
    if entry.version != 1:
        return False
    unique_id = town_unique_id(entry.data[CONF_TOWN])
    existing = hass.config_entries.async_entry_for_domain_unique_id(DOMAIN, unique_id)
    if existing is not None and existing.entry_id != entry.entry_id:
        _LOGGER.warning(
            "Town %s already has a normalized entry; keeping the existing ID for %s",
            entry.data[CONF_TOWN],
            entry.entry_id,
        )
        hass.config_entries.async_update_entry(entry, version=2)
    else:
        hass.config_entries.async_update_entry(entry, unique_id=unique_id, version=2)
    return True


def _store(hass: HomeAssistant, entry: ConfigEntry) -> Store:
    """Return the storage that remembers which notices were already seen."""
    return Store(hass, STORAGE_VERSION, f"{DOMAIN}.{entry.entry_id}", atomic_writes=True)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up monitoring for one town."""
    session = async_get_clientsession(hass)
    cache = {}
    reported_failures = {}
    reported_invalid = 0
    storage_failed = False
    pages = configured_pages(entry)
    town = entry.data[CONF_TOWN]
    store = _store(hass, entry)
    notices_store = NoticeStore(store, lambda: _store(hass, entry))
    await notices_store.async_load()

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

    def select(all_notices):
        """Split the notices by relevance, newest first."""
        newest = sorted(all_notices, key=lambda n: n.published, reverse=True)
        return (
            [n for n in newest if matches(n, town)],
            [n for n in newest if names_no_town(n, town)],
        )

    def reportable(notice):
        """Apply the current settings, also to notices queued under earlier ones."""
        return matches(notice, town) or (general_events(entry) and names_no_town(notice, town))

    def event_enabled():
        """Without the event entity nothing would empty the queue."""
        registry = er.async_get(hass)
        entity_id = registry.async_get_entity_id(
            "event", DOMAIN, f"{entry.entry_id}_{EVENT_NEW_NOTICE}"
        )
        return entity_id is None or not registry.async_get(entity_id).disabled

    async def update():
        nonlocal reported_failures, reported_invalid, storage_failed
        try:
            all_notices, failures, invalid = await collect_pages(
                pages, fetch_page, EXPECTED_ERRORS, cache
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
        selected, general = select(all_notices)
        # Remember all towns so changes to matching cannot turn old notices into new ones.
        try:
            await notices_store.async_record(
                cache[1].notices,
                all_notices,
                # Unreadable boxes can hide notices below the visible first-page floor.
                # Keep the previous floor until both pages and notices are readable.
                bool(failures or invalid),
                reportable,
                event_enabled(),
            )
        except (OSError, HomeAssistantError) as err:
            if not storage_failed:
                _LOGGER.warning("Could not save notice events, will retry: %s", err)
            storage_failed = True
        else:
            if storage_failed:
                _LOGGER.info("Notice event storage is available again")
            storage_failed = False
        previous = coordinator.data or {}
        complete = not failures and not invalid
        return {
            "notices": selected,
            "general": general,
            "listed": len(all_notices),
            "invalid": invalid,
            "checked": dt_util.utcnow() if not failures else previous.get("checked"),
            "failed_pages": sorted(failures),
            "complete": complete,
            "notice_storage_available": not storage_failed,
        }

    coordinator = DataUpdateCoordinator(
        hass,
        logger=_LOGGER,
        name=f"Közműfigyelő {entry.data[CONF_TOWN]}",
        update_method=update,
        update_interval=timedelta(hours=6),
    )
    coordinator.notice_store = notices_store
    coordinator.reportable = reportable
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
