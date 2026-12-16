// Node-RED function. Forward only the named desk's browser routes.
const method = msg.req.method
const origin = "http://localhost:" + env.get("HOTEL_SECURE_DASHBOARD_PORT")
const path = msg.req.path.slice("/identity-api".length)
const reads = ["/identity/setup", "/identity/board", "/identity/desk", "/identity/me", "/status", "/work"]
const writes = [
    "/identity/link/begin", "/identity/link/finish",
    "/identity/register/begin", "/identity/register/finish", "/identity/login/begin", "/identity/login/finish",
    "/identity/setup", "/identity/logout", "/identity/guest/invite", "/identity/staff/invite", "/identity/staff/revoke",
    "/stays/checkout", "/requests",
]
const allowed = method === "GET" ? reads.includes(path) :
    writes.includes(path) || /^\/work\/[a-f0-9]{32}\/(claim|complete|accept)$/.test(path)
const reject = (statusCode, error) => [null, {
    ...msg, statusCode, payload: {error}, headers: {"Cache-Control": "no-store"},
}]
if (msg.req.headers.host !== origin.slice("http://".length) ||
    (method === "POST" && msg.req.headers.origin !== origin)) {
    return reject(403, "open_at_localhost")
}
if (!allowed) return reject(404, "endpoint_not_found")
if (method === "POST" && msg.req.headers["content-type"] !== "application/json") {
    return reject(415, "json_required")
}
msg.url = "https://ingress:8443/v1" + path
msg.method = method
msg.headers = {Accept: "application/json"}
const authorization = msg.req.headers.authorization
if (authorization) msg.headers.Authorization = authorization
if (method === "POST") {
    msg.headers.Origin = origin
    msg.headers["Content-Type"] = "application/json"
    if (JSON.stringify(msg.payload).length > 8192) return reject(413, "payload_too_large")
} else {
    delete msg.payload
}
return [msg, null]
