map(select(.id == "hotel" or .id == "desk" or .id == "theme" or .id == "guest-page" or .id == "stay")) |
map(
    if .id == "desk" or .id == "guest-page" then .name = "LIMI Hotel · Identity desk"
    elif .id == "stay" then .name = "Hotel access" | .showTitle = false
    else . end
) + [
    {id:"identity-ui", type:"ui-template", z:"hotel", group:"stay", name:"Identity desk", order:1,
     width:12, height:0, head:"", format:($identity_ui | sub("__HOTEL_DIRECTORY__"; (($ARGS.named.directory // []) | tojson))), templateScope:"local",
     storeOutMessages:false, passthru:false, resendOnRefresh:false, x:200, y:80, wires:[[]]},
    {id:"identity-get",type:"http in",z:"hotel",name:"Read named desk",url:"/identity-api/*",
     method:"get",upload:false,swaggerDoc:"",x:180,y:160,wires:[["identity-route"]]},
    {id:"identity-post",type:"http in",z:"hotel",name:"Update named desk",url:"/identity-api/*",
     method:"post",upload:false,swaggerDoc:"",x:180,y:210,wires:[["identity-route"]]},
    {id:"identity-route",type:"function",z:"hotel",name:"Allowlisted API",func:$identity_proxy,outputs:2,
     x:400,y:160,wires:[["identity-upstream"],["identity-response"]]},
    {id:"identity-upstream",type:"http request",z:"hotel",name:"Verified TLS ingress",
     method:"use",ret:"obj",paytoqs:"ignore",url:"",tls:"",persist:false,headers:[],
     x:620,y:130,wires:[["identity-clean"]]},
    {id:"identity-clean",type:"function",z:"hotel",name:"No credential caching",
     func:"msg.headers = {'Cache-Control':'no-store','Content-Type':'application/json'}; if (!Number.isInteger(msg.statusCode)) { msg.statusCode = 502; msg.payload = {error:'desk_unavailable'}; } return msg;",
     outputs:1,x:820,y:130,wires:[["identity-response"]]},
    {id:"identity-response",type:"http response",z:"hotel",name:"Browser response",statusCode:"",
     headers:{},x:1050,y:200,wires:[]}
]
| if $ARGS.named.directory then
    map(select(.type | startswith("ui-") | not)) +
    [{id:"workspace-page",type:"http in",z:"hotel",method:"get",url:"/hotel/guest",
      name:"Hotel workspace",upload:false,swaggerDoc:"",x:170,y:70,wires:[["workspace-html"]]},
     {id:"workspace-html",type:"function",z:"hotel",name:"Local workspace shell",outputs:1,
      func:("const directory = '" + ($ARGS.named.directory|tojson|@base64) + "';\n" + $ARGS.named.page),
      x:400,y:70,wires:[["identity-response"]]}] |
    map(if .id == "identity-upstream" then
        {id, z, x, y, wires, name:"Property-pinned TLS relay", type:"function", outputs:1,
         func:("const properties = " + ($ARGS.named.directory|tojson) + ";\n" + $ARGS.named.relay)}
    else . end)
  else . end
