# Home Assistant Blueprints & Device Presets

A collection of Home Assistant automation blueprints plus **Device Presets**, a
local, reusable integration for saving named groups of numeric settings.

Existing blueprints remain at their original repository paths and can still be
imported by URL. Device Presets is installed as a **HACS integration**, not a
Supervisor add-on. HACS manages one integration per repository.

## Device Presets (v0.2.0)

Create groups of writable `number` and `input_number` entities. Save the current
values as a named program, load a program, rename it, overwrite it, or delete it.
There are no fixed preset slots. Each group's settings are stored in Home
Assistant's versioned local storage and survive normal restarts. No cloud
service, extra Python package, or additional HACS dashboard plugin is needed.

An optional `binary_sensor` can prevent saving and loading while the controlled
device is busy. The guard must explicitly report `off`; unavailable or unknown
states are rejected. Only administrators can manage presets through the card
or user-initiated actions. Trusted Home Assistant system automations may call
the actions too. Loading sets numeric entities only and never presses a Start
button.

## Install with HACS

1. Open HACS and select **Custom repositories** from the menu.
2. Add `https://github.com/9mrcookie9/-homeassistant_blueprints` with category
   **Integration**. Download **Device Presets**.
3. Restart Home Assistant.
4. Go to **Settings → Devices & services → Add integration** and search for
   **Device Presets**. Create a group and select its numeric entities.
5. Register the bundled Lovelace resource once:
   **Settings → Dashboards → Resources → Add resource** (enable advanced mode
   in your profile if Resources is hidden).
   - URL: `/device_presets/device-presets-card.js?v=0.2.0`
   - Type: **JavaScript module**
6. Add a **Device Presets** card or use a manual card with the YAML below.

Supported minimum Home Assistant version: 2025.10.0. Use the latest compatible
HACS version. The custom repository can be downloaded from its default branch
without a separate release ZIP. This is a custom repository, not a submission
to the HACS default catalog.

To install manually, copy `custom_components/device_presets/` into your HA
configuration's `custom_components/` directory, then follow steps 3–6.

### Card configuration

```yaml
type: custom:device-presets-card
group: Polerka jubilerska
lang: pl
title: Zapisane programy
```

- `group`: optional group name (exact match) or config-entry ID. Without it,
  the card lists all configured groups and lets you choose one.
- `lang`: optional `pl` or `en`. Defaults to the Home Assistant UI language
  (Polish or English fallback).
- `title`: optional card title.

The card uses only HA's authenticated connection and theme colors. It compares
live values with saved values and lets you save, load, rename, override or
delete presets. Click refresh to see changes made from another client or action.
No card-mod or standalone Mushroom resource is required for this card itself.
The included example dashboard does use Mushroom.

### Jewelry tumbler / polerka jubilerska

Add a group named **Polerka jubilerska**. Select:

- `number.rock_tumbler_motor_speed`
- `number.rock_tumbler_jewelry_cycle_duration`
- `number.rock_tumbler_jewelry_reverse_interval`

As the busy sensor, choose `binary_sensor.rock_tumbler_program_active`.
If your integration assigned different entity IDs, choose the actual entities.

Use [the Polish Mushroom dashboard](examples/rock-tumbler-dashboard-pl.yaml)
as a complete dashboard in the raw configuration editor. This assumes the
previous ESPHome firmware with soft stop, cycle progress, and the entities
above. Alternatively, add the preset card alone to an existing dashboard.
No ESPHome change is required when loading presets from the HA dashboard.
The program itself is still run locally by ESPHome; load a preset, review the
settings, then press Start.

### ESPHome: programs on the landscape TFT (v0.2.0)

The optional firmware [rock-tumbler-d32-presets.yaml](examples/esphome/rock-tumbler-d32-presets.yaml)
and its required sibling header [rock_tumbler_presets.h](examples/esphome/rock_tumbler_presets.h)
extend the existing LOLIN D32 + 240×320 ST7789 large landscape interface.
Copy **both files** into the ESPHome configuration directory. Keep your existing
`secrets.yaml` entries (`wifi_ssid`, `wifi_password`, `rock_tumbler_api_key`,
`rock_tumbler_fallback_password`) and use only one configuration for the
`rock-tumbler` device at a time; back up the old YAML first.

1. Update Device Presets to 0.2.0 in HACS and restart Home Assistant. Existing
   groups, storage, and the dashboard card are unchanged.
