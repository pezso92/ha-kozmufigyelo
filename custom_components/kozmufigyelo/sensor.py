"""Sensors for DPMV published news."""

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CONF_TOWN, DOMAIN, configured_pages

ICONS = {
    "latest": "mdi:clipboard-text-search-outline",
    "general": "mdi:bullhorn-outline",
    "count": "mdi:counter",
    "checked": "mdi:clock-check-outline",
}


async def async_setup_entry(hass, entry, async_add_entities):
    """Create notice sensors."""
    coordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        [NoticeSensor(coordinator, entry, kind) for kind in ICONS]
    )


class NoticeSensor(CoordinatorEntity, SensorEntity):
    """A DPMV notice sensor."""

    _attr_has_entity_name = True
    _unrecorded_attributes = frozenset({"notices"})

    def __init__(self, coordinator, entry, kind):
        super().__init__(coordinator)
        self.entry, self.kind = entry, kind
        self._attr_unique_id = f"{entry.entry_id}_{kind}"
        self._attr_translation_key = kind
        self._attr_icon = ICONS[kind]
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
            "name": f"DPMV – {entry.data[CONF_TOWN]}",
            "manufacturer": "DPMV",
        }
        if kind == "checked":
            self._attr_device_class = SensorDeviceClass.TIMESTAMP

    @property
    def available(self):
        """Keep the last full success timestamp visible during source failures."""
        if self.kind == "checked":
            return self.coordinator.data is not None
        return super().available

    @property
    def native_value(self):
        """Return the state."""
        data = self.coordinator.data
        if self.kind == "count":
            return len(data["notices"])
        if self.kind == "checked":
            return data["checked"]
        notices = self._notices
        return notices[0].title[:255] if notices else None

    @property
    def _notices(self):
        """Return the notices this sensor shows."""
        return self.coordinator.data["general" if self.kind == "general" else "notices"]

    @property
    def extra_state_attributes(self):
        """Describe source completeness and provide original links."""
        data = self.coordinator.data
        attrs = {
            "source_available": self.coordinator.last_update_success,
            "complete": data["complete"] and self.coordinator.last_update_success,
            "failed_pages": data["failed_pages"],
            "notice_storage_available": data["notice_storage_available"],
        }
        if self.kind in ("latest", "general"):
            attrs.update(
                {
                    "town": self.entry.data[CONF_TOWN],
                    "pages_checked": configured_pages(self.entry),
                    "scope": "no_town_named" if self.kind == "general" else "town",
                    "coverage": "listing_title_and_excerpt_only",
                    "unreadable_notices": data["invalid"],
                    "notices": [
                        {
                            "title": n.title,
                            "url": n.url,
                            "published_local": n.published,
                            "excerpt": n.excerpt,
                        }
                        for n in self._notices[:20]
                    ],
                }
            )
        return attrs
