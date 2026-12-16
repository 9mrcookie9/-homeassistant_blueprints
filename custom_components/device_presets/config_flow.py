"""UI configuration for a group of numeric Home Assistant entities."""

from __future__ import annotations

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.const import CONF_NAME
from homeassistant.helpers import selector

from .const import CONF_ENTITIES, CONF_GUARD, DOMAIN
from .presets import PresetError, clean_name, validate_entities


class DevicePresetsConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Configure one independent preset collection per entry."""

    VERSION = 1

    async def async_step_user(self, user_input=None):
        """Configure a new preset group, with optional active-device guard."""
        errors = {}
        if user_input is not None:
            try:
                name = clean_name(user_input[CONF_NAME])
                entities = validate_entities(user_input[CONF_ENTITIES])
                if any(entry.title.casefold() == name.casefold()
                       for entry in self._async_current_entries()):
                    errors["base"] = "duplicate_name"
                else:
                    return self.async_create_entry(
                        title=name,
                        data={
                            CONF_ENTITIES: list(entities),
                            CONF_GUARD: user_input.get(CONF_GUARD) or None,
                        },
                    )
            except PresetError:
                errors["base"] = "invalid_settings"

        schema = vol.Schema({
            vol.Required(CONF_NAME, default="Device presets"): selector.TextSelector(),
            vol.Required(CONF_ENTITIES): selector.EntitySelector(
                selector.EntitySelectorConfig(
                    domain=["number", "input_number"], multiple=True
                )
            ),
            vol.Optional(CONF_GUARD): selector.EntitySelector(
                selector.EntitySelectorConfig(domain="binary_sensor")
            ),
        })
        return self.async_show_form(
            step_id="user", data_schema=schema, errors=errors
        )
