"""Config flow for Közműfigyelő."""

import voluptuous as vol
from homeassistant import config_entries

from .const import CONF_PAGES, CONF_TOWN, DEFAULT_PAGES, DOMAIN


class KozmufigyeloFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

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
                vol.Required(CONF_PAGES, default=DEFAULT_PAGES): vol.All(
                    vol.Coerce(int), vol.Range(min=1, max=3)
                ),
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)
