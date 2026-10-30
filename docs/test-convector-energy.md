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
if manifest['domain'] != 'eldom' or manifest['version'] != '7.4.1.dev1':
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
4. Inspect entity attributes for the date and the 24 `hourly_energy_kwh` values.
   Values are device hour indices P0 to P23; their timezone has not been verified.
5. Confirm existing temperature readings and heater controls still work.

No old dates are imported into HA history. A missing current-day record appears
as unavailable, not zero. This remains a test build: the protocol was validated
against one device, and the full integration needs live HA testing.

## Roll back

Use the printed backup path to restore the previous `eldom` directory into
`/config/custom_components/eldom`, then restart Home Assistant. Alternatively,
redownload the original integration in HACS and restart. Its original manifest
will request the original library version. Keep the existing Devices & services
entry to retain your configuration and entity IDs.
