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
    .rules = ([set_value("payload";"msg";"{\"id\":$flowContext(\"guideView\")." +
      (if $action == "dispatch" then "case" else "work" end) + "}")] + .rules) |
    if $action == "dispatch" then . else
      (.rules[] | select(.p == "auth")) |= (.to = "$flowContext(\"guideView\").staff" | .tot = "jsonata")
    end;
  def is_current: "($v := $flowContext(\"guideView\"); $exists($v.stay) and $v.stay = $flowContext(\"guest\",\"stay\").stay";

  map(
    if .id == "ops-home" then .name = "Walkthrough" | .icon = "play-circle-outline"
    elif .id == "ops-start-group" then .name = "Follow one towel request" | .width = 12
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
    card("guide-review"; "Intake agent and front desk"; 6; 3),
    card("guide-housekeeping"; "Housekeeping and delivery"; 6; 4),
    message("guide-next"; "ops-start-group"; 2; "**{{ msg.payload?.next || 'Choose a room to begin.' }}**\n\n{{ msg.payload?.request || '' }}"),
    (button("start201";"guide-201";"guide-guest";"Check in to 201";1;3)),
    (button("start301";"guide-301";"guide-guest";"Check in to 301";2;3)),
    (button("checkout";"guide-checkout";"guide-guest";"Check out";3;3)),
    (button("towels";"guide-example";"guide-guest";"Ask for 3 towels";4;3) |
      .payload = "{\"message\":\"Could we get three clean towels please?\"}" |
      .payloadType = "json" | .wires = [["guide-intake-gate"]]),
    (copy("ops-agent-form"; "guide-request"; "guide-guest"; 5) |
      .name = "Write a different request" | .submit = "Send my request" | .wires = [["guide-intake-gate"]]),
    message("guide-intake-feedback"; "guide-review"; 1; "{{ msg.payload || '' }}"),
    message("guide-agent-proof"; "guide-review"; 2; "{{ msg.payload?.proof || '' }}"),
    (button("towels";"guide-dispatch";"guide-review";"Dispatch to housekeeping";3;12) |
      .wires = [["guide-dispatch-gate"]]),
    message("guide-staff-state"; "guide-housekeeping"; 1; "{{ msg.payload?.delivery || 'Housekeeping receives the job after the front desk dispatches it.' }}"),
    (button("towels";"guide-claim";"guide-housekeeping";"Claim job";2;6) | .wires = [["guide-claim-gate"]]),
    (button("towels";"guide-complete";"guide-housekeeping";"Mark delivered";3;6) | .wires = [["guide-complete-gate"]]),
    switch("guide-intake-gate"; is_current + " and $v.can.send)"; ["ops-agent-gate"]),
    switch("guide-dispatch-gate"; is_current + " and $v.can.dispatch)"; ["guide-dispatch-call"]),
    switch("guide-claim-gate"; is_current + " and $v.can.claim)"; ["guide-claim-call"]),
    switch("guide-complete-gate"; is_current + " and $v.can.complete)"; ["guide-complete-call"]),
    api_action("dispatch"; "approve-call"),
    api_action("claim"; "claim-call"),
    api_action("complete"; "complete-call"),
    switch("guide-refresh-after-action"; "call in [\"approve\",\"claim\",\"complete\",\"handoff\",\"accept\"]"; ["guest-ready","review-work-read"]),
    enabled("checkin";["guide-201","guide-301"]),
    enabled("checkout";["guide-checkout"]),
    enabled("send";["guide-example","guide-request"]),
    enabled("dispatch";["guide-dispatch"]),
    enabled("claim";["guide-claim"]),
    enabled("complete";["guide-complete"]),
    change("guide-feedback-copy"; "Summarize the intake result";
      [set_value("payload";"msg";"$contains(payload, \"**Awaiting review**\") ? \"The agent created the case.\" : $replace(payload, /[*\\x60]/, \"\")")];
      ["guide-intake-feedback"]),
    state_capture("guide-guest-state"; "guideGuest"; "{\"stay\":sessionId,\"cases\":payload.cases,\"events\":[payload.events[kind in [\"agent.tool_selected\",\"agent.case_created\"]]]}"),
    state_capture("guide-work-state"; "guideWork"; "{\"cards\":payload.cards,\"coverage\":payload.coverage}"),
    state_capture("guide-save-run"; "#:(stay)::guideRun"; "{\"run\":payload.run,\"case\":payload.case,\"quantity\":payload.quantity,\"stay\":sessionId}"),
    change("guide-view"; "Show one request and its next authorized step"; [
      set_value("payload"; "msg"; "(
        $guest := $flowContext(\"guest\",\"stay\");
        $busy := $guest.stay and $guest.stay = $flowContext(\"guideBusyStay\");
        $guestFeed := $flowContext(\"guideGuest\")[stay = $guest.stay];
        $latest := $guestFeed.events[kind = \"agent.case_created\"][-1].data;
        $saved := $flowContext(\"guideRun\",\"stay\")[stay = $guest.stay];
        $run := $saved ? $saved : {\"run\":$latest.id,\"case\":$latest.case,\"quantity\":$latest.quantity};
        $workFeed := $flowContext(\"guideWork\");
        $case := $guestFeed.cases[id = $run.case][0];
        $job := $workFeed.cards[case_id = $case.id][0];
        $actor := $job.assignee ? $job.assignee : $guest.room = \"201\" ? \"staff\" : \"staff-floor03\";
        $canCover := function($name) {(
          $shift := $lookup($workFeed.coverage, $name);
          $shift.active and $job.floor in $shift.floors
        )};
        $staff := $canCover($actor) ? $actor : ($job.assignee ? false : true) and $canCover(\"staff-evening\") ? \"staff-evening\" : null;
        $complete := $case.status = \"completed\";
        $dispatch := $case.status = \"received\";
        $claim := $boolean($staff) and $job.status in [\"queued\",\"escalated\"];
        $deliver := $boolean($staff) and $job.status = \"claimed\" and ($job.handoff_to ? false : true);
        $selected := $guestFeed.events[kind = \"agent.tool_selected\" and data.id = $run.run][0].data;
        $room := $guest.room ? \"Room \" & $guest.room : \"\";
        $caseLine := $run.case ? $room & \" · \" & $string($run.quantity) & ($run.quantity = 1 ? \" towel\" : \" towels\") : $room;
        $next := $not($exists($guest.stay)) ? \"Check in to Room 201 or 301 to start.\" :
          $busy ? \"Intake is running. The model is choosing a tool.\" :
          $complete ? \"Delivered. Guest status is complete. Check out or send another request.\" :
          $dispatch ? \"Front desk is up next. Select Dispatch to housekeeping.\" :
          $claim ? \"Housekeeping is up next. Select Claim job.\" :
          $deliver ? \"Housekeeping has the job. Select Mark delivered to confirm delivery.\" :
          $job.handoff_to ? \"Waiting for shift handoff. Open Housekeeping from the sidebar to continue.\" :
          $job.id ? \"Waiting for eligible staff. Open Review from the sidebar to see shift coverage.\" :
          $run.case ? \"Loading case status…\" :
          \"Ask for towels. Use the example button or write your own request.\";
        $delivery := $complete ? \"Delivered to \" & $room & \". The guest now sees Completed.\" :
          $job.id ? $room & \" · Floor \" & $job.floor & \"\n\n\" &
            ($job.handoff_to ? \"Shift handoff pending.\" : $job.assignee ? \"Housekeeping has claimed the job.\" : \"Waiting for housekeeping to claim the job.\") &
            ($staff ? \"\n\nYou are acting as \" & ($staff = \"staff-evening\" ? \"evening housekeeping.\" : \"day housekeeping for Floor \" & $job.floor & \".\") : \"\") : \"\";
        {\"stay\":$guest.stay,\"case\":$case.id,\"work\":$job.id,\"staff\":$staff,
         \"next\":$next,\"request\":$caseLine,\"delivery\":$delivery,
         \"proof\":$selected ? \"Model \" & $selected.model & \" · Tool case.submit · Quantity \" & $string($selected.quantity) : \"\",
         \"can\":{\"checkin\":$not($exists($flowContext(\"stayId\",\"stay\"))) and $not($exists($flowContext(\"starting\"))),\"checkout\":$exists($flowContext(\"stayId\",\"stay\")),
         \"send\":$exists($guest.stay) and $not($busy) and ($not($exists($run.case)) or $complete),\"dispatch\":$dispatch,\"claim\":$claim,\"complete\":$deliver}}
      )"),
      {t:"set",p:"guideView",pt:"flow",to:"payload",tot:"msg"},
      {t:"delete",p:"headers",pt:"msg"}, {t:"delete",p:"body",pt:"msg"}, {t:"delete",p:"filename",pt:"msg"}
    ]; ["guide-next","guide-agent-proof","guide-staff-state","guide-enable-checkin","guide-enable-checkout",
        "guide-enable-send","guide-enable-dispatch","guide-enable-claim","guide-enable-complete"])
  ];
