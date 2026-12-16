# LIMI Hotel property scale design

[300-room production reference architecture](property-reference-architecture.html)

## Design baseline

Use this baseline when adding a service, a device type, a hotel or an integration. The 300-room reference is an example placement. This section defines the rules that carry across deployments.

| Fixed decision | Property-specific configuration |
| --- | --- |
| **Property is the unit of operational authority.** Scope storage, events, caches, tools and audit by property. Room is the unit of device identity and authorization. A typed request always resolves to a property and, where applicable, a room or queue. | Room and floor IDs, property timezone, residency and retention rules, cross-property operator grants. |
| **Run shared capacity with narrow authority.** A room has a versioned manifest and a separately authorized execution identity. A zonal pool can serve many rooms. Each lease and gateway write must carry authority for the specific room and capability. Give a workload dedicated placement when hardware, security or the site's outage budget requires it. | Device-zone boundaries and hosts, worker and gateway placement, replica counts and dedicated runtimes. Staffing coverage can span different zones from the device layout. |
| **Use durable workflows.** Intake records a case. Separate review authorizes and dispatches staff work. Staff state changes enforce individual role, shift and coverage. Device commands pass through authorization, lease, execution and observed-state verification. Each channel uses the same contracts. | Service catalog, review rules, shift roster, escalation timing and equipment capability mappings. |
| **Keep authority with the owner of each record.** Bifrost issues and revokes capabilities. Home Assistant owns device state and local automation. The transactional store owns operational state and emits events. The wiki owns approved facts. Git defines desired configuration and release history. GitHub Projects receives a scoped projection. | Identity and PMS adapters, device bindings, knowledge sources, field projection rules, event retention, backup and restore targets. |
| **Keep models inside the harness.** Versioned policy and typed tools define customer behavior. The harness assembles context, dispatches clear routes, verifies tool candidates and enforces authorization. Model training uses actual tool contracts. App-local voice submits the same typed intents, and WebRTC carries live media. | Enabled tool manifests, supported languages, local source integrations and human fallback policy within the shared contracts. |
| **Design for recovery at both layers.** Replicas and worker replacements recover from durable state. Gateway fencing rejects execution by stale lease holders. Reconcile uncertain commands before retry. Report stale readings and preserve physical controls and local automation during upstream outages. | Allowable zone outage, availability and restore objectives, peak event and device demand, and measured queue latency. |

For any proposed change, record its authoritative state, the actor and capability that authorize it, its event or verified outcome, and the behavior during retry or outage. Add a versioned contract when a new kind of operation needs one. Use site configuration for variations the contract already supports.

[Engineering diagrams and agent responsibilities](maps/README.md) · [Runnable pilot architecture](architecture.md) · [Pilot verification](verification.md)

## The design in one example

A room is a long-lived identity with its own capability map, policy and history. A stay gives one guest or party temporary access to that room. A staff member has an independent identity and authorized service coverage. Workers are replaceable processes. This separation lets Room 201 retain its configuration and pending work when a process restarts, lets the next guest join Room 201 with a fresh scope, and lets one housekeeper cover multiple rooms through a single queue.

The pilot demonstrates one property, floor 02, rooms 201 and 202, one stay at a time in the browser UI and one housekeeping queue. The design below extends that pattern. Production tenant isolation, fleet deployment, device fencing and failover across hosts are design requirements that the current pilot has yet to implement and verify.

### How this maps to the running demo

| Local component | Where it runs | What it owns |
| --- | --- | --- |
| Node-RED and FlowFuse dashboard | `dashboard` on loopback port 18778 | Three views of the same pilot, with a test guest session. Each view calls the harness using its role. |
| Harness API and state | `harness` on loopback port 18777, with a private PostgreSQL database and persistent volume | Authentication, case transitions, work orders, an action queue, observations and the event cursor |
| Room workers | `room-201` and `room-202` on the private Compose network | Individual room grants, pinned room manifests and simulator state. Workers use leased tool calls. |
| Home Assistant | Optional isolated `ha` profile on loopback port 18123 | Validated simulated entities. The verified end-to-end dashboard used the simulator. |

