# LIMI Hotel architecture

[Visual map of the guest, housekeeping and room-control flows](system-map.html)

[Technical diagrams for placement, request paths and recovery](technical-architecture.html) · [Property scaling design and commissioning gates](property-scale-design.md)

## Data and control

```mermaid
flowchart LR
    App["Native guest and staff apps"] -->|"Typed requests and cursor reads"| H["LIMI harness"]
    B["Bifrost scopes and revocations"] --> H
    H --> W["Room intake / independent reviewer / staff work"]
    W --> DB[("Cases, claims, room actions, append-only event journal")]
    DB -->|"Cursor relay"| App
    DB -. "Private GitHub projection contract" .-> Board["Property Projects board with room filters"]
    Git["Shared deployment repo and a versioned repo per room"] -->|"Reviewed releases"| H
    H -->|"Leased command and room-scoped authorization"| R201["Room 201 worker"]
    H -->|"Leased command and room-scoped authorization"| R202["Room 202 worker"]
    R201 --> HA["LIMI Home Assistant or simulated device adapter"]
    R202 --> HA
```

| Component | Cardinality and placement | Source of truth and recovery |
| --- | --- | --- |
| Shared harness and work relay | One pilot container on the property node, reachable by room workers and the local clients | SQLite volume holds stays, cases, tasks, leases and ordered events. Replace the harness with the same volume for local recovery. |
| Room run environment | One worker per room, both on floor 02 for the pilot | Stable room ID and entity manifest. Workers authenticate with distinct grants. Leases expire so a replacement can take over. |
| Home Assistant | Optional one isolated floor instance in the pilot | Home Assistant owns entity state, availability and local device automation. The pilot also has per-room simulator volumes. |
| Guest and staff | One guest stay and one staff identity in the pilot. Scoped app sessions share the control plane. | A one-use invite is bound to a stay. Checkout revokes it or the exchanged session. Staff claims persist independently. |
| GitHub | Shared `limi-hotel`, room template, two private room repos and one private Projects board | Git is the configuration and release history. The board consumes sanitized case/work events. The bridge to GitHub still needs an installation and project IDs. |

The pilot cursor endpoint returns persisted events after the last acknowledged sequence, capped at 100 per call. Guests see only their own stay's events. Reviewer and operator scopes can read property case history. Staff refresh the filtered work card view. A native client can hold the cursor request for up to ten seconds to receive updates as they are committed. A production relay can use SSE with the same authenticated cursor for recovery. Leave guest profiles, credentials and raw sensor history in protected storage. Case and work references in GitHub use opaque IDs and an allowlisted subset of operational fields.

## Room and entity matrix

Everything in the table is simulated. Each area ID comes from the room manifest. Home Assistant areas are assigned during onboarding.

| Floor | Room | Area | Writable entity | Read-only entities |
| --- | --- | --- | --- | --- |
| 02 | 201 | `pilot_room_201` | `light.pilot_201_lamp` | `sensor.pilot_201_temperature` (°C), `binary_sensor.pilot_201_door` (open / closed) |
| 02 | 202 | `pilot_room_202` | `light.pilot_202_lamp` | `sensor.pilot_202_temperature` (°C), `binary_sensor.pilot_202_door` (open / closed) |

Room workers refresh sensor observations every ten seconds. Values older than two minutes are marked stale and omitted from active reads. Unavailable observations are reported as offline. These are observations, with room ID, unit and timestamps. They can inform a workflow. Entry permission is a separate staff policy decision based on the stay and service rules. For real bindings, confirm stable area and device registry IDs, entity domain, units, sensor heartbeat, command result and local fallback. Remap in the room repo and promote a verified room release.

## Workflow and model boundary

1. Native guest chat and app-local voice resolve to the same typed request. Join exchanges the QR payload for a scoped session with a time limit. WebRTC is for live media, such as connecting the guest to staff.
2. Room intake records a towel case once per stay and request key. The separate reviewer authorizes and creates one linked work order. A room's housekeeping queue provides a staff card. A claim is atomic and completion requires the claimant. An overdue unclaimed order returns to the reviewer queue with an escalation event. Missing room capabilities create an unassigned action status.
3. The harness assembles current room, scoped facts, tools, workflow state and wiki. The pilot selects between typed actions deterministically. Production model training uses the actual tool contracts and behavior examples. The model sees only capabilities allowed for the current step and arguments are checked again by the harness. Customer behavior lives in checked-in contracts and policies.
4. A room command enters a durable lease queue. Its worker uses the manifest, performs an idempotent set operation and verifies the resulting state. Tool results expire or return unconfirmed if a worker cannot verify them. The action and staff case are tracked independently.
5. The guest sees ordered progress and can reconnect using a cursor. Staff can claim or complete a task from cards or voice by making the same authorized transition. The control API exposes no delete path for agents.

The simulator records capability choice, validated arguments, verified completion, denied access and staff correction events. Context and tool contract versions travel with these events. A deployed model should also attach a release identifier and compare the first choice and arguments against reviewed staff outcomes. There is no live inference or model training in this pilot.

## Failure behavior

The verified recovery path is container replacement on a single host. Host failure requires a verified consistent backup and restore for the database and Home Assistant configuration or a replicated state service. A physical rollout needs failover fencing at the room gateway before a standby node can write. This pilot limits writes to the single reversible light capability. A Home Assistant command already in progress at checkout can finish externally. Checkout revokes later API calls and cancels pending actions, and real device use requires a gateway that enforces device-side revocation and fencing.

The Bifrost simulator backs guest tokens with stored hashed grants and operator checkout. Long-lived synthetic staff and worker grants are generated in a private local directory. Replace that identity boundary with the real issuer's audience, expiry, key rotation and revocation checks before connecting a real property. Scope real staff to shifts and assignment records. The pilot staff grant covers the one floor and one queue. Release promotion uses an isolated runner with a protected environment. The runner builds from a protected release tag and retains a previously successful deployment on the same state volume.

## Implementation reference

Home Assistant configuration and service calls follow the [template integration](https://www.home-assistant.io/integrations/template/) and [REST API](https://contributors.home-assistant.io/core/internals/rest-api/). GitHub setup uses the [Projects CLI](https://cli.github.com/manual/gh_project_create) and [dedicated self-hosted runner model](https://docs.github.com/en/actions/how-tos/manage-runners/self-hosted-runners/add-runners).
