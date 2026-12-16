# Assemble the stock FlowFuse widgets with the existing pilot flow.
include "walkthrough";
include "roles";
$roles[0] as $role_registry |

(.[] | select(.id == "guest-page")) as $page |
(.[] | select(.id == "stay")) as $group |
(.[] | select(.id == "start201")) as $button |
(.[] | select(.id == "work-open")) as $table |
(.[] | select(.id == "guest-display")) as $change |
(.[] | select(.id == "review-work-read")) as $reader |
(.[] | select(.id == "towels-call")) as $request_call |
(.[] | select(.id == "towels-if")) as $guest_gate |
(.[] | select(.id == "approve-call")) as $approve |

def page($id; $name; $path; $icon; $order):
  $page + {id: $id, name: $name, path: $path, icon: $icon, order: $order};
def group($id; $name; $page_id; $width; $order):
  $group + {id: $id, name: $name, page: $page_id, width: $width, order: $order};
def markdown($id; $group_id; $content):
  {id: $id, type: "ui-markdown", z: "hotel", name: $id, group: $group_id,
   order: 1, width: 0, height: 0, content: $content, x: 875, y: 1190, wires: [[]]};
def table($id; $group_id; $lookups):
  $table + {id: $id, name: $id, group: $group_id, order: 1, maxrows: 10, showSearch: true,
   columns: [$lookups[] | {key: .[0], title: .[1], type: "text", keyType: "key", align: "start", width: ""}]};
def output($id; $name; $expression; $target):
  $change + {id: $id, name: $name, rules: [{t: "set", p: "payload", pt: "msg", to: $expression, tot: "jsonata"},
    {t: "delete", p: "headers", pt: "msg"}, {t: "delete", p: "body", pt: "msg"},
    {t: "delete", p: "filename", pt: "msg"}],
    x: 610, y: 1120, wires: [[$target]]};
def read($id; $path; $auth):
  $reader + {id: $id, name: $path, rules: [
    {t: "set", p: "call", pt: "msg", to: $id, tot: "str"},
    {t: "set", p: "method", pt: "msg", to: "GET", tot: "str"},
    {t: "set", p: "url", pt: "msg", to: ("http://harness:8777" + $path), tot: "str"},
    {t: "set", p: "auth", pt: "msg", to: $auth, tot: "str"},
    {t: "delete", p: "body", pt: "msg"}
  ]};

def workflow_stages: {
  "agent.started": ["Choosing a tool", "Guest intake · model", "Guest intake"],
  "agent.tool_selected": ["Tool and arguments validated", "Harness · tool validation", "Guest intake"],
  "agent.case_created": ["Awaiting review", "Guest intake · case submitted", "Hotel request"],
  "agent.no_action": ["No case created", "Harness · intake ended", "Guest intake"],
  "case.cancelled": ["Cancelled", "Harness · Stay ended", "Hotel request"],
  "case.received": ["Awaiting review", "Guest · Request submitted", "Hotel request"],
  "work.queued": ["Waiting for staff", "Harness · Work queued", "Hotel request"],
  "review.started": ["Reviewing", "Reviewer agent · Model", "Hotel request"],
  "review.tool_selected": ["Tool proposed", "Reviewer agent · Tool choice", "Hotel request"],
  "review.referred": ["With front desk", "Reviewer agent · Refer", "Hotel request"],
  "review.resolved": ["Completed by front desk", "Front desk · Resolve", "Hotel request"],
  "review.dispatched": ["Waiting for staff", "Reviewer agent · Auto-dispatch", "Hotel request"],
  "work.claimed": ["Claimed by staff", "Staff · Claim", "Hotel request"],
  "work.handoff_requested": ["Waiting for shift handoff", "Reviewer · Offer handoff", "Hotel request"],
  "work.handoff_accepted": ["Accepted by next shift", "Staff · Accept", "Hotel request"],
  "work.escalated": ["Overdue · escalated to review", "Harness · deadline check", "Hotel request"],
  "work.completed": ["Completed by staff", "Staff · Complete", "Hotel request"],
  "action.queued": ["Waiting for room worker", "Guest · lamp control", "Room action"],
  "action.capability_missing": ["Capability unavailable", "Harness · capability check", "Room action"],
  "action.completed": ["Readback verified", "Room worker · simulator", "Room action"],
  "action.unconfirmed": ["Readback unconfirmed", "Room worker · simulator", "Room action"]
};

