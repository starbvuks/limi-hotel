#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
station=${1:?Usage: bash scripts/london-demo.sh a|b [up|prepare|ps|stop]}
case "$station" in a|b) ;; *) exit 2 ;; esac
action=${2:-up}
config=config/london/properties.json
field() { jq -er --arg station "$station" --arg key "$1" '.properties[$station][$key]' "$config"; }

export COMPOSE_PROJECT_NAME="limi-hotel-london-demo-$station"
export PILOT_STATE_DIR="./.pilot/london-demo-$station"
export PILOT_DASHBOARD_PORT="$(field dashboard_port)"
export PILOT_SUBNET="$(field app_subnet)"
export HOTEL_DB_SUBNET="$(field database_subnet)"
export PILOT_REQUEST_ROUTING="$PILOT_STATE_DIR/routing.json"
compose=(docker compose -f compose.yaml -f dashboard/operations.compose.yaml -f dashboard/london.compose.yaml --profile ui)
if [[ $action != up && $action != prepare ]]; then
  case "$action" in ps|stop) exec "${compose[@]}" "$action" ;; *) exit 2 ;; esac
fi

mkdir -p "$PILOT_STATE_DIR"
jq --arg id "$(field id)" --arg label "$(field label)" \
  '.property=$id | .rooms |= with_entries(select(.key == "201" or .key == "301")) |
   .staff["staff-kitchen"]={name:($label + " · Kitchen"), starts:0, ends:1440, floors:(.floors | keys)}' \
  config/property.json > "$PILOT_STATE_DIR/property.json"
jq --arg label "$(field label)" --slurpfile demo "$config" \
  '.services[$demo[0].kitchen_station.service]={
    description:$demo[0].kitchen_station.allowed_request,
    queues:{"02":($label + " · Kitchen"),"03":($label + " · Kitchen")},
    staff:[$demo[0].kitchen_station.staff_actor]}' config/request-routing.json > "$PILOT_REQUEST_ROUTING"
PILOT_PROPERTY_FILE="$PILOT_STATE_DIR/property.json" python3 scripts/init-pilot.py
python3 scripts/init-database.py "$PILOT_STATE_DIR"
if [[ -z ${HOTEL_OPENAI_KEY_FILE:-} && ! -s "$PILOT_STATE_DIR/openai.key" ]]; then
  keychain_item=${HOTEL_OPENAI_KEYCHAIN_ITEM:-api/openai/limi-demo-stack}
  security find-generic-password -s "$keychain_item" -w > "$PILOT_STATE_DIR/openai.key"
fi
test -s "${HOTEL_OPENAI_KEY_FILE:-$PILOT_STATE_DIR/openai.key}"

jq -L dashboard --slurpfile roles config/roles.json --rawfile overview dashboard/operations-overview.md \
  --rawfile architecture dashboard/operations-architecture.md \
  --rawfile workspaces dashboard/operations-workspaces.md \
  --rawfile data dashboard/operations-data.md \
  --rawfile build dashboard/operations-build.md \
  -f dashboard/operations.jq dashboard/flows.json \
  | jq --arg label "$(field label)" -f dashboard/london.jq > "$PILOT_STATE_DIR/flows.json"
chmod 644 "$PILOT_STATE_DIR/"{flows,property,routing}.json
if [[ $action == prepare ]]; then exit 0; fi
for volume in room-201-data room-301-data; do
  docker volume create --label "limi.owner=limi-hotel/$COMPOSE_PROJECT_NAME" \
    "${COMPOSE_PROJECT_NAME}_$volume" >/dev/null
done
"${compose[@]}" up -d --build --wait --wait-timeout 120 harness room-201 room-301 dashboard
curl --noproxy '*' --max-time 5 -fsS -o /dev/null "http://127.0.0.1:$PILOT_DASHBOARD_PORT/hotel/overview"
printf '%s dashboard is reachable at http://127.0.0.1:%s/hotel/overview\n' "$(field label)" "$PILOT_DASHBOARD_PORT"
