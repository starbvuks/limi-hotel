# Hotel operations console

[Open the walkthrough](http://127.0.0.1:18795/hotel/overview) on the pilot Mac. Check in to either room, enter a free-text request and watch **Intake and review**. For dispatched work, select **Claim job** then **Mark complete**. For a referral, open **Review** and use its front desk form to send a guest reply or dispatch to a listed service.

- **Guest, Review and Staff** use Rooms 201 and 301. The console has one active demo stay at a time.
- Every valid submission creates a case before model review. The reviewer gets the guest message and the services available on the assigned floor. The pilot manifest enables housekeeping on two floors. Requests outside configured scope and model failures go to a durable front desk queue.
- The service catalog lives in `config/request-routing.json`. Each service defines a description, queue IDs per floor and staff allowed to work that service. Staff also need an active shift covering the floor. Adding a service requires an operational queue and staffing. Set PILOT_REQUEST_ROUTING to a property-specific manifest when starting Compose. The reviewer uses the service choices from that file.
- **Live workflows** shows the latest stage of each workflow in the 40-event window and the execution journal. Copy a workflow ID into the journal search to follow its tool records, linked work order, or device readback.
- **Build status** explains which services run this pilot, which components have separate rehearsals, and what still needs to be developed for the first hotel.
- **System architecture** maps the running containers, the request sequence and the deployment model for larger hotels.
- **Workspaces & tools** shows the assigned roles and their authority, live guest context, and versioned hotel and room wiki content.
- **Data & release** maps records to their stores, recovery behavior, and the difference between the simulator, the secure desk API, and device commissioning.

The console is loopback-only and uses synthetic identities. Treat it as a single-tester operator console. The reviewer projection is intentionally visible in Live workflows. The secure passkey desk uses a separate API and separate state.

## Rehearse an activity-feed disconnect

1. Open **Live workflows** and wait for **Live**. Click **Pause feed** and note the last event sequence.
2. On **Walkthrough**, send a synthetic request during an active stay. The request and its reviewer continue while the property activity feed is paused.
3. Return to **Live workflows**. The cursor should still show the same sequence. Click **Resume feed**. Look for the recovered event count and find the case ID in the journal.
4. Claim or complete the dispatched job and confirm the journal receives the follow-up event without another manual resume.

The feed waits for changes using the existing status API. The dashboard saves its last applied sequence with its recent rows and automatically reconnects from that checkpoint after replacement with the same dashboard volume.

## Inspect tools and staff handoff

For shift handoff, use the dedicated role pages. Claim a Floor 02 job on the day shift, select **Overlap · 14:55** in Review, then **Offer to evening**. Select **Evening · 15:05**. In Staff choose **Evening · Floors 02 and 03**, then **Accept** and **Complete**. The work order retains its original deadline.

On the Walkthrough, **Reviewer tools** shows the tools and allowed arguments sent to the model for the current case. It shows the selected service's routing rule or the referral reason returned by the model. A harness referral is labeled separately. **What happened next** shows recorded case events such as the work order opening, staff claim and completion, and a front desk referral or reply. The card updates on the dashboard's two-second refresh. Reviews created before tool recording started have no offered-tool list.

The execution journal records the reviewer model, tools offered, validated selection and dispatch or referral. Request text and front desk replies are stored in PostgreSQL and shown only through scoped case or work views. A referred case remains available until staff handle it. Room light control continues through the separate typed button and verified room-worker path.

## Start a clean operations profile

Run the following in Bash from the pilot repository. It reuses the existing Node-RED, FlowFuse Dashboard, room worker and harness definitions.

The reviewer uses OpenAI native tool calling with `gpt-4.1-mini` by default. The Mac provisioning example copies the locally stored key directly into a private ignored file. To provide an existing protected file, set `HOTEL_OPENAI_KEY_FILE` to its absolute path and skip the Keychain line. Use synthetic guest text on this console. Model outages preserve intake and refer cases to the front desk.

```bash
umask 077
export COMPOSE_PROJECT_NAME=limi-hotel-operations PILOT_STATE_DIR="$PWD/.pilot/operations"
export HOTEL_DB_SUBNET=10.247.207.16/28
export PILOT_SUBNET=10.247.207.0/28 PILOT_DASHBOARD_PORT=18795 PILOT_WORK_DEADLINE_SECONDS=90
export DEVICE_BACKEND=simulator
python3 scripts/init-pilot.py
python3 scripts/init-database.py "$PILOT_STATE_DIR"
security find-generic-password -s api/openai/limi-demo-stack -w > "$PILOT_STATE_DIR/openai.key"
jq '.rooms |= with_entries(select(.key == "201" or .key == "301"))' \
  config/property.json > "$PILOT_STATE_DIR/property.json"
jq -L dashboard --slurpfile roles config/roles.json --rawfile overview dashboard/operations-overview.md \
   --rawfile architecture dashboard/operations-architecture.md \
   --rawfile workspaces dashboard/operations-workspaces.md \
   --rawfile data dashboard/operations-data.md \
   --rawfile build dashboard/operations-build.md \
   -f dashboard/operations.jq dashboard/flows.json > "$PILOT_STATE_DIR/flows.json"
chmod 644 "$PILOT_STATE_DIR/"{flows,property}.json
for volume in room-201-data room-301-data; do
  docker volume create --label "limi.owner=limi-hotel/$COMPOSE_PROJECT_NAME" \
    "${COMPOSE_PROJECT_NAME}_$volume" >/dev/null
done
docker compose -f compose.yaml -f dashboard/operations.compose.yaml --profile ui config --quiet
docker compose -f compose.yaml -f dashboard/operations.compose.yaml --profile ui \
  up -d --build --wait harness room-201 room-301 dashboard
```

On the pilot Mac the images are tagged for this project. After building the current revision, use `--no-build --pull never` to reuse them. After generating new flow or property configuration, add `--force-recreate` to load the updated files. To stop and retain the operations data, use the same Compose files and environment with `stop`. The existing shift rehearsal, device commissioning and secure desk use separate Docker projects and volumes.

Use **Roles & handoffs** at `/hotel/roles` for the registry and the three operational paths. **Live workflows** shows the owning role alongside each attributed event. **System architecture** now includes an ownership and first-site coverage matrix.
