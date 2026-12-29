# Install AVS on a Raspberry Pi 5

The [Phase 3C hybrid profile](RUN_PROFILES.md) uses the existing Meshtastic Python library and two USB serial sessions. No Heltec V3, physical GPIO or additional packages are needed for that profile. Keep the primary key and rollback material outside the checkout.

Use Raspberry Pi OS 64-bit with Python 3.11+ and a normal user. Start with the header disconnected. These are instructions for a fresh machine. Phase 2.6 used the existing environment. For Debian without Pi hardware use simulation and omit Pi-specific packages and groups.

## Prepare the host

Run in Bash. Supply the actual repository URL or a local Git repository path at the prompt. The source must contain the finalization branch. For a transferred checkout start at `cd alerting_vehicle_system_AVS`.

```bash
sudo apt update
sudo apt install git python3-venv python3-pip nodejs curl psmisc
sudo apt install python3-lgpio gpiod
getent group dialout gpio
sudo usermod -aG dialout,gpio "$(id -un)"
```

Log out completely and sign back in. Stop if either group is absent on the Pi. Confirm both appear in `id -Gn`.

```bash
id -Gn
read -r -p 'Repository URL or path: ' repo
git clone --branch feature/avs-finalization "$repo" alerting_vehicle_system_AVS
cd alerting_vehicle_system_AVS
git status -sb
python3 -V
python3 -m venv --system-site-packages .venv
source .venv/bin/activate
python -m pip install -r requirements-pi.txt
python -c 'import django, serial, meshtastic, whitenoise, lgpio'
```

[Pi requirements](../requirements-pi.txt) include [base dependencies](../requirements.txt). The venv inherits apt's lgpio. On a simulation-only PC install `requirements.txt` and omit the lgpio import. Dependencies are ranges. See [tested versions](PHASE_2_6_REPORT.md). Django uses `DATABASES = {}` and needs no migrations.

## Configure once

From the repository root with the venv active, generate private values in a **new** file. Exclusive creation protects existing credentials. If it already exists, review it locally against [.env.example](../.env.example) and retain your keys. Keep only trusted shell-safe assignments without spaces or shell expressions.

```bash
umask 077
python - <<'PY'
from pathlib import Path
import secrets
lines = Path(".env.example").read_text().splitlines()
with open(".env", "x") as out:
    for line in lines:
        name = line.partition("=")[0]
        if name in {"DJANGO_SECRET_KEY", "MESH_HMAC_KEY", "DASHBOARD_TOKEN"}:
            line = name + "=" + secrets.token_urlsafe(48)
        print(line, file=out)
PY
chmod 600 .env
git check-ignore .env
```

Django does not load this file automatically. In a fresh Bash session in the checkout, use the following for a configured **simulation**. Review the file before sourcing. The service reads it independently.

```bash
source .venv/bin/activate
set -a
source ./.env
set +a
export MCD_SIMULATE=1 MCD_HW_TESTS=0 MCD_GPIO_ENABLED=0 MCD_RADIO_SIMULATE=1
python manage.py check
python manage.py collectstatic --noinput
NODE_AUTOSTART=1 python manage.py runserver 127.0.0.1:8000 --noreload
```

