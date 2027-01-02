DOMAIN = "kozmufigyelo"
CONF_TOWN = "town"
CONF_PAGES = "pages"
DEFAULT_PAGES = 3


def configured_pages(entry):
    """Use the option when set, including for entries created before options existed."""
    return entry.options.get(CONF_PAGES, entry.data[CONF_PAGES])