The dashboard polls and displays results. A room worker can be replaced independently. The API and state store continue to own the authoritative request timeline.

## Scope and ownership

| Boundary | Identity and state | Enforcement |
| --- | --- | --- |
| Organization or operator | Recognized organization ID and entitlement to manage specific properties | Assign property administrators and fleet operators explicitly. Chain reporting reads an approved aggregate view. Franchise identity follows operational ownership and residency needs. |
| Property | Stable property ID, timezone, policy, queues, live state, event stream and knowledge | Resolve the property from an authorized entry point and grant. Include the property in storage partitions, authorization, cache keys, audit events and projection checkpoints. Enforce the boundary even when two hotels use identical room numbers. |
| Floor, wing or building | Placement and staffing zone | Defines where devices and workloads are hosted and which staff may cover a job. A zone by itself grants no access. |
| Room | Stable room ID mapped to property, zone and device capabilities | The room worker identity is valid for one room. The adapter looks up the entity from the approved manifest. Request payloads cannot name an arbitrary device or Home Assistant service. |
| Stay | Active stay ID, room assignment, time window, session and its revocation state | Join exchanges a one-use invite for a bounded session. Room moves or extensions update the authorization records. A room move revokes the old room scope before issuing the new one. Checkout revokes the stay and stops pending device writes. |
| Staff | Individual identity, role, shift, coverage and current work claims | Derive queue visibility and permitted transitions from assignment and availability. Multi-property coverage is an explicit grant. Recheck grant and assignment at claim and completion. |

Use stable, opaque IDs at contracts. Expose human-readable room labels in the UI and approved projections. A room label such as `201` is only meaningful within a property. Retain the independent `case_id`, `work_id` and `action_id` and link them when an outcome spans more than one workflow. Store guest identity and guest contact details under the property's applicable privacy and retention rules. Scope per-stay data independently of room configuration so the next occupant receives a clean workspace.

## What varies from hotel to hotel

| Configuration or adapter | Site supplies | Platform enforces |
| --- | --- | --- |
| Property and deployment profile | Timezone and languages, buildings and floors, room types, residency and retention requirements, venue network and hardware, backup and failover objectives | Versioned schema, validation, property isolation and promotion rules |
| Services and staffing | Service catalog, hours, available departments, due times and escalation hierarchy, staff shifts and coverage, room-entry and Do Not Disturb policy | Shared workflow transitions, append-only operational events, permitted actions and deadlines. Tenant-specific rules stay within the policy schema. |
| Room bindings | Stable area and entity IDs, supported capability set, write permissions, units, sensor freshness and verification method | Same typed action interface across sites. Validate capability presence, scope, arguments and read-back. Unavailable or legacy equipment appears as missing or offline. |
| Check-in and PMS | Check-in authority, optional PMS integration, mapping from site reservation or room identifiers | Validate provenance and normalize into stay events. Deduplicate by provider event ID, handle out-of-order events and reconcile authoritative state. Operator-issued invites support properties without a PMS integration. |
| Guest and staff surfaces | Supported languages and accessibility needs, approved live-media channels, device enrollment | Shared app contracts and queue state. Native assistant voice produces a typed action on the client. Media signaling and TURN, if needed, require a scoped separate session. |
| Knowledge | Verified facts such as breakfast hours, equipment instructions and property exceptions, with owner and effective date | Cache within property and scope, preserve provenance and freshness, and retrieve deeper facts only as allowed. Operational status comes from the state API and device readings. |

For a new light vendor, the integration work is to bind `light.set(bool)` to an approved action and a reliable read-back in the site adapter. The guest app and the workflow still issue `light.set`. If a hotel wants a new service, start by asking whether its policy fits a supported workflow template. A genuinely new workflow or physical capability requires a reviewable contract and an integration that can verify outcomes. General applicability comes from reuse at these boundaries.

