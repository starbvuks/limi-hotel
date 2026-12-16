#!/usr/bin/env bash
# Local synthetic service desk. The approved runner uses the promotion workflow.
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077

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
    docker build --target security --tag "$SECURITY_IMAGE" .
    "${compose[@]}" up -d --wait --wait-timeout 90 --no-build --pull missing
    bash scripts/desk-release.sh check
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
