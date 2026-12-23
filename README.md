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

## Standard thermostat antifreeze dropdown

Version **7.4.1.dev5** adds **Antifreeze on / Antifreeze off** to the built-in
Thermostat card through **Features > Preset modes > Dropdown**. Protection stays
independent of Off/Heat and target temperature. The dropdown shares state with
the native antifreeze switch and reflects official app changes. No custom card
or dashboard resource is needed. See [native-card setup](docs/test-convector-energy.md#standard-thermostat-card-native-antifreeze-dropdown-recommended).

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

To show window detection and antifreeze independently inside one thermostat,
use the bundled card and substitute your actual entity IDs:

```yaml
type: custom:eldom-thermostat-card
entity: climate.your_convector
antifreeze_entity: switch.your_antifreeze_protection
window_entity: select.your_open_window_mode
```

The custom card is optional. Since **7.4.1.dev7**, the standard thermostat
can display antifreeze and window policy as two independent dropdowns:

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

In the visual editor, add **Preset modes** for antifreeze and **Fan modes**
for window detection, both with Dropdown style. The visible window options
are **Window off**, **Window on**, and **Window smart**. This reuses HA's fan
mode control solely as a compatibility interface for native window detection;
it does not control a fan. HA's editor, service names, more-info labels and
fixed fan icon still use fan terminology. There is no supported per-feature
name/icon override in the stock card. Existing antifreeze controls and the
separate window select stay synchronized through shared coordinators.

Child Lock, Sleep Mode and Delayed Start remain separate device controls.
Update through HACS, restart HA, then refresh your browser.

Temperature changes now preserve existing parameters, including child lock,
instead of sending default values. Sleep and delayed start status also map
to the correct heating/off state. These controls have automated protocol and
HA adapter tests; live device validation is still required.
