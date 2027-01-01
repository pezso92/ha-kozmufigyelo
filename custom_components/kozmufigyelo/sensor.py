"""Sensors for DPMV published news."""
from homeassistant.components.sensor import SensorEntity, SensorDeviceClass
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from .const import DOMAIN, CONF_TOWN, CONF_PAGES

async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([NoticeSensor(coordinator, entry, kind) for kind in ('latest', 'count', 'checked')])

class NoticeSensor(CoordinatorEntity, SensorEntity):
    _attr_has_entity_name = True
    def __init__(self, coordinator, entry, kind):
        super().__init__(coordinator)
        self.entry, self.kind = entry, kind
        self._attr_unique_id = f'{entry.entry_id}_{kind}'
        self._attr_translation_key = kind
        self._attr_device_info = {'identifiers': {(DOMAIN, entry.entry_id)}, 'name': f'DPMV – {entry.data[CONF_TOWN]}', 'manufacturer': 'DPMV'}
        if kind == 'checked': self._attr_device_class = SensorDeviceClass.TIMESTAMP

    @property
    def available(self):
        # Last full refresh remains visible when the source subsequently fails.
        if self.kind == 'checked':
            return self.coordinator.data is not None
        return super().available

    @property
    def native_value(self):
        data = self.coordinator.data
        if self.kind == 'count': return len(data['notices'])
        if self.kind == 'checked': return data['checked']
        return data['notices'][0].title[:255] if data['notices'] else None

    @property
    def extra_state_attributes(self):
        data = self.coordinator.data
        attrs = {'source_available': self.coordinator.last_update_success, 'complete': data['complete'] and self.coordinator.last_update_success, 'failed_pages': data['failed_pages'], 'attempted_utc': data['attempted'].isoformat()}
        if self.kind == 'latest':
            attrs.update({'unreadable_notices': data['invalid'], 'town': self.entry.data[CONF_TOWN], 'pages_checked': self.entry.data[CONF_PAGES], 'coverage': 'listing_title_and_excerpt_only', 'notices': [{'title': n.title, 'url': n.url, 'published_local': n.published, 'excerpt': n.excerpt} for n in data['notices'][:20]]})
        return attrs
