# One person working across properties

Open the [one-screen rehearsal](http://localhost:18871/hotel/guest?rehearsal) on a trusted demo computer. Keep the exact localhost address for passkeys. Use synthetic identities and requests only. The reviewer sends the request text to OpenAI.

## Run everything on one screen

1. Select **Create desk** at both hotels. Save each desk’s passkey. On return, select **Sign in**. Use the settings icon on a hotel photo to change its example usernames, room or profile before registering.
2. Select **Register staff** at one desk. Select **Connect** at the other desk and approve the same staff passkey. If already registered, sign in at that property first. Each property issues a separate grant.
3. Select **Check in** at each hotel and approve each guest’s passkey. If a room already has an active stay, confirm that this guest belongs to it. Check-in can create a stay before passkey registration finishes. Retry with the same details after a cancellation.
4. Edit or send the two example requests. Open **Task board** for either hotel and select a request to see the offered tools, decision and outcome. A referral can stay with the desk without creating a staff card.
5. In **Shared staff queue**, check the property even when the room numbers match. Select **Claim**, simulate delivery, tick the confirmation and select **Complete**. Only the matching guest should see completion. The clients refresh about every 2.5 seconds while visible.
6. **Sign out all** ends these sessions and keeps stays and work. **Check out** ends access for the whole stay. **Revoke** permanently retires that staff username at one hotel and returns its active claims to the queue. Use a fresh test username there for a future grant.

The [rehearsal page](../dashboard/desk/src/Rehearsal.vue) mounts a separate identity client for each operator and guest, plus one shared staff client. Invitations pass in memory. Sessions disappear from the page on reload, but server sessions can last until expiry. All roles share a browser document. This view is for a trusted presenter. Keep real participants on separate devices. The standalone sign-in screens and invitation links still open a single role.

## Separate devices or windows

Open [Demo Hotel A](http://localhost:18871/hotel/guest?property=london-demo-hotel-a) and [Demo Hotel B](http://localhost:18871/hotel/guest?property=london-demo-hotel-b) separately to test the manual invitation flow.

1. In each tab use **Fill example → Create front desk** or create a different test operator, for example `desk-a` and `desk-b`. Save each passkey. On later visits choose **Sign in with passkey**.
2. In A, select **Staff**, choose **Kitchen**, enter a display name and username such as `cook-one`, and select **Invite staff → Open registration**. Register a passkey in the new tab. Keep that staff tab open.
3. In B, invite the same person under **Staff → Kitchen**. Choose **Copy invitation**. In the existing staff tab select **Connect hotel**, paste the link and choose **Connect with invitation**. Use the staff passkey from A. Opening B's registration separately would create a separate credential. Invites last ten minutes.
4. In **Stays** on each desk, admit a different test guest to 201. Use **Open registration** for each. Ask A for “Please send one fruit plate” and B for “Please deliver a bottle of still water.” Each **Task board** shows the offered tools, selection, service rule and resulting work status. If a request reaches review, check that evidence before assuming it dispatched.
5. The cook should see two cards, both for 201. Check both hotel names and **Claim** each. In A's **Staff** tab revoke the cook. Back in the staff tab, A's card should be gone. A's task board should show queued work, available to another authorized kitchen worker. B's card remains assigned.
6. Simulate delivery in B. Check the delivery statement and select **Complete**. Only B's guest should see completion. On A, admit a relief worker with the appropriate profile to pick up the returned card.

**Disconnect** signs one session out. **Revoke access** terminates that local employment grant. Sessions expire after 15 minutes. After a refresh, sign in to an active property and use **Connect hotel → Already linked? Sign in again** with that property's username. Each property independently requires a passkey assertion. There is no central single sign-on or central revocation service here.

## Workspace interface

The [Vue client](../dashboard/desk/src/App.vue) uses [shadcn-vue](https://github.com/unovue/shadcn-vue) components from the New York v4 registry under the [upstream MIT license](../dashboard/desk/src/ui/LICENSE). Its sign-in and navigation adapt the login-02 and sidebar-07 [blocks](https://www.shadcn-vue.com/blocks). Reka UI provides accessible dialogs. The shared [identity client](../dashboard/identity.vue) supplies the passkey and grant lifecycle. The older standalone desk keeps its FlowFuse template. Only the multi-property workspace uses the new shell.

Each manifest property may provide a public, synthetic `example` and a local `photo` identifier. Omit both for a blank form and neutral background. The examples fill fields only. The reviewer and property service still decide which actions are available. The staff view merges authorized work in memory. The front desk sees its own board and the guest sees their own requests.

The build uses a locked npm install and bundles Inter locally. [Photo preparation](../dashboard/desk/prepare-assets.mjs) fetches two [illustrative](https://images.unsplash.com/photo-1564501049412-61c2a3083791?w=1350&q=85) [Unsplash photos](https://images.unsplash.com/photo-1566073771259-6a8506099945?w=1350&q=85) with pinned hashes if absent. Photo downloads are optional. The browser loads assets from the local dashboard. No third-party photo or font requests run in guest tabs.

## Boundaries and operating decisions

| Decision | Enforcement | Consequence |
|---|---|---|
| Each hotel controls admission | Its desk invites a named staff member and chooses a local profile. A fresh challenge binds a single-use invitation and public credential. | A person can use the same passkey with different local usernames. Possessing one hotel's session grants no authority at another. A local invitation is the proof of authorization, pending real workforce identity verification. |
| A shared view holds no universal credential | A shadcn-vue client served by Node-RED keeps grants in the tab's memory. A configured property ID selects a fixed TLS endpoint and CA. | The browser combines cards by property and work ID. The room number serves only as a label. The common origin is a trust boundary. Compromise of that browser could affect all its connected grants. |
| A property's PostgreSQL database owns every transition | The harness verifies the token, requested property, employee, shift, service, floor, assignment and current state inside its transaction. | Losing claims are refused. Revocation returns claimed work to the local queue, preserves deadlines and removes blocked handoffs. Other hotels continue independently. |
| The reviewer proposes service dispatch | Each property offers only routes available for this room and simulated time. The server rechecks the offered choice, policy hash, active stay and current availability. | Rooms can override floor queues. Missing scope or a closed window prevents dispatch to that service. A configured route can queue work while no worker is available. Only eligible on-shift people can claim it. |
| Completion can require a service-specific statement | The server checks the configured statement and records the policy hash, worker ID and acknowledgement with the work event. | The evidence is a human assertion. It does not establish physical delivery, allergen safety, payment or permission to enter. |
| The shared screen is disposable | Independent desk and audit databases, keys and CA per property. The UI refreshes every 2.5 seconds while visible and rechecks on return. | Unavailable grants hide their work. A 401/403 drops the affected grant. The database remains authoritative. There is no cross-hotel event bus or push guarantee. |

## What the published hotel offerings change

These examples establish service differences. They provide no evidence that the operators share workers, kitchens, guest records or internal procedures.

| Published offering | Design implication |
|---|---|
| Accor's [2025 ExCeL offer](https://all.accor.com/a/en/offers/ena/hotel-offers/novotel-ibis-excel-mro-europe2025.html) advertised 24-hour room service and distinct restaurant and bar hours for Novotel. The nearby ibis had its own listing. | Start from an approved property catalogue. Never infer a shared roster, opening hours or unavailable amenities from a common group, proximity or an omission. Treat dated offers as historical. |
| [Four Seasons London at Park Lane](https://www.fourseasons.com/london/dining/in_room_dining/in_room_dining/) advertises all-day dining from 11 am to 11 pm and an overnight menu from 11 pm to 6 am. Its [amenities](https://www.fourseasons.com/london/services-and-amenities/) include twice-daily housekeeping. | Model menu availability separately from restaurant hours, shift coverage and delivery. Give each recurring visit its own due time and entry decision. Only service windows and roster checks are active here. Recurring visits and access decisions need property integration. |
| [Raffles is an Accor brand](https://group.accor.com/en/brands-and-experiences/our-hotel-brands/raffles). At The OWO, the [Lifestyle Suite](https://www.raffles.com/london/rooms-and-suites/skb/) lists butler service and dining by Pillar Kitchen. The [Haldane Suite](https://www.raffles.com/london/rooms-and-suites/sta/) lists 24-hour dining, a complimentary minibar and two-way airport transfer. | Resolve the booked product and entitlement before picking an outlet. Keep guest communication, food preparation and delivery as separate responsibilities. The pilot can route a particular room to a different queue. A real booking entitlement must come from the PMS. |

Before live food service, require property sign-off on outlet hours and timezone, eligible rooms and rate plans, stock and substitutions, allergy review, order acceptance, kitchen preparation, runner custody, delivery evidence and escalation. The current kitchen example combines preparation and delivery in one card. Its menu description guides the reviewer. It is not a transactional menu, POS or food safety control. No request here orders physical goods, posts charges or controls devices.

## Verification on the rehearsal Mac

The local process launcher ran the UI, TLS relay, property harnesses, independent OpenAI reviewers and separate PostgreSQL audit collectors. Two test guests used room 201 at different properties. Through the browser-facing API, a software WebAuthn authenticator registered one cook and proved the same key to a second property. A wrong key, a foreign session, a mismatched property, a competing claim and an unconfirmed completion were denied. Revoking A requeued its work. B remained claimed and its guest saw completion after confirmation. Both audit chains verified with empty delivery backlogs.

A temporary third property accepted that key under a different username and housekeeping profile. Its queue was empty, and a foreign session failed. An isolated routing check covered the overnight opening and closing minutes and a second room outside the service area. BrowserOS displayed the first-run forms, property navigation and walkthrough on the fresh user instance. A human biometric ceremony and the authenticated card interactions still need a manual browser pass.

The Docker run also passed through the shared Node-RED HTTP relay and both Caddy ingresses. With software passkeys, one cook claimed two orders for room 201 at separate hotels. The reviewers dispatched both requests. The desk rejected a wrong key, a foreign session, a mismatched property, a competing claim and completion without confirmation. After revocation at A its order returned to the queue, and B’s guest saw delivery confirmed. The audit chains verified with 20 and 18 entries and no pending deliveries. This used a separate rehearsal workspace to keep the user desks fresh.

## Configure another venue

Edit a copy of [the workspace manifest](../config/london/workspace.json). Give the workspace a fresh name and port. Each entry needs a stable lowercase ID, unambiguous label, unique API port and subnet octet, and a catalogue key. Optional `property_manifest` and `routing_manifest` paths are relative to the repository root. The launcher overlays the catalogue's profiles and services on those base files by identifier. Use a separate base routing file to remove inherited services. The property database rejects rebinding to a different property. Keep secrets, grant data and employee records out of Git.

A service supplies a reviewer description, eligible profile IDs, a floor-to-queue map, optional room overrides, optional opening windows and optional completion text. For example, a night service restricted to one room can use the following fields with a suitable on-duty profile.

```json
{
  "description": "Collect luggage at the agreed time after the guest confirms collection.",
  "queues": {},
  "room_queues": {"201": "Night porter"},
  "staff": ["night-porter"],
  "hours": [{"starts": 1380, "ends": 360}],
  "completion": "I handed over the luggage against the collection record."
}
```

Windows use minutes after midnight on the property's rehearsal clock. Opening is inclusive and closing exclusive. This example crosses midnight. Omit hours for continuous availability. The checked-in example gives Kitchen continuous coverage to make the walkthrough repeatable. Production needs local civil time, breaks, actual workforce assignments, handover and an escalation owner.

## Start on a fresh machine

Choose one launcher. Both bind to loopback. Neither connects to a real hotel's systems. Use a trusted single-user rehearsal computer. Anyone with first access on that computer could take the first setup slot. Never expose this bootstrap on the LAN. Supply the path to an owner-readable OpenAI key file via `HOTEL_OPENAI_KEY_FILE`.

Install Node 24 and npm on the Docker host. The launcher builds the client locally and mounts the generated files read-only. **Docker Compose** uses one shared dashboard plus an ingress, harness, reviewer, PostgreSQL, audit collector and audit database per property. For two properties that is 13 containers. The shared dashboard joins the ingress networks only. This needs spare Docker VM capacity. Use the prerequisites in the [README](../README.md).

```sh
python3 scripts/staff-workspace.py prepare
python3 scripts/staff-workspace.py up
python3 scripts/staff-workspace.py check
# When finished
python3 scripts/staff-workspace.py stop
```

With an existing running workspace and approval to reload the dashboard, run `python3 scripts/staff-workspace.py dashboard` to rebuild the interface and recreate only that container. Use `check` afterward. Refresh browser tabs to load the new bundle. Each refreshed tab needs a new sign-in. The command leaves the property services and their configuration alone. A changed property policy requires the full property rollout.

### Docker startup and recovery

Run one copy of the venue. The older London, kitchen and identity launchers are independent demonstrations with their own databases and dashboards. Running all of them together previously exhausted the Docker Desktop VM and caused kernel out-of-memory kills. The floorplan and commissioning lab can run separately when capacity allows.

- The launcher checks Linux `MemAvailable` inside Docker before building. The rehearsal budget is 768 MiB plus 256 MiB per property (1,280 MiB for two). This is a startup estimate for one reviewer per property. Leave additional capacity for extra replicas and concurrent workloads.
- Compose defaults to two concurrent operations. It builds the dashboard and application once each, then starts the properties sequentially and attaches the dashboard last. Each service has a memory limit. Each rehearsal PostgreSQL instance uses 32 MiB shared buffers and a 40-connection limit. These limits need sizing for real traffic.
- On a low-memory warning, inspect `docker compose ls` and `docker stats --no-stream`. Stop only unused projects after confirming ownership. For another workspace use `python3 scripts/staff-workspace.py stop --config path/to/its-manifest.json`. Keep its volumes and private state together. Avoid pruning Docker or removing volumes.
- For partial startup, address the reported fault and repeat `up` with the same manifest. The `check` command verifies the expected running services, PostgreSQL-backed health, denied routes and the shared relay to every property. It does not issue paid model requests. Explicitly stopped services stay stopped until started again.

### Alternate local launcher

**Local processes** use PostgreSQL 16, Python 3.13, Node 24, npm, OpenSSL 3, Bash, jq and uv on PATH. Run as a non-root user. This route uses the same shadcn-vue UI and property harness. Its pinned TLS relay goes directly to the loopback harnesses, bypassing the Docker Caddy layer. Each property gets separate PostgreSQL processes for operations and audit with private Unix sockets. All processes run under the same OS user. This is a functional rehearsal without container isolation.

```sh
uv venv --python 3.13 .pilot/host/env
uv pip install --python .pilot/host/env/bin/python --require-hashes -r security/requirements.txt
uv pip install --python .pilot/host/env/bin/python 'psycopg[binary]==3.2.13'
npm install --prefix .pilot/host --omit=dev --no-fund --no-audit --save-exact node-red@5.0.10 @flowfuse/node-red-dashboard@1.40.1
.pilot/host/env/bin/python scripts/local-staff-workspace.py
```

Wait for **Ready**. Stop the supervisor with Ctrl-C. Pass `--config path/to/workspace.json` to either launcher for a different deployment. Each launcher keeps separate state under the ignored `.pilot/` directory. Stop it before applying changed configuration. Configuration rollback means returning to the previous reviewed manifest and starting the same launcher against the same state. A database restore is a separate operation. No production rollout, central workforce directory, production Bifrost, PMS, POS, real guests or physical devices are involved.
