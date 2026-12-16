# Hotel operations console

[Open the walkthrough](http://127.0.0.1:18795/hotel/overview) on the pilot Mac. Check in to either room, **Ask for 3 towels**, then wait for the reviewer agent to dispatch to the room’s floor queue. Select **Claim job** and **Mark delivered**. The walkthrough shows the intake and reviewer tools and the guest-visible delivery status on one FlowFuse page.

- **Guest, Review, Housekeeping** test Rooms 201 and 301. The console has one active demo stay at a time.
- **Guest intake agent** accepts a free-text towel request, runs the local model and submits a case through the existing typed tool. The operations harness reviews committed cases independently using the active stay and property queue rules. Front desk can handle pending cases that fall outside automatic dispatch. Start a demo stay and enter “Could we get three clean towels?” Copy the case ID, or the run ID if no case was filed, into **Live workflows**.
- **Live workflows** shows the latest stage of each workflow in the 40-event window and the execution journal. Copy a workflow ID into the journal search to follow its tool records, linked work order, or device readback.
- **Build status** explains which services run this pilot, which components have separate rehearsals, and what still needs to be developed for the first hotel.
- **System architecture** maps the running containers, the request sequence and the deployment model for larger hotels.
- **Workspaces & tools** shows the assigned roles and their authority, live guest context, and versioned hotel and room wiki content.
- **Data & release** maps records to their stores, recovery behavior, and the difference between the simulator, the secure desk API, and device commissioning.

The console is loopback-only and uses synthetic identities. Treat it as a single-tester operator console. The reviewer projection is intentionally visible in Live workflows. The secure passkey desk uses a separate API and separate state.

For shift handoff, use the dedicated role pages. Claim a Floor 02 job on the day shift, select **Overlap · 14:55** in Review, then **Offer to evening**. Select **Evening · 15:05**. In Housekeeping choose **Evening · Floors 02 and 03**, then **Accept** and **Complete**. The work order retains its original deadline.

The local walkthroughs covered towel requests and lamp readback in both rooms, exclusion of a Room 301 job from the Floor 02 queue, and a Floor 02 job accepted and completed by the evening shift. The free-text intake check used the FlowFuse widget events in both rooms and verified the model's quantity, the linked case, automatic reviewer dispatch, the staff completion, and the updated guest view. A Wi-Fi question produced a journal outcome without creating a case. Live workflows reconstructs its event display when the dashboard container is replaced.

## Start a clean operations profile

Run the following in Bash from the pilot repository. It reuses the existing Node-RED, FlowFuse Dashboard, room worker and harness definitions.

Free-text intake expects a local OpenAI-compatible server with native tool calling enabled. This Mac uses `http://host.docker.internal:8098/v1/chat/completions` from Docker and model alias `qwen_qwen3-4b-instruct-2507`. Set `PILOT_AGENT_URL` and `PILOT_AGENT_MODEL` before Compose if your local server differs. Use synthetic guest text. The model receives text and the tool schema. The harness supplies the authorized stay and room internally and keeps only the typed outcome in its journal. When inference is unavailable, the ordinary **Request 2 towels** button remains available.

```bash
umask 077
export COMPOSE_PROJECT_NAME=limi-hotel-operations PILOT_STATE_DIR="$PWD/.pilot/operations"
export PILOT_SUBNET=10.247.207.0/28 PILOT_DASHBOARD_PORT=18795 PILOT_WORK_DEADLINE_SECONDS=90
export DEVICE_BACKEND=simulator
python3 scripts/init-pilot.py
jq '.rooms |= with_entries(select(.key == "201" or .key == "301"))' \
  config/property.json > "$PILOT_STATE_DIR/property.json"
jq -L dashboard --rawfile overview dashboard/operations-overview.md \
   --rawfile architecture dashboard/operations-architecture.md \
   --rawfile workspaces dashboard/operations-workspaces.md \
   --rawfile data dashboard/operations-data.md \
   --rawfile build dashboard/operations-build.md \
   -f dashboard/operations.jq dashboard/flows.json > "$PILOT_STATE_DIR/flows.json"
chmod 644 "$PILOT_STATE_DIR/"{flows,property}.json
for volume in harness-data room-201-data room-301-data; do
  docker volume create --label "limi.owner=limi-hotel/$COMPOSE_PROJECT_NAME" \
    "${COMPOSE_PROJECT_NAME}_$volume" >/dev/null
done
docker compose -f compose.yaml -f dashboard/operations.compose.yaml --profile ui config --quiet
docker compose -f compose.yaml -f dashboard/operations.compose.yaml --profile ui \
  up -d --build --wait harness room-201 room-301 dashboard
```

On the pilot Mac the images are tagged for this project. After building the current revision, use `--no-build --pull never` to reuse them. After generating new flow or property configuration, add `--force-recreate` to load the updated files. To stop and retain the operations data, use the same Compose files and environment with `stop`. The existing shift rehearsal, device commissioning and secure desk use separate Docker projects and volumes.
