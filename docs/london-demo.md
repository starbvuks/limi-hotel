# London multi-hotel and kitchen demo

Two physical demo stations represent two independent hotels. Each hotel has rooms 201 and 202 on Floor 02 and Room 301 on Floor 03. The venue kitchen is the third station. Open both staff dashboards there to handle two property-specific queues. Each queue uses a separate staff identity and shows its property, room and request.

| Station | Guest | Staff & Kitchen | Workflow trace |
| --- | --- | --- | --- |
| Demo Hotel A | [Guest](http://127.0.0.1:18821/hotel/guest) | [Kitchen A](http://127.0.0.1:18821/hotel/housekeeping) | [Hotel A events](http://127.0.0.1:18821/hotel/activity) |
| Demo Hotel B | [Guest](http://127.0.0.1:18822/hotel/guest) | [Kitchen B](http://127.0.0.1:18822/hotel/housekeeping) | [Hotel B events](http://127.0.0.1:18822/hotel/activity) |

## Start and run the walkthrough

From the repo with Docker running, use Bash, Python 3, OpenSSL, curl and jq. Supply an owner-readable OpenAI key file with access to `gpt-4.1-mini`. On the pilot Mac the launcher can read the configured Keychain item directly. Configuration, TLS keys and PostgreSQL credential files stay in the private Git-ignored state directory.

```bash
export HOTEL_OPENAI_KEY_FILE="/absolute/path/to/your/openai-key-file"
HOTEL_SECURE_STATION=a bash scripts/secure-desk.sh up
HOTEL_SECURE_STATION=b bash scripts/secure-desk.sh up
```

1. In **Hotel A → Guest**, check in to Room 202 and ask “Could I get a fruit plate?”
2. In **Hotel B → Guest**, check in to Room 301 and ask “Please send still water to my room.”
3. Open **Live workflows** for either hotel. Search by case ID to see the offered tools, chosen service, configured service rule and dispatch result. No manual review action is needed for a request that fits a configured service.
4. At the kitchen station open **Staff & Kitchen** in both property views. Select **Kitchen** in each. Claim and complete one order at a time. Return to each **Guest** view to verify its own status changes to **Completed**, then check out.
5. To exercise front desk, request an item with an allergy, ask for a menu item outside the demo catalogue, or send a request that needs clarification. **Review** shows the referral. An authorized front-desk user can reply or pick an applicable service.

The dashboard uses one synthetic guest session per property for a single tester. Check out before switching to a different room on the same station. The API supports concurrent stays across different rooms. Both loopback URLs open on the Docker host. Use the same station selector with **check** or **stop**. Stopping preserves history. The optional device profile starts with `bash scripts/london-demo.sh a` or `b` and has separate data and simulated room devices.

## Technical architecture

```mermaid
flowchart LR
  GA["Hotel A guest station"]
  GB["Hotel B guest station"]
  K["Physical kitchen station<br/>Two scoped staff views"]
  O["OpenAI<br/>Typed service selection"]
  subgraph A["Hotel A · independent Compose project"]
    CA["Caddy TLS ingress"] --> HA["Harness<br/>Guest, front desk and staff authority"]
    RA["Scoped Reviewer A"] <-->|"mTLS claim and proposal"| HA
    HA --> PA[("PostgreSQL A<br/>Stays, cases, work, event cursor")]
    HA --> AA[("Audit collector and store A")]
  end
  subgraph B["Hotel B · independent Compose project"]
    CB["Caddy TLS ingress"] --> HB["Harness<br/>Guest, front desk and staff authority"]
    RB["Scoped Reviewer B"] <-->|"mTLS claim and proposal"| HB
    HB --> PB[("PostgreSQL B<br/>Stays, cases, work, event cursor")]
    HB --> AB[("Audit collector and store B")]
  end
  GA --> CA
  GB --> CB
  K -->|"Kitchen A identity"| CA
  K -->|"Kitchen B identity"| CB
  RA --> O
  RB --> O
```

| Layer | Rule |
| --- | --- |
| Property | Each property has separate credentials, runtime networks and durable workflow and audit stores. Room 201 can exist in both hotels. Guest status, staff grants and kitchen tickets are scoped to the issuing property. A physical operator can work both queues using two authorized sessions. |
| Floor and room | A room ID maps to its floor and area in the manifest. A service can declare default queues by floor and override or add queues by room through `room_queues`. Each active stay is bound to one room. The service desk runs at property scope, with rooms as configuration and state. |
| Staff coverage | A staff grant maps to allowed floors. Each service maps to eligible staff. Shift windows can be multiple, overlap or cross midnight. The demo clock drives day, overlap and evening so the presenter can rehearse a handoff. Production scheduling still needs a property-local clock or roster integration. |
| Request lifecycle | Intake records a deduplicated case. The reviewer claims a timed lease and proposes an offered service or a referral. The harness revalidates the stay, lease and route before creating a work order. Only the eligible staff role can claim and complete. A deadline can surface overdue work. Checkout cancels open stay work and revokes the guest grant. |
| Model and tools | The same OpenAI model and schema handle all configured departments. The property contributes the service descriptions and queue mappings. Policy and permissions run in the harness. Guest, staff and operator identities have separate typed surfaces. The reviewer gets request text and service descriptions and never holds a database credential or a staff grant. |
| State and placement | Each rehearsal uses eight containers, including the dashboard, synthetic session registrar and model worker. The request desk does not add a container per room. The durable event journal lets clients resume from a cursor after reconnect. Multiple reviewers can claim work from one property database. Mutations currently serialize under a property database lock, so throughput and high availability need validation against the first site's requirements. |

To configure another topology, version a property and routing manifest derived from [property.json](../config/property.json) and [request-routing.json](../config/request-routing.json). Set `HOTEL_PROPERTY_MANIFEST` and `HOTEL_ROUTING_MANIFEST` together for the launcher. The London station chooses its property ID and supplies the demo kitchen defaults when those entries are absent. The manifest validation checks known floors and rooms, shift windows, and staff coverage for each routed queue. Keep the same property ID and stable room IDs for releases using existing live records. A room or routing ID migration needs a data migration with a rollback plan.

## Venue setup decisions

Confirm the physical demo room and kitchen station map, approved menu, and who can accept each property queue. For access from separate devices, the venue must supply approved protected ingress and staff identity with the correct passkey origin. Local staff grants and the Bifrost issuer are rehearsal fixtures. The secure service desk does not pair devices, contact a live PMS or send tickets to a kitchen system. Physical room control, LAN access and cross-property kitchen aggregation need separate commissioning.

[London station definitions](../config/london/properties.json) · [Role contracts](role-architecture.md) · [Verified release](verified-release.md) · [300-room reference](property-scale-design.md)
