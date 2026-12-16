## Who sees the request and who can act

The four workspaces in the hotel role contract define the context each actor can see and the actions they can take.

| Workspace | Roles | Context and actions |
|---|---|---|
| **Guest / Stay** | Guest, Intake | One active stay and its assigned room. Submit and track cases, read approved facts, and request permitted room actions. Intake validates the session and records the case. |
| **Room / Devices** | Room Executor, Device Gateway | One authorized room and its mapped entities. Lease an authorized command, apply it, verify readback, and publish permitted observations. |
| **Staff** | Front Desk, Service Staff, Shift Supervisor | Front Desk handles exceptions. Service Staff claim and complete eligible work for their department, floors, and shift. Shift Supervisor owns coverage and escalation. The pilot exposes those actions through Front Desk and Property Operator. |
| **Property Operations** | Reviewer Agent, Knowledge Publisher, Queue Watcher, Property Operator, Platform Operator, Audit Reader | The reviewer proposes a dispatch or referral. The other roles govern knowledge, timeouts, stays, releases, and protected audits. Each has a separate permission boundary. |

### How context becomes action

1. An invite binds the guest session to a stay and room. The harness assembles the applicable room, area, sensors, and tool list.
2. Intake records the case and applies idempotency within the stay. The OpenAI reviewer sees the guest request and the services allowed for its floor. It chooses a typed dispatch or a front desk referral.
3. The harness rechecks scope and chooses the queue from property configuration. Staff see eligible cards for their service, floor, and shift. A room executor can lease only commands for its own room.
4. The guest reads their ordered status. The execution journal shows the offered tools, structured decision and recorded outcome.

Kitchen, Housekeeping, Engineering, and other departments use the Service Staff role with distinct grants. The role registry is in `config/roles.json`. Workspace and tool contracts are in `config/workspaces.json` and `config/tools.json`. Knowledge comes from versioned hotel and room pages.
