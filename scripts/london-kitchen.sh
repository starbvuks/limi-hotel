#!/usr/bin/env bash
# One local rehearsal view of two separate property kitchen queues.
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
export HOTEL_PILOT_STATE_DIR="$PWD/.pilot"
export HOTEL_KITCHEN_STATE_DIR="$HOTEL_PILOT_STATE_DIR/limi-hotel-london-kitchen-rehearsal"
if [[ $(uname -s) == Linux ]]; then
  export HOTEL_KITCHEN_USER="$(id -u):$(id -g)"
fi
compose=(docker compose -f dashboard/kitchen.compose.yaml)
case "${1:-}" in
  up)
    for station in a b; do
      grant="$HOTEL_PILOT_STATE_DIR/limi-hotel-secure-london-$station-rehearsal/demo-sessions/kitchen/grant"
      [[ -s "$grant" ]] || { printf 'Start station %s with HOTEL_SECURE_STATION=%s bash scripts/secure-desk.sh up\n' "$station" "$station" >&2; exit 1; }
    done
    mkdir -p "$HOTEL_KITCHEN_STATE_DIR/data"
    jq --slurpfile demo config/london/properties.json --rawfile kitchen_code dashboard/kitchen.js \
      -f dashboard/kitchen.jq dashboard/flows.json \
      > "$HOTEL_KITCHEN_STATE_DIR/flows.next.json"
    mv "$HOTEL_KITCHEN_STATE_DIR/flows.next.json" "$HOTEL_KITCHEN_STATE_DIR/flows.json"
    "${compose[@]}" up -d --force-recreate --wait --wait-timeout 50
    printf 'Open http://127.0.0.1:18823/hotel/kitchen\n'
    ;;
  check)
    curl --noproxy '*' --fail --silent http://127.0.0.1:18823/hotel/kitchen >/dev/null
    ;;
  stop)
    "${compose[@]}" stop
    ;;
  *)
    echo 'Usage: bash scripts/london-kitchen.sh {up|check|stop}' >&2
    exit 2
    ;;
esac
