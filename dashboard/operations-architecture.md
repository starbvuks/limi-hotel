## Running here · two floors, two simulated rooms

```mermaid
flowchart TB
  subgraph UI["Local tester · one browser"]
    G["Guest<br/>check in, request, lamp"]
    R["Review<br/>front desk cases, staff handoff"]
    H["Staff<br/>service, floor and shift work cards"]
    A["Live workflows<br/>reviewer event projection"]
  end
  subgraph C["One Docker host · isolated hotel operations project"]
    N["Node-RED + FlowFuse<br/>loopback port by property<br/>synthetic role selected per request"]
    P["Hotel harness<br/>identity, model tool validation<br/>workflow rules and shift checks"]
    D[("Private PostgreSQL<br/>property state and event log")]
    M["Versioned config + wiki<br/>workspaces, tools, routing, property, devices"]
    subgraph F02["Floor 02"]
      W2["Room 201 worker<br/>room-scoped lease and readback"]
      V2[("201 simulator volume")]
    end
    subgraph F03["Floor 03"]
      W3["Room 301 worker<br/>room-scoped lease and readback"]
      V3[("301 simulator volume")]
    end
  end
  LLM["OpenAI tool calling<br/>guest request and available reviewer tools"]
  G & R & H & A <--> N
  N <-->|"typed requests and scoped views"| P
  P <-->|"native tool call proposal · no runtime grants"| LLM
  P <-->|"transactional state and ordered events"| D
  M -->|"bound context and routing rules"| P
  P <-->|"201 commands, results, observations"| W2
  P <-->|"301 commands, results, observations"| W3
  W2 <--> V2
  W3 <--> V3
```

The harness is the only writer of stay, case, work, and event state. The dashboard reads through HTTP every two seconds. The two room workers poll for durable leases. [Live workflows](/hotel/activity) shows the events recorded by this instance.

## Request lifecycle · from guest input to staff-confirmed completion

```mermaid
sequenceDiagram
  actor G as Guest
  participant R as Reviewer worker
  actor F as Front desk
  participant API as Hotel harness
  participant Model as OpenAI
  participant DB as PostgreSQL
  actor H as Staff
  G->>API: Free text, stay token and request key
  API->>DB: Commit case, pending review and event
  API-->>G: Received and case ID
  R->>DB: Lease review for an active stay
  R->>Model: Guest text, assigned-room scope and available tools
  Model-->>R: Dispatch service or refer to front desk
  R->>DB: Recheck lease, stay and configured service
  alt Authorized service
    R->>DB: Commit one work order and dispatch event
    H->>API: List work for active service, floor and shift grants
    API-->>H: Eligible work cards
    H->>API: Claim work
    API->>DB: Assign work and store claim event
  else Referral or unavailable model
    R->>DB: Commit front desk routing and reason
    F->>API: Reply and resolve, or choose a configured service
  end
  opt Shift change
    F->>API: Offer handoff to authorized evening worker
    H->>API: Accept as the named recipient
    API->>DB: Transfer owner while preserving deadline
  end
  opt Staff work was dispatched
    H->>API: Complete work
    API->>DB: Commit completion and case status
  end
  G->>API: case.status · authenticated cursor
  API-->>G: Only this stay's case and event view
```

A lamp command uses a separate `actions` record. The harness validates the room and capability, then queues it. The room worker leases the action, applies the desired state, reads it back, and returns observed state. `action.completed` records the confirmed result. A missing capability, expired lease, or unconfirmed result has a separate outcome. Housekeeping can continue while a room worker is offline.

## Larger hotel · reference placement

```mermaid
flowchart TB
  subgraph Apps["Native guest and staff apps"]
    V["App-local voice and chat<br/>typed requests"]
    S["Staff cards and queues"]
  end
  subgraph Shared["Shared services per property"]
    I["Bifrost · scoped grants and revocation"]
    H["Harness and workflow orchestration<br/>intake, review, dispatch"]
    Q[("Durable workflow state<br/>cases, work, actions and outbox")]
    L["Relay and staff watchers<br/>scoped status, SLAs and escalation"]
  end
  subgraph Edge["Failure zones per floor or property-defined segment"]
    G["Room execution workers<br/>room-scoped contracts"]
    A["Local Home Assistant<br/>automations and device state"]
    D["Devices and sensors<br/>stable room and entity IDs"]
  end
  subgraph Release["Shared delivery plane"]
    Git["Private Git + Projects<br/>policies, manifests, sanitized work links"]
    CI["Attested build and approved rollout"]
  end
  V & S --> H
  I --> H
  H <--> Q
  Q --> L
  L --> V & S
  H <--> G
  G <--> A
  A <--> D
  Git --> CI
  CI --> H & G
```

