#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077

case "${1:-}" in
  configure)
    : "${HOTEL_DESK_CONFIG_DIR:?Set the approved desk configuration directory}"
    mkdir -p "$HOTEL_DESK_CONFIG_DIR"
    if [[ -n ${HOTEL_PROPERTY_MANIFEST:-} && -n ${HOTEL_ROUTING_MANIFEST:-} ]]; then
      jq -e . "$HOTEL_PROPERTY_MANIFEST" > "$HOTEL_DESK_CONFIG_DIR/property.json"
      jq -e . "$HOTEL_ROUTING_MANIFEST" > "$HOTEL_DESK_CONFIG_DIR/routing.json"
    elif [[ -n ${HOTEL_PROPERTY_MANIFEST:-}${HOTEL_ROUTING_MANIFEST:-} ]]; then
      echo 'Provide both property and routing manifests.' >&2
      exit 1
    else
      jq '.rooms |= {"201": ."201", "301": ."301"}' config/property.json > "$HOTEL_DESK_CONFIG_DIR/property.json"
      cp config/request-routing.json "$HOTEL_DESK_CONFIG_DIR/routing.json"
    fi
    jq 'del(.workspaces.room) | .workspaces.guest.tools -= ["room.light.set"] | .channel_mapping.native_chat = "typed case.submit"' \
      config/workspaces.json > "$HOTEL_DESK_CONFIG_DIR/workspaces.json"
    cp security/service-desk.Caddyfile "$HOTEL_DESK_CONFIG_DIR/service-desk.Caddyfile"
    ;;
  check)
    : "${PILOT_STATE_DIR:?Set the private desk state directory}" "${PILOT_PORT:?Set the secure desk loopback port}"
    probe=(curl --noproxy '*' --silent --show-error --max-time 5 --cacert "$PILOT_STATE_DIR/pki/ingress/ca.pem")
    url="https://localhost:$PILOT_PORT"
    "${probe[@]}" --fail --retry 8 --retry-all-errors "$url/health" | jq -e '.ok == true' >/dev/null
    require_status() {
      local expected=$1 method=$2 path=$3 actual
      actual=$("${probe[@]}" -o /dev/null -w '%{http_code}' -X "$method" "$url$path")
      if [[ "$actual" != "$expected" ]]; then
        printf '%s %s returned %s, expected %s\n' "$method" "$path" "$actual" "$expected" >&2
        return 1
      fi
      printf '%s %s: %s\n' "$method" "$path" "$actual"
    }
    printf 'GET /health: 200 (PostgreSQL ready)\n'
    require_status 401 GET /v1/status
    require_status 404 POST /v1/actions
    require_status 404 POST /v1/security/enroll/begin
    ;;
  *)
    echo 'Usage: bash scripts/desk-release.sh {configure|check}' >&2
    exit 2
    ;;
esac
