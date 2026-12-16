#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
profile=commissioning/local.env
project=limi-hotel-commissioning
# This file is tracked and contains no credentials. Compose uses the same values.
set -a
source "$profile"
set +a
export COMPOSE_PROJECT_NAME=$project
state=$PILOT_STATE_DIR
compose=(docker compose --env-file "$profile" -p "$project" -f compose.yaml -f commissioning/compose.yaml --profile ui --profile ha)

choose_release() {
  if [[ -f "$state/release" ]]; then
    export COMMISSION_RELEASE
    COMMISSION_RELEASE=$(cat "$state/release")
  fi
}
choose_release

validate_tag() {
  if [[ ! $1 =~ ^[a-zA-Z0-9_][a-zA-Z0-9_.-]{0,63}$ || $1 == local ]]; then
    printf 'Use a pinned local release tag.\n' >&2
    exit 2
  fi
}

ensure_new_tag() {
  validate_tag "$1"
  for image in limi-hotel-commissioning limi-hotel-commissioning-dashboard; do
    if docker image inspect "$image:$1" >/dev/null 2>&1; then
      printf 'The release tag is already taken.\n' >&2
      exit 2
    fi
  done
}

case "${1:-up}" in
  up)
    mkdir -p "$state/gateway-secrets"
    python3 scripts/init-pilot.py
    python3 scripts/init-database.py "$state"
    fixture_status=$(python3 commissioning/render_fixtures.py "$state/configuration.yaml" 201)
    "${compose[@]}" config -q
    for volume in room-201-data room-202-data room-301-data ha-data; do
      docker volume create --label "limi.owner=limi-hotel/$project" "${project}_$volume" >/dev/null
    done
    if [[ $fixture_status == changed ]]; then
      "${compose[@]}" up -d --wait --force-recreate home-assistant
    else
      "${compose[@]}" up -d --wait home-assistant
    fi
    python3 commissioning/local_credentials.py "$state" "${compose[@]}" exec -T home-assistant python3 /opt/ha_bootstrap.py
    if [[ -z ${COMMISSION_RELEASE:-} ]]; then
      "${compose[@]}" build harness dashboard
    fi
    "${compose[@]}" up -d --wait --no-build --pull never harness room-201 device-gateway dashboard
    python3 commissioning/control.py ready
    ;;
  down) exec "${compose[@]}" stop ;;
  ps) exec "${compose[@]}" ps ;;
  sensors|fixture|ready|demo) exec python3 commissioning/control.py "$@" ;;
  backup)
    backup="$state/backups"
    mkdir -p "$backup"
    path="$backup/operational-$(date -u +%Y%m%dT%H%M%SZ)-$$.pgdump"
    "${compose[@]}" exec -T postgres pg_dump -U hotel -d hotel --format=custom --no-owner > "$path.partial"
    "${compose[@]}" exec -T postgres pg_restore --list < "$path.partial" >/dev/null
    mv "$path.partial" "$path"
    printf '%s\n' "$path"
    ;;
  restore)
    snapshot=${2:?Supply a commissioning PostgreSQL dump}
    restored="commission_restore_$(date -u +%Y%m%d%H%M%S)_$$"
    "${compose[@]}" exec -T postgres createdb -U hotel "$restored"
    trap '"${compose[@]}" exec -T postgres dropdb -U hotel "$restored"' EXIT
    "${compose[@]}" exec -T postgres pg_restore --exit-on-error --no-owner -U hotel -d "$restored" < "$snapshot"
    "${compose[@]}" exec -T postgres psql -v ON_ERROR_STOP=1 -U hotel -d "$restored" \
      -c 'SELECT count(*) AS recovered_cases FROM cases'
    ;;
  pin)
    tag=${2:?Supply a new local release tag}
    ensure_new_tag "$tag"
    runtime=$(docker inspect --format '{{.Image}}' "$("${compose[@]}" ps -q harness)")
    dashboard=$(docker inspect --format '{{.Image}}' "$("${compose[@]}" ps -q dashboard)")
    docker image tag "$runtime" "limi-hotel-commissioning:$tag"
    docker image tag "$dashboard" "limi-hotel-commissioning-dashboard:$tag"
    ;;
  candidate)
    tag=${2:?Supply a new local release tag}
    ensure_new_tag "$tag"
    COMMISSION_RELEASE=$tag "${compose[@]}" build harness dashboard
    ;;
  release|rollback)
    tag=${2:?Supply an existing local release tag}
    validate_tag "$tag"
    docker image inspect "limi-hotel-commissioning:$tag" "limi-hotel-commissioning-dashboard:$tag" >/dev/null
    bash scripts/commission.sh backup
    if ! COMMISSION_RELEASE=$tag "${compose[@]}" up -d --wait --no-build --pull never harness room-201 device-gateway dashboard ||
      ! python3 commissioning/control.py ready; then
      "${compose[@]}" up -d --wait --no-build --pull never harness room-201 device-gateway dashboard
      exit 1
    fi
    printf '%s\n' "$tag" > "$state/release.new"
    mv "$state/release.new" "$state/release"
    ;;
  *)
    printf 'Usage: %s up|down|ps|ready|sensors|fixture|demo|backup|restore FILE|pin TAG|candidate TAG|release TAG|rollback TAG\n' "$0" >&2
    exit 2
    ;;
esac
