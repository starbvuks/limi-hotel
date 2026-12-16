// Evaluated by a Node-RED function node. FlowFuse supplies the socket ID server-side.
// This rehearsal session map is volatile. A real stay is owned by the property system.
const sessions = flow.get("secureGuests") || {};
const socketId = msg._client?.socketId;
const now = Date.now();
const scope = (id) => ({_client: {socketId: id}});
const save = () => flow.set("secureGuests", sessions);

if (action === "poll" || action === "renew") {
    const refresh = [];
    const cleanup = [];
    for (const [id, session] of Object.entries(sessions)) {
        if (!session.disconnectedAt) {
            if (session.guest) refresh.push(scope(id));
            continue;
        }
        if (action === "renew" || now - session.disconnectedAt < 60000) continue;
        if (!session.stayId) {
            delete sessions[id];
        } else if (!session.cleanupAt || now - session.cleanupAt > 10000) {
            session.cleanupAt = now;
            cleanup.push(scope(id));
        }
    }
    save();
    return action === "renew" ? [refresh] : [refresh, cleanup];
}

if (typeof socketId !== "string" || !/^[A-Za-z0-9_-]{12,128}$/.test(socketId)) return null;
const session = Object.hasOwn(sessions, socketId) ? sessions[socketId] : undefined;
const scoped = scope(socketId);

switch (action) {
case "connection":
    if (msg.payload === "client-connected") {
        if (session) delete session.disconnectedAt;
        save();
        return scoped;
    }
    if (msg.payload === "client-disconnected" && session) {
        session.disconnectedAt = now;
        save();
    }
    break;
case "start":
    if (session?.stayId || session?.starting || Object.keys(sessions).length >= 100) return null;
    sessions[socketId] = {starting: true};
    save();
    return msg;
case "invite":
    if (!session?.starting || !msg.payload?.stay) return null;
    session.stayId = msg.payload.stay;
    save();
    return msg;
case "join":
    if (!session?.stayId || session.stayId !== msg.payload?.stay || !msg.payload?.token) return null;
    session.guest = msg.payload;
    delete session.starting;
    save();
    return scoped;
case "renewed":
    if (!session?.guest || session.stayId !== msg.sessionId || !msg.payload?.token) return null;
    session.guest = {...session.guest, ...msg.payload};
    save();
    break;
case "clear":
    if (!session) return null;
    delete sessions[socketId];
    save();
    return scoped;
case "expire":
    if (!session?.guest || session.stayId !== msg.sessionId) return null;
    delete session.guest;
    save();
    return scoped;
case "failure":
    if (!session) return null;
    if ((msg.call === "invite" || msg.call === "join") && !session.stayId) {
        delete sessions[socketId];
    } else if (msg.call === "join") {
        delete session.starting;
    } else if (msg.call === "checkout" && msg.statusCode === 404 && session.disconnectedAt) {
        delete sessions[socketId];
    }
    save();
    break;
}
return null;
