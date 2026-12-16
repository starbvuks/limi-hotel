## What is running right now

This console drives four containers on the pilot Mac. The harness runs the workflow rules and connects to the existing local Qwen model for free-text guest intake. The reviewer agent dispatches routine towel cases using the property policy. Staff claim and confirm delivery.

| Service | What it executes | Where to see the evidence |
|---|---|---|
| FlowFuse and Node-RED | Collects UI actions, calls the harness with scoped demo grants, and refreshes views | [Guest](/hotel/guest), [Review](/hotel/review), and [Housekeeping](/hotel/housekeeping) |
| Hotel harness | Validates stay, room, role and shift. Records cases, work orders and transitions in SQLite. Runs deadline escalation | [Live workflows](/hotel/activity) shows each recorded step. [Workspaces & tools](/hotel/workspaces) shows what context and tools a stay receives |
| Local Qwen inference | Selects the towel tool and proposes the quantity. The harness checks the arguments and the guest's active stay before submitting a case | [Live workflows](/hotel/activity) shows the model, tool, validated quantity and case ID or the reason the run ended without a case |
| Room 201 and 301 workers | Each claims lamp commands for its own room, applies the simulated state, reads it back and reports the result | [Live workflows](/hotel/activity) shows **Readback verified** after the worker reports a match |

### What drives each workflow

- **Towels**. The free-text form runs model intake and the button submits a typed case directly. Both paths write a case. The reviewer agent checks the active stay, quantity and floor queue before creating a single work order. Staff see the job if their shift covers that floor. Staff claim and complete it. The guest view reads the resulting status from the harness.
- **Room control**. The guest button sends a typed lamp action. The harness queues it. The room worker polls for a lease, writes the simulator, reads it back and reports the result. Lease polling and individual sensor samples are not part of the event journal.

## Built, rehearsed, and still to develop

| Layer | Current delivery | Next development |
|---|---|---|
| Guest, room, staff and property workspaces | Scoped configuration, typed tools and wiki retrieval run in the pilot | Feed real stay and staff assignments into the same contracts |
| Workflow engine and status | Durable case and action state, deduplication, floor and shift authorization, handoff, escalation and a polling UI | Integrate the live relay, reconnect/replay in the clients, and operator alerts with a site recovery plan |
| Model agents | One live model-assisted intake for towel delivery with a journal of validated tool calls and case outcomes | Connect the LIMI model harness and define approval rules for additional request types |
| Home Assistant and floor plan | Separate Room 201 fixture rehearsal uses a gateway and readback. The two-room operations UI uses simulators | Generalize the secure gateway beyond Room 201, commission the first property's device inventory, and verify a real device with local fallback |
| Identity and secure clients | Separate two-room API rehearsal exercises TLS, staff passkeys, scoped guest grants, checkout revocation and audit | Connect real Bifrost issuance, PMS or front-desk stay events, the staff directory, and authenticated guest and staff clients |
| Native app and voice | Gesture/card and app-local voice contracts are specified. The tested client is the local web console | Wire native guest and staff screens to authenticated APIs. Add on-device assistant voice and WebRTC for live media |
| Delivery and recovery | Local Compose profiles, private GitHub workflow files, local security and recovery rehearsals | Enable private repository, runner, attestations and rollback. Provision the first property and verify off-host backup, restore and alerting |
| 300-room deployment | Reference design with shared property services and floor-level failure zones | Choose the first site's placement and capacity, then verify failure isolation, availability, and recovery on that topology |

For the dependencies between these layers, open [System architecture](/hotel/architecture). For database and configuration ownership, open [Data & release](/hotel/data).
