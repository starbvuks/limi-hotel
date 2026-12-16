#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

export COMPOSE_PROJECT_NAME=limi-hotel-shifts
export PILOT_STATE_DIR=./.pilot/shifts
export PILOT_SUBNET=10.247.202.0/28
export HOTEL_DB_SUBNET=10.247.202.16/28
export PILOT_PORT=18779
export PILOT_DASHBOARD_PORT=18780
export PILOT_HA_PORT=18124
export PILOT_WORK_DEADLINE_SECONDS=45
export DEVICE_BACKEND=simulator

case "${1:-up}" in
  up) exec bash scripts/start-pilot.sh dashboard ;;
  demo) exec python3 scripts/demo-shifts.py ;;
  *) exec docker compose --profile ui "$@" ;;
esac