At 300 rooms, room IDs and grants define isolation. The number of deployable processes is chosen per failure zone and capacity requirement. The pilot’s one-worker-per-room arrangement is a rehearsal choice. The reference PMS, real Bifrost, native voice and hosted workflow integrations still require deployment and commissioning.

## Ownership and first-site coverage

Use the [role map](/hotel/roles) for who can act. Use [Live workflows](/hotel/activity) for what actually happened. This matrix covers boundaries the two-floor demo cannot prove on its own.

| Boundary | Owner and source of truth | Exercised in the demo | First-site evidence still needed |
|---|---|---|---|
| Property and tenancy | Property Operator configures stable property, floor, room and service IDs. The harness resolves scope from grants. PostgreSQL stores each property's operational state. | Two independent London property instances and separate staff queues. They share a physical demo counter through separate identities. | Decide site versus hosted placement, property data residency and a separately authorized multi-property staff view if required. Prove network, credential, backup and event-feed isolation across properties. |
| Stay and staff authority | The PMS or front desk owns the stay lifecycle. The staff directory and roster own employment, department and coverage. Bifrost issues and revokes scoped grants. | Synthetic check-in, checkout, and shift grants. A separate lab provides scoped grants and passkeys. | Commission the actual PMS and staff identity sources. Exercise room moves, duplicate or out-of-order check-in events, directory suspension, lost phones and checkout while work is in flight. |
| Tool decisions | Intake persists intent; an OpenAI reviewer sees the allowed service catalogue; the harness checks arguments, current grants and allowed effects before committing. | Typed dispatch/referral, journaled choice and staff confirmation. | Establish approved service policies, tool registrations, staff correction ownership, and what happens during provider outage, budget limits or manual operating mode. Staff or approved systems own high-risk effects and financial commitments. |
| Dispatch and physical work | The harness owns work order, due date and handoff state. Staff own physical completion; Front Desk owns exceptions. | A claim is scoped by property, service, floor and shift. Handoffs and overdue events are recorded. | Connect the real coverage schedule, shift supervisor identity, escalation contacts and notification routes. Agree on cancellation, reassignment, safety exceptions and recovery when no one is available. |
| Room devices and local automation | Home Assistant owns device state and local automation. The Device Gateway binds allowed capability IDs to commissioned entities. | The London worker leases and verifies the simulated lamp. A separate Home Assistant lab exercises fixture readback. | Inventory devices, bind entity IDs, commission safe operating ranges and stale/unavailable behavior, and verify segmentation and manual override through a floor or gateway outage. Occupancy is a sensor reading, never access authority. |
| Event delivery | PostgreSQL commits case, work, action and status events. Node-RED projects the journal using a cursor. Guest and staff views use their scoped interfaces. | Reconnect and replay in the operator console; guest status advances as staff act. | Decide authenticated native event transport, offline delivery, retry/backpressure, ordering and retention. Verify guest/staff isolation, duplicated delivery and recovery when a client misses updates. |
| Knowledge and policy | Approved property facts, room mappings, workflows and policy are Git-versioned. Guest and staff context is assembled under scope by the harness. | Approved Markdown served through the harness; routing and tooling use checked-in contracts. | Assign Knowledge Publisher ownership, decide private wiki/review workflow, schedule freshness reviews and version the source citations sent to clients. |
| Privacy, security and audit | Operational data belongs in protected stores. Platform Operator owns release controls; Audit Reader owns protected evidence access. | Loopback rehearsal with synthetic actors. Separate lab checks the protected audit chain. | Decide retention and access review, protect keys and backups, enable independent audit access, define incident response and verify restore/offboarding with site policy. |
| Native clients and voice | Guest and staff apps own session UX, voice context, and native action cards. WebRTC is for live media. | Browser walkthrough and synthetic staff cards. | Build native auth and card flows, app-local voice, media consent and accessible fallback. Exercise reconnect, offline and interrupted sessions on venue devices. |
| Release and failure recovery | Private GitHub, Actions and Projects provide approved configuration and delivery. Property runtime owns live work. Managed or site PostgreSQL and floor workers have independent recovery plans. | Release manifests, local startup, durable database and per-room simulator data. | Authorize private organization and runner. Drill signed promotion/rollback, failover, off-host restore, floor loss and service continuity with defined recovery objectives. Verify capacity before onboarding a whole property. |

### Placement rules that carry forward

- A room is an identity, capability binding and configuration revision. Share workers by capacity and failure zone if site reliability calls for it.
- A floor is a useful automation failure boundary. Device operations may be unavailable in that zone while guest requests and staff queues continue at the property level.
- A property owns stays, queues, policy and retention. The shared release plane distributes signed versions and sanitized reporting links.
- The pilot can be handed to the founder for configuration review. Real guest use requires commissioned identity, equipment, staffing, client and recovery paths.
