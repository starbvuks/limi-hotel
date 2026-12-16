// Two isolated property desks, projected into one rehearsal kitchen queue.
const https = global.get("https");
const fs = global.get("fs");

async function callDesk(station, path, method = "GET") {
    const [ca, token] = await Promise.all([
        fs.readFile("/run/kitchen/" + station + "/ca.pem"),
        fs.readFile("/run/kitchen/" + station + "/session/grant", "utf8")
    ]);
    const body = method === "POST" ? JSON.stringify({property: properties[station].id}) : undefined;
    return new Promise((resolve, reject) => {
        const req = https.request({
            hostname: "desk-ingress-" + station, port: 8443,
            // DNS selects the property. TLS authenticates its issuing CA and ingress identity.
            servername: "ingress", ca, path, method, timeout: 4000,
            headers: {Authorization: "Bearer " + token.trim(),
                ...(body ? {"Content-Type": "application/json", "Content-Length": Buffer.byteLength(body)} : {})}
        }, (response) => {
            let payload = "";
            response.setEncoding("utf8");
            response.on("error", reject);
            response.on("data", (chunk) => {
                payload += chunk;
                if (payload.length > 1_000_000) req.destroy(new Error("Queue response too large"));
            });
            response.on("end", () => {
                if (response.statusCode !== 200) return reject(new Error("Request rejected by property"));
                try { resolve(JSON.parse(payload)); } catch (error) { reject(error); }
            });
        });
        req.on("error", reject);
        req.on("timeout", () => req.destroy(new Error("Property did not respond")));
        req.end(body);
    });
}

if (msg.topic !== "refresh") {
    const {station, id} = msg.payload || {};
    if (!["claim", "complete"].includes(msg.topic) || !Object.hasOwn(properties, station)
        || typeof id !== "string" || !/^[a-f0-9]{32}$/.test(id)) return null;
    const label = properties[station].label;
    let status = label + " · " + (msg.topic === "claim" ? "Order claimed" : "Order completed");
    try {
        await callDesk(station, "/v1/work/" + id + "/" + msg.topic, "POST");
    } catch {
        status = label + " · Action rejected or unavailable. Check the refreshed queue.";
    }
    const updated = await refresh();
    if (updated) updated[3] = {_client: msg._client, payload: status};
    else return [null, null, null, {_client: msg._client, payload: status}];
    return updated;
}

return await refresh();

async function refresh() {
    // Suppress overlapping polls so slow responses cannot overwrite newer boards.
    if (context.get("refreshing")) return null;
    context.set("refreshing", true);
    try {
        const results = await Promise.allSettled(Object.entries(properties).map(async ([station, property]) => {
            const result = await callDesk(station, "/v1/work");
            if (result.property !== property.id) throw new Error("Property identity mismatch");
            return result.cards.map(({id, room, request, actions}) =>
                ({id, station, property: property.label, room, request, actions}));
        }));
        const cards = results.flatMap((result) => result.status === "fulfilled" ? result.value : []);
        const status = Object.values(properties).map((property, index) =>
            property.label + " · " + (results[index].status === "fulfilled" ? "Connected" : "Unavailable")
        ).join("  |  ");
        return [{payload: cards.filter((card) => card.actions.includes("claim"))},
            {payload: cards.filter((card) => card.actions.includes("complete"))}, {payload: status}, null];
    } finally {
        context.set("refreshing", false);
    }
}
