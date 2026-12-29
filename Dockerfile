# Proximity and Impact Warning System (AVS) - dashboard + sensor runtime
# Debian bookworm is used (not python:slim) because lgpio must come from apt on the Raspberry Pi,
# exactly like the README says. Works on arm64 (Pi 4/5) and amd64 (laptop, simulation).
FROM debian:bookworm-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PATH=/opt/venv/bin:$PATH

RUN apt-get update \
 && apt-get install -y --no-install-recommends python3 python3-venv python3-lgpio \
 && rm -rf /var/lib/apt/lists/*

# --system-site-packages: lgpio is installed by apt, the venv must see it.
RUN python3 -m venv --system-site-packages /opt/venv

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .

RUN useradd --system --uid 1000 --home-dir /app app \
 && mkdir -p /app/data /app/logs /app/staticfiles \
 && chown -R app:app /app/data /app/logs /app/staticfiles \
 && install -m 0755 docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh

USER app
EXPOSE 8000
VOLUME ["/app/data"]

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD ["python", "/app/docker-healthcheck.py"]

ENTRYPOINT ["docker-entrypoint.sh"]
# --noreload keeps ONE process: it owns the GPIO pins and the radios and starts the runtime thread
# (same command as scripts/proximity.service).
CMD ["python", "manage.py", "runserver", "0.0.0.0:8000", "--noreload"]
