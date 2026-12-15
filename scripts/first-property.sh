#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

case "${1:-check}" in
  up)
    tag=${2:?Supply an approved local security release tag}
    bash scripts/shifts.sh up
    bash scripts/commission.sh up
    bash scripts/security.sh up "$tag"
    ;;
  check)
    for port in 18780 18782; do
      for view in guest review housekeeping; do
        curl --noproxy '*' --fail --silent --show-error --max-time 5 \
          --output /dev/null "http://127.0.0.1:$port/hotel/$view"
      done
    done
    printf 'PASS  All six rehearsal dashboard routes respond on loopback.\n'
    bash scripts/commission.sh ready
    bash scripts/security.sh test
    bash scripts/security.sh recovery
    ;;
  *)
    printf 'Usage: bash scripts/first-property.sh up APPROVED_TAG | check\n' >&2
    exit 2
    ;;
esac
