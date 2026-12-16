## Who sees the request and who can act

The harness owns authorization, context and state transitions. The live intake model proposes a towel request through one tool contract. Review and housekeeping use distinct roles.

| Workspace | Context and scope | Permitted actions | Who executes in the pilot |
|---|---|---|---|
| **Hotel / operator** | Property, room catalog, rehearsal clock and stays | Invite, check out, record corrections | Operator controls |
| **Guest / stay** | One active stay, room, area, allowed sensors and guest-safe events | Submit a case, read status and wiki, view room context, request a simulated light change | Intake model proposes the towel tool and quantity from free text. The harness executes the authorized request. Buttons use typed commands directly |
| **Reviewer agent** | Validated towel case, active stay and floor queue | Approve a routine case | Policy workflow in the harness |
| **Front desk / exceptions** | Property-wide incoming case queue and work state | Approve a case, offer handoff, review escalation, read status and wiki | Separate reviewer role |
| **Room execution** | Immutable room scope, current leases, configured capabilities and sensor map | Lease authorized actions, report verified results, publish observations | Worker for 201 or 301 |
| **Staff** | Active shift, set of covered floors and visible work cards | Claim, accept a named handoff, complete assigned work, read wiki | Selected housekeeping role |
| **Wiki retrieval** | Hotel and room notes in versioned source | Read approved wiki pages using authenticated roles | Harness serves the checked-in Markdown |
| **Escalation / watcher** | Persistent due times and eligible coverage | Mark overdue once, surface to review | Harness scheduler. A separate watcher agent belongs to the reference design. |

### How context becomes action

1. An invite binds the guest session to a stay and room. The harness assembles the guest room, area, allowed sensors and tool list. See the live projection below.
2. Free-text intake sends the text and one tool definition to the local model. The typed guest buttons go directly to the harness. In both paths the harness validates role, scope and arguments before it writes state. It applies idempotency within the stay.
3. The reviewer agent picks up the committed towel case and applies the property routing policy. Front desk and housekeeping use separate credentials for their own actions. Housekeeping can finish its assigned work. Room workers can execute only a lease for their own room.
4. The guest reads their own ordered status. Staff see eligible cards. Reviewer activity adds case and work references for troubleshooting.

Contracts live in `config/workspaces.json`, `config/tools.json` and `config/property.json`. Knowledge files are `wiki/hotel.md` and `wiki/room.md`. The journal records the model alias and validated tool call on agent runs. The harness also records typed tool outcomes and contract versions.

The hotel wiki fixture describes Floor 02. The property and shift manifests govern routing for both floors.
