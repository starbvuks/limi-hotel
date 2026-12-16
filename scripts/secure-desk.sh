#!/usr/bin/env bash
# Local synthetic service desk. The approved runner uses the promotion workflow.
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077

station=${HOTEL_SECURE_STATION:-}
if [[ -n "$station" ]]; then
  if [[ -n ${HOTEL_WORKSPACE_SUBNET:-} ]]; then
    subnet=$HOTEL_WORKSPACE_SUBNET
    port=${HOTEL_SECURE_DASHBOARD_PORT:?}
    api_port=${PILOT_PORT:?}
  else
    case "$station" in
      a) port=18821; api_port=18831; subnet=224 ;;
      b) port=18822; api_port=18832; subnet=225 ;;
      *) echo 'Choose secure demo station a or b.' >&2; exit 2 ;;
    esac
  fi
  export HOTEL_DESK_INGRESS_ALIAS="${HOTEL_DESK_INGRESS_ALIAS:-desk-ingress-$station}"
  export HOTEL_SECURE_DASHBOARD_PORT="${HOTEL_SECURE_DASHBOARD_PORT:-$port}"
  export PILOT_PORT="${PILOT_PORT:-$api_port}"
  export HOTEL_DESK_INGRESS_SUBNET="${HOTEL_DESK_INGRESS_SUBNET:-10.247.$subnet.0/28}"
  export HOTEL_DESK_API_SUBNET="${HOTEL_DESK_API_SUBNET:-10.247.$subnet.16/28}"
  export HOTEL_DESK_AUDIT_SUBNET="${HOTEL_DESK_AUDIT_SUBNET:-10.247.$subnet.32/28}"
  export HOTEL_DESK_DB_SUBNET="${HOTEL_DESK_DB_SUBNET:-10.247.$subnet.48/28}"
  export HOTEL_DESK_AUDIT_DB_SUBNET="${HOTEL_DESK_AUDIT_DB_SUBNET:-10.247.$subnet.64/28}"
  export HOTEL_REVIEW_SUBNET="${HOTEL_REVIEW_SUBNET:-10.247.$subnet.80/28}"
  export HOTEL_REVIEW_EGRESS_SUBNET="${HOTEL_REVIEW_EGRESS_SUBNET:-10.247.$subnet.96/28}"
  export HOTEL_DESK_PROJECT="${HOTEL_DESK_PROJECT:-limi-hotel-secure-london-$station-rehearsal}"
fi
project=${HOTEL_DESK_PROJECT:-limi-hotel-secure-desk-rehearsal}
[[ "$project" =~ ^limi-hotel-[a-z0-9-]+-rehearsal$ ]] ||
  { echo 'Use a limi-hotel-*-rehearsal project name with lowercase letters, digits and hyphens.' >&2; exit 2; }
