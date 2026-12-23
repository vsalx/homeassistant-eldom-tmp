# Test legacy convector energy on TrueNAS

This temporary fork retains the `eldom` integration domain and all existing entity
IDs. Install it in place of the existing integration, not alongside it. Do not
delete the Eldom entry under Settings > Devices & services.

The manifest pins `pyeldom` to an immutable archive commit in `vsalx/pyeldom-tmp`.
Home Assistant installs that dependency on startup. No Git executable or manual
pip installation is required in the container. Internet access to GitHub and
Python package download services is required.

## Update through HACS

If HACS already tracks `vsalx/homeassistant-eldom-tmp`, open that entry, select
**Update information**, then **Redownload** the latest `main`, and restart Home
Assistant. The integration version should be **7.5.0.dev1**. The matching
`pyeldom-tmp` dependency installs automatically.

## Install using the TrueNAS shell

The following downloads this fork's `main`, validates the Python syntax, and
replaces only `/config/custom_components/eldom`. An existing installation is moved
to a timestamped backup outside `custom_components`. Credentials and Home
Assistant configuration entries are not read or modified by this script.

```bash
docker exec -i ix-homeassistant-homeassistant-1 python - <<'PY'
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import ast
import io
import json
import urllib.request
import zipfile

url = 'https://github.com/vsalx/homeassistant-eldom-tmp/archive/refs/heads/main.zip'
with urllib.request.urlopen(url, timeout=120) as response:
    archive = zipfile.ZipFile(io.BytesIO(response.read()))
prefixes = {name.split('custom_components/eldom/')[0] + 'custom_components/eldom/'
            for name in archive.namelist()
            if name.endswith('custom_components/eldom/manifest.json')}
if len(prefixes) != 1:
    raise RuntimeError('Unexpected archive layout; no files changed')
prefix = prefixes.pop()
manifest = json.loads(archive.read(prefix + 'manifest.json'))
if manifest['domain'] != 'eldom' or manifest['version'] != '7.5.0.dev1':
    raise RuntimeError('Unexpected test version; no files changed')
with TemporaryDirectory(prefix='eldom-test-', dir='/config') as temporary:
    staged = Path(temporary) / 'eldom'
    staged.mkdir()
    for member in archive.namelist():
        if not member.startswith(prefix) or member.endswith('/'):
            continue
        relative = Path(member[len(prefix):])
        if relative.is_absolute() or '..' in relative.parts:
            raise RuntimeError('Unsafe archive path; no files changed')
        contents = archive.read(member)
        if relative.suffix == '.py':
            ast.parse(contents, filename=str(relative))
        destination = staged / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(contents)
    target = Path('/config/custom_components/eldom')
    target.parent.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    backup = Path('/config/eldom-backups') / stamp / 'eldom'
    had_previous = target.exists()
    if had_previous:
        backup.parent.mkdir(parents=True, exist_ok=False)
        target.rename(backup)
    try:
        staged.rename(target)
    except Exception:
        if had_previous:
            backup.rename(target)
        raise
    print('Installed Eldom', manifest['version'])
    print('Previous installation backup:', backup if had_previous else 'none')
    print('Restart Home Assistant to load the test fork.')
PY
```

Then restart the container:

```bash
docker restart ix-homeassistant-homeassistant-1
```

If HACS still tracks the original repository, avoid updating/redownloading that
entry during this test: it would overwrite the test fork. The manual installation
does not change HACS repository tracking.

## Verify

1. Open Settings > Devices & services > Eldom > the legacy convector.
2. Find **Estimated Daily Energy**, in kWh. Initial setup includes dependency
   installation, followed by a statistics scan taking at least 26 seconds. Allow
   a few minutes for the first value.
3. Compare it with the current day in the ELDOM app. Close the app while scanning
   if records appear incomplete. On the tested device, counter `103` with power
   class `2` gives **6.87 kWh**.
4. Confirm Home Assistant's configured timezone is **Europe/Sofia** for a heater
   whose app was used with Bulgarian local time. The app sets the device clock
   and offset using the phone's local time. The importer assumes device hour
   slots follow the timezone configured in Home Assistant; manufacturer location
   alone is not proof. Verify the resulting hourly bars against the app.
5. Inspect entity attributes for `imported_statistic_id`,
   `statistics_time_zone`, `statistics_skipped_dst_dates`, and
   `statistics_import_error`. The latter should be null.
6. In the Energy dashboard's device consumption configuration, choose the
   statistic named **Eldom Imported Energy** for this heater. Its ID is
   `eldom:<device-id>_imported_energy`. It is a statistic source, not an additional
   sensor entity. Replace the daily sensor as this device's energy source;
   do not add both sources as separate devices for the same heater.
7. Confirm existing temperature readings and heater controls still work.

The daily sensor remains available as a gauge; its entity history is not
rewritten. Separately, the importer feeds the device's available **completed
hours** to Home Assistant's external long-term statistics API. The current hour
is excluded until complete, so the imported series can lag the daily gauge.

