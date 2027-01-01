"""DPMV notice integration."""
import asyncio
from datetime import timedelta
import aiohttp
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util
from .const import DOMAIN, CONF_TOWN, CONF_PAGES
from .parser import parse_listing, matches

PLATFORMS = ['sensor']
MAX_BYTES = 1_500_000

async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    session = async_get_clientsession(hass)
    async def update():
        all_notices = {}
        try:
            for page in range(1, entry.data[CONF_PAGES] + 1):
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
                notices = await hass.async_add_executor_job(parse_listing, html)
                for notice in notices:
                    all_notices[notice.url] = notice
            selected = sorted((n for n in all_notices.values() if matches(n, entry.data[CONF_TOWN])), key=lambda n: n.published, reverse=True)
            return {'notices': selected, 'checked': dt_util.utcnow()}
        except (aiohttp.ClientError, TimeoutError, ValueError, UnicodeError) as err:
            raise UpdateFailed(f'DPMV listing unavailable: {err}') from err
    coordinator = DataUpdateCoordinator(hass, logger=__import__('logging').getLogger(__name__), name=f'Közműfigyelő {entry.data[CONF_TOWN]}', update_method=update, update_interval=timedelta(hours=6))
    await coordinator.async_config_entry_first_refresh()
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True

async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    if await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        hass.data[DOMAIN].pop(entry.entry_id, None)
        return True
    return False