Open [Driver Mode](http://127.0.0.1:8000/) and [Engineering Mode](http://127.0.0.1:8000/overview/). Authorize in Settings → Access with your private token. Stop with Ctrl+C. For the tested standalone local demo use [profile A](RUN_PROFILES.md) in a clean shell.

For another computer, keep the server on loopback. With SSH access already configured, run this on the client and open the same local URL there.

```bash
read -r -p 'Pi user@hostname: ' pi
ssh -N -L 127.0.0.1:8000:127.0.0.1:8000 "$pi"
```

Ctrl+C closes the tunnel. Keep debug and the development server off public networks.

## Settings reference

| Variables | Meaning |
| --- | --- |
| `DJANGO_DEBUG`, `DJANGO_SECRET_KEY` | Debug 1 only for local development. Use 0 and a unique key for deployment |
| `DJANGO_ALLOWED_HOSTS`, `DJANGO_TIME_ZONE` | Comma-separated accepted names without ports, timezone such as UTC |
| `DASHBOARD_TOKEN` | Empty allows open controls. When set, POST and exports require token header, cookie or body. Read queries stay open |
| `NODE_AUTOSTART` | 1 starts the worker with runserver --noreload, 0 leaves it stopped |
| `MCD_SIMULATE` | 1 forces SIMULATED at startup, 0 requests hardware subject to overrides, auto can fall back. Runtime mode changes can override the environment |
| `MCD_GPIO_ENABLED`, `MCD_HW_TESTS` | Outside global simulation use 0 for disabled, sim for SIMULATED, 1 for signed-off wiring. Hardware tests at 1 can implicitly enable GPIO when the first variable is absent |
| `MCD_GPIOCHIP`, `MCD_VIB2` | Blank auto-detects chip, or set a number or gpiochipN. VIB2 defaults on in code. Example disables it. [Pins](GPIO_PIN_MAPPING.md) are constants |
| `AVS_IMPACT_MIN_EDGES` | Startup integer 1–65535, default 3 in 300 ms |
| `MCD_RADIO_SIMULATE` | 1 forces virtual application links, 0 allows normal selection. No independent Zigbee simulation switch |
| `MESHTASTIC_PORT`, `ZIGBEE_PORT` | Full by-id paths. Legacy MCD_ prefixes also accepted. Blank allows discovery. Reserve MCD_SERIAL_BY_ID_DIR for tests |
| `MESH_HMAC_KEY`, `MESH_NODE_ID` | Provision one shared AVS signing secret privately across peers. Missing key triggers a development warning. Optional unique 32-bit ID in decimal or hex, otherwise host-derived |
| `SIM_V2_NODE_ID`, `SIM_V3_NODE_ID` | Optional distinct scripted identities. Legacy SIM_V2/V3 port and host options cannot route scripts to hardware |

## Automated checks

Use a fresh shell in the project root without sourcing .env. Node must support `--test`. Subsystem overrides can mask negative port-selection tests.

```bash
source .venv/bin/activate
unset MCD_RADIO_SIMULATE MCD_GPIO_ENABLED
export MCD_SIMULATE=1 MCD_HW_TESTS=0 DJANGO_DEBUG=1
python -m mcd.test
python -m rte.test
python manage.py test -v 2
python manage.py check
node --test tests/test*js
for f in web/static/web/js/*.js tests/*.js; do node --check "$f" || break; done
```

## Optional deployment after acceptance

Stop the foreground worker. Review [the service](../scripts/proximity.service), .env, collected static files and local firewall. It binds all interfaces on 8000 and uses Django's development server. Restrict it to a trusted lab. Include the Pi hostname in allowed hosts for direct access. Keep loopback allowed for kiosk. Run from a checkout path without spaces. The installer **enables and starts immediately**. Choose one installation.

```bash
sudo bash scripts/install-service.sh
systemctl status proximity
journalctl -u proximity -n 40 --no-pager
sudo systemctl stop proximity
sudo systemctl start proximity
```

Alternatively, on a desktop with graphical login, DISPLAY=:0 and matching .Xauthority, install both units together.

```bash
sudo apt install chromium x11-xserver-utils curl
sudo bash scripts/install-service.sh --kiosk
systemctl status proximity proximity-kiosk
sudo systemctl disable --now proximity-kiosk proximity
```

The kiosk script defaults to loopback port 8000. Verify the page independently after login. The kiosk unit does not read .env. For service alone use `sudo systemctl disable --now proximity` to undo autostart.

## Update an existing checkout

Stop the running owner and close kiosk first. Back up .env outside the repository. With a clean tree and a published branch on origin, run

```bash
umask 077
backup=$(mktemp "$HOME/avs-env.XXXXXXXX")
cp .env "$backup"
git status -sb
git pull --ff-only origin feature/avs-finalization
cmp .env "$backup"
source .venv/bin/activate
python -m pip install -r requirements-pi.txt
```

Stop on divergence or differences. Review new example settings without overwriting local values. Repeat configured simulation, static collection and automated checks before restarting any previously approved service. Keep the backup private.
