# London multi-hotel demo

Each demonstration room represents a separate hotel. The current configuration defines two hotel stations, A and B, with two guest rooms on different logical floors per station. The venue kitchen can act as the staff station for both hotels. Each ticket carries its property, room and queue. A cook switches property views to handle each queue and can work both only through separate property identities. A single cross-property kitchen view is a potential addition that requires explicit dual authorization.

```mermaid
flowchart LR
  subgraph Venue["London venue"]
    A["Hotel A station · Guest and staff"]
    B["Hotel B station · Guest and staff"]
    K["Physical kitchen · two scoped queues"]
  end
  A --> HA["Property A harness"]
  B --> HB["Property B harness"]
  HA --> PA[("A PostgreSQL · stays, work, events")]
  HB --> PB[("B PostgreSQL · stays, work, events")]
  HA --> OA["A model call · offered tools only"]
  HB --> OB["B model call · offered tools only"]
  OA --> O["OpenAI"]
  OB --> O
  HA --> KA["Kitchen A"]
  HB --> KB["Kitchen B"]
  KA --> K
  KB --> K
  HA --> DA["A Room 201 / 301 · device simulator"]
  HB --> DB["B Room 201 / 301 · device simulator"]
```

## Start and walk through it

```bash
bash scripts/london-demo.sh a
bash scripts/london-demo.sh b
```

- In each property's **Walkthrough**, open a synthetic stay. In A request a fruit plate. In B request still water. Both use the same service catalogue and each goes to its own kitchen queue.
- Open **Staff & Kitchen** and select **Kitchen** in each property to claim and complete that property's order. Check **Live workflows** to see the offered tools, chosen service, matching rule and dispatch outcome, then verify the guest sees completion.
- Try the lamp on each hotel's Room 201 and confirm the two instances update independently. Try an unsupported or ambiguous menu request to see the front-desk referral.
- These are loopback dashboards for rehearsal on ports 18811 and 18812. Use `bash scripts/london-demo.sh a prepare` or `b prepare` to generate private local setup and dashboard files without starting containers. Each station also accepts `ps` and `stop`. Physical venue devices, staff tablets, kitchen systems, PMS, Wi-Fi and guest data require site commissioning.

## Inputs for the founder and venue team

Confirm the number of physical stations, their floor plan and network drop, the visible property names, the kitchen ticket handoff and demo menu, and whether the kitchen counter should cover both hotels. Give each property and department a responsible owner. For venue hardware, provide approved Home Assistant entity IDs, operating limits, and a manual fallback. Provide approved ingress, deployment host, private GitHub organization, staff identity and connection policy for the venue network.

[Property definitions](../config/london/properties.json) · [Role contract](role-architecture.md) · [Founder setup](founder-review.md)
