# Running AVS in Docker (and Portainer)

> **Historical deployment guidance.** For Phase 2.6 follow the [installation guide](INSTALLATION_GUIDE.md), [execution profiles](RUN_PROFILES.md) and [breadboard gates](BREADBOARD_ACCEPTANCE_CHECKLIST.md). Earlier wiring, radio and startup examples do not authorize hardware activation. Physical RF remains blocked.

Fast setup for the Proximity and Impact Warning System (`alerting_vehicle_system_AVS`).
One image, two stacks:

| Stack | Compose file | Use it for |
| --- | --- | --- |
| Simulation | `docker-compose.yml` | Laptop, server, or a Pi without wiring (`MCD_SIMULATE=1`) |
| Raspberry Pi | `docker-compose.pi.yml` | The Pi with real GPIO, XBee (Zigbee) and Heltec (Meshtastic) (`MCD_SIMULATE=0`) |

You only ever use **one** of the two compose files.

> The build was written but not tested on a real machine. If something fails, copy the error output and fix from the troubleshooting section at the end.

---

## 1. Files you need

Put these in the **project root**, next to `manage.py`, and commit them to the repo:

| File | Status |
| --- | --- |
| `Dockerfile` | required |
| `docker-compose.yml` **or** `docker-compose.pi.yml` | required (one of them) |
| `.dockerignore` | optional, recommended (keeps `.venv` and `.git` out of the build) |
| `docker-entrypoint.sh` | optional (generates the Django secret key) |
| `docker-healthcheck.py` | optional (Portainer "healthy" status) |
| `.env.docker.example` | optional (notes only) |

If you skip `docker-entrypoint.sh` or `docker-healthcheck.py`, remove the matching lines from the Dockerfile (the `HEALTHCHECK` block, the `ENTRYPOINT` line, and the `install -m 0755 docker-entrypoint.sh ...` part of the `RUN` before `USER app`). If you skip the entrypoint, set `DJANGO_SECRET_KEY` yourself.

---

## 2. Prerequisites

On the machine that will run the container (the Pi or the laptop):

```bash
curl -fsSL https://get.docker.com | sh
sudo usermod -aG docker "$USER"      # log out and in again afterwards
docker --version
docker compose version
```

Portainer must already be running on that machine. Portainer itself uses ports **8000**, **9000** and **9443**, so this project publishes the dashboard on **8080** by default.

---

## 3. Option A: one command (fastest)

On the Pi (real hardware):

```bash
cd alerting_vehicle_system_AVS
docker compose -f docker-compose.pi.yml up -d --build
```

On a laptop or server (simulation):

```bash
cd alerting_vehicle_system_AVS
docker compose up -d --build
```

The first build takes a few minutes. Then open:

```text
http://<pi-ip-or-name>:8080/
```

You do not need a `.env` file or a secret key: a key is generated on first start and stored in the data volume. The stack also appears in Portainer, but because it was not created there you can only partly edit it from Portainer.

---

## 4. Option B: deploy from Portainer (Git repository)

1. Commit the Docker files to your repo and push.
2. In Portainer: **Stacks → Add stack → Repository**.
3. Fill in:
   - **Repository URL:** your repo (add credentials if it is private).
   - **Repository reference:** your branch (for example `refs/heads/main`).
   - **Compose path:** `docker-compose.pi.yml` (Pi) or `docker-compose.yml` (simulation).
4. Under **Environment variables**, add any you need (see section 6). All are optional.
5. Click **Deploy the stack**. Portainer builds the image from the Dockerfile, then starts the container.
6. Open `http://<pi-ip-or-name>:8080/`.

Portainer's Web editor cannot build from a Dockerfile (it has no build context). Use the Repository method, or build the image first with Option A and then use an `image:`-only compose file.

---

## 5. Check that it works

- **Portainer:** Containers → `avs` should be **running** (and **healthy** if you kept the healthcheck). Open **Logs** to see the app output.
- **Dashboard:** the page loads on port 8080.
- **Simulation stack:** the badge shows `SIMULATION`. That is correct.
- **Pi stack:** the badge must **not** say `SIMULATION`. Zigbee and Meshtastic show `SIMULATED` only if the adapter is not found.

---

## 6. Configuration (environment variables)

Set them in Portainer (stack **Environment variables**) or in a `.env` file next to the compose file (use `.env.docker.example` as a template).

