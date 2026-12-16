# Hotel workspace and role contract v1

The four workspaces are **Guest/Stay**, **Room/Devices**, **Staff**, and **Property Operations**. A workspace defines the context and capability boundary. An actor is a guest, employee or service identity. A role defines what that actor can do. A department, shift, language and room assignment are attributes of a role grant. Deployments reuse the same role list and change their scopes through versioned property configuration. New privileges or roles require a reviewed revision to the registry. Use the same IDs across manifests, staff assignment and release review.

| Role | Owner and scope | Responsibility and permitted actions | Implementation |
| --- | --- | --- | --- |
| Guest | One active stay and its assigned room | Submit and track cases, read approved property and room facts, request allowed room capabilities | Scoped stay grant and typed intake. Native conversational UI is a separate integration. |
| Intake | Property, one authenticated session per request | Resolve the active stay, deduplicate submissions and write a case. Hand committed cases to review. | Deterministic harness workflow. |
| Reviewer Agent | Property, one pending case and its allowed services | Call exactly one of `dispatch_request(service)` or `refer_to_front_desk(reason)`. The harness resolves queue, role and scope. | OpenAI tool calling. The model receives text and the available service descriptions. |
| Front Desk | Property desk | Clarify or resolve referrals, approve service, hand off work, escalate exceptions and record corrections | Human actor with scoped queue tools. |
| Service Staff | Property, active shift, department/service and floor assignments | View eligible cards, claim, accept a handoff, and complete work after doing it | Human actor. Housekeeping, Kitchen and Engineering fit here with their own service grants. |
| Shift Supervisor | Property and assigned service teams | Manage coverage, resolve assignment exceptions and oversee overdue work | Deployment role. The pilot exposes handoff and escalation through Front Desk and rehearsal shift switching through Property Operator. |
| Room Executor | Property and one room | Lease authorized capabilities, execute via gateway, verify readback and record the result | Deterministic worker with independent grant. Room hardware remains under Home Assistant. |
| Device Gateway | Property and automation zone | Resolve typed capability to commissioned entities, enforce device scope, and publish safe observations | Device adapter or simulator. |
| Knowledge Publisher | Property and authorized content areas | Review and publish approved facts and operating instructions by revision | Git editorial owner. Live lookup uses a scoped harness tool. |
| Queue Watcher | Property and configured deadlines | Detect overdue work and expired grants, emit escalation and lifecycle events | Deterministic workflow. |
| Property Operator | One property | Issue and revoke stays, configure departments and coverage, authorize commissioning and release actions under separate operator accounts | Stay tools are wired. Configuration and releases have separate operators and credentials. |
| Platform Operator | Approved deployment and release environment | Promote approved signed builds and maintain infrastructure | GitHub release approval. Access to operational guest records is separate. |
| Audit Reader | Explicitly approved audit scope | Read and verify protected audit evidence | The secure lab verifies its protected audit chain. A separate read-only auditor identity is a site integration. |

Housekeeping attendant, cook, expeditor, bell staff, engineering technician, concierge, security and night duty are department or coverage assignments. Services that need special legal, safety, finance, or access judgment go through the on-duty authorized human owner. In particular, occupancy, an incoming message, or a model decision cannot authorize room entry, door access, charging, or cancellation.

**Model provider.** Every model-backed hotel role uses OpenAI through the harness with its own typed tools and scope. The reviewer is the currently implemented model-backed actor. Guest intake, room writes and readback, grant checks, event recording, timers and state transitions are workflows owned by the harness and adapters. Human accounts perform physical work and exception decisions. A future guest, wiki, staff-assist or technical-triage model gets the same provider boundary and a separate allowlist.

**Capability issuers.** Bifrost owns workload and stay grant issuance, audience, scope and revocation. The secure lab uses a simulator. Models cannot create credentials. The policy check occurs again at tool execution and on checkout, shift change and handoff. Hotel A and Hotel B have separate grants and databases even when equipment and staff stations share a venue.

**MCP.** The running reviewer calls native OpenAI JSON-schema tools. The harness and gateway use typed HTTP adapters, and GitHub runs release workflows. Register MCP only for a concrete integration such as property wiki search or a vendor system whose MCP API is approved. Each registration needs its own property, actor, actions, schema, credential reference, timeout and audit requirements.

[Versioned role registry](../config/roles.json) · [Workspace and tool allowlists](../config/workspaces.json) · [Typed contracts](../config/tools.json) · [Native client contract](native-contract.md)
