"""Device Presets integration."""

from __future__ import annotations

from pathlib import Path
import logging
from typing import Any

import voluptuous as vol
from homeassistant.components import websocket_api
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, ServiceCall, ServiceResponse, SupportsResponse
from homeassistant.exceptions import ConfigEntryError, HomeAssistantError
from homeassistant.helpers.typing import ConfigType

from .const import CARD_URL, DOMAIN
from .manager import PresetGroup, entry_store
from .presets import PresetError

_LOGGER = logging.getLogger(__name__)

BASE_FIELDS = {vol.Required("group"): str, vol.Required("name"): str}
LIST_SCHEMA = vol.Schema({
    vol.Required("group"): str,
    vol.Optional("limit", default=50): vol.All(vol.Coerce(int), vol.Range(min=1, max=100)),
    vol.Optional("offset", default=0): vol.All(vol.Coerce(int), vol.Range(min=0)),
})
SCHEMAS = {
    "save": vol.Schema({**BASE_FIELDS, vol.Optional("overwrite", default=False): bool}),
    "apply": vol.Schema(BASE_FIELDS),
    "rename": vol.Schema({**BASE_FIELDS, vol.Required("new_name"): str}),
    "delete": vol.Schema(BASE_FIELDS),
}


def _get_group(hass: HomeAssistant, key: str) -> PresetGroup:
    """Find a loaded group by entry ID or unique display name."""
    groups = hass.data[DOMAIN]
    if key in groups:
        return groups[key]
    matches = [group for group in groups.values() if group.title.casefold() == key.casefold()]
    if len(matches) == 1:
        return matches[0]
    raise PresetError("Preset group not found or not loaded.")


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/list"})
@websocket_api.async_response
async def ws_list(hass: HomeAssistant, connection, msg: dict[str, Any]) -> None:
    """List loaded groups for authenticated administrators."""
    connection.send_result(msg["id"], [
        group.summary() for group in hass.data.get(DOMAIN, {}).values()
        if group.loaded
    ])


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register local card assets, dashboard API and native HA actions once."""
    hass.data.setdefault(DOMAIN, {})
    # Static JS only; no unauthenticated state or control endpoint.
    await hass.http.async_register_static_paths([
        StaticPathConfig(
            CARD_URL,
            str(Path(__file__).parent / "frontend" / "device-presets-card.js"),
            False,
        )
    ])
    websocket_api.async_register_command(hass, ws_list)

    async def ensure_admin(call: ServiceCall) -> None:
        """Allow administrators and trusted HA system automations only."""
        if call.context.user_id:
            user = await hass.auth.async_get_user(call.context.user_id)
            if user is None or not user.is_admin:
                raise HomeAssistantError("Device Presets requires administrator access.")

    async def handle(call: ServiceCall) -> None:
        await ensure_admin(call)
        try:
            group = _get_group(hass, call.data["group"])
            await group.operate(call.service, call.data, call.context)
        except PresetError as exc:
            raise HomeAssistantError(str(exc)) from exc

    async def handle_list(call: ServiceCall) -> ServiceResponse:
        """Read a paginated, isolated snapshot; never control a device."""
        await ensure_admin(call)
        try:
            group = _get_group(hass, call.data["group"])
            return await group.catalog(call.data["offset"], call.data["limit"])
        except PresetError as exc:
            raise HomeAssistantError(str(exc)) from exc

    hass.services.async_register(
        DOMAIN, "list", handle_list, schema=LIST_SCHEMA,
        supports_response=SupportsResponse.ONLY,
    )
    for service, schema in SCHEMAS.items():
        hass.services.async_register(DOMAIN, service, handle, schema=schema)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Load an independent collection."""
    try:
        group = PresetGroup(hass, entry)
        await group.async_load()
    except PresetError as exc:
        _LOGGER.error("Unable to load preset group %s: %s", entry.title, exc)
        raise ConfigEntryError(str(exc)) from exc
    hass.data[DOMAIN][entry.entry_id] = group
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Stop accepting operations; leave storage intact."""
    group = hass.data[DOMAIN].get(entry.entry_id)
    if group:
        async with group.lock:
            group.loaded = False
            hass.data[DOMAIN].pop(entry.entry_id, None)
    return True


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Delete saved programs only when the user removes the config entry."""
    await entry_store(hass, entry.entry_id).async_remove()
