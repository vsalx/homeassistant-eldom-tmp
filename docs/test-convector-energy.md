# Test legacy convector energy on TrueNAS

This temporary fork retains the `eldom` integration domain and all existing entity
IDs. Install it in place of the existing integration, not alongside it. Do not
delete the Eldom entry under Settings > Devices & services.

The manifest pins `pyeldom` to an immutable archive commit in `vsalx/pyeldom-tmp`.
Home Assistant installs that dependency on startup. No Git executable or manual
pip installation is required in the container. Internet access to GitHub and
Python package download services is required.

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
if manifest['domain'] != 'eldom' or manifest['version'] != '7.4.1.dev2':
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
