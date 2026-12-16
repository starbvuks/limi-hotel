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
