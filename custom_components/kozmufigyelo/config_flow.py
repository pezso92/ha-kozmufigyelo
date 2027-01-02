"""Config flow for Közműfigyelő."""

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    BooleanSelector,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)

from .const import (
    CONF_GENERAL_EVENTS,
    CONF_PAGES,
    CONF_TOWN,
    DEFAULT_PAGES,
    DOMAIN,
    configured_pages,
    general_events,
)
from .identity import town_unique_id
from .towns import DPMV_TOWNS, official_name

TOWN_SELECTOR = SelectSelector(
    SelectSelectorConfig(
        options=list(DPMV_TOWNS), custom_value=True, mode=SelectSelectorMode.DROPDOWN
    )
)


def pages_fields(default):
    """Validate the number of listing pages in both forms."""
    return {
        vol.Required(CONF_PAGES, default=default): vol.All(
            NumberSelector(
                NumberSelectorConfig(
                    min=1, max=3, step=1, mode=NumberSelectorMode.BOX
                )
            ),
            vol.In([1, 2, 3]),
            vol.Coerce(int),
        )
    }


class KozmufigyeloFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Add a town."""

    VERSION = 2

    def __init__(self):
        """Start without an entry to confirm."""
        self._data = {}

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        """Return the options flow for an existing town."""
        return KozmufigyeloOptionsFlow()

    async def async_step_user(self, user_input=None):
        """Choose a town, or type one that is not listed."""
        errors = {}
        if user_input is not None:
            town = user_input[CONF_TOWN].strip()
            known = official_name(town)
            town = known or town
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
                self._data = {CONF_TOWN: town, CONF_PAGES: user_input[CONF_PAGES]}
                return self._create() if known else await self.async_step_unknown_town()
        schema = vol.Schema(
            {vol.Required(CONF_TOWN): TOWN_SELECTOR, **pages_fields(DEFAULT_PAGES)}
        )
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(schema, user_input),
            errors=errors,
        )

    async def async_step_unknown_town(self, user_input=None):
        """Ask before adding a town that may never have a match."""
        if user_input is not None:
            return self._create()
        return self.async_show_form(
            step_id="unknown_town",
            description_placeholders={"town": self._data[CONF_TOWN]},
        )

    @callback
    def _create(self):
        """Create the entry from the accepted values."""
        return self.async_create_entry(title=f"DPMV – {self._data[CONF_TOWN]}", data=self._data)


class KozmufigyeloOptionsFlow(config_entries.OptionsFlowWithReload):
    """Change the settings without removing the town or its saved state."""

    async def async_step_init(self, user_input=None):
        """Show and save the settings."""
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)
        entry = self.config_entry
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    **pages_fields(configured_pages(entry)),
                    vol.Required(
                        CONF_GENERAL_EVENTS, default=general_events(entry)
                    ): BooleanSelector(),
                }
            ),
        )
