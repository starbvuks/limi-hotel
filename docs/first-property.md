# First property rehearsal on our lab

This Mac is the first commissioning property. The three Compose projects remain isolated, and each serves a distinct check.

| Rehearsal | Use it for | Scope |
| --- | --- | --- |
| [Guest and staff dashboard](http://127.0.0.1:18782/hotel/guest) | Check in, request towels, dispatch, claim, complete and verify a lamp change | Room 201. Stock FlowFuse Dashboard and a real, isolated Home Assistant instance with fixture entities. Synthetic role selector. |
| [Two-floor dashboard](http://127.0.0.1:18780/hotel/guest) | Floor assignment and shift handoff | Rooms 201, 202 and 301. Synthetic identities and room devices. |
| `limi-hotel-security` | Passkeys, revocation, scopes, verified room actions, audit and signed releases | Authenticated APIs with software passkeys and a Bifrost simulator, separate from both dashboards. |

### Click through the guest and staff flow

1. In [Guest](http://127.0.0.1:18782/hotel/guest), choose **Check in · 201**. Select **Request 2 towels** and **Lamp on**. The lamp should report a verified result.
2. In [Review](http://127.0.0.1:18782/hotel/review), use **Day · 14:45** and click **Dispatch** for Room 201.
3. In [Housekeeping](http://127.0.0.1:18782/hotel/housekeeping), pick **Day · Floor 02**, then **Claim** and **Complete**. Return to Guest, confirm **Completed**, and check out.

The [two-floor walkthrough](shift-rehearsal.md) covers a wrong-floor claim, shift handoff and job escalation.

### Recheck the local property

```bash
cd /Users/s/Documents/Codex/2026-12-15/limi-hotel--pilot
bash scripts/first-property.sh check
```

This verifies the dashboard endpoints, commissioning fixture availability, the authenticated security flow, and an encrypted offline recovery drill. Recovery uses `age`, writes encrypted database copies under `.pilot/security/recovery/`, verifies the audit chain against its retained prefix, and checks in a disposable copy that work survives while recovered credentials and pending device commands are cleared. The lab recovery key lives in macOS Keychain. A Linux rehearsal can supply an age identity through `HOTEL_RECOVERY_IDENTITY_FILE` mounted from its secret store. Measure recovery time and data loss during real restore commissioning. This drill covers the operational and audit databases. Home Assistant volume restoration remains a separate gate.

After a local stop, run `bash scripts/first-property.sh up local-r6` to start the signed lab release and its walkthroughs. On a clean machine use the [security commissioning guide](security-commissioning.md) to build and approve a local release first. The private catalog and its installer URL still need an authorized hosting and release target.

### Connect the first real floor

| Gate | Ready to rehearse in the lab | Input or integration required for site commissioning |
| --- | --- | --- |
| Guest and staff identity | Room-bound guest grants, expiry, checkout and individual passkey enforcement | Approved Bifrost issuer, PMS or front-desk stay events and a staff directory with shift/role mappings. Connect the actual guest and staff clients to authenticated APIs, then verify enrollment with representative devices. |
| Device boundary | Home Assistant fixture with separate room worker, zone gateway and verified lamp read-back | One floor's room/area IDs and equipment register, approved device network and installer. Start read-only, verify freshness and fallbacks, then enable one approved control. |
| Deployment and recovery | Signed local release, protected audit collector and encrypted database restore drill | Dedicated Linux target and private release hosting, managed service certificates and independent signing identities. Configure immutable off-host audit retention, encrypted backups and recovery of both application state and Home Assistant. |
| Staff operation and guest safety | Work acceptance, floor boundary and handoff through a simulated shift | Named duty owners, outage procedures, local manual controls, guest-data retention approval and independent security review before the first guest stay. |

### Floor plan plugin handoff

The lab includes an illustrative [floor SVG](../commissioning/floorplan/floor-02.svg) and [read-only ha-floorplan card](../commissioning/floorplan/card.yaml). The stock plugin renders Home Assistant state for the room lamp and temperature. The sample is prepared for import. The isolated Home Assistant instance is private and the plugin has yet to be installed there. [ha-floorplan usage](https://experiencelovelace.github.io/ha-floorplan/docs/usage/)

For the founder walkthrough, get one approved floor drawing or room sketch and the corresponding areas/entity register. Replace the geometry while retaining verified room IDs and stable marker IDs. Import the approved SVG into a private operator dashboard and load the matching card after the plugin version and installation target are approved. Keep the card read-only and out of guest/staff role paths. Guest actions stay with the scoped room capability and gateway. No guest identity, occupancy feed or physical control is exposed by the sample.