| Variable | Default | Meaning |
| --- | --- | --- |
| `APP_PORT` | `8080` | Host port for the dashboard |
| `DJANGO_SECRET_KEY` | generated | Leave empty to auto-generate once (kept in the volume) |
| `DJANGO_ALLOWED_HOSTS` | `*` | Comma-separated names/IPs. Tighten later, for example `localhost,192.168.1.50,Pi4Master.local` |
| `DJANGO_TIME_ZONE` | `Europe/Bucharest` | Dashboard time zone |
| `MESH_HMAC_KEY` | empty (insecure dev key, logs a warning) | Signing key, **identical on every node** |
| `MESH_NODE_ID` | derived from host name | Fixed 32-bit node id |
| `MCD_VIB2` | `1` | `0` if only one vibration sensor is fitted |
| `NODE_AUTOSTART` | `1` | `0` stops the sensor/alert runtime thread |
| `DJANGO_DEBUG` | `0` | `1` for development only |

Pi stack only:

| Variable | Default | Meaning |
| --- | --- | --- |
| `ZIGBEE_PORT` | empty | XBee serial port; empty = auto-detect via `/dev/serial/by-id` |
| `MESHTASTIC_PORT` | empty | Heltec serial port; empty = auto-detect |
| `MCD_GPIOCHIP` | empty | GPIO chip number or name; empty = auto-detect |
| `SIM_V2_PORT`, `SIM_V2_HOST`, `SIM_V3_PORT`, `SIM_V3_HOST` | empty | Extra boards used as remote vehicles V2 / V3; empty = simulated |

---

## 7. How the Pi stack reaches the hardware

`docker-compose.pi.yml` runs the container as **privileged**, as **root**, with `/dev` mounted. This is the simplest way to reach `/dev/gpiochip*` and the USB serial adapters, including ones plugged in after the container started. If you want a tighter setup later, replace it with explicit `devices:` entries for your `gpiochip` and `/dev/ttyUSB*` / `/dev/ttyACM*` ports.

The app runs as a **single process** (`manage.py runserver --noreload`, the same command as `scripts/proximity.service`), because one process must own the GPIO pins and the radios.

---

## 8. Data and persistence

The named volume `avs-data` is mounted at `/app/data`. It holds `devices.json` and the generated secret key, and survives rebuilds and restarts.

---

## 9. Everyday commands

```bash
docker compose -f docker-compose.pi.yml logs -f        # follow the logs
docker compose -f docker-compose.pi.yml restart        # restart
docker compose -f docker-compose.pi.yml down           # stop and remove the container (keeps data)
docker compose -f docker-compose.pi.yml down -v        # also delete the data volume
```

Update after changing the code:

```bash
git pull
docker compose -f docker-compose.pi.yml up -d --build
```

In Portainer: open the stack and use **Pull and redeploy** (Repository method).

Use `docker-compose.yml` instead of `docker-compose.pi.yml` in these commands for the simulation stack.

---

## 10. Troubleshooting

| Symptom | Cause / fix |
| --- | --- |
| `port is already allocated` | Another service uses 8080. Set `APP_PORT` to a free port |
| Dashboard shows HTTP 400 / `DisallowedHost` | Add the name or IP you typed to `DJANGO_ALLOWED_HOSTS` |
| `SIMULATION` badge on the Pi stack | You deployed `docker-compose.yml` instead of `docker-compose.pi.yml`, or `/dev/gpiochip*` is not visible. Check `ls /dev/gpiochip*` on the Pi, set `MCD_GPIOCHIP` if needed, and read the container logs |
| Zigbee or Meshtastic shows `SIMULATED` | Adapter not found. Check `ls -l /dev/serial/by-id/` on the Pi, or set `ZIGBEE_PORT` / `MESHTASTIC_PORT` |
| Port detection says "ambiguous" | Two matching adapters are plugged in: set both port variables |
| Warning about the development HMAC key | Set `MESH_HMAC_KEY` (same value on every node) |
| Packets from another node are dropped | Different `MESH_HMAC_KEY`, or the sender repeated an old sequence number (replay guard) |
| `ImproperlyConfigured: DJANGO_SECRET_KEY is not set` | You removed `docker-entrypoint.sh`: set `DJANGO_SECRET_KEY` yourself, or set `DJANGO_DEBUG=1` for testing |
| Build fails while installing packages | Check the Pi has internet access and enough disk space (`df -h`), then rebuild |
| Container keeps restarting | Open the container **Logs** in Portainer; the first Python error line is the cause |
