## Who sees the request and who can act

The harness owns authorization, context and state transitions. The review model proposes a service dispatch or front desk referral. Review and service staff use distinct roles.

| Workspace | Context and scope | Permitted actions | Who executes in the pilot |
|---|---|---|---|
| **Hotel / operator** | Property, room catalog, rehearsal clock and stays | Invite, check out, record corrections | Operator controls |
| **Guest / stay** | One active stay, room, area, allowed sensors and guest-safe events | Submit a case, read status and wiki, view room context, request a simulated light change | Harness records the free-text case and returns its ID. Room controls use typed commands. |
| **Reviewer agent** | Guest request and services configured for the assigned room’s floor | Propose one service dispatch or front desk referral | Local model selects a tool; the harness authorizes and commits the result |
| **Front desk / exceptions** | Property-wide incoming case queue and work state | Dispatch to a configured service, resolve with a guest reply, offer handoff and review escalation | Separate reviewer role |
| **Room execution** | Immutable room scope, current leases, configured capabilities and sensor map | Lease authorized actions, report verified results, publish observations | Worker for 201 or 301 |
| **Staff** | Active shift, covered floors, assigned services and visible work cards | Claim, accept a named handoff, complete assigned work, read wiki | Selected housekeeping role |
| **Wiki retrieval** | Hotel and room notes in versioned source | Read approved wiki pages using authenticated roles | Harness serves the checked-in Markdown |
| **Escalation / watcher** | Persistent due times and eligible coverage | Mark overdue once, surface to review | Harness scheduler. A separate watcher agent belongs to the reference design. |

### How context becomes action

1. An invite binds the guest session to a stay and room. The harness assembles the guest room, area, allowed sensors and tool list. See the live projection below.
2. Free-text intake commits the case before calling a model. The harness validates role, scope and arguments. It applies idempotency within the stay.
3. The reviewer agent leases the committed case and sees the available service tools for the assigned room. The harness validates the decision again before committing any dispatch. Front desk and service staff use separate credentials. A room worker can execute only a lease for its own room.
4. The guest reads their own ordered status. Staff see eligible cards. Reviewer activity adds case and work references for troubleshooting.

Contracts live in `config/workspaces.json`, `config/tools.json` and `config/property.json`. Knowledge files are `wiki/hotel.md` and `wiki/room.md`. The journal records the model alias and the committed tool decision. The harness also records typed tool outcomes and contract versions.

The hotel wiki fixture describes Floor 02. The property and shift manifests govern routing for both floors.
