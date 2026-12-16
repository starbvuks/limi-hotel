# Local verification

## Concurrent London rehearsal

The two isolated London property stacks ran on the same Docker host with two OpenAI review workers per property. Three browser tabs held concurrent stays across Hotel A rooms 201 and 301 and Hotel B room 201. The shared kitchen showed the three requests with their property and room labels. Staff claimed and completed them in the kitchen. Each guest tab showed its own completion. An off-menu request went to Front Desk.

An authenticated HTTPS read using Hotel A's kitchen grant against Hotel B returned HTTP 401. Rollback-only PostgreSQL checks confirmed that binding the existing database to another property fails, a cross-property work mutation returns HTTP 403, and stale-policy or late review decisions produce one front desk referral and zero work orders. These checks used the local rehearsal fixtures. The native app, venue network, PMS, real Bifrost and physical devices still need site commissioning. [London walkthrough](london-demo.md) · [Production architecture](production-architecture.md)

## Browser dashboard

BrowserOS neo exercised Room 201 check-in, a two-towel request, reviewer dispatch, staff claim and completion, and the guest's **Completed** status. The guest also saw **On · verified** after the simulated lamp was switched on. The final image also passed Room 202 check-in and checkout. The three role routes responded on loopback, and the dashboard container reported healthy.

Executed in the isolated `limi-hotel-pilot` Docker Compose project on 15 December 2026.

- Rendered and checked both room manifests from the single room template.
- Validated Compose and started the harness and both room workers.
- Ran the local demo. The QR invite was single-use. Room 201 received its own temperature context. Duplicate towel submissions returned the same case. Guest review and cross-room light writes were denied. A reviewer created the staff work order and staff claimed it.
- Stopped room 201 and queued a lamp command. Recreated the room worker. The simulated lamp reported the expected state and the existing staff claim and guest event cursor survived. The guest's waiting status request received staff completion. A reviewer linked a correction to its recorded operation. Checkout invalidated subsequent guest context and status reads.
- Ran the installer again against the same installation and verified all 81 recorded events remained.
- Materialized the template and both room repositories locally. Validated the Compose and workflow YAML and confirmed all five workspace allowlists resolve to tool definitions.
- Executed Home Assistant Core 2026.11.2's native `check_config` against the supplied two-room YAML. It returned success. A device token, native client, Bifrost service, GitHub App and physical equipment were not connected.
- Docker's automatic subnet pool was exhausted on this host. The project used a dedicated configurable /28 bridge. No shared services were changed.

Runnable locally now: durable single-host workflows, scoped simulator grants, room manifests, simulated device and sensor adapter, cursor replay, private repository sources, and Home Assistant configuration validation.

Pending site integration: GitHub remote setup and board writer, deployment runner and host selection, native voice and staff app wiring, real PMS or check-in webhooks, Bifrost issuer, external training, and real room entity binding and device verification.

## Two-floor shift rehearsal

The isolated `limi-hotel-shifts` Compose run validated Rooms 201, 202 and 301 and served the dashboard on loopback port 18780. `bash scripts/shifts.sh demo` used simultaneous stays on Floors 02 and 03 and observed both active floor restrictions and an off-shift denial. The original assignee and deadline survived a shift change until the named recipient accepted the work. One unclaimed order escalated while the client only polled. Housekeeping completed another order with Room 202's worker stopped. Its queued lamp command was verified after the worker came back. Both guest grants were rejected after checkout.

The optional Home Assistant image passed its native configuration check with the added Room 301 bindings. The rehearsal used the simulated device backend. See the [browser walkthrough](shift-rehearsal.md) for the exact clicks and the room-worker stop and start commands.

## Floor plan

Installed the checksum-verified ha-floorplan bundle into the commissioning Home Assistant instance. Reran the installer against the same volume and confirmed that the registered dashboard, plugin resource and SVG matched the tracked configuration. The loopback proxy served the SVG and JavaScript and upgraded the WebSocket connection.

Signed in as the lab operator and verified the rendered SVG in the browser. Room 201 showed the lamp on and 21.2 °C. Changed the simulated lamp to off and temperature to 22.3 °C, then confirmed that both markers updated without a page reload. Restored the original fixture values and confirmed both markers updated again. See the [operator walkthrough](floorplan.md).

## London two-property rehearsal

Both isolated Docker Compose projects ran with PostgreSQL and an OpenAI reviewer. In BrowserOS neo, Hotel A checked in to Room 301 and sent a fruit-plate request. Hotel B checked in to Room 201 and sent a still-water request. Each console showed the tools offered, `dispatch_request` with `service=kitchen_service`, and a work order in the appropriate property's kitchen queue. Staff claimed and completed each ticket. Both guest views recorded completion, and both synthetic stays checked out. Docker's bridge DNS briefly timed out before those runs and recovered without a Docker restart.

An independent local run against separate PostgreSQL databases verified duplicate submission, cross-property guest and staff denial, service-scope denial, status replay, and checkout revocation. The PostgreSQL audit lab also verified append, replay deduplication, the audit chain, and rejection of destructive writes. The London dashboards use room simulators and a demo menu. Venue hardware, live Bifrost, PMS/POS, native clients and private GitHub publishing remain site work.
