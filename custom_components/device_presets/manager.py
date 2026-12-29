"""Persistence and Home Assistant state/action adapter."""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import Context, HomeAssistant
from homeassistant.helpers.storage import Store

from .const import CONF_ENTITIES, CONF_GUARD, DOMAIN, STORAGE_VERSION
from .presets import (
    NumberState, PresetError, capture, clean_name, ensure_idle, finite_number,
    find_name, remove, rename, upsert, validate_entities, validate_preset,
)


def entry_store(hass: HomeAssistant, entry_id: str) -> Store:
    """One HA-managed, versioned storage record per config entry."""
    return Store(hass, STORAGE_VERSION, f"{DOMAIN}.{entry_id}")


class PresetGroup:
    """Manage a configured group without fixed preset slots."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry_id = entry.entry_id
        self.title = entry.title
        self.entities = validate_entities(entry.data[CONF_ENTITIES])
        self.guard = entry.data.get(CONF_GUARD)
        self.store = entry_store(hass, self.entry_id)
        self.presets: dict[str, dict[str, float]] = {}
        self.lock = asyncio.Lock()
        self.loaded = False

    async def async_load(self) -> None:
        """Restore previously saved presets without discarding malformed data."""
        data = await self.store.async_load()
        if data is not None:
            if not isinstance(data, dict) or not isinstance(data.get("presets"), dict):
                raise PresetError("Invalid preset storage; restore a backup.")
            restored = {}
            for name, values in data["presets"].items():
                if not isinstance(values, dict):
                    raise PresetError("Invalid preset storage; restore a backup.")
                restored = upsert(
                    restored, clean_name(name),
                    {entity_id: finite_number(value) for entity_id, value in values.items()},
                )
            self.presets = restored
        self.loaded = True

    def _states(self) -> dict[str, NumberState]:
        """Get currently advertised values and bounds."""
        states = {}
        for entity_id in self.entities:
            if (state := self.hass.states.get(entity_id)) is not None:
                states[entity_id] = NumberState(state.state, state.attributes)
        return states

    def _ensure_idle(self) -> None:
        state = self.hass.states.get(self.guard) if self.guard else None
        ensure_idle(self.guard, state.state if state else None)

    async def _persist(self, presets: dict[str, dict[str, float]]) -> None:
        """Commit in-memory changes only after storage succeeds."""
        await self.store.async_save({"presets": presets})
        self.presets = presets

    def summary(self) -> dict[str, Any]:
        """Return a JSON-safe, isolated collection for the admin dashboard."""
        return {
            "id": self.entry_id,
            "name": self.title,
            "entities": list(self.entities),
            "guard": self.guard,
            "presets": [
                {"name": name, "values": dict(values)}
                for name, values in sorted(self.presets.items(), key=lambda p: p[0].casefold())
            ],
        }

    async def catalog(self, offset: int = 0, limit: int = 50) -> dict[str, Any]:
        """Get a consistent, bounded read-only page even while a device is busy."""
        if not isinstance(offset, int) or not isinstance(limit, int) or offset < 0 or not 1 <= limit <= 100:
            raise PresetError("Invalid catalog page.")
        async with self.lock:
            if not self.loaded:
                raise PresetError("Preset group is not available.")
            snapshot = self.summary()
            presets = snapshot["presets"]
            snapshot["total"] = len(presets)
            snapshot["offset"] = offset
            snapshot["presets"] = presets[offset:offset + limit]
            return snapshot

    async def operate(
        self, operation: str, data: Mapping[str, Any], context: Context,
    ) -> None:
        """Serialize operations and never start a device."""
        async with self.lock:
            if not self.loaded:
                raise PresetError("Preset group is not available.")
            name = clean_name(data["name"])
            if operation == "save":
                self._ensure_idle()
                values = capture(self.entities, self._states())
                await self._persist(upsert(self.presets, name, values, data.get("overwrite", False)))
            elif operation == "rename":
                await self._persist(rename(self.presets, name, data["new_name"]))
            elif operation == "delete":
                await self._persist(remove(self.presets, name))
            elif operation == "apply":
                self._ensure_idle()
                existing = find_name(self.presets, name)
                if existing is None:
                    raise PresetError("Preset not found.")
                # Validate ALL parameters before issuing the first command.
                values = validate_preset(self.entities, self.presets[existing], self._states())
                applied = []
                for entity_id, value in values.items():
                    try:
                        self._ensure_idle()
                        # Revalidate in case availability or bounds have changed.
                        validate_preset((entity_id,), {entity_id: value}, self._states())
                        domain = entity_id.split(".", 1)[0]
                        await self.hass.services.async_call(
                            domain, "set_value",
                            {"entity_id": entity_id, "value": value},
                            blocking=True, context=context,
                        )
                        applied.append(entity_id)
                    except Exception as exc:
                        # Commands are sequential, not transactional. Do not retry
                        # or roll back against potentially active equipment.
                        completed = ", ".join(applied) or "none"
                        raise PresetError(
                            f"Apply stopped at {entity_id}. Already sent: {completed}. {exc}"
                        ) from exc
            else:
                raise PresetError("Unknown preset operation.")
