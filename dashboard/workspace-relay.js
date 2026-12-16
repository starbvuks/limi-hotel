// The preceding proxy enforces the browser origin, method, path and size.
// Each deployment supplies its own directory and CA mounts. No service account.
const station = msg.req.headers["x-hotel-property"]
try {
    if (!properties.some(site => site.id === station)) {
        msg.statusCode = 404
        msg.payload = {error: "unknown_property"}
        return msg
    }
    const local = global.get("propertyEndpoints")?.[station]
    const ca = await global.get("fs").readFile(local?.ca || "/run/properties/" + station + ".pem")
    const body = msg.method === "POST" ? JSON.stringify(msg.payload) : undefined
    if (body) msg.headers["Content-Length"] = Buffer.byteLength(body)
    const result = await new Promise((resolve, reject) => {
        const req = global.get("https").request({
            hostname: local ? "127.0.0.1" : "desk-ingress-" + station,
            port: local?.port || 8443, servername: local ? "localhost" : "ingress", ca,
            method: msg.method, headers: msg.headers, path: msg.url.slice("https://ingress:8443".length),
            timeout: 5000, agent: false,
        }, res => {
            let data = ""
            res.setEncoding("utf8")
            res.on("error", reject)
            res.on("data", chunk => {
                data += chunk
                if (data.length > 2000000) res.destroy(new Error("Response too large"))
            })
            res.on("end", () => resolve({status: res.statusCode, data}))
        })
        req.on("error", reject)
        req.on("timeout", () => req.destroy(new Error("Timeout")))
        req.end(body)
    })
    msg.statusCode = result.status
    msg.payload = JSON.parse(result.data)
} catch {
    msg.statusCode = 502
    msg.payload = {error: "desk_unavailable"}
}
return msg
