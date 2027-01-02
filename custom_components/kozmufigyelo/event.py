"""Event entity for newly published DPMV notices."""

import asyncio
import logging

from homeassistant.components.event import EventEntity
from homeassistant.core import CoreState, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.event import async_call_later
from homeassistant.helpers.start import async_at_started
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CONF_TOWN, DOMAIN
from .parser import matches

EVENT_NEW_NOTICE = "new_notice"
EVENT_GENERAL_NOTICE = "general_notice"
_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(hass, entry, async_add_entities):
    """Create the new notice event."""
    async_add_entities([NewNoticeEvent(hass.data[DOMAIN][entry.entry_id], entry)])


class NewNoticeEvent(CoordinatorEntity, EventEntity):
    """Fire for each new notice that names the town, and optionally for those naming none."""

    _attr_has_entity_name = True
    _attr_icon = "mdi:bell-ring-outline"
    _attr_translation_key = EVENT_NEW_NOTICE
    _attr_event_types = [EVENT_NEW_NOTICE, EVENT_GENERAL_NOTICE]
    # Source outages must not create spurious state-change automations.
    available = True

    def __init__(self, coordinator, entry):
        """Attach the event to the town's device."""
        super().__init__(coordinator)
        self._town = entry.data[CONF_TOWN]
        self._started = False
        self._report_task = None
        self._cancel_retry = None
        self._retry_delay = 60
        self._attr_unique_id = f"{entry.entry_id}_{EVENT_NEW_NOTICE}"
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
            "name": f"DPMV – {self._town}",
            "manufacturer": "DPMV",
        }

    async def async_added_to_hass(self):
        """Report notices after automations have started."""
        await super().async_added_to_hass()

        @callback
        def started(_hass):
            self._started = True
            self._schedule_report()

        self.async_on_remove(async_at_started(self.hass, started))

    async def async_will_remove_from_hass(self):
        """Stop delivery when the entity is unloaded."""
        self._started = False
        if self._cancel_retry:
            self._cancel_retry()
            self._cancel_retry = None
        if self._report_task and not self._report_task.done():
            # Let an in-flight checkpoint finish before the entity is removed.
            await asyncio.gather(self._report_task, return_exceptions=True)
        await super().async_will_remove_from_hass()

    @callback
    def _handle_coordinator_update(self):
        """Report pending notices after a refresh."""
        self._schedule_report()

    @callback
    def _schedule_report(self):
        """Start at most one delivery task for this entity."""
        if (
            self._started
            and self._cancel_retry is None
            and self.coordinator.notice_store.has_pending
            and (self._report_task is None or self._report_task.done())
        ):
            self._report_task = self.hass.async_create_task(self._async_report(), eager_start=False)

    @callback
    def _retry_report(self, _now):
        """Retry delivery after a storage failure."""
        self._cancel_retry = None
        self._schedule_report()

    @callback
    def _fire_notice(self, notice):
        """Publish the event to Home Assistant."""
        self._trigger_event(
            EVENT_NEW_NOTICE if matches(notice, self._town) else EVENT_GENERAL_NOTICE,
            {
                "town": self._town,
                "title": notice.title,
                "url": notice.url,
                "published_local": notice.published,
                "excerpt": notice.excerpt,
            },
        )
        self.async_write_ha_state()

    async def _async_report(self):
        """Deliver pending notices oldest first and checkpoint each event."""
        while self._started and self.hass.state is CoreState.running:
            try:
                delivered = await self.coordinator.notice_store.async_deliver_one(
                    self._fire_notice, self.coordinator.reportable
                )
            except (OSError, HomeAssistantError) as err:
                _LOGGER.warning("Could not checkpoint notice delivery, retrying: %s", err)
                self._cancel_retry = async_call_later(
                    self.hass, self._retry_delay, self._retry_report
                )
                self._retry_delay = min(self._retry_delay * 2, 900)
                return
            if not delivered:
                return
            self._retry_delay = 60
            # Keep consecutive event timestamps distinct.
            await asyncio.sleep(0.01)
