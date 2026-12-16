# Assemble the stock FlowFuse widgets with the existing pilot flow.
include "walkthrough";

(.[] | select(.id == "guest-page")) as $page |
(.[] | select(.id == "stay")) as $group |
(.[] | select(.id == "work-open")) as $table |
(.[] | select(.id == "guest-display")) as $change |
(.[] | select(.id == "review-work-read")) as $reader |
(.[] | select(.id == "towels-call")) as $towels |
(.[] | select(.id == "towels-if")) as $guest_gate |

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
  "agent.case_created": ["Awaiting review", "Guest intake · case submitted", "Towel request"],
  "agent.no_action": ["No case created", "Harness · intake ended", "Guest intake"],
  "case.received": ["Awaiting review", "Guest · button", "Towel request"],
  "work.queued": ["Waiting for staff", "Reviewer · Dispatch", "Towel request"],
  "review.dispatched": ["Waiting for staff", "Reviewer agent · Auto-dispatch", "Towel request"],
  "work.claimed": ["Claimed by staff", "Housekeeping · Claim", "Towel request"],
  "work.handoff_requested": ["Waiting for shift handoff", "Reviewer · Offer handoff", "Towel request"],
  "work.handoff_accepted": ["Accepted by next shift", "Housekeeping · Accept", "Towel request"],
  "work.escalated": ["Overdue · escalated to review", "Harness · deadline check", "Towel request"],
  "work.completed": ["Completed by staff", "Housekeeping · Complete", "Towel request"],
  "action.queued": ["Waiting for room worker", "Guest · lamp control", "Room action"],
  "action.capability_missing": ["Capability unavailable", "Harness · capability check", "Room action"],
  "action.completed": ["Readback verified", "Room worker · simulator", "Room action"],
  "action.unconfirmed": ["Readback unconfirmed", "Room worker · simulator", "Room action"]
};

