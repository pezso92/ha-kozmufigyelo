"""Sensors for DPMV published news."""

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CONF_PAGES, CONF_TOWN, DOMAIN


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        [NoticeSensor(coordinator, entry, kind) for kind in ("latest", "count", "checked")]
    )


class NoticeSensor(CoordinatorEntity, SensorEntity):
    _attr_has_entity_name = True

    def __init__(self, coordinator, entry, kind):
        super().__init__(coordinator)
        self.entry, self.kind = entry, kind
        self._attr_unique_id = f"{entry.entry_id}_{kind}"
        self._attr_translation_key = kind
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
            "name": f"DPMV – {entry.data[CONF_TOWN]}",
            "manufacturer": "DPMV",
        }
        if kind == "checked":
            self._attr_device_class = SensorDeviceClass.TIMESTAMP

    @property
    def native_value(self):
        data = self.coordinator.data
        if self.kind == "count":
            return len(data["notices"])
        if self.kind == "checked":
            return data["checked"]
        return data["notices"][0].title[:255] if data["notices"] else None

    @property
    def extra_state_attributes(self):
        if self.kind != "latest":
            return None
        notices = self.coordinator.data["notices"]
        return {
            "town": self.entry.data[CONF_TOWN],
            "pages_checked": self.entry.data[CONF_PAGES],
            "coverage": "listing_title_and_excerpt_only",
            "unreadable_notices": self.coordinator.data["invalid"],
            "notices": [
                {
                    "title": n.title,
                    "url": n.url,
                    "published_local": n.published,
                    "excerpt": n.excerpt,
                }
                for n in notices[:20]
            ],
        }
