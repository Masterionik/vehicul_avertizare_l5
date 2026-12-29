#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
profile=${1:-}
if [[ -f .env ]]; then
    set -a
    source ./.env
    set +a
fi
export NODE_AUTOSTART=1 AVS_IMPACT_MIN_EDGES=3 MCD_HW_TESTS=0
unset AVS_XIAO_PORT MESHTASTIC_PORT MCD_MESHTASTIC_PORT ZIGBEE_PORT MCD_ZIGBEE_PORT
port=8033
case "$profile" in
    simulation)
        port=${2:-8033}
        if [[ ! $port =~ ^[1-9][0-9]{3,4}$ ]] || (( port < 1024 || port > 65535 )); then
            echo "Use a simulation port between 1024 and 65535." >&2
            exit 2
        fi
        export MCD_SIMULATE=1 MCD_RADIO_SIMULATE=1 MCD_GPIO_ENABLED=0 ;;
    hybrid|physical)
        gpio=sim
        if [[ $profile == physical ]]; then
            if [[ ! -t 0 || ! -f ${2:-} || ! -s ${2:-} ]]; then
                echo "Blocked. Provide the completed bench acceptance record in an interactive terminal." >&2
                exit 1
            fi
            printf 'Review %s and confirm electrical checks, outputs and Pi acceptance for this assembly.\n' "$2"
            read -r -p 'Type GPIO SIGNED OFF to enable real sensors and actuators: ' answer
            [[ $answer == "GPIO SIGNED OFF" ]] || exit 1
            gpio=1
        fi
        export AVS_XIAO_PORT=/dev/serial/by-id/usb-Espressif_Systems_seeed-xiao-s3_B8F862F9FD48-if00
        export MESHTASTIC_PORT=/dev/serial/by-id/usb-Silicon_Labs_CP2102_USB_to_UART_Bridge_Controller_0001-if00-port0
        if [[ ! -c $AVS_XIAO_PORT || ! -c $MESHTASTIC_PORT || $AVS_XIAO_PORT -ef $MESHTASTIC_PORT ]] ||
           fuser "$AVS_XIAO_PORT" "$MESHTASTIC_PORT"; then
            echo "Two distinct, free bench radios required." >&2
            exit 1
        fi
        if [[ -z ${DASHBOARD_TOKEN:-} ]]; then
            DASHBOARD_TOKEN=$(cat "$HOME/.local/state/avs/phase3c/session-token")
            export DASHBOARD_TOKEN
        fi
        : "${DASHBOARD_TOKEN:?configure access}" "${MESH_HMAC_KEY:?configure signing}"
        export MCD_SIMULATE=0 MCD_RADIO_SIMULATE=0 MCD_GPIO_ENABLED="$gpio" ;;
    *) echo "Usage: $0 simulation|hybrid|physical" >&2; exit 2 ;;
esac
export DJANGO_DEBUG=1
exec .venv/bin/python manage.py runserver "127.0.0.1:$port" --noreload
