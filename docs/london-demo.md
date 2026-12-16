# London multi-hotel and kitchen demo

Two physical demo stations represent two independent hotels. Each hotel has rooms 201 and 202 on Floor 02 and Room 301 on Floor 03. The venue kitchen is the third station. A shared kitchen view handles both property-specific queues. Each queue uses its own demo staff grant and shows its property, room and request.

| Station | Guest | Property staff | Workflow trace |
| --- | --- | --- | --- |
| Demo Hotel A | [Guest](http://127.0.0.1:18821/hotel/guest) | [Kitchen A](http://127.0.0.1:18821/hotel/housekeeping) | [Hotel A events](http://127.0.0.1:18821/hotel/activity) |
| Demo Hotel B | [Guest](http://127.0.0.1:18822/hotel/guest) | [Kitchen B](http://127.0.0.1:18822/hotel/housekeeping) | [Hotel B events](http://127.0.0.1:18822/hotel/activity) |

On the demo host, open the [shared kitchen for both hotels](http://127.0.0.1:18823/hotel/kitchen).

## Start and run the walkthrough

From the repo with Docker running, use Bash, Python 3, OpenSSL, curl and jq. Supply an owner-readable OpenAI key file with access to `gpt-4.1-mini`. On the pilot Mac the launcher can read the configured Keychain item directly. Configuration, TLS keys and PostgreSQL credential files stay in the private Git-ignored state directory.

```bash
export HOTEL_OPENAI_KEY_FILE="/absolute/path/to/your/openai-key-file"
HOTEL_SECURE_STATION=a bash scripts/secure-desk.sh up
HOTEL_SECURE_STATION=b bash scripts/secure-desk.sh up
bash scripts/london-kitchen.sh up
```

1. Open two **Hotel A → Guest** tabs. Check into 201 in one tab and 301 in the other. Ask for still water in 201 and a fruit plate in 301.
2. In a third tab open **Hotel B → Guest**. Check into 201 and ask for sparkling water. Each guest tab shows the cases for its own stay.
3. Open **Live workflows** in a separate tab for either hotel. Search by case ID to see the offered tools, chosen service, configured rule and dispatch result. A request that fits the configured service reaches the kitchen automatically.
4. In **Venue kitchen**, verify both connections and the three orders' property and room labels. Claim and complete the orders. Return to each guest tab, verify **Completed** and check out there.
5. For a front desk exception, use an unavailable menu item. **Review** shows the referral. An authorized front desk user can reply or select an applicable service.

Guest sessions are scoped to individual browser tabs for this rehearsal. Each property allows one active stay per room. Check out before closing or refreshing an active guest tab. The dashboard attempts cleanup after a disconnected tab's grace period. A dashboard restart discards its tab bindings, while PostgreSQL retains stay and request history. Use a trusted loopback browser on the Docker host. This fixture uses shared, software-backed staff identities and a synthetic registrar.

Use the same station selector with `check` or `stop`. Stop or check the kitchen separately with `bash scripts/london-kitchen.sh stop` or `check`. Stopping preserves history. To run concurrent review workers on a desk, set `HOTEL_REVIEWER_REPLICAS=2` on that station's `up` command. Workers share the property queue and use fenced leases. The optional device profile starts with `bash scripts/london-demo.sh a` or `b` and has separate data and simulated room devices.

## Technical architecture

```mermaid
flowchart LR
  GA["Hotel A guest station"]
  GB["Hotel B guest station"]
  K["Physical kitchen station<br/>One view · two scoped grants"]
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
| State and placement | Each property uses eight containers at the default replica count. The shared kitchen adds one. Additional reviewer replicas can be configured per property. Adding rooms to the service desk is a configuration change. The durable event journal lets clients resume from a cursor after reconnect. Multiple reviewers can claim work from one property database. Mutations currently serialize under a property database lock, so throughput and high availability need validation against the first site's requirements. |

To configure another topology, version a property and routing manifest derived from [property.json](../config/property.json) and [request-routing.json](../config/request-routing.json). Set `HOTEL_PROPERTY_MANIFEST` and `HOTEL_ROUTING_MANIFEST` together for the launcher. The London station chooses its property ID and supplies the demo kitchen defaults when those entries are absent. The manifest validation checks known floors and rooms, shift windows, and staff coverage for each routed queue. Keep the same property ID and stable room IDs for releases using existing live records. A room or routing ID migration needs a data migration with a rollback plan.

## Venue setup decisions

Confirm the physical demo room and kitchen station map, approved menu, and who can accept each property queue. For access from separate devices, the venue must supply approved protected ingress and staff identity with the correct passkey origin. Local staff grants and the Bifrost issuer are rehearsal fixtures. The secure service desk does not pair devices, contact a live PMS or send tickets to a kitchen system. Physical room control, protected network access and per-person kitchen authorization need separate commissioning.

[London station definitions](../config/london/properties.json) · [Role contracts](role-architecture.md) · [Verified release](verified-release.md) · [300-room reference](property-scale-design.md)
