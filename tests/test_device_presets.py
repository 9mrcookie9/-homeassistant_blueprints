"""Run without a Home Assistant installation: pure checks + mocked adapter."""

from __future__ import annotations

import asyncio
import copy
import importlib
from pathlib import Path
import sys
import types
import unittest

# Load the pure package and manager without importing HA's integration entrypoint.
ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "custom_components" / "device_presets"
pkg = types.ModuleType("device_presets")
pkg.__path__ = [str(PACKAGE)]
sys.modules["device_presets"] = pkg

pure = importlib.import_module("device_presets.presets")
E = ("number.speed", "number.duration", "input_number.reverse")
GUARD = "binary_sensor.active"


class State:
    def __init__(self, value, **attrs):
        self.state = str(value)
        self.attributes = attrs


class Store:
    saved = {}
    fail_save = False

    def __init__(self, hass, version, key):
        self.key = key

    async def async_load(self):
        return copy.deepcopy(self.saved.get(self.key))

    async def async_save(self, data):
        if self.fail_save:
            raise OSError("disk unavailable")
        self.saved[self.key] = copy.deepcopy(data)

    async def async_remove(self):
        self.saved.pop(self.key, None)


class Services:
    def __init__(self, hass):
        self.hass = hass
        self.calls = []
        self.fail_at = None
        self.start_guard_at = None

    async def async_call(self, domain, service, data, **kwargs):
        if data["entity_id"] == self.fail_at:
            raise RuntimeError("test failure")
        self.calls.append((domain, service, dict(data), kwargs))
        if data["entity_id"] == self.start_guard_at:
            self.hass.states[GUARD] = State("on")


class Hass:
    def __init__(self):
        self.states = {
            E[0]: State(180, min=2, max=250, step=1),
            E[1]: State(60, min=1, max=240, step=1),
            E[2]: State(4, min=1, max=60, step=1),
            GUARD: State("off"),
        }
        self.services = Services(self)


def mock(name, **attrs):
    module = types.ModuleType(name)
    for k, v in attrs.items():
        setattr(module, k, v)
    sys.modules[name] = module


mock("homeassistant")
mock("homeassistant.config_entries", ConfigEntry=object)
mock("homeassistant.core", Context=object, HomeAssistant=Hass)
mock("homeassistant.helpers")
mock("homeassistant.helpers.storage", Store=Store)
manager = importlib.import_module("device_presets.manager")


def entry(id="one", title="Polerka", entities=E, guard=GUARD):
    return types.SimpleNamespace(entry_id=id, title=title,
        data={"entities": list(entities), "guard": guard})


class PureTests(unittest.TestCase):
    def setUp(self):
        self.states = {
            e: pure.NumberState("4", {"min": 1, "max": 10, "step": 1})
            for e in E
        }

    def test_numeric_domains_and_nonfinite(self):
        self.assertEqual(pure.validate_entities([E[0], E[0]]), (E[0],))
        for bad in (["button.start"], [], ["number."], ["switch.motor"]):
            with self.assertRaises(pure.PresetError):
                pure.validate_entities(bad)
        for value in (None, "unknown", "nan", float("inf"), True):
            with self.assertRaises(pure.PresetError):
                pure.finite_number(value)

    def test_capture_rejects_missing_unavailable_out_of_range(self):
        self.assertEqual(pure.capture(E, self.states), {e: 4.0 for e in E})
        for v in ("unknown", "unavailable", "11", "2.5"):
            with self.subTest(v=v):
                self.states[E[0]] = pure.NumberState(v, {"min": 1, "max": 10, "step": 1})
                with self.assertRaises(pure.PresetError):
                    pure.capture(E, self.states)

    def test_step_and_tampered_preset(self):
        state = pure.NumberState("0.3", {"min": 0.1, "max": 1.1, "step": 0.2})
        self.assertEqual(pure.validate_value(E[0], 0.7, state), 0.7)
        with self.assertRaises(pure.PresetError):
            pure.validate_value(E[0], 0.8, state)
        with self.assertRaises(pure.PresetError):
            pure.validate_preset(E, {**{e: 4 for e in E}, "button.start": 1}, self.states)

    def test_crud_no_fixed_slots_and_casefold(self):
        original = {}
        values = {e: 4.0 for e in E}
        current = pure.upsert(original, " Standard ", values)
        self.assertEqual(original, {})
        with self.assertRaises(pure.PresetError):
            pure.upsert(current, "STANDARD", values)
        current = pure.upsert(current, "standard", {e: 5.0 for e in E}, True)
        current = pure.rename(current, "standard", "Nowy")
        for i in range(50):
            current = pure.upsert(current, f"Program {i}", values)
        self.assertEqual(len(current), 51)
        self.assertEqual(len(pure.remove(current, "NOWY")), 50)


class ManagerTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        Store.saved.clear()
        Store.fail_save = False
        self.hass = Hass()
        self.group = manager.PresetGroup(self.hass, entry())
        await self.group.async_load()
        self.context = object()

    async def op(self, operation, name="Test", **data):
        await self.group.operate(operation, {"name": name, **data}, self.context)

    async def test_persistence_reload_isolation_rename_delete(self):
        await self.op("save")
        restored = manager.PresetGroup(self.hass, entry())
        await restored.async_load()
        self.assertEqual(restored.presets, self.group.presets)
        other = manager.PresetGroup(self.hass, entry("two", "Other"))
        await other.async_load()
        self.assertEqual(other.presets, {})
        await restored.operate("rename", {"name": "Test", "new_name": "Nowy"}, self.context)
        await restored.operate("delete", {"name": "Nowy"}, self.context)
        again = manager.PresetGroup(self.hass, entry())
        await again.async_load()
        self.assertEqual(again.presets, {})

    async def test_save_collision_and_storage_failure(self):
        await self.op("save")
        with self.assertRaises(pure.PresetError):
            await self.op("save", "test")
        self.hass.states[E[0]].state = "200"
        self.group.store.fail_save = True
        with self.assertRaises(OSError):
            await self.op("save", overwrite=True)
        self.assertEqual(self.group.presets["Test"][E[0]], 180)

    async def test_apply_only_numeric_services_no_start(self):
        await self.op("save")
        self.hass.states[E[0]].state = "30"
        await self.op("apply")
        calls = self.hass.services.calls
        self.assertEqual(len(calls), 3)
        self.assertEqual([x[1] for x in calls], ["set_value"] * 3)
        self.assertEqual([x[0] for x in calls], ["number","number","input_number"])
        self.assertEqual([x[2]["value"] for x in calls], [180.0,60.0,4.0])
        self.assertTrue(all(x[3]["blocking"] and x[3]["context"] is self.context for x in calls))

    async def test_guard_and_all_values_prevalidated(self):
        await self.op("save")
        for v in ("on","unknown","unavailable"):
            self.hass.states[GUARD].state = v
            with self.assertRaises(pure.PresetError):
                await self.op("apply")
            with self.assertRaises(pure.PresetError):
                await self.op("save","Other")
        self.hass.states[GUARD].state = "off"
        self.hass.states[E[2]].attributes["max"] = 3
        with self.assertRaises(pure.PresetError):
            await self.op("apply")
        self.assertEqual(self.hass.services.calls, [])

    async def test_partial_failure_stops_and_reports(self):
        await self.op("save")
        self.hass.services.fail_at = E[1]
        with self.assertRaisesRegex(pure.PresetError, "Already sent: number.speed"):
            await self.op("apply")
        self.assertEqual(len(self.hass.services.calls),1)

    async def test_guard_activates_mid_apply(self):
        await self.op("save")
        self.hass.services.start_guard_at = E[0]
        with self.assertRaisesRegex(pure.PresetError, "Already sent: number.speed"):
            await self.op("apply")
        self.assertEqual(len(self.hass.services.calls),1)

    async def test_concurrent_save_no_lost_updates(self):
        await asyncio.gather(*(self.op("save",f"Preset {i}") for i in range(20)))
        self.assertEqual(len(self.group.presets),20)
        restored=manager.PresetGroup(self.hass,entry())
        await restored.async_load()
        self.assertEqual(restored.presets,self.group.presets)

    async def test_catalog_pagination_read_only_and_snapshot_isolation(self):
        for name in ("Zeta", "alfa", "Beta"):
            await self.op("save", name)
        self.hass.states[GUARD].state = "on"
        page = await self.group.catalog(1, 1)
        self.assertEqual(page["total"], 3)
        self.assertEqual(page["offset"], 1)
        self.assertEqual(page["entities"], list(E))
        self.assertEqual(page["guard"], GUARD)
        self.assertEqual(page["presets"][0]["name"], "Beta")
        page["presets"][0]["values"][E[0]] = 2
        self.assertEqual(self.group.presets["Beta"][E[0]], 180)
        self.assertEqual(self.hass.services.calls, [])
        self.assertEqual((await self.group.catalog(100, 1))["presets"], [])
        for offset, limit in ((-1, 1), (0, 0), (0, 101)):
            with self.assertRaises(pure.PresetError):
                await self.group.catalog(offset, limit)
        self.group.loaded = False
        with self.assertRaises(pure.PresetError):
            await self.group.catalog()

    async def test_unloaded_group_rejected(self):
        self.group.loaded=False
        with self.assertRaises(pure.PresetError):
            await self.op("save")


if __name__ == "__main__":
    unittest.main()
