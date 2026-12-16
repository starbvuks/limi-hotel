# Run the hotel pilot

Test Rooms **201** and **301** from one browser. The console uses synthetic stays, staff roles and lamps. Start with **Day · 14:45** in [Review](/hotel/review).

| Step | Where | What you should see |
|---|---|---|
| 1. Start a stay | [Guest](/hotel/guest) → **Check in · 201** | A stay is scoped to Room 201 on Floor 02. |
| 2. Run the intake agent | In **Guest intake agent**, enter **Could we get three clean towels?** and select **Send to intake** | A case ID appears with **Awaiting review**. Search that ID in **Live workflows** to see the model, tool choice and quantity. |
| 3. Release work | [Review](/hotel/review) → **Dispatch** | The reviewer creates a work order in Floor 02 housekeeping. |
| 4. Fulfil it | [Housekeeping](/hotel/housekeeping) → **Day · Floor 02** → **Claim**, then **Complete** | The guest sees **Completed**. Day Floor 03 cannot claim the job. |
| 5. Change rooms | **Check out**, then **Check in · 301** | Repeat on Floor 03. The previous stay’s controls are revoked. |

[Live workflows](/hotel/activity) shows each request’s latest recorded step, who triggered it, and the underlying event journal. [Build status](/hotel/build) shows which services are running and what still needs development. [Workspaces & tools](/hotel/workspaces) shows what the current guest can access. [System architecture](/hotel/architecture) and [Data & release](/hotel/data) show service placement and persistence.

To test handoff, claim a Floor 02 job in the day shift. In Review select **Overlap · 14:55**, choose **Offer to evening**, then select **Evening · 15:05**. In Housekeeping choose **Evening · Floors 02 and 03**, then **Accept** and **Complete**. The work order keeps its original deadline.
