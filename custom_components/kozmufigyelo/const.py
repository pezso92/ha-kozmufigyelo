"""Constants and settings helpers."""

DOMAIN = "kozmufigyelo"
CONF_TOWN = "town"
CONF_PAGES = "pages"
CONF_GENERAL_EVENTS = "general_events"
DEFAULT_PAGES = 3


def configured_pages(entry):
    """Use the option when set, including for entries created before options existed."""
    return entry.options.get(CONF_PAGES, entry.data[CONF_PAGES])


def general_events(entry):
    """Tell whether notices without a town name should fire events too."""
    return entry.options.get(CONF_GENERAL_EVENTS, False)
