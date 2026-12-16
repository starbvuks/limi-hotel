# Assemble the stock FlowFuse widgets with the existing pilot flow.
(.[] | select(.id == "guest-page")) as $page |
(.[] | select(.id == "stay")) as $group |
(.[] | select(.id == "work-open")) as $table |
(.[] | select(.id == "guest-display")) as $change |
(.[] | select(.id == "review-work-read")) as $reader |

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
  "case.received": ["Awaiting review", "Guest · button", "Towel request"],
  "work.queued": ["Waiting for staff", "Reviewer · Dispatch", "Towel request"],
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
  elif .id == "guest-ready" then .wires[0] += ["ops-context-read"]
  elif .id == "empty-guest" then .wires[0] += ["ops-context-table"]
  elif .id == "guest-history" then .columns += [{key: "id", title: "Case ID", type: "text", keyType: "key", align: "start", width: ""}]
  elif .id == "guest-display" then .rules[0].to |= sub("\"quantity\":"; "\"id\":id,\"quantity\":")
  elif .id == "refresh" then .wires[0] += ["ops-health-read"]
  elif .id == "http-result" or .id == "report-error" then .wires[-1] += ["ops-health-guard"]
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
      $fallback
    ] |
    .wires[-1] = ["ops-context-guard"] |
    .wires += [["ops-hotel-wiki-copy"], ["ops-room-wiki-copy"], ["ops-health-ready"], ["action-notice"]] |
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
  markdown("ops-start"; "ops-start-group"; $overview),
  markdown("ops-system-doc"; "ops-systems-group"; $architecture),
  markdown("ops-workspace-doc"; "ops-roles-group"; $workspaces),
  markdown("ops-data-doc"; "ops-storage-group"; $data),
  markdown("ops-build-doc"; "ops-build-group"; $build),
  (markdown("ops-health"; "ops-now-group"; "### {{ msg.payload || 'Connecting to the harness…' }}") | .order = 1),
  (markdown("ops-cases"; "ops-now-group"; "- **{{ msg.payload?.review ?? '—' }}** awaiting review\n- **{{ msg.payload?.progress ?? '—' }}** in progress\n- **{{ msg.payload?.complete ?? '—' }}** completed") | .order = 2),
  markdown("ops-tracker-help"; "ops-tracker-group"; "A human triggers each guest, review and housekeeping step. The harness applies the rules, and a room worker executes lamp commands. **No model agents are running in this pilot.** Make a request in [Guest](/hotel/guest), then copy its workflow ID below into the Execution journal search."),
  (table("ops-tracker"; "ops-tracker-group"; [["room","Room"],["kind","Workflow"],["stage","Latest recorded step"],["actor","Triggered by"],["root","Workflow ID"]]) | .order = 2 | .maxrows = 5),
  markdown("ops-events-help"; "ops-events-group"; "The latest 40 committed events, newest first. Search a case ID to follow review and staff work, or an action ID to follow a lamp command through readback. A `tool.trace` row records deterministic tool handling. See [Build status](/hotel/build) for the integrations still to build."),
  (table("ops-events"; "ops-events-group"; [["seq","Seq"],["time","UTC"],["room","Room"],["event","Event"],["actor","Triggered by"],["operation","Operation ID"],["related","Related case ID"],["evidence","Evidence"]]) | .order = 2),
  (markdown("ops-context-help"; "ops-context-group"; "Check in on Guest to see the harness’s current area, allowed tools and read-only sensor values for that stay. Checking out clears the view.") | .order = 1),
  (table("ops-context-table"; "ops-context-group"; [["kind","Type"],["name","Contract"],["value","Value or result"],["quality","Freshness"]]) | .order = 2),
  markdown("ops-hotel-wiki"; "ops-wiki-hotel-group"; "{{ msg.payload || 'Loading the hotel wiki from the harness…' }}"),
  markdown("ops-room-wiki"; "ops-wiki-room-group"; "{{ msg.payload || 'Loading the room wiki from the harness…' }}"),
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
    "($old := $flowContext(\"opsCursor\") ? $flowContext(\"opsCursor\") : 0; $prior := $flowContext(\"opsEvents\") ? $flowContext(\"opsEvents\") : []; $new := [payload.events[seq > $old].{\"seq\":seq,\"time\":$fromMillis($floor(at * 1000), \"[H01]:[m01]:[s01]\"),\"room\":room ? room : \"Property\",\"event\":kind,\"operation\":data.id ? data.id : data.operation,\"related\":data.case,\"evidence\":data.outcome ? data.outcome & (data.tool ? \" · \" & data.tool : \"\") : $exists(data.verified) ? (data.verified ? \"Verified · \" : \"Unconfirmed · \") & $string(data.observed) : data.phase ? data.phase : data.reason}]; $all := $append($prior, $new); [$all[[$max([0, $count($all) - 40])..($count($all) - 1)]]])";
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
        $merge([$, {\"related\":$case,\"root\":$case ? $case : $operation,
          \"stage\":$labels[0],\"actor\":$labels[1] ? $labels[1] : \"Harness · journal\",\"kind\":$labels[2]}])
      )])");
    "ops-events") | .wires[0] += ["ops-latest-workflow"]),
  output("ops-latest-workflow"; "Keep the latest stage for each visible workflow";
    "($runs := payload[$exists(stage) and $exists(root)]; [$distinct($runs.root).($id := $; $runs[root = $id][0])])";
    "ops-tracker")
]