export PILOT_STATE_DIR="${PILOT_STATE_DIR:-$PWD/.pilot/$project}"
if [[ "$PILOT_STATE_DIR" != /* ]]; then
  PILOT_STATE_DIR="$PWD/$PILOT_STATE_DIR"
fi
export HOTEL_DESK_CONFIG_DIR="$PILOT_STATE_DIR/config"
export PILOT_PORT="${PILOT_PORT:-18794}"
export SECURITY_IMAGE="$project:local"
export HOTEL_OPENSSL="${HOTEL_OPENSSL:-openssl}"
if [[ $(uname -s) == Linux ]]; then
  export HOTEL_DESK_RUNTIME_USER="$(id -u):$(id -g)"
fi
compose=(docker compose -f security/service-desk.compose.yaml --project-name "$project")
if [[ -n "$station" ]]; then
  export HOTEL_REVIEWER_REPLICAS="${HOTEL_REVIEWER_REPLICAS:-1}"
  [[ "$HOTEL_REVIEWER_REPLICAS" =~ ^[1-4]$ ]] ||
    { echo 'Choose one to four local reviewer replicas per property.' >&2; exit 2; }
  # Copy once into same-owner private state so Linux bind mounts keep their access restrictions.
  export HOTEL_REVIEWER_KEY_FILE="$PILOT_STATE_DIR/reviewer.key"
  if [[ -z ${HOTEL_PROPERTY_MANIFEST:-}${HOTEL_ROUTING_MANIFEST:-} ]]; then
    export HOTEL_PROPERTY_MANIFEST="$PWD/config/property.json"
    export HOTEL_ROUTING_MANIFEST="$PWD/config/request-routing.json"
  fi
  compose+=(-f security/reviewer.compose.yaml -f security/demo-ui.compose.yaml)
fi

if [[ ${HOTEL_NAMED_IDENTITY:-0} == 1 ]]; then
  [[ -n "$station" ]] || { echo 'The named desk needs a local station.' >&2; exit 2; }
  compose+=(-f security/named-identity.compose.yaml)
  if [[ -n ${HOTEL_WORKSPACE_SUBNET:-} ]]; then
    compose+=(-f security/workspace.compose.yaml)
  fi
fi
configure_station() {
  local source label
  source=${HOTEL_OPENAI_KEY_FILE:-}
  mkdir -p "$PILOT_STATE_DIR"/{demo-sessions/kitchen,dashboard-data}
  if [[ -n "$source" && -s "$source" && "$source" != "$HOTEL_REVIEWER_KEY_FILE" ]]; then
    cat "$source" > "$HOTEL_REVIEWER_KEY_FILE.next"
    mv "$HOTEL_REVIEWER_KEY_FILE.next" "$HOTEL_REVIEWER_KEY_FILE"
  elif [[ ! -s "$HOTEL_REVIEWER_KEY_FILE" && -z "$source" && $(uname -s) == Darwin ]]; then
    security find-generic-password -s "${HOTEL_OPENAI_KEYCHAIN_ITEM:-api/openai/limi-demo-stack}" -w \
      > "$HOTEL_REVIEWER_KEY_FILE"
  fi
  [[ -s "$HOTEL_REVIEWER_KEY_FILE" ]] || { echo 'Set HOTEL_OPENAI_KEY_FILE to a readable OpenAI key file.' >&2; exit 1; }
  [[ -z ${HOTEL_WORKSPACE_SUBNET:-} ]] || return 0
  label=$(jq -er --arg station "$station" '.properties[$station].label' config/london/properties.json)
  jq --arg station "$station" --slurpfile demo config/london/properties.json '
    .property = $demo[0].properties[$station].id |
    .staff[$demo[0].kitchen_station.staff_actor] //= {name:"Kitchen", starts:0, ends:1440, floors:(.floors | keys)}
  ' "$HOTEL_PROPERTY_MANIFEST" > "$HOTEL_DESK_CONFIG_DIR/property.json"
  jq --arg label "$label" --slurpfile demo config/london/properties.json \
    --slurpfile property "$HOTEL_DESK_CONFIG_DIR/property.json" '
    $demo[0].kitchen_station as $kitchen |
    .services[$kitchen.service] //= {description:$kitchen.allowed_request,
      queues:($property[0].floors | map_values($label + " · Kitchen")), staff:[$kitchen.staff_actor]}
  ' "$HOTEL_ROUTING_MANIFEST" > "$HOTEL_DESK_CONFIG_DIR/routing.json"
  if [[ ${HOTEL_NAMED_IDENTITY:-0} == 1 ]]; then
    jq --rawfile identity_ui dashboard/identity.vue --rawfile identity_proxy dashboard/identity-proxy.js \
      -f dashboard/identity.jq dashboard/flows.json > "$PILOT_STATE_DIR/flows.json"
  else
    jq -L dashboard --slurpfile roles config/roles.json --rawfile overview dashboard/operations-overview.md \
      --rawfile architecture dashboard/operations-architecture.md --rawfile workspaces dashboard/operations-workspaces.md \
      --rawfile data dashboard/operations-data.md --rawfile build dashboard/operations-build.md \
      -f dashboard/operations.jq dashboard/flows.json \
      | jq --arg label "$label" --slurpfile property "$HOTEL_DESK_CONFIG_DIR/property.json" --rawfile guest_session_code dashboard/secure-guest-session.js -f dashboard/secure.jq \
      > "$PILOT_STATE_DIR/flows.json"
  fi
}

case "${1:-}" in
  up)
    python3 scripts/init-database.py "$PILOT_STATE_DIR"
    bash -c 'source security/pki.sh "$1"; issue ingress server "DNS:localhost,DNS:ingress,IP:127.0.0.1"' _ "$PILOT_STATE_DIR"
    for key in audit.key audit-pseudonym.key; do
      [[ -s "$PILOT_STATE_DIR/$key" ]] || "$HOTEL_OPENSSL" rand -out "$PILOT_STATE_DIR/$key" 32
    done
    export HOTEL_CERT_REVISION
    HOTEL_CERT_REVISION=$(cat "$PILOT_STATE_DIR"/pki/{ingress,harness,audit}/{ca,server}.pem | "$HOTEL_OPENSSL" dgst -sha256)
    bash scripts/desk-release.sh configure
    if [[ ${HOTEL_NAMED_IDENTITY:-0} == 1 ]]; then
      cp security/named-identity.Caddyfile "$HOTEL_DESK_CONFIG_DIR/service-desk.Caddyfile"
    fi
    if [[ -n "$station" ]]; then
      bash -c 'source security/pki.sh "$1"; issue request-reviewer peer' _ "$PILOT_STATE_DIR"
      configure_station
      HOTEL_CERT_REVISION=$(cat "$PILOT_STATE_DIR"/pki/{ingress,harness,audit}/{ca,server}.pem \
        "$PILOT_STATE_DIR"/pki/{registrar,request-reviewer}/peer.pem | "$HOTEL_OPENSSL" dgst -sha256)
      if [[ -z ${HOTEL_WORKSPACE_SUBNET:-} ]]; then "${compose[@]}" build dashboard; fi
    fi
    export HOTEL_DESK_CONFIG_REVISION
    HOTEL_DESK_CONFIG_REVISION=$(cat "$HOTEL_DESK_CONFIG_DIR"/{property,routing,workspaces}.json "$HOTEL_DESK_CONFIG_DIR/service-desk.Caddyfile" \
      | "$HOTEL_OPENSSL" dgst -sha256)
    if [[ -n "$station" && -z ${HOTEL_WORKSPACE_SUBNET:-} ]]; then
      export HOTEL_DASHBOARD_REVISION
      HOTEL_DASHBOARD_REVISION=$("$HOTEL_OPENSSL" dgst -sha256 < "$PILOT_STATE_DIR/flows.json")
    fi
    if [[ -n ${HOTEL_WORKSPACE_SUBNET:-} && -n ${HOTEL_WORKSPACE_IMAGE:-} ]]; then
      export SECURITY_IMAGE="$HOTEL_WORKSPACE_IMAGE"
    else
      docker build --target security --tag "$SECURITY_IMAGE" .
    fi
    "${compose[@]}" up -d --wait --wait-timeout 90 --no-build --pull missing
    bash scripts/desk-release.sh check
    if [[ ${HOTEL_NAMED_IDENTITY:-0} == 1 ]]; then
      [[ -z ${HOTEL_WORKSPACE_SUBNET:-} ]] || exit 0
      printf 'Open http://localhost:%s/hotel/guest\n' "$HOTEL_SECURE_DASHBOARD_PORT"
    elif [[ -n "$station" ]]; then
      printf 'Open http://127.0.0.1:%s/hotel/guest\n' "$HOTEL_SECURE_DASHBOARD_PORT"
    fi
    ;;
  bootstrap)
    [[ ${HOTEL_NAMED_IDENTITY:-0} == 1 && $# == 3 ]] ||       { echo 'Usage: bash scripts/identity-desk.sh bootstrap USERNAME "Full Name"' >&2; exit 2; }
    "${compose[@]}" exec -T harness python -m security.registration "$2" "$3"
    ;;
  check)
    bash scripts/desk-release.sh check
    ;;
  stop)
    "${compose[@]}" stop
    ;;
  *)
    echo 'Usage: bash scripts/secure-desk.sh {up|check|stop}' >&2
    exit 2
    ;;
esac
