# LIMI Hotel production architecture

The unit of tenancy is a property. A room is an identity, an access scope, a release configuration and an ordered stream of device work. A floor or building zone is a placement and outage boundary. A guest stay is a short-lived authorization relationship. Staff custody belongs to a named person and may span rooms, departments or properties through separately issued grants. The hotel continues to use its approved human procedures during a dependency outage.

The London rehearsal is two independently configured Docker projects with PostgreSQL, separate PKI and an OpenAI reviewer per property. Multiple rooms share each desk. The shared kitchen dashboard reads both approved queues with separate grants. Its session registrar, guest UI and kitchen identities are fixtures for a trusted local presenter. Decisions below describe the production destination. [London rehearsal](london-demo.md)

## Data and authority flow

```mermaid
flowchart TB
  subgraph Global["Brand and shared release plane"]
    G["GitHub · deployment repo · room configuration repos · approved wiki"]
    R["Actions · migration validation · build attestations · property promotion"]
    G --> R
  end
  subgraph Access["Identity and user surfaces"]
    N["Native guest · local voice · passkey"]
    S["Native staff cards · individual operator identity"]
    P["PMS · occupancy and room assignment"]
    B["Bifrost capability issuer · expiry · revocation · audience"]
    N --> B
    S --> B
    P --> B
  end
  subgraph Cell["Repeatable property cell · dedicated identity and database"]
    I["Authenticated ingress"]
    H["Harness · authorize · accept · commit"]
    D[("PostgreSQL · case/work state · leases · journal · outbox")]
    W["Bounded review workers · scoped tools · expiring leases"]
    A["Front desk · shift owners · dispatch and exception authority"]
    F["Scoped live relay · replay / resumable cursor"]
    I --> H
    H <-->|"atomic guarded transitions"| D
    H <-->|"claim / propose"| W
    A <-->|"operator grants"| H
    D --> F
  end
  subgraph Edges["Isolated zone and external integration boundaries"]
    X["Egress gateway · approved OpenAI project"]
    HA["Zone gateway · scoped Home Assistant · verify state"]
    E["PMS / POS adapters · idempotency · reconcile"]
    J["Private GitHub Projects · sanitized projection"]
  end
  N --> I
  S --> I
  B --> H
  R -->|"signed configuration and image"| H
  W -->|"minimal request context"| X
  H <-->|"leased command / result"| HA
  H <-->|"typed action / receipt"| E
  D -->|"approved references only"| J
  F --> N
  F --> S
```

| Boundary | Engineering contract |
| --- | --- |
| Brand → property | Common software, templates and release approvals. Separate databases, workload identities, encryption keys, integration credentials and recovery controls. This limits blast radius for a compromise, outage or bad release. Cross-property work uses a purpose-specific projection and independent authorization to each property. |
| Property → zone → room | Property owns the stay and workflow. An isolated Home Assistant zone owns device state and local automation. Runtime placement follows physical failure domains, network coverage and the approved failover design. Each write carries a precise entity mapping and scope. A room repo records configuration history, while floor membership and rollout placement come from a versioned property manifest. |
| Guest and staff | Native guest authentication establishes an account. The PMS or authorized front desk binds that identity to a stay and room. Named staff membership, shift eligibility and delegated scope determine available work and actions. Staff cards distinguish claim, transfer, accept, escalate and complete. Room moves and checkout revoke prior room grants. |
| Authority ↔ agent | Intake acknowledges durable acceptance. A separate reviewer proposes from this case's eligible tools. The harness validates property, role, stay, policy version, lease and transition at commit. The executor performs only an authorized typed operation. The watcher escalates persisted deadlines. Wiki retrieval reads a published, scoped snapshot with version and provenance. |
| Cross-property kitchen | A person signs in once to the client and acquires independently revocable grants for each property. Each card carries the immutable property and work IDs. Claim and complete go to the owning property. Availability and last-update indicators are per queue. Production attribution follows the human actor through every action. |
| Git boundary | GitHub hosts the shared deployment workflow and private room repos materialized from a pinned template. Protected releases include the property, room, wiki and tool manifests and image digests. One property board filters room, floor, service, priority, status and linked staff work. The journal projector publishes approved references and coarse states. Guests, raw request text, tokens and authority stay in the runtime. |

