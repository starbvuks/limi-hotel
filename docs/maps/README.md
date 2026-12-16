# LIMI Hotel engineering diagrams

## Agent groups and permissions

The product has three groups of agents and a shared property coordination boundary. Groups describe responsibilities and scope. The harness can execute a deterministic workflow step or run a narrowly scoped agent for that step.

| Group | Instance and scope | Roles inside the group | Authority |
| --- | --- | --- | --- |
| **Guest** | One session per active stay. The grant names the property and assigned room. | Guest assistant handles chat and app-local voice intents. It retrieves hotel facts and the guest's own status. | Submit a case or request an allowed room capability. Checkout ends the grant. |
| **Room** | One stable room identity. Multiple identities can share floor or building compute. | Room intake uses the room's policy and capabilities. The room worker executes typed device actions and observes state. Room facts come from scoped knowledge. | Classify and record requests for the room. Execute only leased commands for that room and report verified state. The property harness can still record a towel case while the device worker is offline. |
| **Staff** | One staff identity with role, shift and coverage. A person may cover many rooms. | Department queues and watchers for housekeeping, maintenance or front desk. A supervisor receives escalations appropriate to the property's coverage rules. | See eligible work, claim it and record completion. On-site work stays assigned to a human when required. Staff access does not follow from a sensor reading. |
| **Property coordination** | One policy, authorization and workflow boundary per property. | An independent reviewer approves and dispatches. Shared services provide status, deadlines, escalation, approved knowledge and check-in or checkout. | Authorize the next transition. Enforce policy, scope, dedupe and durable event history. Review has a separate grant from intake and fulfillment. |

Bifrost owns grant issuance and revocation in the target. Home Assistant owns device state and local automation. Git carries safe versioned configuration and releases. Operational state and its event history belong to the property's database. A private Projects board can mirror approved case and work fields.

A housekeeper serves a queue. A room worker serves a room. A guest session serves a stay. A reviewer serves the property queue under a separate identity. At a small hotel one employee may act in more than one staff role under the hotel's policy. A larger hotel can add departments, shifts and zones using the same contracts.

## Diagram source

| View | What it shows |
| --- | --- |
| [Logical components and authority](components.puml) | Workspaces, shared services, ownership and dependency direction |
| [Local pilot deployment](pilot-deployment.puml) | Actual Compose containers, ports, network calls and durable volumes |
| [Deployment and isolation](deployment.puml) | The target node topology, independent properties, repeated room workers, CI promotion and the GitHub projection |
| [Towel request sequence](towel-request.puml) | The pilot endpoints and separate reviewer, fulfillment and guest replay paths |
| [Room control sequence](room-control.puml) | The pilot typed action, per-room lease, state read-back, replacement and checkout behavior |

The pilot uses Node-RED for the browser surfaces, local simulator grants, PostgreSQL on one host per property, and separate service queues. The London profile uses an OpenAI reviewer. Production staff coverage, native apps, trained models, real Bifrost issuance, multi-property infrastructure, GitHub projection workers and gateway fencing belong to the target. See the [property scale design](../property-scale-design.md) for the rollout and the [verification record](../verification.md) for exercised pilot behavior.

## Render locally

From the pilot root, with Java and a local PlantUML jar. PlantUML 1.2025.10 rendered these diagrams. The component and deployment sources select PlantUML's built-in Smetana layout. [PlantUML layout documentation](https://plantuml.com/layout-engines)

```sh
mkdir -p .pilot/architecture-maps
java -Djava.awt.headless=true -jar /path/to/plantuml.jar \
  -failfast2 -nometadata -tsvg -o ../../.pilot/architecture-maps docs/maps/*.puml
```