map(
  select(.id != "start202" and .id != "towels") |
  if .id == "desk" then .name = "LIMI Hotel Operations" | .navigationStyle = "fixed"
  elif .id == "theme" then
    .colors = {surface: "#ffffff", primary: "#195456", bgPage: "#edf3f5", groupBg: "#ffffff", groupOutline: "#c9d7df"}
  elif .id == "staff-page" then .name = "Staff" | .order += 1
  elif .id == "guest-page" or .id == "review-page" then .order += 1
  elif .id == "handoffs" then .order = 3
  elif .id == "active-work" then .order = 4
  elif .id == "claims" or .id == "staff-incoming" then .width = 6
  elif .id == "session-buttons" then .wires |= map(map(select(. != "towels")))
  elif .id == "services" or .id == "progress" then .order += 1
  elif .id == "save-guest" or .id == "clear-stay" or .id == "expired" then .wires[0] += ["ops-agent-reset"]
  elif .id == "guest-ready" then .wires[0] += ["ops-context-read"]
  elif .id == "empty-guest" then .wires[0] += ["ops-context-table"]
  elif .id == "guest-history" then
    .columns = (table(""; ""; [["request","Request"],["phase","Status"],["response","Front desk reply"],["id","Case ID"]]).columns)
  elif .id == "guest-display" then .rules[0].to =
    "[payload.cases.{\"id\":id,\"request\":request ? request : \"Earlier request\",\"response\":response,\"phase\":status = \"completed\" ? \"Completed\" : status = \"cancelled\" ? \"Cancelled\" : review = \"front_desk\" ? \"With front desk\" : delivery = \"handoff_pending\" ? \"Shift handoff in progress\" : delivery = \"claimed\" ? \"Staff claimed\" : delivery = \"escalated\" ? \"Overdue · with front desk\" : status = \"in_progress\" ? \"Sent to staff\" : \"Received · awaiting review\"}]"
  elif .id == "review-table" then
    .name = "Front desk cases" | .label = "Front desk cases" | .wires = [[]] |
    .columns = (table(""; ""; [["id","Case ID"],["room","Room"],["request","Request"],["reason","Reason"],["queue","Queue"],["services","Dispatch options"]]).columns)
  elif .id == "review-public" then .rules[0].to =
    "[payload.cases[review = \"front_desk\"].{\"id\":id,\"room\":room,\"request\":request,\"reason\":$replace(reason, \"_\", \" \"),\"queue\":queue,\"services\":$join(available_services, \", \")}]"
  elif .id == "reviews" then .name = "Front desk"
  elif .id == "work-open" or .id == "staff-open" or .id == "staff-claimed" or .id == "staff-accept" then
    (.columns[] | select(.key == "quantity")) |= (.key = "request" | .title = "Request") |
    .columns += (table(""; ""; [["queue","Queue"]]).columns)
  elif .id == "work-open-public" or .id == "staff-open-public" or .id == "staff-claimed-public" or .id == "staff-accept-public" then
    .rules[0].to |= sub("\"quantity\":quantity"; "\"request\":request ? request : \"Earlier request\",\"queue\":queue")
  elif .id == "refresh" then .wires[0] |= (map(select(. != "review-read")) + ["ops-health-read"])
  elif .id == "http-result" or .id == "report-error" then .wires[-1] += ["ops-health-guard", "ops-agent-error", "ops-relay"]
  elif .id == "review-read" then
    (.rules[] | select(.p == "url")) |=
      (.to = "\"http://harness:8777/v1/status?wait=4&after=\" & (cursor ? cursor : 0)")
  elif .id == "success" then
    .wires[4] = ["ops-relay"] |
    .rules[-1] as $fallback |
    .rules[-1] = {t: "eq", v: "ops-context-read", vt: "str"} |
    .rules += [
      {t: "eq", v: "ops-hotel-wiki-read", vt: "str"},
      {t: "eq", v: "ops-room-wiki-read", vt: "str"},
      {t: "eq", v: "ops-health-read", vt: "str"},
      {t: "eq", v: "ops-agent-intake", vt: "str"},
      $fallback
    ] |
    .wires[-1] = ["ops-context-guard"] |
    .wires += [["ops-hotel-wiki-copy"], ["ops-room-wiki-copy"], ["ops-health-ready"], ["ops-agent-snapshot"], ["action-notice"]] |
    .outputs = (.rules | length)
  else . end
) +
[
  page("ops-home"; "Overview"; "/overview"; "view-dashboard-outline"; 1),
  page("ops-activity"; "Live workflows"; "/activity"; "timeline-clock-outline"; 5),
  page("ops-system"; "System architecture"; "/architecture"; "sitemap-outline"; 7),
  page("ops-workspaces"; "Workspaces & tools"; "/workspaces"; "layers-triple-outline"; 8),
  page("ops-data"; "Data & release"; "/data"; "database-outline"; 9),
  page("ops-build"; "Build status"; "/build"; "clipboard-check-outline"; 10),
  page("ops-role-catalog"; "Roles & handoffs"; "/roles"; "account-group-outline"; 6),
  group("ops-start-group"; "Rehearsal guide"; "ops-home"; 8; 1),
  group("ops-now-group"; "Runtime"; "ops-home"; 4; 2),
  group("ops-relay-group"; "Activity feed"; "ops-activity"; 12; 1),
  group("ops-tracker-group"; "Recent workflow runs"; "ops-activity"; 12; 2),
  group("ops-events-group"; "Execution journal"; "ops-activity"; 12; 3),
  group("ops-systems-group"; "Architecture and deployment"; "ops-system"; 12; 1),
  group("ops-role-flow-group"; "Follow the workflow"; "ops-role-catalog"; 12; 1),
  group("ops-role-catalog-group"; "Role registry and pilot evidence"; "ops-role-catalog"; 12; 2),
  group("ops-roles-group"; "Routing and authority"; "ops-workspaces"; 12; 1),
  group("ops-context-group"; "Live guest context"; "ops-workspaces"; 12; 2),
  group("ops-wiki-hotel-group"; "Hotel wiki"; "ops-workspaces"; 6; 3),
  group("ops-wiki-room-group"; "Room wiki"; "ops-workspaces"; 6; 4),
  group("ops-storage-group"; "Storage, recovery and release"; "ops-data"; 12; 1),
  group("ops-build-group"; "Pilot scope and remaining work"; "ops-build"; 12; 1),
  group("ops-agent-group"; "Send a request"; "guest-page"; 12; 2),
  markdown("ops-start"; "ops-start-group"; $overview),
  markdown("ops-system-doc"; "ops-systems-group"; $architecture),
  markdown("ops-role-flow"; "ops-role-flow-group"; "**Service request.** In [Walkthrough](/hotel/overview), check in and ask for a configured service. Intake records a case. The OpenAI Reviewer Agent proposes dispatch or referral. The harness validates the proposal and moves committed work to the queue. Claim and complete as Service Staff, then check guest status. Search the case ID in the [live journal](/hotel/activity) to see the role attached to each event.\n\n**Exception.** Ask for something without an approved service. In [Review](/hotel/review) find the referral and reply or choose a configured route. Work left open beyond its deadline is surfaced by Queue Watcher. Front Desk can offer a named handoff and the next eligible staff member accepts it.\n\n**Device action.** Set the lamp on [Guest](/hotel/guest), then see the Room Executor's verified or unconfirmed result in the journal. The London demo applies the command to a simulator.\n\n[System architecture and coverage](/hotel/architecture)"),
  markdown("ops-role-catalog-widget"; "ops-role-catalog-group"; role_catalog($role_registry)),
  markdown("ops-workspace-doc"; "ops-roles-group"; $workspaces),
  markdown("ops-data-doc"; "ops-storage-group"; $data),
  markdown("ops-build-doc"; "ops-build-group"; $build),
  (markdown("ops-health"; "ops-now-group"; "### {{ msg.payload || 'Connecting to the harness…' }}") | .order = 1),
  (markdown("ops-cases"; "ops-now-group"; "- **{{ msg.payload?.review ?? '—' }}** awaiting review\n- **{{ msg.payload?.progress ?? '—' }}** in progress\n- **{{ msg.payload?.complete ?? '—' }}** completed") | .order = 2),
  markdown("ops-relay-card"; "ops-relay-group"; "**{{ msg.payload?.phase ?? 'Connecting' }}** · Last event **{{ msg.payload?.cursor ?? 0 }}** · Recovered **{{ msg.payload?.recovered ?? 0 }}** events on the last reconnect\n\nTo rehearse a disconnect, pause here, send a request on [Guest](/hotel/guest), then come back and resume."),
  ($button + {id: "ops-relay-pause", name: "Pause feed", label: "Pause feed", icon: "pause", group: "ops-relay-group",
    order: 2, payload: "", topic: "pause", x: 165, y: 1450, wires: [["ops-relay"]]}),
  ($button + {id: "ops-relay-resume", name: "Resume feed", label: "Resume feed", icon: "play", group: "ops-relay-group",
    order: 3, payload: "", topic: "resume", x: 165, y: 1490, wires: [["ops-relay"]]}),
  {id: "ops-relay-tick", type: "inject", z: "hotel", name: "Keep at most one event read open",
    props: [{p: "topic", v: "relay-tick", vt: "str"}], once: true, onceDelay: 1, repeat: "1",
    x: 165, y: 1530, wires: [["ops-relay"]]},
  {id: "ops-relay", type: "function", z: "hotel", name: "Resume the journal from its last saved event",
    outputs: 3, x: 500, y: 1490, wires: [["ops-relay-card"], ["review-read"], ["ops-events-cursor", "review-public", "ops-case-count"]],
    func: "const checkpoint = flow.get('opsCheckpoint', 'stay');
const cursor = checkpoint?.cursor ?? 0;
const feed = context.get('feed') ?? { phase: 'Connecting', ticket: null, recovered: 0 };
let read = null;
let batch = null;

if (msg.relayApplied && msg.relayTicket === feed.ticket) {
    feed.ticket = null;
    if (feed.phase === 'Catching up') feed.recovered += msg.receivedCount;
    if (feed.phase !== 'Paused' && msg.receivedCount < 100) feed.phase = 'Live';
} else if (msg.call === 'review-status') {
    if (!feed.ticket || msg.relayTicket !== feed.ticket) return;
    if (feed.phase === 'Paused') {
        feed.ticket = null;
    } else if (msg.error || msg.statusCode < 200 || msg.statusCode >= 300 || !Array.isArray(msg.payload?.events)) {
        if (feed.phase === 'Live') feed.recovered = 0;
        feed.phase = 'Reconnecting';
        feed.ticket = null;
    } else {
        if (feed.phase === 'Reconnecting') feed.phase = 'Catching up';
        msg.receivedCount = msg.payload.events.length;
        batch = msg;
    }
} else if (msg.topic === 'pause') {
    feed.phase = 'Paused';
} else if (msg.topic === 'resume') {
    if (feed.phase !== 'Paused') return;
    feed.phase = 'Catching up';
    feed.recovered = 0;
} else if (msg.topic !== 'relay-tick' || feed.ticket || feed.phase === 'Paused') {
    return;
}

if (!feed.ticket && (msg.topic === 'resume' || msg.topic === 'relay-tick')) {
    feed.ticket = msg._msgid;
    read = { relayTicket: feed.ticket, cursor };
}
context.set('feed', feed);
return [{ payload: { phase: feed.phase, cursor, recovered: feed.recovered } }, read, batch];"},
  markdown("ops-tracker-help"; "ops-tracker-group"; "The [Guest](/hotel/guest) form files a case. The model-backed reviewer dispatches to a configured queue or refers it to the front desk. A room worker executes lamp commands. Search a workflow ID in the execution journal."),
  (table("ops-tracker"; "ops-tracker-group"; [["room","Room"],["kind","Workflow"],["stage","Latest recorded step"],["role","Owning role"],["root","Workflow ID"]]) | .order = 2 | .maxrows = 5),
  markdown("ops-events-help"; "ops-events-group"; "The latest 40 committed events, newest first. Search a role name to see the steps attributed to it, or search a case ID to follow the full handoff. [Role registry](/hotel/roles). Search an action ID for lamp readback. A `tool.trace` row records harness tool handling."),
  (table("ops-events"; "ops-events-group"; [["seq","Seq"],["time","UTC"],["room","Room"],["event","Event"],["role","Owning role"],["actor","Step or staff identity"],["operation","Operation ID"],["related","Related case ID"],["evidence","Evidence"]]) | .order = 2),
  (markdown("ops-context-help"; "ops-context-group"; "Check in on Guest to see the harness’s current area, allowed tools and read-only sensor values for that stay. Checking out clears the view.") | .order = 1),
  (table("ops-context-table"; "ops-context-group"; [["kind","Type"],["name","Contract"],["value","Value or result"],["quality","Freshness"]]) | .order = 2),
  markdown("ops-hotel-wiki"; "ops-wiki-hotel-group"; "{{ msg.payload || 'Loading the hotel wiki from the harness…' }}"),
  markdown("ops-room-wiki"; "ops-wiki-room-group"; "{{ msg.payload || 'Loading the room wiki from the harness…' }}"),
  markdown("ops-agent-help"; "ops-agent-group"; "Enter a request for your stay. Follow it under **Your requests** or [Live workflows](/hotel/activity). Use synthetic guest details in this pilot."),
  {id: "ops-agent-form", type: "ui-form", z: "hotel", name: "Free-text intake", group: "ops-agent-group",
   order: 2, width: 0, height: 0, label: "", options: [{label: "Your request", key: "message", type: "text", required: true}],
   formValue: {message: ""}, submit: "Send request", cancel: "Clear", resetOnSubmit: true, passthru: false,
   topic: "", topicType: "str", dropdownOptions: [], x: 160, y: 1310, wires: [["ops-agent-gate"]]},
  (markdown("ops-agent-feedback"; "ops-agent-group"; "{{ msg.payload || '' }}") | .order = 3),
  ($guest_gate + {id: "ops-agent-gate", name: "Require an active guest stay for intake",
    x: 390, y: 1310, rules: [{t: "true"}, {t: "else"}], outputs: 2, wires: [["ops-agent-call"], ["ops-agent-no-stay"]]}),
  ($request_call + {id: "ops-agent-call", name: "Create a durable guest case", x: 680, y: 1310,
    wires: [["authorize", "ops-agent-wait"]]} |
    (.rules[] | select(.p == "call")).to = "ops-agent-intake" |
    (.rules[] | select(.p == "url")) |= (.to = "http://harness:8777/v1/requests" | .tot = "str") |
    (.rules[] | select(.p == "body")).to = "{\"message\":payload.message,\"key\":_msgid}" |
    .rules += [{t: "set", p: "sessionId", pt: "msg", to: "$flowContext(\"guest\",\"stay\").stay", tot: "jsonata"},
      {t: "set", p: "requestTimeout", pt: "msg", to: "16000", tot: "num"}]),
  {id: "ops-agent-snapshot", type: "switch", z: "hotel", name: "Show only the current stay’s intake result",
    property: "call = \"ops-agent-intake\" and $exists(sessionId) and sessionId = $flowContext(\"guest\",\"stay\").stay",
    propertyType: "jsonata", rules: [{t: "true"}], checkall: "false", outputs: 1, x: 410, y: 1350,
    wires: [["ops-agent-result"]]},
  {id: "ops-agent-error", type: "switch", z: "hotel", name: "Show intake errors for the current stay",
    property: "call = \"ops-agent-intake\" and $exists(sessionId) and sessionId = $flowContext(\"guest\",\"stay\").stay",
    propertyType: "jsonata", rules: [{t: "true"}], checkall: "false", outputs: 1, x: 405, y: 1390,
    wires: [["ops-agent-transport"]]},
  output("ops-agent-no-stay"; "Explain that a stay is required"; "\"Check in before sending a request.\""; "ops-agent-feedback"),
  output("ops-agent-reset"; "Clear intake feedback when the stay changes"; "\"\""; "ops-agent-feedback"),
  output("ops-agent-wait"; "Show that intake is saving the request"; "\"Submitting your request…\""; "ops-agent-feedback"),
  output("ops-agent-transport"; "Show intake availability safely";
    "payload.error = \"message_required\" ? \"Enter a request of up to 500 characters.\" : \"Intake could not confirm the result. Check **Your requests** before trying again.\"";
    "ops-agent-feedback"),
  output("ops-agent-result"; "Show the committed case";
    "payload.id ? \"Case submitted for review · \" & payload.id : \"Check Your requests to confirm submission.\"";
    "ops-agent-feedback"),
  {id: "ops-front-desk-form", type: "ui-form", z: "hotel", name: "Resolve or dispatch a referred case", group: "reviews",
   order: 2, width: 0, height: 0, label: "", options: [
     {label: "Case ID", key: "id", type: "text", required: true},
     {label: "Service ID to dispatch", key: "service", type: "text", required: false},
     {label: "Guest reply to resolve", key: "message", type: "text", required: false}],
   formValue: {id: "", service: "", message: ""}, submit: "Save", cancel: "Clear", resetOnSubmit: false, passthru: false,
   topic: "", topicType: "str", dropdownOptions: [], x: 160, y: 1400, wires: [["ops-front-desk-gate"]]},
  ($guest_gate + {id: "ops-front-desk-gate", name: "Require exactly one front desk action", x: 390, y: 1400,
    property: "(($length($trim(payload.service ? payload.service : \"\")) > 0) != ($length($trim(payload.message ? payload.message : \"\")) > 0))",
    rules: [{t: "true"}, {t: "else"}], outputs: 2, wires: [["ops-front-desk-call"], ["ops-front-desk-invalid"]]}),
  ($approve + {id: "ops-front-desk-call", name: "Dispatch or resolve with reviewer grant", x: 650, y: 1400} |
    (.rules[] | select(.p == "call")).to = "approve" |
    (.rules[] | select(.p == "url")).to =
      "\"http://harness:8777/v1/cases/\" & $encodeUrlComponent($trim(payload.id)) & ($trim(payload.service ? payload.service : \"\" ) ? \"/approve\" : \"/resolve\")" |
    (.rules[] | select(.p == "body")).to = "{\"service\":$trim(payload.service ? payload.service : \"\" ),\"message\":$trim(payload.message ? payload.message : \"\" )}"),
  output("ops-front-desk-invalid"; "Explain how to handle a referred case";
    "\"Enter a service ID to dispatch, or write a guest reply to resolve.\""; "ops-front-desk-feedback"),
  (markdown("ops-front-desk-feedback"; "reviews"; "{{ msg.payload || '' }}") | .order = 3),
  (read("ops-context-read"; "/v1/context"; "guest") |
    .rules += [{t: "set", p: "sessionId", pt: "msg", to: "$flowContext(\"guest\",\"stay\").stay", tot: "jsonata"}]),
  read("ops-health-read"; "/health"; "public"),
  read("ops-hotel-wiki-read"; "/v1/wiki?page=hotel"; "reviewer"),
  read("ops-room-wiki-read"; "/v1/wiki?page=room"; "reviewer"),
  {id: "ops-wiki-start", type: "inject", z: "hotel", name: "Load the versioned wiki on start",
    props: [{p: "payload"}], once: true, onceDelay: 1, repeat: "", crontab: "", payload: "", payloadType: "date",
    x: 160, y: 1240, wires: [["ops-hotel-wiki-read", "ops-room-wiki-read"]]},
  (output("ops-context-guard"; "Keep context for the current stay"; "payload"; "ops-context-copy") |
    .type = "switch" | del(.action, .property, .from, .to, .reg) |
    .property = "$exists(sessionId) and sessionId = $flowContext(\"guest\",\"stay\").stay" |
    .propertyType = "jsonata" | .rules = [{t: "true"}] | .outputs = 1 | .checkall = "false"),
  output("ops-context-copy"; "Project safe guest context";
    "$append([{\"kind\":\"Workspace\",\"name\":\"Guest room\",\"value\":payload.room & \" · \" & payload.area,\"quality\":\"context v\" & $string(payload.context_version)}], $append([payload.tools.{\"kind\":\"Tool\",\"name\":$,\"value\":\"Allowed\"}], $each(payload.sensors, function($sensor, $name) {{\"kind\":\"Sensor\",\"name\":$name,\"value\":$exists($sensor.value) and $sensor.value != null ? ($sensor.unit = \"open\" ? ($sensor.value ? \"Open\" : \"Closed\") : $string($sensor.value) & ($sensor.unit ? \" \" & $sensor.unit : \"\")) : \"—\",\"quality\":$sensor.status}})))";
    "ops-context-table"),
  output("ops-hotel-wiki-copy"; "Show the hotel wiki"; "$trim($replace(payload.content, /^#[^\\n]*\\n/, \"\"))"; "ops-hotel-wiki"),
  output("ops-room-wiki-copy"; "Show the room wiki"; "$trim($replace(payload.content, /^#[^\\n]*\\n/, \"\"))"; "ops-room-wiki"),
  {id: "ops-health-guard", type: "switch", z: "hotel", name: "Show failed harness probes", property: "call",
    propertyType: "msg", rules: [{t: "eq", v: "ops-health-read", vt: "str"}],
    checkall: "false", outputs: 1, x: 615, y: 1200, wires: [["ops-health-ready"]]},
  output("ops-health-ready"; "Show real harness response"; "payload.ok ? \"Harness online\" : \"Harness unavailable\""; "ops-health"),
  output("ops-case-count"; "Summarize the reviewer projection";
    "{\"review\":$count(payload.cases[status = \"received\"]),\"progress\":$count(payload.cases[status = \"in_progress\"]),\"complete\":$count(payload.cases[status = \"completed\"])}";
    "ops-cases"),
  (output("ops-events-cursor"; "Advance the event cursor and retain recent rows";
    "($checkpoint := $flowContext(\"opsCheckpoint\", \"stay\"); $old := $checkpoint.cursor ? $checkpoint.cursor : 0; $prior := $checkpoint.rows ? $checkpoint.rows : []; $new := [payload.events[seq > $old].{\"seq\":seq,\"time\":$fromMillis($floor(at * 1000), \"[H01]:[m01]:[s01]\"),\"room\":room ? room : \"Property\",\"event\":kind,\"staff\":data.staff,\"operation\":data.id ? data.id : data.operation,\"related\":data.case,\"evidence\":kind = \"agent.tool_selected\" ? data.tool & \" · quantity \" & $string(data.quantity) & \" · \" & data.model : kind = \"agent.started\" ? data.model :
      kind = \"review.started\" ? (data.tools[0] ? data.model & \" · Offered: \" & $join(data.tools.tool, \", \") : data.model) :
      kind = \"review.tool_selected\" ? data.tool & \" · \" & data.argument & \" = \" & data.value : kind = \"review.dispatched\" ? data.tool & \" · \" & data.queue : kind = \"review.referred\" ? data.queue & \" · \" & data.reason : data.outcome ? data.outcome & (data.tool ? \" · \" & data.tool : \"\") : $exists(data.verified) ? (data.verified ? \"Verified · \" : \"Unconfirmed · \") & $string(data.observed) : data.phase ? data.phase : data.reason}]; $all := $append($prior, $new); [$all[[$max([0, $count($all) - 40])..($count($all) - 1)]]])";
    "ops-label-events") |
    .rules = ([{t: "set", p: "receivedCursor", pt: "msg", to: "payload.cursor", tot: "msg"}] + .rules + [
      {t: "set", p: "#:(stay)::opsCheckpoint", pt: "flow", to: "{\"cursor\":receivedCursor,\"rows\":payload}", tot: "jsonata"},
      {t: "set", p: "relayApplied", pt: "msg", to: "true", tot: "bool"},
      {t: "set", p: "payload", pt: "msg", to: "$reverse(payload)", tot: "jsonata"}
    ]) | .wires[0] += ["ops-relay"]),
  (output("ops-label-events"; "Label the recorded workflow steps";
    ("($steps := " + (workflow_stages | tojson) + "; $owners := " + (event_role_labels($role_registry) | tojson) + ";
      $events := payload;
      [payload.(
        $labels := $lookup($steps, event);
        $operation := operation;
        $case := related ? related : $events[operation = $operation and $exists(related)][0].related;
        $actor := event = \"case.received\" and $exists($events[event = \"agent.case_created\" and related = $operation][0]) ? \"Guest intake · case submitted\" : $labels[1];
        $owner := event = \"review.dispatched\" and $substringBefore(evidence, \" · \") = \"case.approve\" ? \"Front Desk\" :
          event = \"stay.ended\" and evidence = \"expired\" ? \"Queue Watcher\" : $lookup($owners, event);
        $merge([$, {\"related\":$case,\"root\":$case ? $case : $operation,\"role\":$owner ? $owner : \"—\",
          \"stage\":$labels[0],\"actor\":staff ? staff : $actor ? $actor : \"Harness · journal\",\"kind\":$labels[2]}])
      )])");
    "ops-events") | .wires[0] += ["ops-latest-workflow"]),
  output("ops-latest-workflow"; "Keep the latest stage for each visible workflow";
    "($runs := payload[$exists(stage) and $exists(root)]; [$distinct($runs.root).($id := $; $runs[root = $id][0])])";
    "ops-tracker")
] | walkthrough