## Concurrency and communication

1. **Use a transaction for acceptance.** The property receives a typed request scoped to a stay. An idempotency key is unique for its issuing stay and operation. Commit the command, new state and durable event together before confirming receipt. Record what accepted, queued and successfully completed each mean on the client.
2. **Separate concurrency from authority.** Independent stays, properties and queues can progress concurrently. A review worker holds an expiring lease for one case, runs the provider call outside a database transaction, and submits a proposal. Per-property queues have a concurrency cap, provider quota, admission limits and deadline budget. Fair scheduling and reserved human escalation capacity keep a busy property from starving another.
3. **Use fencing at the boundary that can cause the effect.** A late result can change state only if its lease, object version, policy version and authorization remain current. Use a stable external operation key through retries. If a provider accepted a write and its response was lost, reconcile the external record before retrying. The system distinguishes a durable intent, received acknowledgment and verified external effect. Current pilot leases and policy digest guard dispatch. Site-specific external fencing and reconciliation still need commissioning.
4. **Make replay independent from live delivery.** A client starts with an authorized snapshot and a scoped cursor, then subscribes to changes and deduplicates deliveries. On reconnect, validate the new scope first and resume from the durable cursor, or resnapshot if it expired. The cursor carries a stream and restore epoch. Keep journal cursors in commit order. A broker wakeup can carry an empty hint, with the journal as the replay source. Mobile push can wake the app with an opaque update hint. WebRTC is for live media. Native assistant voice runs on the client and submits the same typed request as chat. [PostgreSQL NOTIFY](https://www.postgresql.org/docs/current/sql-notify.html) · [HTML Server-Sent Events](https://html.spec.whatwg.org/multipage/server-sent-events.html)
5. **Keep failure and ordering local.** Release the pilot's property-wide SQL lock only after moving to an explicit committed journal sequence with bounded transaction scope. Row-locked queues can use `SKIP LOCKED` for claims. Preserve ordering where it matters, such as a single room's device commands and one work item's custody changes. Give each relay subscription a bounded queue and disconnect clients that need to resnapshot. [PostgreSQL SELECT](https://www.postgresql.org/docs/current/sql-select.html)

At a 300-room property, size the property replicas and workers from active requests, connections and deadlines. Size Home Assistant gateways from network and physical failure domains. A room continues to have its own configuration history and logical device stream. Capacity, failover and latency are commissioning measurements. [300-room deployment reference](property-scale-design.md)

## Security and resilience

| Threat or failure | Control | Evidence for release |
| --- | --- | --- |
| A gateway, worker or integration tries to cross tenants | Property-bound stores and distinct credentials. Authenticate workload identity and audience at every hop. Authorize the property and resource against the authenticated grant and bound record. Deny east-west traffic by default. Privileged operators have separately approved access. | A wrong property configuration fails startup. A grant or signed workload from a different property cannot read or modify a same-numbered room, claim work, subscribe, restore or publish a projection. |
| Unsafe or manipulated model proposals | Guest text is untrusted input. The reviewer can propose an enumerated service or refer. Typed inputs, workflow rules and tool scopes enforce authority outside inference. No direct network from a model worker to devices, GitHub, POS or data services. A changed policy or expired lease rejects the dispatch. | Review trace shows offered tools, chosen operation, rule/version and committed outcome. Staff corrections are a reason-coded product event. Reviewers can inspect evidence without needing hidden model reasoning. |
| Credentials, endpoints or network connections are compromised | Short-lived workload certificates and capability grants scoped by subject, issuer, audience and property. Independently rotate issuance, egress and database identities. Segment guest, staff, IoT, control and data traffic. Allowlist vendor egress at a gateway with peer verification and bounded resource use. Record denials with sanitized metadata. | Confirm unauthorized routes and expired/revoked identities fail closed, valid sessions recover after rotation, and the guest surface stays available during a model or GitHub outage. [NIST Zero Trust Architecture](https://doi.org/10.6028/NIST.SP.800-207) · [SPIFFE workload identity](https://spiffe.io/docs/latest/spiffe-about/overview/) |
| Adapter returns stale or ambiguous results | Validate sensor freshness and authority on use. Use read-back for device actions and receipts for other side effects. Escalate unknown outcomes and preserve manual fallback. Life safety uses the property's independent channels. A sensor observation never grants entry. | Confirm behavior for unreachable devices, clock skew, revocation between claim and execution, loss after external commit, and expired decision context. |
| Host, database or issuer is lost | Separate failure domains for stateless runtime and database replicas. Use encrypted backups and WAL archives, failover fencing, a restore epoch and recovery reconciliation. Keep independent manual front desk and safety channels. The controller chooses recovery and availability objectives with the property. | Demonstrate restore into isolation, prove point-in-time and transaction consistency, revoke cached authority, reconcile pending actions, and record measured recovery time and data loss. [PostgreSQL point-in-time recovery](https://www.postgresql.org/docs/current/continuous-archiving.html) |
| Bad release or compromised supply chain | Pin source dependencies and Actions. Build attestations and SBOMs, separate migration and runtime roles, signed config, independent promotion approvals and property rollout waves. Use additive migrations with an overlap window, then remove old fields in a later release. Roll back to the last known-good compatible bundle. | The artifact and configuration digests match the approved release. Unapproved code cannot deploy. A rollback retains active stays and work. [NIST Secure Software Development Framework](https://csrc.nist.gov/Pubs/sp/800/218/Final) |
| Human unavailable or overloaded | Deadline and coverage checks, queue ownership, capacity caps, accepted handoffs and escalation to named alternates. Track manual completion against the same durable case. | Confirm front desk takes over a stalled review, an incoming staff member accepts custody, and a venue supervisor can pause a route while keeping the rest of the property active. |

## Privacy, compliance and hotel policy

A property-specific data inventory records the business purpose, responsible controller, processing authority, recipients, location, retention and deletion procedure for each data class. The property and LIMI confirm their roles, vendor terms and applicable law before enabling live processing. The London venue reviews UK GDPR and PECR where applicable. Separate approvals cover staff monitoring, guest voice, incidents, accessibility, payments, keys and any health or dietary information. The operating model identifies the department owners who own the actual rules. [ICO design and default guidance](https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/accountability-and-governance/guide-to-accountability-and-governance/data-protection-by-design-and-by-default/) · [ICO DPIA guidance](https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/accountability-and-governance/data-protection-impact-assessments-dpias/) · [Hotel operating model](hotel-operating-model.md)

| Class | Storage, exposure and lifecycle |
| --- | --- |
| Guest identity and room assignment | Keep identity with the identity provider and authoritative stay with the PMS. Workflows refer to opaque property, stay and person identifiers. Biometrics used for passkeys stay with the authenticator. Restrict linked data to the approved guest/staff surfaces. |
| Request text, voice and sensitive notes | Default voice capture to the app-local processing path. Strip data unnecessary for the work, keep sensitive material in approved staff paths and block unapproved transfer. Send a minimized request and approved service metadata through the OpenAI project only under an authorized processor, region and retention configuration. The pilot sends synthetic request text and sets `store: false`. API abuse-monitoring retention is governed separately. [OpenAI API data controls](https://developers.openai.com/api/docs/guides/your-data) |
| Operations and telemetry | Keep purpose-limited task state and scope metadata in the property. Use pseudonymous identifiers, timings and outcome codes in audit and product telemetry. Restrict security investigations. Keep logs outside guest search, general analytics and open-source handoff. |
| Git, wiki and cache | Git stores approved configuration and public or staff-authored knowledge. Export sanitized issue references only to an authorized board. Version the source and publication date of wiki entries and key cache access by property, audience and version. |
| Backup, deletion and incident response | Define retention and deletion for live data, exports, caches, telemetries, vendors and backups. Keep a controlled legal hold and a restore-time deletion reconciliation procedure. Incident owners decide containment, evidence retention, notification thresholds and clocks with the property. [ICO personal data breaches](https://ico.org.uk/for-organisations/report-a-breach/personal-data-breach/personal-data-breaches-a-guide/) |

## Code conventions and open-source adoption

- **Write the domain transition first.** Keep authorization, state machine and durable effect intent together. Keep adapters separate behind typed contracts for PMS, HA, Bifrost, OpenAI and POS. Make the safe path the default in how commands are constructed. Represent verified results, rejection and uncertainty as distinct types. Typed state machines make illegal transitions hard to express. Consider Rust typestate at a high-risk edge only if it earns its operational cost. [Rust Embedded Book on typestate](https://doc.rust-lang.org/embedded-book/static-guarantees/typestate-programming.html)
- **Specify the invariants for concurrency.** Good candidates for formal specification are single staff custody, tenant separation, lease fencing, effect reconciliation and revocation. TLA+ is a candidate for reviewing those state transitions. A model check would prove properties of a bounded specification. Code, deployment and device integration need their own evidence. [TLA+](https://github.com/tlaplus/tlaplus)
- **Choose one durable engine if the domain outgrows transactions and leased jobs.** Prototype DBOS against the Python/PostgreSQL boundary if workflow versioning, repeatable failures and persisted timers justify a new component. Compare Temporal when independent worker fleets need explicit workflow histories and a supported engine operations team. Consider Hatchet if its queue lifecycle and deployment needs fit better. Preserve compatibility of external effects, workflows and migration states before a switch. [DBOS](https://github.com/dbos-inc/dbos-transact-py) · [Temporal Python versioning](https://docs.temporal.io/develop/python/workflows/versioning) · [Hatchet](https://github.com/hatchet-dev/hatchet)
- **Pick policy infrastructure after fixing the authority model.** Cedar is a candidate for typed principal, action, resource and context checks. OpenFGA is a candidate when site-specific group and relationship grants dominate. Keep deadline, custody and device checks at the transactional authorization boundary. Add workload issuance through a commissioned SPIFFE/SPIRE domain when hosts require automated certificate rotation. [Cedar schema validation](https://docs.cedarpolicy.com/policies/validation.html) · [OpenFGA](https://openfga.dev/) · [SPIRE configuration](https://spiffe.io/docs/latest/deploying/configuring/)
- **Add one live transport when needed.** A scoped SSE relay from PostgreSQL is the first integration for the native clients. Centrifugo is a candidate for containerized fan-out and subscription recovery once a property needs horizontal relay capacity. A broker such as NATS JetStream is a candidate for backend delivery across node boundaries. Keep application state and recovery ownership in PostgreSQL in all three cases. [Centrifugo channels](https://centrifugal.dev/docs/server/channel_permissions) · [NATS JetStream](https://docs.nats.io/nats-concepts/jetstream)
- **Observe behavior in the product.** Use OpenTelemetry to report the first tool offered/selected, argument validation, verified effects, denied scope and staff corrections. Correlate with policy version, event cursor and operation ID. Model training, if separately approved, uses approved tool contracts and data provenance. [OpenTelemetry Collector](https://opentelemetry.io/docs/collector/)

## Release sequence

| Stage | Deliverable | Gate |
| --- | --- | --- |
| Local rehearsal | Independent property stores, scoped demo desk, automated reviewer, shared kitchen, isolated device simulation. | Synthetic multi-room requests finish with guest isolation, proper staff attribution at the demo-account level and visible failure states. |
| First site foundation | Named staff identity, PMS-backed stay grants with multiple registered guests, property-scoped keys and migrated schema, minimal provider egress, backup and restore runbook, owned retention policy and property-approved procedures. | Property IT and operating owners approve each integration, its recovery objective, data exposure and manual path. |
| Controlled launch | One commissioned property, one service, scoped realtime and one proven device capability. Separate environment promotion, recovery and on-call roles. | Observe an actual shift handoff and the same service during a dependency outage. Confirm manual reconciliation against the source system before enabling a write retry. |
| Multi-property rollout | Automated signed configuration release, private room repos/board projection, tested site isolation, capacity planning, selective delegation across properties. | Repeat installation, restore and rollback for a second property. Verify same room numbers and device names stay isolated, including when one site is unavailable. |

The local system uses polling for the current UI, a centralized write-order lock per property, a simulated capability issuer and demo identities. Ledger-backed recovery, live revocation across native sessions, production ingress and actual site integrations remain work. The design has concrete guarantees to prove and residual risks for the operator to accept. [Security commissioning](security-commissioning.md) · [Verified release](verified-release.md)