For example, an independent property with manual check-in and supported connected lighting can use operator-issued invites and one housekeeping queue. A tower can use a PMS adapter, bind one floor to a lighting gateway and offer staff-only service on a legacy floor. A resort can route towels by building and after-hours coverage while using the same claim, completion and escalation transitions. Each property declares the capabilities it can fulfill so the guest experience remains truthful at sites with partial equipment coverage.

## Deployment profiles and scaling limits

| Site shape | Placement | Capacity decision |
| --- | --- | --- |
| Independent hotel | One property coordination runtime and one appliance or virtual machine hosting room workers and Home Assistant where supported | Establish local backup and recovery and measure queue age, device polling and runner headroom. The Compose pilot is the starting deployment shape. |
| Tower or multi-building resort | One property coordination boundary. Isolate worker pools and Home Assistant gateways by floor, building, vendor or other failure zone | Scale device execution by its zones. Scale API and event consumers separately. Partition housekeeping by coverage while retaining property-wide supervisor visibility. |
| Group of hotels | Repeat the property deployment. Use private shared releases, enrollment, and explicit cross-property operations access | Roll out by property cohort and region. Keep each property's authorization, database or logical partition, event replay, and device routes scoped. Central reporting consumes only permitted aggregates. |

A room has a schedulable, separately authorized execution identity. A zonal worker pool can serve multiple rooms under individual room grants. Room, worker, gateway and host counts are independent. For example, 10 floors of 30 rooms could use five two-floor device zones, each with 60 room manifests. Place the gateways and compute so a shared failure affects only the agreed outage scope. Guest and staff sessions and optional agent workloads scale with active use. Size the property around peak stays and concurrent calls, command rate, sensor reporting cadence, active clients, and acceptable queue and device latency. Estimate staff coverage from departures, stayovers and other service minutes per time window, including travel, rework, peak demand and reserve coverage. Use actual local workload before choosing a worker-to-room or cleaner-to-room ratio.

The pilot runs PostgreSQL on the property host with a dedicated data volume. The proposed high-availability path is a property-scoped transactional database with standby or managed recovery, stateless API replicas, versioned state transitions and a durable outbox or journal consumed by independent relay and projection workers. Add that profile when availability requirements, sustained write concurrency or measured headroom justify it. Keep event retention long enough for the expected reconnect window. If the cursor predates retention, re-fetch a scoped snapshot and resume from its sequence.

Place Home Assistant and local device automation inside the property network. Room workers should dial the property control plane over a private authenticated path or be reachable only through a controlled gateway. Native clients reach the authorized property endpoint. The shared fleet services distribute releases and identity policy. Routine ordered work history and raw device telemetry stay within the property's approved data boundary. Preserve local equipment behavior and physical controls during upstream outages.

## Runtime contracts and failure behavior

| Contract | Pilot behavior | Production requirement |
| --- | --- | --- |
| Request idempotency | A towel or lamp retry with the same stay and key returns the same object for the same payload. Reusing the key with conflicting payload returns a conflict. Approval creates a single linked work order. | Namespace keys by property and the responsible actor or stay, and retain them long enough for channel retries. Preserve identity through relay and PMS retries. |
| Staff ownership | Each work order has one assignee. The reviewer approves separately. An overdue unclaimed order emits an escalation event. | Re-evaluate service eligibility, queue assignment and coverage at state change. Use explicit reassignment or supervisor resolution for a claimed job that stalls. Write separate SLA milestones and show late work with its last confirmed status. |
| Device execution | One 20-second room action lease in the pilot. If the worker is lost, the durable command can be leased again. A successful update requires matching observed state. | Enforce current authority at the gateway using a fencing token, generation or equivalent. Reconcile existing device state before replaying an uncertain operation. Allow repeated execution only for operations whose semantics support it. |
| Missing or stale inputs | Temperature and door are read-only. Pilot workers report every 10 seconds and observations older than 120 seconds are stale. Missing lamp capability creates an unassigned status. | Use device observation time and an expected heartbeat for the bound sensor. Treat failure, stale state and unchanged live state distinctly. Enter rooms only through stay or staff policy, regardless of occupancy. |
| Revocation | Checkout invalidates the session and cancels unfinished queued actions. A command already sent to an external device may finish. | Revalidate revocation at command dispatch and at the device boundary. Ensure an old room grant cannot write after checkout, a room move or failover, subject to the physical device's execution semantics. |
| Event delivery | A durable sequence supports replay. The pilot API can wait up to 10 seconds for changes. The operations journal keeps one four-second read open and resumes from its saved sequence. Role views refresh separately. | Use an authenticated relay with cursor replay and per-event authorization. Push to connected clients and active runtimes, and let reconnecting clients rehydrate from a snapshot if needed. Consumers tolerate duplicate delivery. Treat 10 seconds as a candidate visible acknowledgment target, with resolution SLA set per service. |
| Audit and privacy | The pilot records operational transitions and corrections. Agents use state transitions and have no delete operation. | Protect journal access and define retention, correction and required deletion through separate governed data controls. Keep the Projects bridge restricted to explicitly approved fields. |

