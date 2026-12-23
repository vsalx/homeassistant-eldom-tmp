[![Discord](https://img.shields.io/discord/1312381782942810192?logo=discord&labelColor=white&label=Discord)](https://discord.gg/4sRmgb9Vph)
[![hassfest](https://github.com/qbaware/homeassistant-eldom/actions/workflows/hassfest-validation.yaml/badge.svg?branch=main)](https://github.com/qbaware/homeassistant-eldom/actions/workflows/hassfest-validation.yaml)
[![HACS-action](https://github.com/qbaware/homeassistant-eldom/actions/workflows/hacs-action-validation.yaml/badge.svg)](https://github.com/qbaware/homeassistant-eldom/actions/workflows/hacs-action-validation.yaml)

---

# Eldom Integration For Home Assistant

## Temporary convector energy test fork

This fork adds an **Estimated Daily Energy** sensor for legacy `iot.myeldom.com` convectors. It installs the matching library from an exact commit of `vsalx/pyeldom-tmp`; no manual pip install is needed. See [TrueNAS test installation and rollback](docs/test-convector-energy.md). No upstream pull requests have been opened.

Energy is estimated using the legacy app's power-class conversion. Statistics are polled separately every five minutes, with 14 spaced requests and deduplication by date. The sensor is unavailable when today's record is absent or a statistics scan fails. The hourly values are available as attributes; completed hourly records are also imported into a separate **Eldom Imported Energy** statistics source, including available past dates. It uses HA's configured timezone, deduplicates records, persists a replayable ledger, and skips ambiguous DST transition days. See the test guide for selecting this source without double counting.

Connect your [Eldom](https://eldominvest.com/en/index.html) devices to Home Assistant and operate them via Eldom's Cloud APIs with [pyeldom](https://github.com/qbaware/pyeldom).

![eldom-integration](https://github.com/user-attachments/assets/d058d86b-0796-4d2f-b686-e9d4312ecd76)

[!["Buy Me A Coffee"](https://buymeacoffee.com/assets/img/custom_images/yellow_img.png)](https://www.buymeacoffee.com/danielgospodinow), or you can just ⭐️ the repository. I'd love that too. :smile:

---

## IoT energy counters and recent power (7.5.0.dev1)

Includes upstream 7.5.0 and pyeldom 2.2.0 changes: independent offline-device
handling and support for encrypted API replies, plus day/night energy counters.
All existing thermostat controls and imported hourly statistics are retained.

For legacy IoT convectors, open the device page under Settings > Devices &
services > Eldom:

| Entity | Meaning |
| --- | --- |
| Day Energy Consumption | Cumulative day tariff counter (assumed Wh, displayed as kWh) |
| Night Energy Consumption | Cumulative night tariff counter (assumed Wh, displayed as kWh) |
| Recent Energy Consumption | On if either counter increased over the last valid status interval; Off if neither changed |
| Estimated Average Power | Average watts over the last valid status interval, assuming Wh; disabled by default until calibrated |

The last two use consecutive normal status polls (about 30 seconds apart),
without additional API requests. Recent consumption is not a live relay
indicator: counters may update in batches, so Off means no reported increment,
not necessarily that the element is idle. Power and activity are unavailable
until two valid samples are received; resets, detected stale replies, outages
and long sampling gaps are excluded. The official status example has no
instantaneous wattage or relay field.

**The counter unit is unverified upstream.** To check it, compare the sum of
both new energy sensor increases against measured energy during a known test.
For example, a 2 kW heater heating continuously for 10 minutes should add
about 0.333 kWh (333 Wh). Once verified, enable Estimated Average Power from
the device's entity list. It calculates `delta Wh × 3600 / seconds`.

Keep the existing historical statistics source if it is already configured for
Energy. The new tariff sensors are an alternative source for the same heater;
do not count them as additional consumption alongside the existing source.
See [live test instructions](docs/test-convector-energy.md#verify-new-tariff-counters-and-recent-consumption).

## Standard thermostat: antifreeze and open-window dropdowns

For legacy `iot.myeldom.com` convectors, **7.4.1.dev7 or newer** supports
both controls on the **standard Home Assistant Thermostat card**. No custom
card or dashboard resource is required.

After updating through HACS, restart Home Assistant and refresh your browser.
Edit your existing Thermostat card, open **Features**, and configure:

| Feature to add in HA | Style | What it controls | Dropdown options |
| --- | --- | --- | --- |
| Preset modes | Dropdown | Antifreeze protection | Antifreeze off / Antifreeze on |
| Fan modes | Dropdown | Open-window detection policy | Window off / Window on / Window smart |

**Why does window detection appear under Fan modes?** The integration reuses
HA's separate fan-mode control so window detection and antifreeze can each
have their own dropdown. For these convectors, this control changes only
the native open-window setting; it does not operate a fan.

The dashboard options identify the window setting explicitly, but the
feature editor still calls it **Fan modes** and HA displays a **fan icon**.
The more-info dialog and automation/service interfaces may also use fan
terminology (`fan_mode` / `climate.set_fan_mode`). The stock card does not
provide a per-feature name or icon override. When using that service, choose
`Window off`, `Window on`, or `Window smart`; these map to the native
window modes `off`, `on`, and `smart`.

Both dropdowns are independent of each other, Off/Heat, and target temperature.
The separate antifreeze switch and Open Window Mode select remain available
and synchronized. Changes made in the official app are polled every 30
seconds. Open Window Mode is the configured detection policy, not an
indication that a window is currently open. Child Lock, Sleep Mode and
Delayed Start remain separate device controls; they are not added to this card.

Alternatively, replace the example climate entity ID in this YAML:

```yaml
type: thermostat
entity: climate.your_convector
features:
  - type: climate-hvac-modes
  - type: climate-preset-modes
    style: dropdown
  - type: climate-fan-modes
    style: dropdown
```

See the [live verification guide](docs/test-convector-energy.md#stock-thermostat-independent-window-dropdown-741dev7)
for device checks.

## Native antifreeze and hourly charts

Test version **7.4.1.dev3** adds a native **Antifreeze Protection** switch for
`iot.myeldom.com` convectors, with independent polling and device readback.
Hourly consumption is already available through **Eldom Imported Energy**;
[the test guide](docs/test-convector-energy.md#hourly-consumption-chart) now
includes built-in HA hourly bar charts and a calendar-date selector.

## Thermostat with an independent antifreeze toggle

Version **7.4.1.dev4** also bundles `custom:eldom-thermostat-card`: the usual
thermostat plus a separate antifreeze switch inside one card. Heating mode and
protection stay independent. The frontend module loads automatically after
updating the integration, restarting HA, and refreshing the dashboard.
See [card configuration](docs/test-convector-energy.md#thermostat-and-independent-antifreeze-toggle-in-one-card).

## Supported devices

Currently, there's primarely support for devices that are managed by the `My Eldom` app (or the `myeldom.com` website).

Devices that are managed via the `Eldom` app (or the `iot.myeldom.com` website) are in experimental support from release [5.0.1](https://github.com/qbaware/homeassistant-eldom/releases/tag/5.0.1). Some of the devices under experimentation are flat boilers and convector heaters.

## Features

This integration allows you to control Eldom devices via Home Assistant.

Note that there's only one way to control your Eldom devices - via their Cloud APIs. There's no support for local network control.

### 1. Flat boilers

- Operational mode selection
  - `Electric` (corresponds to "Heating")
  - `Eco` (corresponds to "Smart")
  - `High Demand` (corresponds to "Study")
  - `Off`
- Set target temperature
- Display current temperature (the average of both chambers)
- Enable `Powerful mode` switch (only works while `Eco` mode is enabled)
- Display sensors
  - Heater is currently on/off
  - Day energy consumption
  - Night energy consumption
  - Saved energy
  - Energy usage reset date
  - Chamber 1 temperature
  - Chamber 2 temperature
- `Reset Energy Usage` button

### 2. Smart boilers

- Operational mode selection
  - `Electric` (corresponds to "Heating")
  - `Eco` (corresponds to "Smart")
  - `High Demand` (corresponds to "Study")
  - `Off`
- Set target temperature
- Display current temperature
- Enable `Powerful mode` switch (only works while `Eco` mode is enabled)
- Display sensors
  - Heater is currently on/off
  - Day energy consumption
  - Night energy consumption
  - Saved energy
  - Energy usage reset date
- `Reset Energy Usage` button

### 3. Naturela boilers

- Operational mode selection
  - `Electric` (corresponds to "On")
  - `Eco` (corresponds to "Holiday")
  - `Off`
- Set target temperature
- Display current temperature
- Enable `Powerful mode` switch (only works while the boiler is not off)
- Display sensors
  - Heater is currently on/off
  - Day energy consumption
  - Night energy consumption
  - Energy usage reset date
  - Solar collector temperature
  - Boiler intake temperature
  - Tank temperature (top, middle, and bottom zones)
  - Electric heater activation temperature
- `Reset Energy Usage` button

### 4. Convector heaters

- Operational mode selection
  - `Heat`
  - `Off`
- Set target temperature
- Display current temperature

### 5. IoT flat boilers

Devices managed via the `Eldom` app (or the `iot.myeldom.com` website) — see the [experimental support note](#supported-devices) above.

- Operational mode selection
  - `Electric` (corresponds to "Extra safe")
  - `Eco` (corresponds to "Eco")
  - `High Demand` (corresponds to "Smart")
  - `Performance` (corresponds to "Powerful")
  - `Off`
- Display current temperature (no target temperature control yet)
- Display sensors
  - Heater is currently on/off
  - Chamber 1 temperature
  - Chamber 2 temperature

### 6. IoT convector heaters

Devices managed via the `Eldom` app (or the `iot.myeldom.com` website) — see the [experimental support note](#supported-devices) above.

- Operational mode selection
  - `Heat`
  - `Off`
- Set target temperature
- Display current temperature
- Display sensors
  - Day energy consumption
  - Night energy consumption

### Showcase

![Flat boiler detailed view](./docs/flat-boiler-detailed-view-new.png)

![Flat boiler main view](./docs/flat-boiler-main-view-new.png)

## Installation

### HACS Installation (Recommended)

0. Install HACS if it's not already installed. Look at [this](https://www.youtube.com/watch?v=0hDyVoDGFbc) video.
1. Open HACS.
2. Select `Integrations`, then select the 3-dots in the upper-right corner, then select `Custom Repositories`.
3. Put the reposity URL in the `Repository` field, then select `Integration` in the `Category` dropdown list and click `Add`.
4. Now, you can search for `Eldom` in HACS and install the integration.
5. After the installation, you need to restart Home Assistant.
6. Now, you can proceed with [Usage](#usage).

I've made a video tutorial on YouTube on how to do all this:

[![Watch the video](https://img.youtube.com/vi/57qsCXNVMMA/hqdefault.jpg)](https://youtu.be/57qsCXNVMMA)

### Custom components

1. Download or clone the integration to your local machine.
2. Navigate to the `custom_components` directory in your Home Assistant installation directory.
3. Copy the folder `custom_components/eldom` from the downloaded integration to the Home Assistant `custom_components` directory.
4. Restart Home Assistant.

## Usage

- After installation, go to `Settings > Devices & services > Add integration` and search for `Eldom`.
- Provide an Eldom account `email` and `password` and click `Submit`.

## Custom UI Card

If you find the default card boring, you can try out this custom one.

![image](https://github.com/user-attachments/assets/623fef6c-1c99-4ec2-ae4e-e9db7400e784)

<details>
  <summary>YAML</summary>
  
  ```yaml
  features:
    - type: target-temperature
    - type: water-heater-operation-modes
      operation_modes:
        - "off"
        - eco
        - electric
        - high_demand
  type: tile
  entity: water_heater.flat_boiler_edab63cb2b9c
  color: primary
  name: Flat Boiler
  hide_state: false
  show_entity_picture: false
  vertical: true
  state_content:
    - state
    - last-changed
  ```
</details>

## Community

For additional questions, you can head over to our [Discord channel](https://discord.gg/4sRmgb9Vph).



## Native convector controls (7.4.1.dev6)

Legacy **IoT Eldom** convectors now expose an **Open Window Mode** select
(`off`, `on`, `smart`), **Child Lock** and **Sleep Mode** switches, and a
**Delayed Start** time entity. Settings are polled every 30 seconds, including
changes made in the official app. Unsupported settings become unavailable
independently of heating and energy entities.

Setting Delayed Start schedules the next occurrence of that clock time using
the heater's clock (today or tomorrow, as in the app). It is not a duration.
Its state is unknown when no delayed start is active. Cancel it with the
climate entity's **Turn off** action, as the official app does. Scheduling is
immediate when the time is submitted. The weekly programmer is unchanged.

For both dropdowns on the standard thermostat, follow
[Standard thermostat: antifreeze and open-window dropdowns](#standard-thermostat-antifreeze-and-open-window-dropdowns).
The bundled custom card is an optional alternative:

```yaml
type: custom:eldom-thermostat-card
entity: climate.your_convector
antifreeze_entity: switch.your_antifreeze_protection
window_entity: select.your_open_window_mode
```

Temperature changes now preserve existing parameters, including child lock,
instead of sending default values. Sleep and delayed start status also map
to the correct heating/off state. These controls have automated protocol and
HA adapter tests; live device validation is still required.
