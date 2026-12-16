def change($id; $rules; $wires):
  {id: $id, type: "change", z: "hotel", name: $id, rules: $rules, wires: $wires, x: 450, y: 1530};
def set($p; $to; $tot):
  {t: "set", p: $p, pt: "msg", to: $to, tot: $tot};

(.[] | select(.id == "start201")) as $checkin |
(.[] | select(.id == "pick-staff")) as $staff_button |
($property[0].staff | keys_unsorted) as $staff |
if all($staff[]; test("^[a-z0-9][a-z0-9-]{0,63}$")) then . else error("Invalid staff identifier") end |
map(select(.id as $id | ["start201","start301","light-on","light-off","lamp-state"] | index($id) | not)
    | select(.id | startswith("pick-staff") | not)
    | if .id == "desk" then .name = $label
      elif .id == "staff-page" then .name = "Staff & Kitchen"
      elif .id == "stay" then .name = ($label + " · Guest check-in")
      elif .id == "staff-selector" then .name = ($label + " · Choose a staff role")
      elif .id == "ops-start" then .content = ("### " + $label + "\n\n1. Open [Guest](/hotel/guest), check in and ask for still water, sparkling water or a fruit plate.\n2. In [Live workflows](/hotel/activity), read the offered tools and the automatic routing decision.\n3. In [Staff & Kitchen](/hotel/housekeeping), select **Kitchen**, then **Claim** and **Complete**.\n4. Return to Guest to confirm the result and check out.\n\n[Review](/hotel/review) handles exceptions. This station has its own stays, staff credentials and kitchen queue.")
      elif .id == "ops-build-doc" then .content = "### Running on this station\n\nCaddy TLS ingress, stay grants, passkey-backed test identities, the OpenAI Reviewer Agent, PostgreSQL workflow state, a separate audit store and the FlowFuse desk.\n\n### Site commissioning\n\nVenue identity and PMS integrations, staff scheduling, production network access, physical devices and live kitchen systems require site configuration. Room-control demos run in the separate device profile."
      elif .id == "ops-system-doc" or .id == "ops-workspace-doc" or .id == "ops-role-catalog-widget" then
        .content = ("**" + $label + " secure service desk.** The broader architecture below includes room control from the separate device profile. This station runs the guest, reviewer, front desk and staff request path.\n\n" + .content)
      elif .id == "ops-role-flow" then
        .content |= split("\n\n**Device action.**")[0]
      elif .id == "ops-tracker-help" then .content = "Submit from [Guest](/hotel/guest). Search the case ID in the execution journal to follow the automated reviewer, staff claim and completion."
      elif .id == "ops-events-help" then .content = "The latest 40 committed events. Search by case ID to see the offered tools, selected service, queue and staff actions."
      elif .id == "authorize" then .rules[2].v = ("^(" + ((["operator","reviewer"] + $staff) | join("|")) + ")$")
      else . end
    | if (.wires | type) == "array" then
        .wires |= map(map(select(. != "light-on" and . != "light-off" and . != "lamp-state")))
      else . end
    | if .id == "success" then
        .rules = ([{t:"eq",v:"renew-stay",vt:"str"}] + .rules) |
        .wires = ([["renew-result-current"]] + .wires) | .outputs += 1
      else . end)
| . + [($property[0].rooms | keys[]) as $room |
       $checkin + {id: ("secure-checkin-" + $room), name: ("Check in · " + $room),
                   label: ("Check in · " + $room), payload: $room}]
| . + [($staff | to_entries[]) as $actor |
       $property[0].staff[$actor.value].name as $name |
       $staff_button + {id: ("secure-pick-" + $actor.value), name: $name, label: $name,
                        payload: $actor.value, order: ($actor.key + 1)}]
| . + [
    {id:"renew-clock", type:"inject", z:"hotel", name:"Refresh demo guest grant",
     props:[{p:"payload"}], repeat:"60", once:false, wires:[["renew-guard"]], x:150,y:1500},
    {id:"renew-guard", type:"switch", z:"hotel", name:"Active guest grant",
     property:"$exists($flowContext(\"guest\",\"stay\").token)", propertyType:"jsonata",
     rules:[{t:"true"}], checkall:"true", outputs:1, wires:[["renew-call"]],x:300,y:1500},
    change("renew-call"; [set("call";"renew-stay";"str"), set("method";"POST";"str"),
      set("url";"https://ingress:8443/v1/security/renew";"str"), set("auth";"guest";"str"),
      set("sessionId";"$flowContext(\"guest\",\"stay\").stay";"jsonata"),
      set("body";"{}";"json")]; [["authorize"]]),
    {id:"renew-result-current", type:"switch", z:"hotel", name:"Same guest stay",
     property:"$exists(sessionId) and sessionId = $flowContext(\"guest\",\"stay\").stay",
     propertyType:"jsonata", rules:[{t:"true"}], checkall:"true", outputs:1,
     wires:[["save-renewed-guest"]], x:590,y:1500},
    change("save-renewed-guest"; [
      {t:"set", p:"#:(stay)::guest", pt:"flow",
       to:"$merge([$flowContext(\"guest\",\"stay\"),payload])", tot:"jsonata"}]; [[]])
  ]
| walk(if type == "string" then
    gsub("http://harness:8777";"https://ingress:8443")
    | if contains("[\"staff\",\"staff-floor03\",\"staff-evening\"]") then
        gsub(": \"staff\""; (": " + ($staff[0] | tojson)))
        | split("[\"staff\",\"staff-floor03\",\"staff-evening\"]") | join($staff | tojson)
      else . end
    else . end)
