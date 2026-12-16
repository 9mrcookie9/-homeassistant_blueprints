"""Home Assistant-independent validation and preset operations."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Mapping

from .const import ALLOWED_DOMAINS


class PresetError(ValueError):
    """Invalid or currently unavailable preset operation."""


def clean_name(value: str) -> str:
    """Return a trimmed, bounded, nonempty human-readable name."""
    if not isinstance(value, str):
        raise PresetError("Enter a preset name (1–64 characters).")
    name = value.strip()
    if not name or len(name) > 64 or any(ord(c) < 32 for c in name):
        raise PresetError("Enter a preset name (1–64 characters).")
    return name


def finite_number(value: Any) -> float:
    """Reject missing, non-numeric and non-finite states."""
    if isinstance(value, bool):
        raise PresetError("A numeric value is required.")
    try:
        number = float(value)
    except (ValueError, TypeError, OverflowError) as exc:
        raise PresetError("A numeric value is required.") from exc
    if not math.isfinite(number):
        raise PresetError("A finite numeric value is required.")
    return number


def validate_entities(entities: list[str] | tuple[str, ...]) -> tuple[str, ...]:
    """Accept only distinct, writable numeric entity domains."""
    if not entities or any(
        not isinstance(e, str)
        or e.count(".") != 1
        or e.split(".")[0] not in ALLOWED_DOMAINS
        or not e.split(".")[1]
        for e in entities
    ):
        raise PresetError("Select one or more number or input_number entities.")
    return tuple(dict.fromkeys(entities))


@dataclass(frozen=True)
class NumberState:
    """Numeric entity state and advertised constraints."""

    value: Any
    attributes: Mapping[str, Any]


def validate_value(entity_id: str, value: Any, state: NumberState | None) -> float:
    """Validate a saved or captured value against current entity constraints."""
    if state is None or state.value in ("unknown", "unavailable", None):
        raise PresetError(f"{entity_id}: entity is unavailable.")
    number = finite_number(value)
    a = state.attributes
    minimum = finite_number(a.get("min"))
    maximum = finite_number(a.get("max"))
    step = finite_number(a.get("step"))
    if minimum > maximum or step <= 0:
        raise PresetError(f"{entity_id}: invalid numeric constraints.")
    if number < minimum - 1e-8 or number > maximum + 1e-8:
        raise PresetError(f"{entity_id}: value {number:g} is outside {minimum:g}–{maximum:g}.")
    # Use the entity's minimum as the step origin, allowing rounding noise.
    steps = (number - minimum) / step
    if not math.isclose(steps, round(steps), rel_tol=0, abs_tol=1e-6):
        raise PresetError(f"{entity_id}: value {number:g} does not match step {step:g}.")
    return number


def capture(entities: tuple[str, ...], states: Mapping[str, NumberState]) -> dict[str, float]:
    """Collect and validate all configured states before saving."""
    values = {}
    for entity_id in entities:
        state = states.get(entity_id)
        values[entity_id] = validate_value(entity_id, state.value if state else None, state)
    return values


def validate_preset(
    entities: tuple[str, ...],
    values: Mapping[str, Any],
    states: Mapping[str, NumberState],
) -> dict[str, float]:
    """Prevalidate every setting; never apply stale or injected entity IDs."""
    if set(values) != set(entities):
        raise PresetError("This preset does not match the group's configured entities.")
    return {e: validate_value(e, values[e], states.get(e)) for e in entities}


def ensure_idle(guard_entity: str | None, guard_state: str | None) -> None:
    """Fail closed if a configured runtime guard is not explicitly off."""
    if guard_entity and guard_state != "off":
        raise PresetError(f"{guard_entity}: device is active or unavailable.")


def find_name(presets: Mapping[str, Any], name: str) -> str | None:
    """Resolve names case-insensitively."""
    return next((key for key in presets if key.casefold() == name.casefold()), None)


def upsert(
    presets: Mapping[str, dict[str, float]], name: str,
    values: dict[str, float], overwrite: bool = False,
) -> dict[str, dict[str, float]]:
    """Construct an updated collection without mutating persisted data."""
    name = clean_name(name)
    existing = find_name(presets, name)
    if existing is not None and not overwrite:
        raise PresetError("A preset with this name already exists.")
    result = dict(presets)
    if existing is not None:
        del result[existing]
    result[name] = dict(values)
    return result


def rename(
    presets: Mapping[str, dict[str, float]], name: str, new_name: str,
) -> dict[str, dict[str, float]]:
    """Rename without replacing another preset."""
    old = find_name(presets, clean_name(name))
    new = clean_name(new_name)
    if old is None:
        raise PresetError("Preset not found.")
    collision = find_name(presets, new)
    if collision is not None and collision != old:
        raise PresetError("A preset with this name already exists.")
    result = dict(presets)
    result[new] = result.pop(old)
    return result


def remove(presets: Mapping[str, dict[str, float]], name: str) -> dict[str, dict[str, float]]:
    """Remove a previously saved preset."""
    existing = find_name(presets, clean_name(name))
    if existing is None:
        raise PresetError("Preset not found.")
    result = dict(presets)
    del result[existing]
    return result
