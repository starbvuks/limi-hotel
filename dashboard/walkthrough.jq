# Guided view over the same guest, review and housekeeping flows.
def walkthrough:
  . as $nodes |
  def node($id): $nodes[] | select(.id == $id);
  def card($id; $title; $width; $order):
    node("ops-start-group") + {id: $id, name: $title, width: $width, order: $order};
  def copy($source; $id; $group; $order):
    node($source) + {id: $id, group: $group, order: $order};
  def button($source; $id; $group; $label; $order; $width):
    copy($source; $id; $group; $order) + {name: $label, label: $label, width: $width};
  def message($id; $group; $order; $content):
    copy("ops-agent-feedback"; $id; $group; $order) + {name: $id, content: $content};
  def set_value($property; $type; $expr):
    {t: "set", p: $property, pt: $type, to: $expr, tot: "jsonata"};
  def change($id; $name; $rules; $targets):
    node("guest-display") + {id: $id, name: $name, x: 560, y: 1510, rules: $rules, wires: [$targets]};
  def switch($id; $condition; $targets):
    node("towels-if") + {id: $id, name: $id, x: 330, y: 1510, property: $condition, wires: [$targets]};
  def enabled($name; $targets):
    change("guide-enable-" + $name; "Enable the available walkthrough action";
      [set_value("enabled";"msg";"payload.can." + $name), {t:"delete",p:"payload",pt:"msg"}]; $targets);
  def state_capture($id; $variable; $expression):
    change($id; "Refresh the guided request";
      [set_value($variable;"flow";$expression)]; ["guide-view"]);
  def api_action($action; $source):
    node($source) + {id: ("guide-" + $action + "-call"), x: 670, y: 1530} |
    .rules = ([set_value("payload";"msg";"{\"id\":$flowContext(\"guideView\").work}")] + .rules) |
    (.rules[] | select(.p == "auth")) |= (.to = "$flowContext(\"guideView\").staff" | .tot = "jsonata");
  def is_current: "($v := $flowContext(\"guideView\"); $exists($v.stay) and $v.stay = $flowContext(\"guest\",\"stay\").stay";

  map(
    if .id == "ops-home" then .name = "Walkthrough" | .icon = "play-circle-outline"
    elif .id == "ops-start-group" then .name = "Follow a hotel request" | .width = 12
    elif .id == "ops-now-group" then .page = "ops-activity" | .order = 3
    elif .id == "guard-stale" then .wires[0] += ["guide-guest-state"]
    elif .id == "success" then
      .wires[6] += ["guide-work-state"] |
      .wires[7] += ["review-work-read"] |
      .wires[-1] += ["guide-refresh-after-action"]
    elif .id == "ops-agent-snapshot" then .wires[0] += ["guide-save-run"]
    elif .id == "ops-agent-reset" then
      .rules = ([{t: "delete", p: "#:(stay)::guideRun", pt: "flow"},
        {t: "delete", p: "guideBusyStay", pt: "flow"}] + .rules) |
      .wires[0] += ["guide-view", "guide-intake-feedback"]
    elif .id == "ops-agent-wait" then
      .rules = ([set_value("guideBusyStay"; "flow"; "sessionId")] + .rules) |
      .wires[0] += ["guide-view", "guide-intake-feedback"]
    elif .id == "ops-agent-result" or .id == "ops-agent-transport" then
      .rules = ([{t: "delete", p: "guideBusyStay", pt: "flow"}] + .rules) |
      .wires[0] += ["guide-view", "guide-feedback-copy"]
    elif .id == "ops-agent-no-stay" then
      .wires[0] += ["guide-intake-feedback"]
    else . end
  ) + [
    card("guide-guest"; "Guest"; 12; 2),
    card("guide-review"; "Reviewer tools"; 6; 3),
    card("guide-housekeeping"; "Staff and completion"; 6; 4),
    message("guide-next"; "ops-start-group"; 2; "**{{ msg.payload?.next || 'Choose a room to begin.' }}**\n\n{{ msg.payload?.request || '' }}"),
    (button("start201";"guide-201";"guide-guest";"Check in to 201";1;3)),
    (button("start301";"guide-301";"guide-guest";"Check in to 301";2;3)),
    (button("checkout";"guide-checkout";"guide-guest";"Check out";3;3)),
    (copy("ops-agent-form"; "guide-request"; "guide-guest"; 5) |
      .name = "Write a request" | .submit = "Send my request" | .wires = [["guide-intake-gate"]]),
    message("guide-intake-feedback"; "guide-review"; 1; "{{ msg.payload || '' }}"),
    message("guide-agent-proof"; "guide-review"; 2; "**{{ msg.payload?.reviewSummary || 'Send a request to see the reviewer’s tools.' }}**\n\n{{ msg.payload?.reviewModel || '' }}"),
    (copy("ops-context-table"; "guide-review-tools"; "guide-review"; 3) |
      .showSearch = false | .maxrows = 0 | .columns = [
        {key:"tool", title:"Tool offered", type:"text", keyType:"key", align:"start", width:""},
        {key:"options", title:"Allowed arguments", type:"text", keyType:"key", align:"start", width:""},
        {key:"pick", title:"Selection", type:"text", keyType:"key", align:"start", width:""}
      ]),
    message("guide-review-proof"; "guide-review"; 4; "{{ msg.payload?.reviewBasis || '' }}"),
    message("guide-history-label"; "guide-review"; 5; "**What happened next**"),
    (copy("ops-context-table"; "guide-review-history"; "guide-review"; 6) |
      .showSearch = false | .maxrows = 0 | .columns = [
        {key:"at", title:"Time (UTC)", type:"text", keyType:"key", align:"start", width:""},
        {key:"event", title:"Recorded outcome", type:"text", keyType:"key", align:"start", width:""}
      ]),
    message("guide-staff-state"; "guide-housekeeping"; 1; "{{ msg.payload?.delivery || 'A staff job appears when the reviewer dispatches it.' }}"),
    (button("start201";"guide-claim";"guide-housekeeping";"Claim job";2;6) | .wires = [["guide-claim-gate"]]),
    (button("start201";"guide-complete";"guide-housekeeping";"Mark complete";3;6) | .wires = [["guide-complete-gate"]]),
    switch("guide-intake-gate"; is_current + " and $v.can.send)"; ["ops-agent-gate"]),
    switch("guide-claim-gate"; is_current + " and $v.can.claim)"; ["guide-claim-call"]),
    switch("guide-complete-gate"; is_current + " and $v.can.complete)"; ["guide-complete-call"]),
    api_action("claim"; "claim-call"),
    api_action("complete"; "complete-call"),
    switch("guide-refresh-after-action"; "call in [\"approve\",\"claim\",\"complete\",\"handoff\",\"accept\"]"; ["guest-ready","review-work-read"]),
    enabled("checkin";["guide-201","guide-301"]),
    enabled("checkout";["guide-checkout"]),
    enabled("send";["guide-request"]),
    enabled("claim";["guide-claim"]),
    enabled("complete";["guide-complete"]),
    change("guide-feedback-copy"; "Summarize the intake result";
      [set_value("payload";"msg";"$contains(payload, \"Case submitted\") ? \"Your request was saved.\" : $replace(payload, /[*\\x60]/, \"\")")];
      ["guide-intake-feedback"]),
    state_capture("guide-guest-state"; "guideGuest"; "{\"stay\":sessionId,\"cases\":payload.cases}"),
    state_capture("guide-work-state"; "guideWork"; "{\"cards\":payload.cards,\"coverage\":payload.coverage}"),
    state_capture("guide-save-run"; "#:(stay)::guideRun"; "{\"case\":payload.id,\"stay\":sessionId}"),
    change("guide-review-table"; "Show the tools offered for this case";
      [set_value("payload";"msg";"payload.reviewTools")]; ["guide-review-tools"]),
    change("guide-history-table"; "Show recorded outcomes for this case";
      [set_value("payload";"msg";"payload.history")]; ["guide-review-history"]),
    change("guide-view"; "Show one request and its next authorized step"; [
      set_value("payload"; "msg"; "(
        $guest := $flowContext(\"guest\",\"stay\");
        $busy := $guest.stay and $guest.stay = $flowContext(\"guideBusyStay\");
        $guestFeed := $flowContext(\"guideGuest\")[stay = $guest.stay];
        $latest := $guestFeed.cases[-1].id;
        $saved := $flowContext(\"guideRun\",\"stay\")[stay = $guest.stay];
        $id := $saved.case ? $saved.case : $latest;
        $workFeed := $flowContext(\"guideWork\");
        $case := $guestFeed.cases[id = $id][0];
        $job := $workFeed.cards[case_id = $case.id][0];
        $staff := $job.assignee ? ($job.assignee in $job.eligible_staff ? $job.assignee : null) : $job.eligible_staff[0];
        $complete := $case.status = \"completed\";
        $referred := $case.review = \"front_desk\";
        $awaitingReview := $case.status = \"received\" and $not($referred);
        $claim := $boolean($staff) and $job.status in [\"queued\",\"escalated\"];
        $finish := $boolean($staff) and $job.status = \"claimed\" and $not($boolean($job.handoff_to));
        $trace := $case.reviewer_trace;
        $selection := $trace.selected;
        $referralReasons := {
          \"unsupported\":\"The reviewer marked the request outside the available services.\",
          \"needs_clarification\":\"The reviewer marked the request as needing clarification.\",
          \"requires_human\":\"The reviewer marked the request as needing human judgment.\"
        };
        $reviewBasis := $selection.tool = \"dispatch_request\" ?
          ($trace.service_rule ? \"Routing rule for \" & $selection.value & \": \" & $trace.service_rule :
            \"The reviewer selected \" & $selection.value & \" from the services available for this room.\") :
          $selection.tool = \"refer_to_front_desk\" ? $lookup($referralReasons, $selection.value) :
          $trace.state = \"fallback\" and $referred ? \"The harness referred the request for human review.\" : \"\";
        $outcomes := {
          \"review.dispatched\":\"Work order opened\",
          \"review.referred\":\"Sent to front desk for human review\",
          \"review.resolved\":\"Front desk closed the case and replied to the guest\",
          \"work.claimed\":\"Staff claimed the work order\",
          \"work.escalated\":\"Deadline missed. Escalated to review\",
          \"work.handoff_requested\":\"Handoff offered to the next shift\",
          \"work.handoff_accepted\":\"Next shift accepted the handoff\",
          \"work.completed\":\"Staff marked the work complete. Guest status updated\",
          \"case.cancelled\":\"Case cancelled when the stay ended\"
        };
        $reviewSummary := $case.status = \"cancelled\" ? \"Review cancelled at checkout\" :
          $trace.state = \"selected\" ? \"Model picked \" & $selection.tool :
          $trace.state = \"choosing\" ? \"Model is choosing a tool…\" :
          $trace.state = \"fallback\" ? \"No model selection · \" & $replace($trace.issue, \"_\", \" \") :
          $awaitingReview ? \"Waiting for the reviewer\" :
          $case.id ? \"Tool choices were not recorded for this request.\" : \"\";
        $room := $guest.room ? \"Room \" & $guest.room : \"\";
        $next := $not($exists($guest.stay)) ? \"Check in to a room to start.\" :
          $busy ? \"Saving your request…\" :
          $complete ? \"Completed. See the guest status, or send another request.\" :
          $referred ? \"The front desk has the request. Open Review to handle it.\" :
          $awaitingReview ? \"The reviewer agent is checking the request.\" :
          $claim ? \"Select Claim job to act as eligible staff.\" :
          $finish ? \"Select Mark complete when the job is done.\" :
          $job.handoff_to ? \"Shift handoff is pending. Open the staff page to continue.\" :
          $job.id ? \"Waiting for eligible staff. Open Review to see shift coverage.\" :
          $id ? \"Loading case status…\" : \"Write a request for this stay.\";
        $delivery := $complete ? \"The guest now sees Completed for \" & $room & \".\" :
          $job.id ? $room & \" · Floor \" & $job.floor & \" · \" & $job.queue & \"\n\n\" &
            ($job.handoff_to ? \"Shift handoff pending.\" : $job.assignee ? \"Staff have claimed the job.\" : \"Waiting for staff to claim the job.\") &
            ($staff ? \"\n\nActing as \" & $lookup($workFeed.coverage, $staff).name & \".\" : \"\") : \"\";
        {\"stay\":$guest.stay,\"work\":$job.id,\"staff\":$staff,
         \"next\":$next,\"request\":$id ? $room & \" · Case \" & $id : $room,\"delivery\":$delivery,
         \"reviewSummary\":$reviewSummary, \"reviewModel\":$trace.model ? \"Reviewer model: \" & $trace.model : \"\",
         \"reviewTools\":[$trace.offered.{
           \"tool\":tool, \"options\":argument & \": \" & $join(choices, \", \"),
           \"pick\":tool = $selection.tool ? $selection.argument & \" = \" & $selection.value : \"\"
         }],
         \"reviewBasis\":$reviewBasis,
         \"history\":[$case.history.{
           \"at\":$fromMillis($floor(at * 1000), \"[H01]:[m01]:[s01]\"),
           \"event\":$lookup($outcomes, kind) & (queue ? \" · \" & queue : \"\")
         }],
         \"can\":{\"checkin\":$not($exists($flowContext(\"stayId\",\"stay\"))) and $not($exists($flowContext(\"starting\"))),\"checkout\":$exists($flowContext(\"stayId\",\"stay\")),
         \"send\":$exists($guest.stay) and $not($busy) and $not($awaitingReview),\"claim\":$claim,\"complete\":$finish}}
      )"),
      {t:"set",p:"guideView",pt:"flow",to:"payload",tot:"msg"},
      {t:"delete",p:"headers",pt:"msg"}, {t:"delete",p:"body",pt:"msg"}, {t:"delete",p:"filename",pt:"msg"}
    ]; ["guide-next","guide-agent-proof","guide-review-table","guide-review-proof","guide-history-table","guide-staff-state","guide-enable-checkin","guide-enable-checkout",
        "guide-enable-send","guide-enable-claim","guide-enable-complete"])
  ];
