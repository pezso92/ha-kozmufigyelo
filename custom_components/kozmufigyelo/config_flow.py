"""Config flow for Közműfigyelő."""

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback

from .const import CONF_PAGES, CONF_TOWN, DEFAULT_PAGES, DOMAIN, configured_pages


def pages_fields(default):
    """Validate the number of listing pages in both forms."""
    return {
        vol.Required(CONF_PAGES, default=default): vol.All(vol.Coerce(int), vol.Range(min=1, max=3))
    }


class KozmufigyeloFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        """Return the options flow for an existing town."""
        return KozmufigyeloOptionsFlow()

    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input is not None:
            town = user_input[CONF_TOWN].strip()
            if len(town) < 2 or len(town) > 80:
                errors["base"] = "invalid_town"
            else:
                await self.async_set_unique_id("dpmv_" + town.casefold())
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=f"DPMV – {town}",
                    data={CONF_TOWN: town, CONF_PAGES: user_input[CONF_PAGES]},
                )
        schema = vol.Schema(
            {
                vol.Required(CONF_TOWN): str,
                **pages_fields(DEFAULT_PAGES),
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)


class KozmufigyeloOptionsFlow(config_entries.OptionsFlowWithReload):
    """Change the listing depth without removing the town or its saved state."""

    async def async_step_init(self, user_input=None):
        """Show and save the page count."""
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(pages_fields(configured_pages(self.config_entry))),
        )
