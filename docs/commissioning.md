# Hotel commissioning kit

The commissioning stack runs on this Mac in `limi-hotel-commissioning`. It reuses the guest, review and housekeeping screens from the two-floor rehearsal. Room 201 is enabled for this hardware-commissioning pass. Its entities run inside an actual Home Assistant instance. The light, sensors, stay identity and staff shifts are synthetic. The existing two-floor rehearsal remains a separate stack.

## Run the rehearsal

```sh
bash scripts/commission.sh up
bash scripts/commission.sh demo
bash scripts/commission.sh sensors
```

Run these commands from the pilot repository. The demo needs room 201 vacant and the fixture online. To drive it yourself:

1. Open [Guest](http://127.0.0.1:18782/hotel/guest), check into **201**, request two towels and turn the lamp on or off. Look for the confirmed device result.
2. Open [Review](http://127.0.0.1:18782/hotel/review) and select **Day**. Click **Dispatch** on the towel request to create the work order.
3. Open [Housekeeping](http://127.0.0.1:18782/hotel/housekeeping), choose **Day · Floor 02**, click **Claim**, then click **Complete** when the job moves to claimed work. Return to Guest and check the request status, then check out.

Use the operator commands to see an updated reading and recover from unavailable devices.

```sh
bash scripts/commission.sh fixture humidity 62
bash scripts/commission.sh fixture window on
bash scripts/commission.sh fixture online off
bash scripts/commission.sh sensors
bash scripts/commission.sh fixture online on
```

The invoked script changes synthetic state only. When offline, the harness reports unavailable sensor readings and cannot confirm a lamp command. Housekeeping remains available. The Home Assistant UI and API are private to the device network. Operate the fixtures through the script so the operator token stays on the local machine.

## Runtime and device bindings

| Component | Responsibility | State and access |
|---|---|---|
| Harness | Stay grants, request states, staff and reviewer transitions, device action leases | Property runtime with persistent PostgreSQL; host API on loopback 18781 |
| Room worker | Leases typed actions and reports sensor observations | Room 201 identity and volume; no Home Assistant credential or device network route |
| Device gateway | Validates the room, lease, active stay and entity before a write; confirms the result from Home Assistant | Dual-homed on the internal app and private device networks; holds the separate, non-administrator Home Assistant token |
| Home Assistant | Device state and local automation | Pinned image, persistent config and entity registry; no host port; room 201 area `pilot_room_201` |
| FlowFuse Dashboard / Node-RED | Existing guest, review and housekeeping screens | Loopback 18782; synthetic role switcher for rehearsal |

```mermaid
flowchart LR
    Guest[Guest device] --> Harness[Property harness]
    Staff[Reviewer and staff] --> Harness
    Harness <--> DB[(Durable requests and work)]
    Worker[Room 201 worker] -->|Room grant and leased action| Harness
    Worker -->|Typed command| Gateway[Device gateway]
    Gateway -->|Verify scope and lease| Harness
    Gateway -->|Allowlisted write and read-back| HA[Private Home Assistant]
    HA --> SIM[SIM room entities]
```

The [device catalog](../config/commissioning-devices.json) defines types, units, bounds and audiences. The fixture renderer attaches explicitly labeled `SIM` entities to the room. The one writable capability is `light.set` on `light.pilot_201_lamp`. Guest sensor access is scoped to their room's temperature, entry-door state and humidity. Commissioning operators can also see illuminance, CO₂, window, motion, occupancy, leak, HVAC running state, battery and power. Occupancy has no bearing on authorization to enter. Locks, cameras, microphones and life-safety systems are outside these bindings.

Before adding a device, record its room and Home Assistant area, actual entity ID and protocol, supported operation and bounds, who can see or change it, expected heartbeat or freshness interval, read-back method and behavior on loss of connection. Compare each new binding against an approved device inventory before enabling writes. The kit records observed time and Home Assistant report time. On a real site, derive the freshness deadline from a device’s own reporting or a validated heartbeat. A successful poll of Home Assistant alone establishes gateway reachability.

## Backup and local rollback

```sh
snapshot=$(bash scripts/commission.sh backup)
bash scripts/commission.sh restore "$snapshot"
bash scripts/commission.sh ps
```

The backup uses PostgreSQL's consistent custom-format dump. Restore loads the dump into a separate database and verifies its work records. It preserves work records, revokes recovered stay grants and cancels pending device actions. It does not replace the live database or restore Home Assistant. Keep operational and Home Assistant recovery separate and exercise both at the first site. Local copies are private to the operator and contain synthetic data.

```sh
bash scripts/commission.sh pin commissioning-before-change
bash scripts/commission.sh candidate commissioning-candidate
bash scripts/commission.sh release commissioning-candidate
bash scripts/commission.sh rollback commissioning-before-change
```

The candidate build leaves the running services in place. Release selects existing local runtime and dashboard tags, snapshots the database first and checks readiness. A failed readiness check reselects the previously chosen images. Local tags exercise the mechanics only. Use backward-compatible data migrations until an independently verified migration rollback is available. Stop the rehearsal with `bash scripts/commission.sh down`. Its volumes are retained.

## Security standard for a real property

| Paradigm | Demonstrated here | Required before real stays |
|---|---|---|
| Capability security and least privilege | Typed room-bound action and lease. Explicit state read-back. Guest denied cross-room writes, staff endpoints and operator sensor view. Checkout removes the grant. | Issue short-lived, room/stay/action-scoped credentials through real Bifrost. Authenticate staff with phishing-resistant MFA. Recheck revocation at execution and fence stale workers at the device boundary. |
| Defense in depth and compartmentalization | Home Assistant is unexposed to the host and unreachable from the room worker network. The gateway alone has the token and an entity allowlist. | Use site/zone boundaries, authenticated encrypted service transport, restricted egress and protected secrets with rotation. Treat a compromised gateway as exposure of its whole Home Assistant zone. A standard Home Assistant user token is broader than the harness's entity allowlist. |
| Separation of duties and explicit state transitions | Guest intake, approval, claim and completion have separate checks. A failed device command stays unconfirmed. Housekeeping continued during device failure. | Bind roles to individual staff identities, verified shifts and property assignments. Keep sensitive overrides separately approved, time-bound and audited. Keep local device/manual controls available. |
| Privacy by design and protected audit | Synthetic identity only. Staff action history and room-scoped guest status. Git holds configuration and code. | Keep identities in the property identity store. Minimize model context, retain no raw voice by default and keep room observations out of cross-room staff views. Use a protected operational audit trail with access reviews, retention and deletion schedules. Keep names, voice, tokens, movement histories and payment data out of Git and general-purpose telemetry. |
| Secure supply chain and recovery | Pinned Home Assistant image, explicit local releases, durable request state and offline recovery with revoked credentials. | Verify release signatures and provenance, generate an SBOM, require two-person release approval and exercise signed rollback. Encrypt and restore off-host backups. Commission with representative hardware and obtain an independent security review before first guest use. |

These choices follow the principles in the [DoD Zero Trust Strategy](https://dodcio.defense.gov/Portals/0/Documents/Library/DoD-ZTStrategy.pdf), [NIST Zero Trust Architecture](https://csrc.nist.gov/pubs/sp/800/207/final), [NIST SSDF](https://csrc.nist.gov/pubs/sp/800/218/final), [NIST Privacy Framework](https://csrc.nist.gov/pubs/cswp/40/nist-privacy-framework-11/final) and [CISA Secure by Design pledge](https://www.cisa.gov/sites/default/files/2024-05/CISA%20Secure%20by%20Design%20Pledge_508c.pdf). They establish design and release requirements for this project. The current rehearsal uses loopback HTTP and local synthetic credentials with plaintext tokens in a mode-restricted, Git-ignored directory.

Luxury hospitality adds an operational privacy requirement. Four Seasons describes purpose-based access and retention in its guest privacy notice and says it regularly reviews property cybersecurity with third parties. For LIMI that means a housekeeper receives the room and task details needed to do the job, the model sees the minimum context for the request, and an authorized reviewer can still account for consequential actions. [Four Seasons Privacy Notice](https://www.fourseasons.com/en/privacy/) · [Four Seasons 2024 Progress Report](https://www.fourseasons.com/content/dam/fourseasons/images/web/PDFs/2024-Progress-Report.pdf#page=43)

Before release, demonstrate the property and room isolation boundaries using distinct credentials. Cover room reassignment, a revocation during a pending command, loss of the property uplink and stale sensors. Model or document text may suggest an action. The harness derives allowed tools from authenticated scope and validates every transition independently. Use standard transport and cryptographic libraries and keep root keys outside application workers. Treat network segmentation, authentication and workload permissions as independent controls.

## Inputs for the first install

The [commissioning profile](../commissioning/profile.json) lists the site inputs. Start with an approved room and device inventory, the property host and device network topology, a staff identity source and the PMS or front-desk check-in interface. Name the person authorized to approve entity bindings and guest-data retention. Set the recovery objectives, secret store and backup destination before promoting a property build. The local installer was exercised on Docker Desktop. A private release catalog, signed one-command VM/container provisioner and target Linux validation are first-site deliverables.