Hourly counters retain conversion precision; their displayed rounding may
slightly differ from summing individually rounded bars in the ELDOM app.
Existing dated values are updated, not added again. A small per-device ledger in
HA storage preserves records after they disappear from the device, and is
replayed safely after a restart. No missing days are fabricated as zero.
Only days returned by the device can be recovered; this is not a complete
historical archive of all past use.

The 23- and 25-hour daylight-saving transition days are skipped because 24
counters cannot unambiguously represent them. Skipped dates are listed in sensor
attributes. A change to HA's timezone pauses importing rather than shifting
already imported history. Do not change it casually after the first import.
Recorder/storage import failures leave the daily sensor and climate polling
operational; inspect `statistics_import_error` if the series does not appear.

This remains a test build: date mapping, retries, corrections, restart replay,
and timezone cases have automated coverage, but live Recorder and dashboard
validation is still required.

## Roll back

Use the printed backup path to restore the previous `eldom` directory into
`/config/custom_components/eldom`, then restart Home Assistant. Alternatively,
redownload the original integration in HACS and restart. Its original manifest
will request the original library version. Keep the existing Devices & services
entry to retain your configuration and entity IDs. Previously imported external
statistics remain in Recorder after rollback; rolling back does not erase history.



## Native antifreeze switch

Version `7.4.1.dev4` adds **Antifreeze Protection** to each legacy IoT convector's
entities. Add it to a dashboard or use `switch.turn_on` / `switch.turn_off` in an
automation. This uses `GetAntifreezeMode` / `SetAntifreezeMode`, with the app's
`Enable` field. It does not substitute a temperature setpoint or change the
convector's operating mode. It is the protection setting, not a sensor indicating
that frost protection is actively heating right now.

The setting is read every 30 seconds and read back immediately after a change.
If the device rejects a request, HA reports an action error. A read failure marks
only this switch unavailable; energy and climate controls continue separately.

The request format was recovered from the saved ELDOM Android 3.3.3 app. Tests
cover both values, checksums, rejected responses and HA switch behavior with
mocked APIs. Live on-device verification of this new option is still required:
after an update, compare the switch with the official app, change it in HA, and
check the app reflects the change.

## Hourly consumption chart

The fork already imports completed hour slots P0 through P23 into the external
**Eldom Imported Energy** statistics source. A daily gauge or an ordinary History
Graph does not automatically display these hourly bars.

In Developer Tools > States, open **Estimated Daily Energy** and copy its
`imported_statistic_id` attribute. Then open a dashboard > Edit > Add card >
Manual, and paste the following, replacing the full example ID with that value:

```yaml
type: statistics-graph
title: Convector consumption by hour
chart_type: bar
period: hour
days_to_show: 1
stat_types:
  - change
entities:
  - eldom:your_device_id_imported_energy
```

This shows one bar per completed hour over the last day, in kWh. Use `change`,
not `sum`, because the imported `sum` is a running meter total. To inspect the
last seven days at hourly resolution, change `days_to_show` to `7`. For daily
bars over a month, use `period: day` and `days_to_show: 30`.

For calendar-date selection like the Energy dashboard, use this optional stack:

```yaml
type: vertical-stack
cards:
  - type: energy-date-selection
  - type: statistics-graph
    title: Convector hourly consumption
    energy_date_selection: true
    period: hour
    chart_type: bar
    stat_types:
      - change
    entities:
      - eldom:your_device_id_imported_energy
```

These are built-in HA cards; no extra frontend plugin is required. An external
statistics ID contains a colon (`eldom:...`), not `sensor.`. Do not select the
daily gauge's entity ID for the imported historical chart. Current-hour values
are imported after that hour completes. Only dates the convector returned can
be recovered; missing dates and ambiguous DST transition days remain gaps.

Reference: https://www.home-assistant.io/dashboards/statistics-graph/


## Standard thermostat card: native antifreeze dropdown (recommended)

Version **7.4.1.dev5** exposes the native antifreeze setting as climate presets
**Antifreeze off** and **Antifreeze on**. HA's standard thermostat can display
these through its existing **Features > Preset modes** dropdown. This does not
require the custom card or any dashboard JavaScript resource.

The preset represents only the independent protection setting. Selecting either
choice leaves Off/Heat and the target temperature unchanged. The separate
antifreeze switch remains available; both controls share one readback/polling
coordinator so changes via the switch or official app update the dropdown too.
A failed protection read reports an unknown preset without disabling climate.

1. In HACS, update/redownload the latest `main` of this fork; restart HA.
2. Edit the existing **Thermostat** card.
3. Under **Features**, select **Add feature > Preset modes**, with style
   **Dropdown**. Keep the existing HVAC modes feature for Off/Heat.

Equivalent native-card YAML (replace the example climate entity):

```yaml
type: thermostat
entity: climate.your_convector
name: Convector small
features:
  - type: climate-hvac-modes
    hvac_modes:
      - "off"
      - heat
  - type: climate-preset-modes
    style: dropdown
```

If you previously tried `custom:eldom-thermostat-card`, change `type` back to
`thermostat` and remove `antifreeze_entity`; it is not needed for this native
feature. The optional custom card remains available for a literal toggle.

## Thermostat and independent antifreeze toggle in one card

