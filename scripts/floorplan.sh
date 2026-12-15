#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077

action=${1:-check}
assets=commissioning/floorplan
cache=.pilot/floorplan
bundle=floorplan-v1.1.5.js
digest=df2b2252aa113011ee65e528dade4a2e1f769869b2488daee54f7aa59e9969db
container=limi-hotel-commissioning-home-assistant-1
token=.pilot/commissioning/operator-ha.token
credentials=.pilot/commissioning/fixture-credentials.json
target=/config/www/limi-floorplan
url=http://127.0.0.1:18783
compose=(docker compose -f "$assets/compose.yaml")

if [[ $action == stop ]]; then
    exec "${compose[@]}" stop
fi
if [[ $action != up && $action != check ]]; then
    printf 'Usage: bash scripts/floorplan.sh {up|check|stop}\n' >&2
    exit 2
fi
if [[ ! -s $token || $(docker inspect --format '{{.State.Health.Status}}' "$container" 2>/dev/null) != healthy ]]; then
    printf 'Start the isolated commissioning lab with bash scripts/commission.sh up.\n' >&2
    exit 1
fi

dashboard() {
    python3 -c '
import json
from pathlib import Path
import sys
action, token, credentials = sys.argv[1:]
secrets = {"token": Path(token).read_text().strip()}
if action == "install":
    secrets["password"] = json.loads(Path(credentials).read_text())["operator"]
json.dump(secrets, sys.stdout)
' "$1" "$token" "$credentials" |
        docker exec -i "$container" python -c "$(cat "$assets/install.py")" "$1" "$(cat "$assets/card.yaml")"
}

if [[ $action == up ]]; then
    mkdir -p "$cache"
    if [[ ! -s $cache/$bundle ]]; then
        curl --fail --silent --show-error --location --max-time 45 --output "$cache/$bundle.download" \
            https://github.com/ExperienceLovelace/ha-floorplan/releases/download/v1.1.5/floorplan.js
        mv "$cache/$bundle.download" "$cache/$bundle"
    fi
    printf '%s  %s\n' "$digest" "$cache/$bundle" | shasum -a 256 -c -
    docker exec "$container" install -d -m 0755 "$target"
    docker cp "$cache/$bundle" "$container:$target/$bundle"
    docker cp "$assets/floor-02.svg" "$container:$target/floor-02.svg"
    dashboard install
    "${compose[@]}" up -d --wait
else
    dashboard check
fi

curl --noproxy '*' --fail --silent --show-error --retry 3 --retry-connrefused --max-time 5 \
    --output /dev/null "$url/limi-floorplan/floor-02"
module_digest=$(curl --noproxy '*' --fail --silent --show-error --max-time 5 "$url/local/limi-floorplan/$bundle" | shasum -a 256)
[[ ${module_digest%% *} == "$digest" ]]
curl --noproxy '*' --fail --silent --show-error --max-time 5 "$url/local/limi-floorplan/floor-02.svg" \
    | cmp "$assets/floor-02.svg" -
printf '%s/limi-floorplan/floor-02\n' "$url"