Operational fallbacks preserve a truthful guest view. A worker outage leaves the command pending until a replacement verifies it. An unavailable device returns an unavailable or unconfirmed outcome. A property WAN outage can leave on-site automation available while off-site clients display their last confirmed state with its age. A failed Projects mirror must resume from its checkpoint without duplicating tasks or delaying hotel work. Restoring a property after database loss requires a tested consistent backup or replica and reconciliation with the device state and delivery journal.

## Release and model decisions

1. **Version reusable releases and site bindings independently.** The shared deployment repo carries harness, tool contracts, workflow definitions and runner configuration. The room template produces a small repo per room for its safe policy and bindings. Share the same runtime version across rooms. The deployment manifest pins compatible property policy, room configuration, adapter and tool-contract versions.
2. **Promote through a property-scoped runner.** Validate tool schemas, manifests and compatibility in CI. Use protected tags and explicit promotion. Deploy one cohort at a time, check health, active lease recovery and authorized verification, then expand. Roll back to a known compatible release. Protect database and Home Assistant configuration before migrations. Use a consistent backup and a rehearsed restore for incompatible changes.
3. **Use a deliberate source of truth for each kind of information.** Home Assistant owns local device state and automation. The operational database owns cases, claims and their history. The wiki owns approved facts. Git owns deployment history and policy. The private Projects board mirrors approved case fields using stable opaque IDs and a durable sequence checkpoint. If a board action later needs to drive work, model it as a separately authorized API command.
4. **Keep tool choice inside the harness boundary.** Assemble the current workflow stage, actor, stay, room, relevant knowledge, freshness and allowed tool schemas. Route unambiguous operations deterministically. The trained model can choose among the allowed tools for ambiguous input. The validator enforces schema and scope before execution. Missing capabilities remain visibly unassigned or route to an approved human fallback. Per-property rules live in versioned policy and contracts.
5. **Use product telemetry to improve the right layer.** Capture first attempted tool, schema validity, authorization outcome, verified completion and staff corrections with operation, model release, policy and tool-contract version. A missing entity mapping points to an adapter problem. Wrong tool choice points to routing or training. Approved and privacy-filtered examples can inform future model training. The local pilot uses a deterministic router.

## Expansion gates

1. **Prove one real site binding.** Select the property and installation node, agree on check-in authority and staff coverage, and bind one authorized room to the actual equipment. Demonstrate known-good read-back, missing capability, stale sensors, revoked access and safe fallback.
2. **Prove operation through a failure.** Exercise room-worker replacement and an adapter outage. Agree on backup and restore objectives. Before multi-node writes, demonstrate that a stale writer is fenced and a replacement reconciles uncertain commands.
3. **Prove a second property as a separate boundary.** Reuse the release with different room IDs, staffing policy and one different integration. Demonstrate that same-numbered rooms, credentials, event replay, projections and cache entries stay property-scoped. Confirm site-specific policy can be configured without a fork.

The first expansion deliverable is a repeatable property enrollment and commissioning procedure that covers these gates. The local pilot is the starting reference, with its actual verified scope recorded separately. [Verification record](verification.md)
