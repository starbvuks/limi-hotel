## What is running right now

This console uses stock Node-RED and FlowFuse on the pilot Mac. The harness commits free-text guest requests and uses OpenAI tool calling for independent review. The model chooses an available service or front desk referral. The harness validates the decision and staff complete assigned work.

| Service | What it executes | Where to see the evidence |
|---|---|---|
| FlowFuse and Node-RED | Collects UI actions, calls the harness with scoped demo grants, and refreshes views | [Guest](/hotel/guest), [Review](/hotel/review), and [Housekeeping](/hotel/housekeeping) |
| Hotel harness | Validates stay, room, role and shift. Records cases, work orders and transitions in PostgreSQL. Runs deadline escalation | [Live workflows](/hotel/activity) shows each recorded step. [Workspaces & tools](/hotel/workspaces) shows what context and tools a stay receives |
| OpenAI reviewer | Proposes a typed service dispatch or front desk referral after intake commits the case | [Live workflows](/hotel/activity) shows the model, tool choice, queue and case ID |
| Room 201 and 301 workers | Each claims lamp commands for its own room, applies the simulated state, reads it back and reports the result | [Live workflows](/hotel/activity) shows **Readback verified** after the worker reports a match |

### What drives each workflow

- **Guest requests.** Intake accepts free text and immediately returns a durable case ID. A separate review worker uses the property's configured services. The harness rechecks the stay and route before creating one work order. Unmatched, ambiguous and unreviewable requests go to the front desk. Staff can claim work only while covering the service and floor.
- **Room control**. The guest button sends a typed lamp action. The harness queues it. The room worker polls for a lease, writes the simulator, reads it back and reports the result. Lease polling and individual sensor samples are not part of the event journal.

## Built, rehearsed, and still to develop

| Layer | Current delivery | Next development |
|---|---|---|
| Guest, room, staff and property workspaces | Scoped configuration, typed tools and wiki retrieval run in the pilot | Feed real stay and staff assignments into the same contracts |
| Workflow engine and status | Durable case and action state, deduplication, floor and shift authorization, handoff, escalation and a resumable activity feed. The console checkpoints the journal sequence and recent rows | Bind the relay to authenticated native clients, add operator alerts and drill recovery at the site |
| Model agents | A live model-backed reviewer with typed dispatch, front desk referral and a journal | Configure each property’s services and connect operational tools such as reservations or dining systems when available |
| Home Assistant and floor plan | Separate Room 201 fixture rehearsal uses a gateway and readback. The two-room operations UI uses simulators | Generalize the secure gateway beyond Room 201, commission the first property's device inventory, and verify a real device with local fallback |
| Identity and secure clients | Separate two-room API rehearsal exercises TLS, staff passkeys, scoped guest grants, checkout revocation and audit | Connect real Bifrost issuance, PMS or front-desk stay events, the staff directory, and authenticated guest and staff clients |
| Native app and voice | Gesture/card and app-local voice contracts are specified. The tested client is the local web console | Wire native guest and staff screens to authenticated APIs. Add on-device assistant voice and WebRTC for live media |
| Delivery and recovery | Local Compose profiles, private GitHub workflow files, local security and recovery rehearsals | Enable private repository, runner, attestations and rollback. Provision the first property and verify off-host backup, restore and alerting |
| 300-room deployment | Reference design with shared property services and floor-level failure zones | Choose the first site's placement and capacity, then verify failure isolation, availability, and recovery on that topology |

For the dependencies between these layers, open [System architecture](/hotel/architecture). For database and configuration ownership, open [Data & release](/hotel/data).
