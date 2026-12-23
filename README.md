# Eldom Integration for Home Assistant — legacy IoT convector fork

This is a development fork of [qbaware/homeassistant-eldom](https://github.com/qbaware/homeassistant-eldom), originally created by the upstream Eldom integration contributors. It extends support for older Eldom convector heaters.

- **Upstream base:** [homeassistant-eldom 7.5.0](https://github.com/qbaware/homeassistant-eldom/releases/tag/7.5.0)
- **General documentation:** [Original README at version 7.5.0](https://github.com/qbaware/homeassistant-eldom/blob/7.5.0/README.md) — supported devices, installation, account configuration, standard features and upstream community.
- **Fork version:** `7.5.0.dev1`
- **Companion library:** [vsalx/pyeldom-tmp](https://github.com/vsalx/pyeldom-tmp), based on [qbaware/pyeldom 2.2.0](https://github.com/qbaware/pyeldom/tree/2.2.0). The integration installs the pinned fork dependency automatically.

## Device compatibility

| Device / platform | Support in this fork |
| --- | --- |
| Older IoT convectors — **Eldom** app / `iot.myeldom.com` (device type `HTRCNV`) | Primary target; all additional features described below. Legacy IoT support is experimental upstream. Firmware capabilities may vary. |
| Newer convectors — **My Eldom** app / `myeldom.com` | Standard upstream support retained; the additional legacy IoT features are not implemented for these models. |
| Other supported Eldom devices, including boilers | Existing upstream support retained; no fork-specific controls added. |

The fork still operates through Eldom's cloud APIs, not through the local network.
The additional features have automated tests; not all have been validated on physical devices.

## What this fork adds

### Standard thermostat card

Both native **Antifreeze Protection** and **Open Window Mode** can be controlled independently directly on the built-in Home Assistant Thermostat card, alongside the usual Off/Heat controls and target temperature. **No custom card is required.**

<img src="docs/eldom-thermostat-card.webp" alt="Standard Home Assistant thermostat showing Heat, Antifreeze on and Window smart" width="420">

*Actual Home Assistant dashboard using an older Eldom IoT convector.*

Edit the Thermostat card and add these features:

| Home Assistant feature | Style | Options |
| --- | --- | --- |
| HVAC modes | Buttons | Off / Heat |
| Preset modes | Dropdown | Antifreeze off / Antifreeze on |
| Fan modes | Dropdown | Window off / Window on / Window smart |

Home Assistant's standard card has no dedicated open-window feature. This fork uses the fan-mode interface to expose a second independent dropdown. It changes only the native window detection policy; it does not operate a fan. The editor and service interface still use fan terminology (`fan_mode` / `climate.set_fan_mode`), and the stock card controls its icon and feature name. The options themselves are named for the window policy. Open Window Mode is a configured policy, not a sensor indicating that a window is currently open.

Both dropdowns stay synchronized with their separate entities and with settings read from the official app.

Example YAML (replace the climate entity ID):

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

An optional bundled [custom thermostat card](docs/test-convector-energy.md#thermostat-and-independent-antifreeze-toggle-in-one-card) is also available for dedicated controls instead of the stock dropdowns.

### Additional native controls

Available as separate entities on the legacy IoT convector's device page, and usable in dashboards and automations:

| Entity | Function |
| --- | --- |
| Antifreeze Protection | Switch — native antifreeze on/off, independent of heating mode and target temperature. |
| Open Window Mode | Select — off, on or smart window detection policy. |
| Child Lock | Switch — enable or disable the device's child lock. |
| Sleep Mode | Switch — enable or disable the native sleep mode. |
| Delayed Start | Time — schedule the next occurrence of a clock time using the heater's clock (today or tomorrow), not a duration. Submitting the time schedules it immediately. Cancel with the climate entity's Turn off action. |

Settings are polled approximately every 30 seconds; unsupported settings can become unavailable independently. Temperature changes preserve existing device parameters, including child lock. The weekly programmer is unchanged.

### Historical energy consumption

- **Estimated Daily Energy:** daily kWh calculated from the legacy app's power-class conversion, using the device's statistics. Statistics are fetched separately from climate polling, approximately every five minutes.
- **Eldom Imported Energy:** completed hourly energy records, including available past dates, imported into Home Assistant's long-term statistics for the Energy dashboard and hourly or daily charts. Records are deduplicated and retained across restarts. Missing dates and ambiguous daylight-saving transition days are not fabricated.

See [energy configuration and verification](docs/test-convector-energy.md#verify) and [hourly consumption charts](docs/test-convector-energy.md#hourly-consumption-chart).

### Recent consumption and estimated power

Upstream 7.5.0 introduced day/night cumulative energy counters for legacy IoT convectors. This fork additionally uses their changes over consecutive normal status polls (approximately 30 seconds apart) to expose:

| Entity | Function |
| --- | --- |
| Recent Energy Consumption | Binary sensor — on when day or night energy increases, off when neither changes. |
| Estimated Average Power | Average watts over the last valid sampling interval; disabled by default until the counter unit is verified. |

No additional polling requests are needed. Both entities require two valid samples. These are **not direct real-time relay or instantaneous power readings**: counters may update in batches, so an off state does not necessarily mean the heater is idle. Power estimation assumes the cumulative counters are in Wh; this unit remains unverified. Resets, stale replies and long sampling gaps are excluded.

The upstream day/night energy sensors and the historical imported energy source are alternative ways to account for the same heater. **Do not add them together in the Energy dashboard.** See [counter calibration and validation](docs/test-convector-energy.md#verify-new-tariff-counters-and-recent-consumption).

## Installing or updating this fork

Follow the [upstream installation and usage instructions](https://github.com/qbaware/homeassistant-eldom/blob/7.5.0/README.md#installation), but use this fork's URL as the HACS custom repository (category **Integration**):

```
https://github.com/vsalx/homeassistant-eldom-tmp
```

Install or redownload the latest `main`, restart Home Assistant, and refresh the dashboard. The matching Python library is installed automatically; no manual pip installation is required.

This replaces the original integration under the same `eldom` domain, not alongside it. Keep the existing Eldom configuration entry to retain existing entities and settings.

For more details, including TrueNAS installation, rollback, and hardware verification, see the [fork's test guide](docs/test-convector-energy.md).

## Credits and issues

All credit for the original integration and upstream device support goes to [qbaware/homeassistant-eldom](https://github.com/qbaware/homeassistant-eldom) and [qbaware/pyeldom](https://github.com/qbaware/pyeldom) and their contributors. Please use [this fork's issues](https://github.com/vsalx/homeassistant-eldom-tmp/issues) for problems with the features added here.
