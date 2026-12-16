# Home Assistant Blueprints & Device Presets

A collection of Home Assistant automation blueprints plus **Device Presets**, a
local, reusable integration for saving named groups of numeric settings.

Existing blueprints remain at their original repository paths and can still be
imported by URL. Device Presets is installed as a **HACS integration**, not a
Supervisor add-on. HACS manages one integration per repository.

## Device Presets (v0.1.0)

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
   - URL: `/device_presets/device-presets-card.js?v=0.1.0`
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
No ESPHome change is required for presets. The program itself is still run
locally by ESPHome; load a preset, review the settings, then press Start.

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
```

Unit tests use a small in-memory HA adapter for persistence and action calls.
They do not replace a real Home Assistant installation test. This first
release should be tested on a noncritical device before use on motor equipment.
