#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
profile=security/local.env
set -a
source "$profile"
set +a
project=limi-hotel-security
export COMPOSE_PROJECT_NAME=$project
export HOTEL_SECURE=1
export HA_IMAGE="$(sed -n 's/.*\(ghcr.io\/home-assistant\/home-assistant@sha256:[0-9a-f]*\).*/\1/p' compose.yaml)"
unset SECURITY_IMAGE SECURITY_RELEASE_DIR
export HOTEL_OPENSSL="${HOTEL_OPENSSL:-$(command -v openssl)}"
state=$PILOT_STATE_DIR
compose=(docker compose --env-file "$profile" -p "$project" -f compose.yaml -f commissioning/compose.yaml -f security/compose.yaml --profile ha)

prepare() {
  mkdir -p "$state/gateway-secrets"
  python3 scripts/init-database.py "$state"
  bash security/pki.sh "$state"
  python3 - <<'PY'
import os
from pathlib import Path
import secrets
root = Path(os.environ["PILOT_STATE_DIR"])
for name in ("audit.key", "audit-pseudonym.key"):
    try:
        with (root / name).open("xb") as fd:
            fd.write(secrets.token_bytes(32))
    except FileExistsError:
        pass
PY
  export HOTEL_CERT_REVISION
  HOTEL_CERT_REVISION=$(python3 -c 'from hashlib import sha256; from pathlib import Path; import sys; print(sha256(b"".join(p.read_bytes() for p in sorted(Path(sys.argv[1]).glob("*/*.pem")))).hexdigest())' "$state/pki")
  python3 commissioning/render_fixtures.py "$state/configuration.yaml" 201 >/dev/null
  "${compose[@]}" config -q
}

start() {
  local tag=$1 image=$2
  export SECURITY_IMAGE=$image SECURITY_RELEASE_DIR="$state/releases/$tag"
  for volume in ha-data; do
    docker volume create --label "limi.owner=limi-hotel/$project" "${project}_$volume" >/dev/null || return
  done
  if grep -q -- '--confirm-tls' "$SECURITY_RELEASE_DIR/ha_bootstrap.py"; then
    "${compose[@]}" up -d --no-build --pull never home-assistant || return
    python3 commissioning/local_credentials.py "$state" "${compose[@]}" exec -T home-assistant python3 /opt/ha_bootstrap.py --confirm-tls || return
  fi
  "${compose[@]}" up -d --wait --wait-timeout 180 --no-build --pull never home-assistant || return
  python3 commissioning/local_credentials.py "$state" "${compose[@]}" exec -T home-assistant python3 /opt/ha_bootstrap.py || return
  "${compose[@]}" up -d --wait --wait-timeout 45 --no-build --pull never harness audit room-201 device-gateway || return
  local live
  live=$(docker inspect --format '{{.Image}}' "$("${compose[@]}" ps -q harness)") || return
  [[ $live == "$(docker image inspect --format '{{.Id}}' "$image")" ]]
}

case "${1:-}" in
  candidate)
    tag=${2:?Supply a new release tag}
    python3 security/release.py new "$tag"
    prepare
    "${compose[@]}" build harness
    python3 security/release.py candidate "$tag"
    ;;
  approve) exec python3 security/release.py "$@" ;;
  up|rollback)
    tag=${2:?Supply an approved release tag}
    image=$(python3 security/release.py verify "$tag")
    prepare
    if start "$tag" "$image"; then
      printf '%s\n' "$tag" > "$state/active.next"
      mv "$state/active.next" "$state/active"
    else
      printf 'Activation failed. Restoring the previous approved runtime if possible.\n' >&2
      previous=$(cat "$state/active" 2>/dev/null || true)
      if [[ -n $previous && $previous != "$tag" ]]; then
        previous_image=$(python3 security/release.py verify "$previous")
        start "$previous" "$previous_image"
      fi
      exit 1
    fi
    ;;
  test)
    exec uv run --no-project --python 3.13 --with-requirements security/requirements.txt python -m security.rehearsal
    ;;
  audit)
    if [[ -n ${2:-} ]]; then
      exec "${compose[@]}" exec -T audit python -m security.audit verify --checkpoint < "$2"
    fi
    exec "${compose[@]}" exec -T audit python -m security.audit verify
    ;;
  recovery) exec python3 -m security.recovery "$state" "${compose[@]}" ;;
  ps) exec "${compose[@]}" ps ;;
  down) exec "${compose[@]}" stop ;;
  *) printf 'Usage: bash scripts/security.sh candidate TAG | approve TAG build|security | up TAG | rollback TAG | test | audit [CHECKPOINT] | recovery | ps | down\n' >&2; exit 2 ;;
esac
