"""DPMV notice integration."""
import asyncio
import logging
from datetime import timedelta

import aiohttp
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .const import CONF_PAGES, CONF_TOWN, DOMAIN
from .parser import matches, parse_listing
from .source_health import collect_pages

PLATFORMS = ['sensor']
MAX_BYTES = 1_500_000
_LOGGER = logging.getLogger(__name__)
EXPECTED_ERRORS = (aiohttp.ClientError, TimeoutError, ValueError, UnicodeError)

async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    session = async_get_clientsession(hass)

    page_invalid = {}

    async def fetch_page(page):
        async with asyncio.timeout(25):
            async with session.get('https://dpmv.hu/hirek', params={'oldal': page}, allow_redirects=False) as response:
                if response.status != 200:
                    raise ValueError(f'HTTP {response.status}')
                body = bytearray()
                async for chunk in response.content.iter_chunked(65536):
                    body.extend(chunk)
                    if len(body) > MAX_BYTES:
                        raise ValueError('response too large')
                html = body.decode('utf-8-sig')
        listing = await hass.async_add_executor_job(parse_listing, html)
        page_invalid[page] = listing.invalid
        return listing.notices

    async def update():
        try:
            all_notices, failed = await collect_pages(entry.data[CONF_PAGES], fetch_page, EXPECTED_ERRORS)
        except EXPECTED_ERRORS as err:
            raise UpdateFailed(f'DPMV first page unavailable: {err}') from err
        invalid = sum(page_invalid.get(page, 0) for page in range(1, entry.data[CONF_PAGES] + 1) if page not in failed)
        if failed:
            _LOGGER.warning('DPMV listing incomplete; failed page numbers: %s', failed)
        if invalid:
            _LOGGER.warning('%s DPMV notices could not be read and were skipped', invalid)
        selected = sorted((n for n in all_notices if matches(n, entry.data[CONF_TOWN])), key=lambda n: n.published, reverse=True)
        previous = coordinator.data or {}
        now = dt_util.utcnow()
        complete = not failed and not invalid
        return {
            'notices': selected,
            'invalid': invalid,
            'checked': now if complete else previous.get('checked'),
            'attempted': now,
            'failed_pages': failed,
            'complete': complete,
        }

    coordinator = DataUpdateCoordinator(hass, logger=_LOGGER, name=f'Közműfigyelő {entry.data[CONF_TOWN]}', update_method=update, update_interval=timedelta(hours=6))
    await coordinator.async_config_entry_first_refresh()
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True

async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    if await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        hass.data[DOMAIN].pop(entry.entry_id, None)
        return True
    return False
