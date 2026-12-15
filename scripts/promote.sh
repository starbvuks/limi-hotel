#!/usr/bin/env bash
# Run on the dedicated Linux pilot runner after the hotel-pilot environment approves.
set -euo pipefail
: "${HOTEL_PILOT_DEPLOY_ROOT:?Set an operator-owned deploy directory on the pilot runner}"
: "${RELEASE_TAG:?Pass a protected release tag}"
[[ "$RELEASE_TAG" =~ ^v[0-9]+\.[0-9]+\.[0-9]+$ ]]
root="$(realpath "$HOTEL_PILOT_DEPLOY_ROOT")"
[[ -d "$root/.pilot" && -f "$root/.pilot/identity.json" ]]
revision="$(git rev-parse HEAD)"
release="$root/releases/$revision"
mkdir -p "$release"
git archive HEAD | tar -x -C "$release"
if [[ ! -L "$release/.pilot" ]]; then ln -s "$root/.pilot" "$release/.pilot"; fi
previous=""
if [[ -f "$root/active-release" ]]; then previous="$(cat "$root/active-release")"; fi
health() {
  for attempt in {1..25}; do
    if curl --noproxy '*' -fsS "http://127.0.0.1:${PILOT_PORT:-18777}/health" >/dev/null; then return 0; fi
    sleep 1
  done
  return 1
}
apply() {
  local candidate="$1"
  if [[ "$candidate" == "$release" ]]; then
    (cd "$candidate" && bash scripts/start-pilot.sh --remove-orphans) && health
  else
    # An older release may have fewer workers and an older grant initializer.
    (cd "$candidate" && docker compose up -d --build --wait --remove-orphans) && health
  fi
}
if apply "$release"; then
  printf '%s\n' "$release" > "$root/active-release.tmp"
  mv "$root/active-release.tmp" "$root/active-release"
  printf 'Pilot active release %s at %s\n' "$RELEASE_TAG" "$revision"
else
  if [[ -n "$previous" && "$previous" != "$release" && -d "$previous" ]]; then apply "$previous"; fi
  exit 1
fi
