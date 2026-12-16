#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
python3 scripts/local-compose-state.py "${PILOT_STATE_DIR:-.pilot}" --directory-only
python3 scripts/init-pilot.py
python3 scripts/init-database.py "${PILOT_STATE_DIR:-.pilot}"
python3 scripts/local-compose-state.py "${PILOT_STATE_DIR:-.pilot}"
docker compose version >/dev/null
docker compose config -q
project=${COMPOSE_PROJECT_NAME:-limi-hotel-pilot}
for volume in room-201-data room-202-data room-301-data ha-data; do
  docker volume create --label "limi.owner=limi-hotel/$project" "${project}_$volume" >/dev/null
done
if ! docker compose up -d --build --wait harness room-201 room-202 room-301 "$@"; then
  docker compose logs --no-color --tail 25 postgres harness >&2
  exit 1
fi
curl --noproxy '*' -fsS -o /dev/null --retry 8 --retry-all-errors \
  "http://127.0.0.1:${PILOT_PORT:-18777}/health"
printf 'LIMI Hotel pilot is healthy. Run python3 scripts/demo.py to exercise both flows.\n'
