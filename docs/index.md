# LIMI Hotel start here

The lab uses synthetic stays, staff accounts and devices. Open loopback views on the computer running Docker.

[Founder handoff](founder-review.md) · [London multi-hotel demo](london-demo.md) · [Role contract v1](role-architecture.md) · [Coding agent handoff](../AGENTS.md) · [Open-source adoption](open-source-adoption.md) · [Demo ideas and reuse shortlist](founder-demo-ideas.md)

## Try it

| View | What to try |
| --- | --- |
| [Shared staff workspace](http://localhost:18871/hotel/guest) | [One cook, two hotels](shared-staff.md) with independent grants, identical room numbers and local revocation. |
| [Named identity desk](http://localhost:18861/hotel/guest) | Register two guests against one stay, give staff scoped passkey access, and test checkout and revocation. [Walkthrough](named-identity.md) |
| [Hotel A](http://127.0.0.1:18821/hotel/guest) · [Hotel B](http://127.0.0.1:18822/hotel/guest) | Start both [secure London stations](london-demo.md) and trace cases through automatic review into the [shared kitchen](http://127.0.0.1:18823/hotel/kitchen). |
| [Guest](http://127.0.0.1:18782/hotel/guest) · [Review](http://127.0.0.1:18782/hotel/review) · [Housekeeping](http://127.0.0.1:18782/hotel/housekeeping) | Request towels, dispatch, claim, complete and verify the Room 201 lamp through the room gateway. [First-property walkthrough](first-property.md) |
| [Two-floor Guest](http://127.0.0.1:18780/hotel/guest) · [Review](http://127.0.0.1:18780/hotel/review) · [Housekeeping](http://127.0.0.1:18780/hotel/housekeeping) | Try floor-scoped staff assignment, shift handoff and room worker recovery. [Shift rehearsal](shift-rehearsal.md) |
| [Hotel operations console](http://127.0.0.1:18795/hotel/overview) | Run the two rooms and follow live events, workspace scope, architecture, and storage from the same sidebar. [Operations console guide](operations-console.md) |
| [Activity feed rehearsal](http://127.0.0.1:18796/hotel/activity) | On the pilot Mac, pause the feed, send a request on Walkthrough, then resume and check the recovered events. [Steps](operations-console.md#rehearse-an-activity-feed-disconnect) |
| [Home Assistant floor plan](http://127.0.0.1:18783/limi-floorplan/floor-02) | Watch the read-only Room 201 lamp and temperature markers. Room 202 appears as reference geometry. [Sign-in and floor plan steps](floorplan.md) |

## See the architecture

- [Production architecture and release gates](production-architecture.md) covers tenant placement, concurrent agents, network trust, privacy and continuity. [Hotel operating rules and sign-off](hotel-operating-model.md)
- [System map](system-map.html) covers the guest, staff and room flows.
- [Technical architecture of the pilot](technical-architecture.html) shows the running boundaries and simulated integrations.
- [300-room property reference](property-reference-architecture.html) shows how the platform scales across floors and services. [Scale rules and placement](property-scale-design.md)
- [Editable PlantUML sources](maps/README.md) cover deployment, components, towel requests and room control.
- [Dashboard architecture and first-site coverage](../dashboard/operations-architecture.md) shows the live topology, sequence and production boundary matrix.
- [Founder walkthrough](founder-review.md) records design decisions and readiness gates. [Architecture spec](architecture.md)
- [Architecture review and reuse plan](architecture-review.md) maps reviewer questions to code, names the first-property blockers and records what we can reuse from open source and prior LIMI projects.
- [Verified release and secure two-room desk](verified-release.md) documents the attested build and rollout, rooms and shift boundaries, and the local API startup steps.

## Bring the stack back

Run the commands from the [pilot repository](../README.md). Start only the profiles you need.

| Profile | Start | Check |
| --- | --- | --- |
| First-property rehearsal | `bash scripts/commission.sh up` | `bash scripts/commission.sh ready` |
| Floor plan | `bash scripts/floorplan.sh up` after commissioning | `bash scripts/floorplan.sh check` |
| Two-floor rehearsal | `bash scripts/shifts.sh up` | `bash scripts/shifts.sh ps` |
| Secure commissioning | See [signed release and recovery commands](security-commissioning.md) | See [authorized proof and restore procedures](security-commissioning.md) |

`bash scripts/floorplan.sh stop` closes the browser listener and preserves dashboard setup in the commissioning Home Assistant volume. The [commissioning recovery guide](commissioning.md) and [security commissioning guide](security-commissioning.md) cover their distinct state volumes. Docker must be running for any browser link to respond.

## Implementation and handoff

- [GitHub and host bootstrap](bootstrap.md) includes repositories, board, runner and rollout. [Deployment definitions](../compose.yaml) · [Commissioning override](../commissioning/compose.yaml) · [Secure profile](../security/compose.yaml) · [Property topology](../config/property.json)
- [Browser-driven property handoff](github-property-workflow.md) covers preparing room repositories and the Projects board from GitHub Actions.
- [Native app contract](native-contract.md) covers guest and staff UI, voice and media. [Harness tool contracts and instrumentation](tool-training.md)
- [Verification record](verification.md) covers local checks and deferred integration. [First-property inputs](first-property.md#connect-the-first-real-floor) cover what the venue must supply.

Runtime state and lab credentials stay in local Docker volumes and ignored `.pilot` directories. The repository contains the source, versioned configuration, diagrams and runbooks.