2. Confirm that the group is named `Polerka jubilerska` (or set `preset_group`
   in the new YAML). Confirm actual entity IDs in the substitutions at the top
   of YAML. Required settings: motor speed, cycle minutes and reverse minutes.
   Optional additional settings: manual test duration, modulation amplitude,
   modulation period. The current integration stores numeric values only; the
   modulation on/off switch is not part of a preset.
3. In HA, go to ESPHome integration → the tumbler device/configure and enable
   **Allow the device to perform Home Assistant actions**. The device uses the
   existing encrypted native API; no access token or MQTT broker is required.
4. Compile/install the firmware with ESPHome 2025.10+ (2026.12 recommended).
   Test first without motor power and confirm that loading changes only settings.
5. On TFT: **Programy HA** → select a program → review values (turn the encoder
   to see page 2 if optional fields exist) → click to load. After the confirmation,
   return to the menu and press **Start biżuteria** separately. A refresh occurs
   when entering the catalog, and **Odśwież z HA** requests a new one.

The local firmware caches the first 16 alphabetically sorted programs from HA
(including their numeric values), displays a clear cached/limited-list indicator,
and persists the catalog through ESP32 flash preferences. ESPHome normally
flushes changed preferences periodically; wait at least a minute after first
sync before testing a power cycle. If HA is temporarily unreachable, the last
valid cached list is usable, but may be stale; review values before starting.
HA itself retains an unlimited collection and supports paging through the list
action. Explicit incompatible responses invalidate the cache; a catalog with a
missing required setting, unknown entity, out-of-range value, or a busy guard
other than the tumbler's own `program_active` (or no guard) is rejected. Local
loading is blocked if the motor is active, stopping, enabled or temperature
locked. It makes normal ESPHome numeric calls (which synchronize to HA), not
a remote Start call. Presets can be managed only in HA for this firmware.
Do not consider the cached list or software interlocks safety-rated.

To create programs, adjust the settings in the tumbler card, enter a name in
the preset card and select **Zapisz aktualne ustawienia**. To modify existing
saved values, select the program, adjust the device settings and use
**Nadpisz wybrany**. Rename and Delete manage the stored name only.

## Automation actions

The following actions also appear in Home Assistant's action selector.
Use the group name or configuration entry ID as `group`.

```yaml
action: device_presets.save
data:
  group: Polerka jubilerska
  name: Program 60 min
  overwrite: false
```

```yaml
action: device_presets.apply
data:
  group: Polerka jubilerska
  name: Program 60 min
```

```yaml
action: device_presets.rename
data:
  group: Polerka jubilerska
  name: Program 60 min
  new_name: Program standardowy
```

```yaml
action: device_presets.delete
data:
  group: Polerka jubilerska
  name: Program standardowy
```

The read-only action `device_presets.list` returns the catalog for a single
group. It requires response data and accepts `offset` (zero-based) and
`limit` (1–100, default 50). It can be called while a device is busy and
never sets any entities. The response includes `id`, `name`, `entities`,
`guard`, `total`, `offset`, and `presets` (each with `name` and `values`).
It uses the same administrator/trusted-system authorization as the other
native HA actions.

```yaml
action: device_presets.list
data:
  group: Polerka jubilerska
  offset: 0
  limit: 16
response_variable: catalog
```

Preset names are case-insensitively unique per group. Saving an existing name
requires explicit overwrite. All values are checked against the configured
entity list, availability, finite numeric values, and advertised min/max/step
before writing anything. Applying values calls the normal HA numeric actions
sequentially and rechecks the guard before each call. If a call fails, remaining
calls are not sent, and the error identifies which commands were already sent;
loading is **not transactional** and successful service delivery does not
guarantee physical device acknowledgement. Do not start the equipment until
you review the resulting settings. This guard is not a hardware safety interlock.

## Persistence and backup

Presets are stored per config entry in Home Assistant's standard versioned
storage, not in recorder history. Back up HA's configuration including
`.storage`. Removing a Device Presets config entry deletes its collection.
Unloading/reloading the entry does not delete it. In this first version, group
entity selection is configured when creating the integration entry; to use a
different set of entities, create another group. No cloud transfer is performed.

## Development

```sh
python -m unittest discover -s tests -v
python -m compileall -q custom_components
node --check custom_components/device_presets/frontend/device-presets-card.js
node --test tests/test_card.cjs
g++ -std=c++17 -Wall -Wextra -Werror tests/test_rock_tumbler_presets.cpp -o /tmp/test-presets
/tmp/test-presets
```

Unit tests use a small in-memory HA adapter for persistence and action calls.
They do not replace a real Home Assistant installation test. This first
release should be tested on a noncritical device before use on motor equipment.
