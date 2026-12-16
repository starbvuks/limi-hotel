# Two-floor shift rehearsal

Open the [Guest dashboard](http://127.0.0.1:18780/hotel/guest). It runs on the Mac that hosts the pilot. Use the sidebar to switch between **Guest**, **Review** and **Housekeeping**, or open the links below. Node-RED and FlowFuse Dashboard supply the controls and tables. The dashboard is a single-tester console with a shared synthetic stay and role selector.

| Simulated time | Day Floor 02 | Day Floor 03 | Evening |
| --- | --- | --- | --- |
| 14:45 Day | 201 and 202 | 301 | Off shift |
| 14:55 Overlap | 201 and 202 | 301 | 201, 202 and 301 |
| 15:05 Evening | Off shift | Off shift | 201, 202 and 301 |

## Walkthrough to run before the founder

1. In [Review](http://127.0.0.1:18780/hotel/review), select **Day · 14:45**. In [Guest](http://127.0.0.1:18780/hotel/guest), select **Check in · 201** and **Request 2 towels**.
2. In **Review**, select **Dispatch**, then **Try Floor 03 claim** in the scope-check table. Expect a blocked claim message. In [Housekeeping](http://127.0.0.1:18780/hotel/housekeeping), select **Day · Floor 03**. Its available jobs exclude Room 201. Select **Day · Floor 02** and **Claim**.
3. In **Review**, select **Overlap · 14:55**, then **Offer to evening**. Open work shows **Handoff pending**. The day worker retains the assignment until acceptance. The guest sees **Housekeeping handoff in progress**.
4. Select **Evening · 15:05**. In **Housekeeping**, select **Evening · Floors 02 and 03**. Under **Incoming handoffs**, select **Accept**. Select **Complete** in the claimed jobs. Return to **Guest**, confirm **Completed**, then check out.
5. Select **Day · 14:45** again, check into **301**, request towels and dispatch. The work shows Floor **03**, and Day Floor **03** can see it. To watch escalation, leave it unclaimed for 45 real seconds from dispatch. Review shows **escalated · overdue**. Claim and complete it as Day Floor 03, then check out. Changing the simulated clock does not advance that deadline.

Allow up to two seconds for the tables to refresh. Use one browser session for the walkthrough. The two-floor terminal replay below runs concurrent synthetic stays through the API.

## Room worker outage

Pick Room 301, check in and dispatch a towel order. Run these from the pilot directory:

```sh
bash scripts/shifts.sh stop room-301
```

In **Guest**, select **Lamp on**. The command stays pending. In **Housekeeping**, use the active identity that covers Floor 03 to claim and complete the order. The guest still receives **Completed**. Bring the worker back and watch the lamp status become verified.

```sh
bash scripts/shifts.sh start room-301
```

## What runs on each side

| Component | Pilot placement and authority |
| --- | --- |
| Property harness and PostgreSQL volume | Owns stay assignment, staff scope, the work queue, deadlines, and the event cursor. Mutations and their events commit together. |
| Day and evening staff | Three synthetic fixed grants. Each request checks the grant against the current simulated shift and the work order's floor. The reviewer offers a transfer, and only the named authorized recipient can accept it. |
| Room worker | Rooms 201, 202 and 301 have separate containers, room grants and simulator volumes. The worker handles only that room's controls and observations. |
| Guest and staff dashboard | Three stock dashboard pages call the harness and poll for updates. The guest event feed omits staff identity. |
| Deadline scheduler | Reads persistent deadlines independently of client writes. Records escalation once per work order. A deadline breach preserves a claimed owner's assignment. |

## Start, replay or stop

```sh
cd /Users/s/Documents/Codex/2026-12-15/limi-hotel--pilot
bash scripts/shifts.sh up
bash scripts/shifts.sh demo
bash scripts/shifts.sh ps
bash scripts/shifts.sh stop
```

The automated replay takes about a minute. Before running it, check out browser stays and finish any open rehearsal work. It checks two floor queues, blocked claims, offer and recipient acceptance, deadline preservation, guest status during a room-worker stop, device verification after recovery and checkout revocation. Stopping the rehearsal preserves its data.

This is a local founder demo with fixed rehearsal times, synthetic identities and simulated room devices. Site commissioning still needs staff attendance and roster integration, real Bifrost grants, the hotel check-in system, a scoped device gateway, native apps, and a recovery and access review with the property. See the [founder commissioning gates](founder-review.md) and [technical maps](maps/README.md).
