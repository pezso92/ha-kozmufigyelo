"""Downloadable diagnostics without the town name or notice texts."""

from .const import CONF_TOWN, DOMAIN, configured_pages, general_events
from .towns import official_name


async def async_get_config_entry_diagnostics(hass, entry):
    """Describe the source and the notice queue. The town would reveal where the user lives."""
    coordinator = hass.data[DOMAIN][entry.entry_id]
    data = coordinator.data
    return {
        "settings": {
            "pages": configured_pages(entry),
            "general_events": general_events(entry),
            "town_in_service_area": official_name(entry.data[CONF_TOWN]) is not None,
        },
        "source": {
            "last_update_success": coordinator.last_update_success,
            "last_error": repr(coordinator.last_exception) if coordinator.last_exception else None,
            "complete": data["complete"],
            "checked": data["checked"].isoformat() if data["checked"] else None,
            "failed_pages": data["failed_pages"],
            "unreadable_notices": data["invalid"],
        },
        "results": {
            "listed": data["listed"],
            "matching": len(data["notices"]),
            "without_town": len(data["general"]),
        },
        "events": {
            "storage_available": data["notice_storage_available"],
            **coordinator.notice_store.summary(),
        },
    }
