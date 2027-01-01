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

_LOGGER = logging.getLogger(__name__)
PLATFORMS = ["sensor"]
MAX_BYTES = 1_500_000


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    session = async_get_clientsession(hass)
    reported_invalid = 0

    async def update():
        nonlocal reported_invalid
        all_notices = {}
        invalid = 0
        try:
            for page in range(1, entry.data[CONF_PAGES] + 1):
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
                listing = await hass.async_add_executor_job(parse_listing, html)
                invalid += listing.invalid
                for notice in listing.notices:
                    all_notices[notice.url] = notice
            selected = sorted(
                (n for n in all_notices.values() if matches(n, entry.data[CONF_TOWN])),
                key=lambda n: n.published,
                reverse=True,
            )
            if invalid and invalid != reported_invalid:
                _LOGGER.warning("%s DPMV notices could not be read and were skipped", invalid)
            reported_invalid = invalid
            return {"notices": selected, "checked": dt_util.utcnow(), "invalid": invalid}
        except (aiohttp.ClientError, TimeoutError, ValueError, UnicodeError) as err:
            raise UpdateFailed(f"DPMV listing unavailable: {err}") from err

    coordinator = DataUpdateCoordinator(
        hass,
        logger=_LOGGER,
        name=f"Közműfigyelő {entry.data[CONF_TOWN]}",
        update_method=update,
        update_interval=timedelta(hours=6),
    )
    await coordinator.async_config_entry_first_refresh()
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    if await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        hass.data[DOMAIN].pop(entry.entry_id, None)
        return True
    return False
