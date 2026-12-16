def byid($id): .[] | select(.id == $id);
def col($key; $label): {key:$key, title:$label, type:"text", keyType:"key", align:"start", width:""};
def action($id; $topic; $y): {id:$id, type:"change", z:"hotel", name:$topic, x:550, y:$y,
    rules:[{t:"set", p:"topic", pt:"msg", to:$topic, tot:"str"}], wires:[["kitchen-api"]]};
[
  (byid("hotel") | .label = "Venue kitchen"),
  (byid("desk") | .name = "LIMI Hotel · Venue kitchen"),
  byid("theme"),
  (byid("guest-page") | .name = "Venue kitchen" | .path = "/kitchen" | .icon = "silverware-fork-knife"),
  (byid("queued") | .page = "guest-page" | .name = "Waiting for kitchen" | .width = 12 | .order = 2),
  (byid("claims") | .page = "guest-page" | .name = "In preparation" | .width = 12 | .order = 3),
  (byid("stay") | .page = "guest-page" | .name = "Property connections" | .width = 12 | .order = 1),
  (byid("stay-state") | .label = "" | .name = "Connection state"),
  (byid("staff-open") | .columns = ([col("property";"Hotel"),col("room";"Room"),col("request";"Request")] + [.columns[-1]]) |
    .wires = [["kitchen-claim"]]),
  (byid("staff-claimed") | .columns = ([col("property";"Hotel"),col("room";"Room"),col("request";"Request")] + [.columns[-1]]) |
    .wires = [["kitchen-complete"]]),
  byid("notice"),
  {id:"kitchen-refresh", type:"inject", z:"hotel", name:"Refresh both property queues", repeat:"2",
    once:true, onceDelay:"0.2", props:[{p:"topic",vt:"str"}], topic:"refresh", x:200,y:160,wires:[["kitchen-api"]]},
  action("kitchen-claim"; "claim"; 200),
  action("kitchen-complete"; "complete"; 240),
  {id:"kitchen-api", type:"function", z:"hotel", name:"Property-scoped kitchen API", outputs:4,
    func:("const properties = " + ($demo[0].properties | map_values({id,label}) | tojson) + ";\n" + $kitchen_code),
    x:520,y:160,wires:[["staff-open"],["staff-claimed"],["stay-state"],["notice"]]}
]
