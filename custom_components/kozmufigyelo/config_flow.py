"""Config flow for Közműfigyelő."""

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers import selector

from .const import CONF_PAGES, CONF_TOWN, DEFAULT_PAGES, DOMAIN, configured_pages
from .identity import town_unique_id


def pages_fields(default):
    """Validate the number of listing pages in both forms."""
    return {
        vol.Required(CONF_PAGES, default=default): vol.All(
            selector.NumberSelector(
                selector.NumberSelectorConfig(
                    min=1, max=3, step=1, mode=selector.NumberSelectorMode.BOX
                )
            ),
            vol.In([1, 2, 3]),
            vol.Coerce(int),
        )
    }


class KozmufigyeloFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 2

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        """Return the options flow for an existing town."""
        return KozmufigyeloOptionsFlow()

    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input is not None:
            town = user_input[CONF_TOWN].strip()
            if len(town) < 2 or len(town) > 80 or town_unique_id(town) == "dpmv_":
                errors["base"] = "invalid_town"
            else:
                unique_id = town_unique_id(town)
                await self.async_set_unique_id(unique_id)
                self._abort_if_unique_id_configured()
                # Legacy entries may not have been migrated yet or may have a collision.
                if any(
                    town_unique_id(entry.data[CONF_TOWN]) == unique_id
                    for entry in self._async_current_entries()
                ):
                    return self.async_abort(reason="already_configured")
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