map(
  select(.id != "start202") |
  if .id == "desk" then .name = "LIMI Hotel Operations" | .navigationStyle = "fixed"
  elif .id == "theme" then
    .colors = {surface: "#ffffff", primary: "#195456", bgPage: "#edf3f5", groupBg: "#ffffff", groupOutline: "#c9d7df"}
  elif .id == "guest-page" or .id == "review-page" or .id == "staff-page" then .order += 1
  elif .id == "handoffs" then .order = 3
  elif .id == "active-work" then .order = 4
  elif .id == "claims" or .id == "staff-incoming" then .width = 6
  elif .id == "services" or .id == "progress" then .order += 1
  elif .id == "save-guest" or .id == "clear-stay" or .id == "expired" then .wires[0] += ["ops-agent-reset"]
  elif .id == "guest-ready" then .wires[0] += ["ops-context-read"]
  elif .id == "empty-guest" then .wires[0] += ["ops-context-table"]
  elif .id == "guest-history" then .columns += [{key: "id", title: "Case ID", type: "text", keyType: "key", align: "start", width: ""}]
  elif .id == "guest-display" then .rules[0].to |= sub("\"quantity\":"; "\"id\":id,\"quantity\":")
  elif .id == "refresh" then .wires[0] += ["ops-health-read"]
  elif .id == "http-result" or .id == "report-error" then .wires[-1] += ["ops-health-guard", "ops-agent-error"]
  elif .id == "review-read" then
    (.rules[] | select(.p == "url")) |=
      (.to = "\"http://harness:8777/v1/status?after=\" & ($flowContext(\"opsCursor\") ? $flowContext(\"opsCursor\") : 0)")
  elif .id == "success" then
    .wires[4] += ["ops-events-cursor", "ops-case-count"] |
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
  page("ops-system"; "System architecture"; "/architecture"; "sitemap-outline"; 6),
  page("ops-workspaces"; "Workspaces & tools"; "/workspaces"; "layers-triple-outline"; 7),
  page("ops-data"; "Data & release"; "/data"; "database-outline"; 8),
  page("ops-build"; "Build status"; "/build"; "clipboard-check-outline"; 9),
  group("ops-start-group"; "Rehearsal guide"; "ops-home"; 8; 1),
  group("ops-now-group"; "Runtime"; "ops-home"; 4; 2),
  group("ops-tracker-group"; "Recent workflow runs"; "ops-activity"; 12; 1),
  group("ops-events-group"; "Execution journal"; "ops-activity"; 12; 2),
  group("ops-systems-group"; "Architecture and deployment"; "ops-system"; 12; 1),
  group("ops-roles-group"; "Routing and authority"; "ops-workspaces"; 12; 1),
  group("ops-context-group"; "Live guest context"; "ops-workspaces"; 12; 2),
  group("ops-wiki-hotel-group"; "Hotel wiki"; "ops-workspaces"; 6; 3),
  group("ops-wiki-room-group"; "Room wiki"; "ops-workspaces"; 6; 4),
  group("ops-storage-group"; "Storage, recovery and release"; "ops-data"; 12; 1),
  group("ops-build-group"; "Pilot scope and remaining work"; "ops-build"; 12; 1),
  group("ops-agent-group"; "Guest intake agent"; "guest-page"; 12; 2),
  markdown("ops-start"; "ops-start-group"; $overview),
  markdown("ops-system-doc"; "ops-systems-group"; $architecture),
  markdown("ops-workspace-doc"; "ops-roles-group"; $workspaces),
  markdown("ops-data-doc"; "ops-storage-group"; $data),
  markdown("ops-build-doc"; "ops-build-group"; $build),
  (markdown("ops-health"; "ops-now-group"; "### {{ msg.payload || 'Connecting to the harness…' }}") | .order = 1),
  (markdown("ops-cases"; "ops-now-group"; "- **{{ msg.payload?.review ?? '—' }}** awaiting review\n- **{{ msg.payload?.progress ?? '—' }}** in progress\n- **{{ msg.payload?.complete ?? '—' }}** completed") | .order = 2),
  markdown("ops-tracker-help"; "ops-tracker-group"; "The free-text form in [Guest](/hotel/guest) runs the intake model. The reviewer agent checks the case and dispatches routine towel requests to the room's housekeeping queue. A room worker executes lamp commands. Copy a workflow ID below into the execution journal search."),
  (table("ops-tracker"; "ops-tracker-group"; [["room","Room"],["kind","Workflow"],["stage","Latest recorded step"],["actor","Triggered by"],["root","Workflow ID"]]) | .order = 2 | .maxrows = 5),
  markdown("ops-events-help"; "ops-events-group"; "The latest 40 committed events, newest first. Search a case ID to see the intake model, validated tool and arguments, and subsequent staff work. Search a run ID when no case was created, or an action ID for lamp readback. A `tool.trace` row records harness tool handling."),
  (table("ops-events"; "ops-events-group"; [["seq","Seq"],["time","UTC"],["room","Room"],["event","Event"],["actor","Triggered by"],["operation","Operation ID"],["related","Related case ID"],["evidence","Evidence"]]) | .order = 2),
  (markdown("ops-context-help"; "ops-context-group"; "Check in on Guest to see the harness’s current area, allowed tools and read-only sensor values for that stay. Checking out clears the view.") | .order = 1),
  (table("ops-context-table"; "ops-context-group"; [["kind","Type"],["name","Contract"],["value","Value or result"],["quality","Freshness"]]) | .order = 2),
  markdown("ops-hotel-wiki"; "ops-wiki-hotel-group"; "{{ msg.payload || 'Loading the hotel wiki from the harness…' }}"),
  markdown("ops-room-wiki"; "ops-wiki-room-group"; "{{ msg.payload || 'Loading the room wiki from the harness…' }}"),
  markdown("ops-agent-help"; "ops-agent-group"; "Ask for towels in your own room, for example **Could we get three clean towels?** Use demo text. See the tool choice and result in [Live workflows](/hotel/activity)."),
  {id: "ops-agent-form", type: "ui-form", z: "hotel", name: "Free-text intake", group: "ops-agent-group",
   order: 2, width: 0, height: 0, label: "", options: [{label: "Your request", key: "message", type: "text", required: true}],
   formValue: {message: ""}, submit: "Send to intake", cancel: "Clear", resetOnSubmit: true, passthru: false,
   topic: "", topicType: "str", dropdownOptions: [], x: 160, y: 1310, wires: [["ops-agent-gate"]]},
  (markdown("ops-agent-feedback"; "ops-agent-group"; "{{ msg.payload || '' }}") | .order = 3),
  ($guest_gate + {id: "ops-agent-gate", name: "Require an active guest stay for intake",
    x: 390, y: 1310, rules: [{t: "true"}, {t: "else"}], outputs: 2, wires: [["ops-agent-call"], ["ops-agent-no-stay"]]}),
  ($towels + {id: "ops-agent-call", name: "Run the intake model through the harness", x: 680, y: 1310,
    wires: [["authorize", "ops-agent-wait"]]} |
    (.rules[] | select(.p == "call")).to = "ops-agent-intake" |
    (.rules[] | select(.p == "url")) |= (.to = "http://harness:8777/v1/agent/intake" | .tot = "str") |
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
  output("ops-agent-no-stay"; "Explain that a stay is required"; "\"Check in to Room 201 or 301 before sending a request.\""; "ops-agent-feedback"),
  output("ops-agent-reset"; "Clear intake feedback when the stay changes"; "\"\""; "ops-agent-feedback"),
  output("ops-agent-wait"; "Show that the intake model is working"; "\"Intake is choosing a tool…\""; "ops-agent-feedback"),
  output("ops-agent-transport"; "Show intake availability safely";
    "payload.error = \"agent_busy\" ? \"Intake is already working on a request. Wait and try again if needed.\" : payload.error = \"message_required\" ? \"Enter a request of up to 500 characters.\" : \"Intake could not confirm the result. Check **Your requests** before trying again.\"";
    "ops-agent-feedback"),
  (output("ops-agent-result"; "Show the committed result of model intake";
    "payload.case ? \"Case submitted · \" & $string(payload.quantity) & (payload.quantity = 1 ? \" towel\" : \" towels\") & \" · Case ` \" & payload.case & \" `\" : payload.outcome = \"running\" ? \"Intake is still running. Check Live workflows. Run `\" & payload.run & \"`\" : (payload.outcome = \"model_unavailable\" ? \"The intake model is unavailable. No case was created.\" : payload.outcome = \"no_supported_tool\" ? \"No case was created. This intake handles towel requests for your current room.\" : \"No case was created. See Live workflows for the recorded outcome.\") & \" Run `\" & payload.run & \"`\"";
    "ops-agent-feedback")),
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
    "($old := $flowContext(\"opsCursor\") ? $flowContext(\"opsCursor\") : 0; $prior := $flowContext(\"opsEvents\") ? $flowContext(\"opsEvents\") : []; $new := [payload.events[seq > $old].{\"seq\":seq,\"time\":$fromMillis($floor(at * 1000), \"[H01]:[m01]:[s01]\"),\"room\":room ? room : \"Property\",\"event\":kind,\"operation\":data.id ? data.id : data.operation,\"related\":data.case,\"evidence\":kind = \"agent.tool_selected\" ? data.tool & \" · quantity \" & $string(data.quantity) & \" · \" & data.model : kind = \"agent.started\" ? data.model : kind = \"review.dispatched\" ? data.tool & \" · \" & data.queue & \" · \" & data.policy : data.outcome ? data.outcome & (data.tool ? \" · \" & data.tool : \"\") : $exists(data.verified) ? (data.verified ? \"Verified · \" : \"Unconfirmed · \") & $string(data.observed) : data.phase ? data.phase : data.reason}]; $all := $append($prior, $new); [$all[[$max([0, $count($all) - 40])..($count($all) - 1)]]])";
    "ops-label-events") |
    .rules = ([{t: "set", p: "receivedCursor", pt: "msg", to: "payload.cursor", tot: "msg"}] + .rules + [
      {t: "set", p: "opsEvents", pt: "flow", to: "payload", tot: "msg"},
      {t: "set", p: "opsCursor", pt: "flow", to: "$max([$flowContext(\"opsCursor\"), receivedCursor])", tot: "jsonata"},
      {t: "set", p: "payload", pt: "msg", to: "$reverse(payload)", tot: "jsonata"}
    ])),
  (output("ops-label-events"; "Label the recorded workflow steps";
    ("($steps := " + (workflow_stages | tojson) + ";
      $events := payload;
      [payload.(
        $labels := $lookup($steps, event);
        $operation := operation;
        $case := related ? related : $events[operation = $operation and $exists(related)][0].related;
        $actor := event = \"case.received\" and $exists($events[event = \"agent.case_created\" and related = $operation][0]) ? \"Guest intake · case submitted\" : $labels[1];
        $merge([$, {\"related\":$case,\"root\":$case ? $case : $operation,
          \"stage\":$labels[0],\"actor\":$actor ? $actor : \"Harness · journal\",\"kind\":$labels[2]}])
      )])");
    "ops-events") | .wires[0] += ["ops-latest-workflow"]),
  output("ops-latest-workflow"; "Keep the latest stage for each visible workflow";
    "($runs := payload[$exists(stage) and $exists(root)]; [$distinct($runs.root).($id := $; $runs[root = $id][0])])";
    "ops-tracker")
] | walkthrough