Version **7.4.1.dev4** bundles `custom:eldom-thermostat-card`. It wraps HA's
built-in thermostat and adds a separate antifreeze toggle in the same card.
Off/Heat and antifreeze remain independent: all four combinations are possible.
Toggling protection calls only the native switch entity; the card never changes
HVAC mode, target temperature or a climate preset.

1. Redownload the latest `main` of this fork in HACS and restart HA.
2. Refresh the browser page (reload the dashboard in the companion app).
   The module is served and registered by the integration automatically.
3. Edit your dashboard and replace the old thermostat with a Manual card:

```yaml
type: custom:eldom-thermostat-card
entity: climate.your_convector
antifreeze_entity: switch.your_antifreeze_protection
name: Convector small
```

Replace both example entity IDs with your existing climate and antifreeze
switch entities. Do not select a different heater's switch. No extra HACS
frontend repository or npm build is required.

Optional: pass built-in thermostat options under `thermostat`, and change the
toggle label with `antifreeze_name`:

```yaml
type: custom:eldom-thermostat-card
entity: climate.your_convector
antifreeze_entity: switch.your_antifreeze_protection
name: Convector small
antifreeze_name: Antifreeze protection
thermostat:
  show_current_as_primary: true
  features:
    - type: climate-hvac-modes
      hvac_modes:
        - "off"
        - heat
```

If HA reports that the custom element does not exist after refreshing, check
Settings > System > Logs for optional card registration errors. The served
resource is `/eldom-static/eldom-thermostat-card.js?v=7.4.1.dev6`; it can also
be added under dashboard Resources as a JavaScript module when configuring
resources manually. The resource uses the integration's existing assets only.

The toggle shows the device-reported switch state, disables itself when that
state is unknown/unavailable, and displays rejected actions. HA API-stub and
JavaScript control-logic checks cover independence and state handling. Full
visual validation against the actual HA thermostat frontend remains pending.

## Additional native controls: live checks

After updating to 7.4.1.dev6 and restarting HA:

1. Open the IoT convector's device page. Find Open Window Mode, Child Lock,
   Sleep Mode and Delayed Start. These apply to legacy IoT convectors only.
2. Select each window mode, then confirm it in the official app. Change it in
   the app and confirm HA follows within 30 seconds. Verify antifreeze and
   heating mode stay independent.
3. Enable Child Lock, change target temperature in HA, and confirm the lock
   and existing device parameters remain set. Toggle the lock in the app and
   confirm HA follows.
4. With heating on, toggle Sleep Mode and verify the app and HA agree, and
   climate continues to display Heat. Firmware may reject sleep in a
   programmed mode; HA must report an error rather than assume success.
5. Set Delayed Start to a few minutes ahead using the heater's own clock.
   Verify the app's scheduled time, HA time state and climate Off state.
   Call `climate.turn_off` to cancel and confirm the time becomes unknown
   within 30 seconds. Also check scheduling across midnight.
6. If using the optional bundled custom card, configure it with `window_entity`:

   ```yaml
   type: custom:eldom-thermostat-card
   entity: climate.your_convector
   antifreeze_entity: switch.your_antifreeze_protection
   window_entity: select.your_open_window_mode
   ```

   Confirm Off/On/Smart changes only the select; unavailable entities disable
   their control. Check this with heating both on and off.

Do not confuse Open Window Mode (configured policy) with the heater's active
open-window status indication. No weekly schedules are created or changed.


## Stock thermostat: independent window dropdown (7.4.1.dev7)

Use the stock `thermostat` card. Keep its Preset modes dropdown for antifreeze
and add **Features > Add feature > Fan modes > Dropdown**. The second feature
shows Window off / Window on / Window smart. The fan-mode API is a compatibility
interface for the native window policy; the UI's fixed fan icon and editor
name remain. No custom card or frontend modifications are required.

Check all three window policies with heating off/on and antifreeze off/on.
Window changes must not change antifreeze, target temperature or heating mode.
Verify that app changes and changes through the separate window select reach
the dropdown within 30 seconds. On failed window polling its value is unknown;
antifreeze and climate remain usable. Verify both listeners unload cleanly.


## Verify new tariff counters and recent consumption

After redownloading 7.5.0.dev1 and restarting Home Assistant, open the IoT
convector's device page. Wait for at least two regular status polls. Note the
Day and Night Energy Consumption readings, then observe Recent Energy
Consumption during a period of known heating and a period of no heating.
The counters may be batched; compare a longer interval as well.

For a 2 kW heater heating continuously for 10 minutes, the sum of both energy
sensor increases should be approximately 0.333 kWh if the assumed Wh unit is
correct. Compare with a suitable independent power meter or actual known
continuous heating. If the measured increment differs, do not rely on the
new energy or power values; report the counter changes and elapsed time.
Enable the disabled Estimated Average Power entity only to test after this
check. If you have an existing imported hourly energy source, leave it
configured to avoid duplicate accounting. No direct relay state is inferred.

An offline heater should become unavailable independently while other
heaters remain usable, then recover automatically when it reconnects.
After reconnecting allow another valid status interval before expecting an
activity or average power reading.
