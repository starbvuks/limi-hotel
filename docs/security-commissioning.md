# Hotel pilot security commissioning

The security profile runs separately from the existing shifts and commissioning demos. It uses synthetic stays, four rehearsal staff identities and Home Assistant fixture entities for room 201. It exposes the harness on loopback at `https://localhost:18791`, with a property-local CA. Keep the existing demos for the UI walkthrough. The security rehearsal uses the actual authenticated API and does not need a browser dashboard.

```mermaid
flowchart LR
    G[Guest session] -->|TLS and stay grant| H[Harness on property ingress]
    S[Staff or reviewer] -->|WebAuthn and individual session| H
    R[Local enrollment registrar] -->|Registrar mTLS| H
    H --> D[(Durable workflow state and audit outbox)]
    W[Room 201 worker] -->|mTLS lease| H
    W -->|mTLS action ID and lease| Z[Device gateway]
    Z -->|mTLS recheck and result| H
    Z -->|TLS and zone credential| HA[Isolated Home Assistant]
    HA --> F[Room 201 fixture lamp and sensors]
    H -->|mTLS and replay-safe append| A[Audit collector]
    A --> L[(Separate audit volume)]
    P[Build and security approvals] -->|Signed manifest and SPDX evidence| H
```

| Boundary | Enforcement |
| --- | --- |
| Staff / reviewer / operator | Individually enrolled WebAuthn credentials with exact origin and required user verification. Challenges are single use. Hashed bearer sessions expire in five minutes and are revoked immediately on credential removal. A registrar certificate is required for enrollment and revocation. Staff floor and active shift are enforced separately from login. |
| Guest / stay | Single-use invitation with room binding. Property-local Bifrost simulator issues an opaque five-minute grant bounded by checkout, with atomic rotation and revocation. Guest events omit staff identities. |
| Room / devices | The worker can lease jobs for room 201 and pass the lease to the gateway. The gateway verifies the stay, room, lease and capability and owns the Home Assistant credential. It reads the lamp back and is the only machine identity that can report the result. Workers have no mounts or network attachment for Home Assistant or audit. Home Assistant owns device state and fixture controls. An already transmitted device command may take effect during checkout. Checkout rejects new commands and cancels outstanding grants and completion claims. |
| Audit | Workflow mutations and security denials enqueue restricted audit metadata. Delivery retries to an mTLS collector with the original event ID. The collector appends to a separate volume, chains records with an HMAC and rejects update and delete operations. Staff identity references are keyed pseudonyms. Guest identifiers, request text, tokens, sensor values and keys stay out of the collector. Retain a checkpoint independently to detect removal of a valid tail. |
| Releases | Docker Scout captures local SPDX package inventories for both the exact runtime and Home Assistant images. Two distinct Ed25519 approvals bind the runtime image ID, pinned Home Assistant image, inventories, fixture files and deployment definitions. Boot verifies both signatures and all digests. Existing operational and audit volume state survives reactivation. |

## Run the rehearsal

Use Docker with Compose, Docker Scout, OpenSSL 3, Python and `uv`. The pinned Home Assistant image must be present locally. The earlier commissioning profile already uses this image. With a fresh checkout, pull the exact `home-assistant` image declared in `compose.yaml` before building the candidate.

```bash
cd /Users/s/Documents/Codex/2026-12-15/limi-hotel--pilot
bash scripts/security.sh ps
bash scripts/security.sh test
bash scripts/security.sh audit
bash scripts/security.sh recovery
```

The test uses disposable software passkeys and reserved identities, so run it only against this synthetic property. It reenrolls the four rehearsal accounts on each run, initiates and checks out a synthetic stay, exercises the actual towel workflow, verifies that a wrong-floor staff member cannot claim it, and switches the fixture light both ways. Outside an active rehearsal the test host has no trusted use for these credentials. The recovery command also requires `age` and `age-keygen`. See the [first-property rehearsal](first-property.md) for the local and site recovery boundaries.

To build and activate a new candidate, choose a fresh lowercase tag.

```bash
bash scripts/security.sh candidate local-r7
bash scripts/security.sh approve local-r7 build
bash scripts/security.sh approve local-r7 security
bash scripts/security.sh up local-r7
bash scripts/security.sh test
```

A missing signature, amended manifest, altered material file or drifted image fails approval. On an activation failure the script attempts to restore a previous approved release. Use `bash scripts/security.sh rollback <prior-tag>` to explicitly activate a retained release under the same signed Compose contract. Rollback preserves volumes. Cross-version database migration and restoration require a separate compatibility plan.

```bash
umask 077
bash scripts/security.sh audit > .pilot/security/audit-checkpoint.json
bash scripts/security.sh audit .pilot/security/audit-checkpoint.json
bash scripts/security.sh down
```

For a meaningful truncation check, store the checkpoint copy under independent custody. The local collector and checkpoints share the Docker host for this rehearsal. `down` stops only this profile and retains its volumes.

## Site dependencies before guest use

- Replace the Bifrost/PMS simulator with the approved property/stay identity and check-in/out interfaces. Connect the staff IdP or hardware-backed enrollment process and use the actual native client relying-party configuration. Validate passkeys with representative staff devices.
- Issue service identities from managed property trust and test renewal and revocation. Route the room and device networks through property-managed firewall rules. Verify a representative gateway, hardware sensor freshness, and manual fallbacks. Keep locks and life-safety systems outside the pilot control scope.
- Put audit keys and independently retained checkpoints under separate custody, with a remote immutable retention target and monitored delivery. Keep signers on distinct managed identities and establish approved registry and deployment-runner access.
- Schedule an independent security review before real device pairing or real guest data. The local commissioning checks cover this trial configuration and simulated fixtures.
