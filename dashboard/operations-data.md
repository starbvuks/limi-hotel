## Storage and ownership

| Record | Authority and location | How it moves |
|---|---|---|
| Stay, case, work, claim, handoff and shift clock | Harness SQLite at `/data/hotel.db`, volume `limi-hotel-operations_harness-data` | The harness authorizes transitions and commits state before the clients see it. |
| Action queue, lease and observed state | Harness SQLite `actions` and `observations` | A room worker polls its own queue and reports actual observations. The guest gets the scoped context. |
| Events and tool decisions | SQLite `events` with increasing sequence IDs | Guest queries are filtered to one stay. Reviewer queries drive Live workflows. The console checkpoints the cursor and latest 40 projected rows in its own persistent volume. It resumes from the checkpoint and deduplicates by event sequence. |
| Guest request and reviewer decision | SQLite `cases`, `request_reviews`, `review_trace`, `case_responses` and linked `events` | The guest walkthrough shows the exact tools and allowed arguments offered to the reviewer, its validated selection, and the routing outcome. The journal records the model, tools, selection and outcome without free text. An interrupted review can be picked up again after its lease expires. |
| Room simulator state | Each room’s `/data/light.json`, separate 201 and 301 volumes | Room workers persist the desired simulated lamp and read it back. A commissioned Home Assistant installation would own actual device state. |
| Dashboard session | Node-RED local context in a separate dashboard volume | Keeps the single test stay across a dashboard restart. Checkout drops the session and closes it in the harness. |
| Synthetic grants | Git-ignored `.pilot/operations` files, mounted read-only for the services that need them | Node-RED sends each credential server-side. The browser receives scoped outcomes. |
| Workspace, tool, room and shift rules, wiki | Versioned manifests and Markdown in Git | The image contains the shared contracts. This local profile mounts a property config filtered to Rooms 201 and 301. |

### What survives a failure

Wiping the dashboard’s in-memory activity display only removes its local projection. The harness keeps the authoritative state in its volume. Replacing a room worker preserves the separate simulator volume and queued actions. A worker must acquire a valid lease before applying an action. A physical deployment also needs approved backup and restore, device fencing, and a tested host-failure plan.

### Three separate operating profiles

| Profile | What runs or was verified | Boundary |
|---|---|---|
| **This console** | Simulator for two rooms and two floors, synthetic shifts, live case and device events | Local operator access. The console assumes a trusted user on this Mac. It uses no staff passkeys or secure audit service. |
| **Secure two-room desk** | TLS edge, passkey staff login, stay revocation, floor and shift authorization and HMAC audit chain | Separate API-only rehearsal. Device writes are disabled. |
| **Room 201 device commissioning** | Separate Home Assistant adapter and verified readback path for one permitted room | Room 301 commissioning is outside the existing gateway’s authorization. |

### Release and rollback

The private release workflow builds the security image and software bill of materials on protected `main`, signs build provenance, and records the source commit and image digest. The independent deployment job verifies both against the approved workflow before activation. An earlier approved digest goes through the same gate for rollback. GitHub cloud signing and rollback still need the private Enterprise Cloud repository and runner.
