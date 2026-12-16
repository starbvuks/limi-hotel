# Named identity rehearsal

The named desk uses WebAuthn passkeys for individual front desk, guest and staff accounts. It runs as its own Docker Compose project with property-local PostgreSQL and a separate audit store. The London stations and shared kitchen use their existing rehearsal profiles.

## Start

Use the Docker host and a current browser with a passkey provider. Start the desk with the same OpenAI key configuration as the [London walkthrough](london-demo.md). On the pilot Mac the launcher can read the configured Keychain item.

```sh
bash scripts/identity-desk.sh up
```

Open [the named desk](http://localhost:18861/hotel/guest) on the Docker host. The launcher is the host-side install step. First-use setup and the rehearsal below run entirely in the browser. Use the exact `localhost` URL because WebAuthn verifies the browser origin. Each tab keeps its own session in memory.

## Walk through the flow

1. **Front desk.** Open **Set up desk** and enter a synthetic display name and a username such as `pilot-desk`. Select **Create desk and passkey** and complete the browser prompt. An initialized desk opens to **Sign in**. If you cancel the first prompt, retry in the same tab within 10 minutes.
2. **First guest.** In **Stays**, select room **201**. Enter a synthetic name and a unique username, such as `pilot-guest-a`. Select **Admit guest** and **Open registration**. A separate tab opens with the invitation. Select **Register passkey** and complete the browser prompt.
3. **Second guest.** In the front-desk tab, admit a second named guest for room **201**. Both guests share the stay and have separate request histories.
4. **Staff.** In **Staff**, enter a synthetic employee name and username and choose a kitchen profile that is on duty. Select **Invite staff member**, then **Open registration** to register the staff passkey in a separate tab.
5. **Dispatch and completion.** In Guest A’s tab, request a bottle of still water. In the front desk’s **Task board**, filter by room **201** and expand the request to see the tools offered, the reviewer’s choice, and the routing evidence. The OpenAI reviewer chooses a route and the harness dispatches it. In the staff tab, select **Claim** and **Complete**. Guest A should see **Completed**. Guest B should still have an empty request list. The active tabs refresh their scoped views every 2.5 seconds.
6. **Revoke access.** Revoke the staff member from **Staff access** and confirm that their tab loses access. Check room 201 out under **Active stays** and confirm both guest tabs lose access, including any additional session opened for either guest. Use **Sign in with passkey** after a successful registration to test returning users. A returning guest still needs an active stay.

Use synthetic data. A receptionist checks the guest’s identity and entitlement to the stay before admission. Select another room to create a separate stay. For a second guest in an occupied room, select the room with its active stay. **Agents & releases** lists the registered roles and opens GitHub Actions and the property-board configuration. The task board reflects property work in PostgreSQL. The GitHub board configuration is for the separate operating and release projection.

## Authority and state

| Boundary | Implementation |
| --- | --- |
| Browser | FlowFuse Dashboard on Node-RED renders the forms. WebAuthn uses the browser’s passkey provider. The application receives a signed assertion and public key material. The device handles the user verification. |
| Registration | Local front desk admission binds a named guest to a stay. A staff invitation binds the employee to an existing property shift, floor and queue profile. Registration checks the exact origin, user verification, one-use challenge and one-use invitation. The loopback rehearsal launcher opts into first-use browser setup for a trusted host. One invitation can be outstanding and setup closes once the first operator enrolls. |
| Sessions | PostgreSQL stores hashed grants for up to 15 minutes. Each guest grant binds a person to a stay. Return visits reuse the guest's passkey after front desk admission. Checkout invalidates all stay grants and outstanding registration codes. Staff revocation disables the person’s grants and returns unfinished claims to the eligible queue. |
| Workflow | The harness authorizes queue access using the staff person's profile and shift. Work events retain the named principal ID. The security audit records a keyed pseudonym. Guests receive their own case snapshots. |
| Runtime | The dashboard publishes on loopback at port 18861. Its allowlisted HTTP routes forward to Caddy over TLS. The PostgreSQL databases, audit collector and reviewer stay on the property’s internal networks. |

This local rehearsal uses a synthetic staff directory, manual front desk admission, and local grant issuance. A first-property rollout still needs production workforce identity and recovery for lost passkeys, PMS/native guest identity and stay reconciliation, the real Bifrost integration, and independent per-person grants for the venue's shared kitchen. The named desk covers the normal automatic dispatch path. A named exception review UI and mobile enrolment remain separate work.

Run `bash scripts/identity-desk.sh check` to check the local ingress and `bash scripts/identity-desk.sh stop` to stop the desk while preserving its database and passkey registrations.
