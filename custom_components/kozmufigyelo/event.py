"""Event entity for newly published DPMV notices."""

import asyncio

from homeassistant.components.event import EventEntity
from homeassistant.core import callback
from homeassistant.helpers.start import async_at_started
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CONF_TOWN, DOMAIN

EVENT_NEW_NOTICE = "new_notice"


async def async_setup_entry(hass, entry, async_add_entities):
    """Create the new notice event."""
    async_add_entities([NewNoticeEvent(hass.data[DOMAIN][entry.entry_id], entry)])


class NewNoticeEvent(CoordinatorEntity, EventEntity):
    """Fires once for each new notice that names the town."""

    _attr_has_entity_name = True
    _attr_icon = "mdi:bell-ring-outline"
    _attr_translation_key = EVENT_NEW_NOTICE
    _attr_event_types = [EVENT_NEW_NOTICE]
    # The last event stays valid while the source is down. Changing to unavailable and back
    # would also start automations without a new notice.
    available = True

    def __init__(self, coordinator, entry):
        """Attach the event to the town's device."""
        super().__init__(coordinator)
        self._town = entry.data[CONF_TOWN]
        self._started = False
        self._lock = asyncio.Lock()
        self._attr_unique_id = f"{entry.entry_id}_{EVENT_NEW_NOTICE}"
        self._attr_device_info = {"identifiers": {(DOMAIN, entry.entry_id)}}

    async def async_added_to_hass(self):
        """Report notices found during startup once automations are listening."""
        await super().async_added_to_hass()

        async def started(_hass):
            self._started = True
            await self._async_report()

        self.async_on_remove(async_at_started(self.hass, started))

    @callback
    def _handle_coordinator_update(self):
        """Report new notices after a refresh."""
        if self._started and self.coordinator.new_notices:
            self.hass.async_create_task(self._async_report())

    async def _async_report(self):
        """Fire one event per notice, oldest first."""
        async with self._lock:
            while self.coordinator.new_notices:
                notice = self.coordinator.new_notices.pop(0)
                self._trigger_event(
                    EVENT_NEW_NOTICE,
                    {
                        "town": self._town,
                        "title": notice.title,
                        "url": notice.url,
                        "published_local": notice.published,
                        "excerpt": notice.excerpt,
                    },
                )
                self.async_write_ha_state()
                # The state is a timestamp in milliseconds. Keep consecutive events distinct.
                await asyncio.sleep(0.01)
