#!/bin/sh
# Fast-setup helper: with DJANGO_DEBUG=0 Django refuses to start without a secret key.
# If none is given (or it is still the placeholder), generate one once and keep it in the data volume.
set -e

if [ "${DJANGO_DEBUG:-0}" != "1" ]; then
  if [ -z "${DJANGO_SECRET_KEY:-}" ] || [ "${DJANGO_SECRET_KEY}" = "change-me" ]; then
    KEY_FILE=/app/data/.secret_key
    if [ ! -s "$KEY_FILE" ]; then
      python -c "import secrets; print(secrets.token_urlsafe(50))" > "$KEY_FILE"
      chmod 600 "$KEY_FILE"
    fi
    DJANGO_SECRET_KEY="$(cat "$KEY_FILE")"
    export DJANGO_SECRET_KEY
  fi
fi

exec "$@"
