# Pilot evidence for the roles in config/roles.json. Labels and scopes come from that registry.
def role_observation: {
  guest: ["Interactive", "Check in, submit and track a request, or set the room lamp. Checkout ends access.", "[Guest](/hotel/guest) · stay.joined, action.queued"],
  intake: ["Running workflow", "Validates the stay, records one case per request key, then hands it to review.", "[Live workflows](/hotel/activity) · case.received"],
  reviewer_agent: ["Live OpenAI", "Sees allowed tools for the assigned room. Proposes a service or a referral. The harness rechecks scope and commits the result.", "[Walkthrough](/hotel/overview) · review.started, review.tool_selected"],
  front_desk: ["Interactive", "Receives referrals, resolves them with a guest reply, chooses an allowed service, or offers a handoff.", "[Review](/hotel/review) · review.resolved, work.handoff_requested"],
  service_staff: ["Interactive", "Select a scoped demo identity. Claim, accept a named handoff, or complete a card for the covered service, floor and shift.", "[Staff](/hotel/housekeeping) · work.claimed, work.handoff_accepted, work.completed"],
  shift_supervisor: ["Actions covered by two roles", "Front Desk handles handoff and escalations. Property Operator changes the rehearsal clock. A separate supervisor grant and staffing console are pending.", "[Review](/hotel/review) · work.escalated, clock.rehearsed"],
  room_executor: ["Running worker", "Leases the command for its own room, checks readback, and reports a verified or unconfirmed result.", "[Live workflows](/hotel/activity) · action.completed, action.unconfirmed"],
  device_gateway: ["Simulated here", "The room worker applies the lamp to a simulator. Home Assistant is the intended device authority. An independent gateway has a separate lab.", "[Guest lamp control](/hotel/guest) · action.completed"],
  knowledge_publisher: ["Content served", "The harness serves reviewed Git wiki content. Publishing and approval happen in Git. A hotel editor and live publishing pipeline are pending.", "[Wiki views](/hotel/workspaces) · source content"],
  queue_watcher: ["Running workflow", "Checks due times and raises overdue work for review. The pilot has a scheduler. Staff push and an on-call escalation integration are pending.", "[Live workflows](/hotel/activity) · work.escalated"],
  property_operator: ["Rehearsal actions", "Issues or ends a demo stay and controls the rehearsal clock. The setup screen uses a local synthetic operator identity.", "[Walkthrough](/hotel/overview) · stay.invited, stay.ended, clock.rehearsed"],
  platform_operator: ["Release files ready", "Owns reviewed promotion and rollback. Private GitHub environment approvals, production runner and fleet rollout are pending.", "[Data & release](/hotel/data) · release design"],
  audit_reader: ["Separate audit lab", "Verifies protected audit evidence. Live workflows is the operational journal. A separate auditor identity and evidence export are pending.", "[Data & release](/hotel/data) · audit boundary"]
};
def role_rows($registry):
  role_observation as $observations
  | ["| Role | Status in this pilot | Responsibility | Where to see it |",
     "|---|---|---|---|"]
    + [$registry.roles | to_entries[] |
       ($observations[.key] // error("Missing dashboard evidence for role " + .key)) as $observation |
       "| **\(.value.label)** | \($observation[0]) | \($observation[1]) | \($observation[2]) |"];
def role_catalog($registry):
  [($registry.workspaces | to_entries[]) as $workspace |
    "### \($workspace.value)\n\n"
    + (role_rows($registry | .roles |= with_entries(select(.value.workspace == $workspace.key))) | join("\n"))]
  | join("\n\n");

def event_role_ids: {
  "stay.invited": "property_operator",
  "stay.joined": "guest",
  "stay.ended": "property_operator",
  "clock.rehearsed": "property_operator",
  "case.received": "intake",
  "review.started": "reviewer_agent",
  "review.tool_selected": "reviewer_agent",
  "review.dispatched": "reviewer_agent",
  "review.referred": "reviewer_agent",
  "review.resolved": "front_desk",
  "work.handoff_requested": "front_desk",
  "work.handoff_accepted": "service_staff",
  "work.claimed": "service_staff",
  "work.completed": "service_staff",
  "work.escalated": "queue_watcher",
  "action.queued": "guest",
  "action.completed": "room_executor",
  "action.unconfirmed": "room_executor"
};
def event_role_labels($registry):
  event_role_ids | map_values(. as $id | $registry.roles[$id].label // error("Unknown event role " + $id));
