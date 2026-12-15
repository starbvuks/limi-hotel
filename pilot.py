"""Local hotel harness, durable workflow state and simulated Bifrost grants."""
import hashlib
import hmac
import json
import logging
import os
from pathlib import Path
import secrets
import sqlite3
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from time import monotonic, sleep, time
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

ROOT = Path(__file__).resolve().parent
PROPERTY = json.loads((ROOT / "config/property.json").read_text())
TOOLS = json.loads((ROOT / "config/tools.json").read_text())
WORKSPACES = json.loads((ROOT / "config/workspaces.json").read_text())["workspaces"]
IDENTITY = Path(os.getenv("PILOT_IDENTITY", "/run/pilot/identity.json"))
DB = Path(os.getenv("PILOT_DB", "/data/hotel.db"))

SCHEMA = """
PRAGMA journal_mode=WAL;
CREATE TABLE IF NOT EXISTS stays (
  id TEXT PRIMARY KEY, room TEXT, invite TEXT UNIQUE, invite_until REAL,
  session TEXT UNIQUE, expires REAL, active INTEGER
);
CREATE UNIQUE INDEX IF NOT EXISTS one_stay_per_room ON stays(room) WHERE active=1;
CREATE TABLE IF NOT EXISTS cases (
  id TEXT PRIMARY KEY, stay TEXT, room TEXT, request_key TEXT, quantity INTEGER,
  status TEXT, created REAL, UNIQUE(stay, request_key)
);
CREATE TABLE IF NOT EXISTS work (
  id TEXT PRIMARY KEY, case_id TEXT UNIQUE, status TEXT, assignee TEXT, due REAL
);
CREATE TABLE IF NOT EXISTS actions (
  id TEXT PRIMARY KEY, stay TEXT, room TEXT, request_key TEXT, capability TEXT,
  value INTEGER, status TEXT, lease TEXT, until REAL, verified INTEGER,
  UNIQUE(stay, request_key)
);
CREATE TABLE IF NOT EXISTS observations (room TEXT PRIMARY KEY, data TEXT);
CREATE TABLE IF NOT EXISTS events (
  seq INTEGER PRIMARY KEY AUTOINCREMENT, stay TEXT, room TEXT, kind TEXT, data TEXT, at REAL
);
"""


class Problem(Exception):
    def __init__(self, status, reason):
        self.status, self.reason = status, reason


def need(condition, status, reason):
    if not condition:
        raise Problem(status, reason)


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def connect():
    db = sqlite3.connect(DB, timeout=10)
    db.row_factory = sqlite3.Row
    return db


def one(db, sql, *params):
    row = db.execute(sql, params).fetchone()
    need(row is not None, 404, "record_not_found")
    return dict(row)


def new_id():
    return uuid4().hex


def mark(db, kind, data, stay=None, room=None):
    db.execute("INSERT INTO events(stay,room,kind,data,at) VALUES(?,?,?,?,?)",
               (stay, room, kind, json.dumps(data), time()))


def trace(db, name, outcome, stay=None, room=None, operation=None):
    mark(db, "tool.trace", {"tool": name, "outcome": outcome,
         "router": TOOLS["router"], "model_version": None, "operation": operation,
         "context_version": TOOLS["context_version"], "tool_version": TOOLS["version"]},
         stay, room)


def authenticate(db, header):
    token = header.removeprefix("Bearer ") if header.startswith("Bearer ") else ""
    need(bool(token), 401, "grant_required")
    for actor, info in json.loads(IDENTITY.read_text()).items():
        if hmac.compare_digest(info["hash"], digest(token)):
            return actor, info["role"], info.get("room"), None
    row = db.execute("SELECT id,room FROM stays WHERE session=? AND active=1 AND expires>?",
                     (digest(token), time())).fetchone()
    need(row is not None, 401, "grant_invalid_or_expired")
    return row["id"], "guest", row["room"], row["id"]


def scope(role, *allowed):
    need(role in allowed, 403, "role_scope_denied")


def room_scope(body, room):
    need(body.get("room", room) == room, 403, "room_scope_denied")


def key_from(body):
    key = body.get("key")
    need(isinstance(key, str) and 0 < len(key) <= 100, 400, "request_key_required")
    return key


def expire(db):
    now = time()
    expired = db.execute("SELECT id,room FROM stays WHERE active=1 AND expires<=?", (now,)).fetchall()
    for stay in expired:
        end_stay(db, stay["id"], stay["room"], "expired")
    overdue = db.execute("""
        SELECT w.id,c.stay,c.room FROM work w JOIN cases c ON c.id=w.case_id
        WHERE w.status='queued' AND w.due<=?
    """, (now,)).fetchall()
    for task in overdue:
        db.execute("UPDATE work SET status='escalated' WHERE id=?", (task["id"],))
        mark(db, "work.escalated", {"id": task["id"], "to": "reviewer"}, task["stay"], task["room"])


def end_stay(db, stay, room, reason):
    db.execute("UPDATE stays SET active=0,invite=NULL,session=NULL WHERE id=?", (stay,))
    db.execute("""UPDATE actions SET status='cancelled', lease=NULL
                  WHERE stay=? AND status IN ('queued','leased')""", (stay,))
    mark(db, "stay.ended", {"reason": reason}, stay, room)


def status(db, role, stay, query):
    try:
        after = max(0, int(query.get("after", ["0"])[0]))
    except ValueError as exc:
        raise Problem(400, "invalid_cursor") from exc
    if role == "guest":
        rows = db.execute("""SELECT seq,kind,data,at FROM events WHERE stay=? AND seq>?
                             AND kind NOT LIKE 'tool.%' ORDER BY seq LIMIT 100""", (stay, after))
        cases = db.execute("SELECT id,quantity,status FROM cases WHERE stay=? ORDER BY created", (stay,))
    else:
        rows = db.execute("SELECT seq,kind,data,at,room FROM events WHERE seq>? ORDER BY seq LIMIT 100", (after,))
        cases = db.execute("SELECT id,room,quantity,status FROM cases ORDER BY created")
    events = [{**dict(row), "data": json.loads(row["data"])} for row in rows]
    return {"cursor": events[-1]["seq"] if events else after, "events": events,
            "cases": [dict(case) for case in cases]}


def wait_for_status(db, role, stay, query, authorization):
    try:
        wait = min(10, max(0, int(query.get("wait", ["0"])[0])))
    except ValueError as exc:
        raise Problem(400, "invalid_wait") from exc
    deadline = monotonic() + wait
    while True:
        if wait:
            authenticate(db, authorization)
        result = status(db, role, stay, query)
        if result["events"] or monotonic() >= deadline:
            return result
        sleep(0.25)


def dispatch(db, method, path, query, body, header):
    if method == "GET" and path == "/health":
        return {"ok": db.execute("SELECT 1").fetchone()[0] == 1}
    if method == "POST" and path == "/v1/join":
        code = body.get("code")
        need(isinstance(code, str) and 0 < len(code) <= 100, 400, "invite_required")
        row = db.execute("""SELECT id,room,expires FROM stays WHERE invite=? AND active=1
                            AND invite_until>? AND expires>?""", (digest(code), time(), time())).fetchone()
        need(row is not None, 401, "invite_invalid_or_used")
        token = secrets.token_urlsafe(32)
        db.execute("UPDATE stays SET invite=NULL,session=? WHERE id=?", (digest(token), row["id"]))
        mark(db, "stay.joined", {}, row["id"], row["room"])
        return {"token": token, "stay": row["id"], "room": row["room"], "expires": row["expires"]}
    actor, role, room, stay = authenticate(db, header)

    if method == "GET" and path == "/v1/status":
        scope(role, "guest", "reviewer", "operator")
        return wait_for_status(db, role, stay, query, header)
    if method == "GET" and path == "/v1/context":
        scope(role, "guest")
        manifest = PROPERTY["rooms"][room]
        row = db.execute("SELECT data FROM observations WHERE room=?", (room,)).fetchone()
        sensors = json.loads(row["data"]) if row else {}
        for name in ("temperature", "door"):
            sensor = sensors.setdefault(name, {})
            if time() - sensor.get("observed_at", 0) > PROPERTY["sensor_max_age_seconds"]:
                sensor.update({"status": "stale" if sensor else "offline", "value": None})
        return {"stay": stay, "room": room, "area": manifest["area"], "sensors": sensors,
                "tools": WORKSPACES["guest"]["tools"],
                "context_version": TOOLS["context_version"]}
    if method == "GET" and path == "/v1/wiki":
        scope(role, "guest", "staff", "reviewer")
        name = query.get("page", ["hotel"])[0]
        need(name in ("hotel", "room"), 404, "wiki_page_not_found")
        return {"page": name, "content": (ROOT / f"wiki/{name}.md").read_text()}
    if method == "GET" and path == "/v1/work":
        scope(role, "staff", "reviewer")
        rows = db.execute("""SELECT w.id,w.status,w.assignee,w.due,c.room,c.quantity,c.id AS case_id
            FROM work w JOIN cases c ON c.id=w.case_id WHERE w.status IN ('queued','escalated')
            OR (w.status='claimed' AND (w.assignee=? OR ?='reviewer')) ORDER BY w.due""", (actor, role))
        cards = []
        for row in rows:
            card = dict(row)
            card["queue"] = PROPERTY["housekeeping_queue"]
            card["actions"] = {"queued": ["claim"], "claimed": ["complete"], "escalated": ["claim"]}[card["status"]]
            cards.append(card)
        return {"cards": cards}
    need(method == "POST", 404, "endpoint_not_found")
    parts = path.split("/")
    if path == "/v1/stays/invite":
        scope(role, "operator")
        room = body.get("room")
        need(isinstance(room, str) and room in PROPERTY["rooms"], 400, "room_unknown")
        need(not db.execute("SELECT 1 FROM stays WHERE room=? AND active=1", (room,)).fetchone(),
             409, "room_has_active_stay")
        stay, code = new_id(), secrets.token_urlsafe(32)
        db.execute("INSERT INTO stays VALUES(?,?,?,?,?,?,1)",
                   (stay, room, digest(code), time() + 600, None, time() + 8 * 3600))
        mark(db, "stay.invited", {}, stay, room)
        return {"stay": stay, "qr_payload": f"limi-hotel://join?code={code}"}
    if path == "/v1/stays/checkout":
        scope(role, "operator")
        row = one(db, "SELECT id,room FROM stays WHERE id=? AND active=1", body.get("stay"))
        end_stay(db, row["id"], row["room"], "checkout")
        return {"status": "closed"}
    if path == "/v1/requests":
        scope(role, "guest")
        room_scope(body, room)
        key, qty = key_from(body), body.get("quantity")
        need(body.get("kind") == "towels" and type(qty) is int and 1 <= qty <= 10, 400, "invalid_towel_request")
        prior = db.execute("SELECT id,quantity,status FROM cases WHERE stay=? AND request_key=?", (stay, key)).fetchone()
        if prior:
            need(prior["quantity"] == qty, 409, "request_key_reused")
            return dict(prior)
        case = new_id()
        db.execute("INSERT INTO cases VALUES(?,?,?,?,?,?,?)", (case, stay, room, key, qty, "received", time()))
        mark(db, "case.received", {"id": case, "quantity": qty}, stay, room)
        trace(db, "case.submit", "arguments_validated", stay, room, case)
        return {"id": case, "status": "received"}
    if len(parts) == 5 and parts[2] == "cases" and parts[4] == "approve" and path.startswith("/v1/"):
        scope(role, "reviewer")
        case = one(db, "SELECT * FROM cases WHERE id=?", parts[3])
        prior = db.execute("SELECT id,status FROM work WHERE case_id=?", (case["id"],)).fetchone()
        if prior:
            return dict(prior)
        work, due = new_id(), time() + PROPERTY["escalate_after_seconds"]
        db.execute("INSERT INTO work VALUES(?,?,?,NULL,?)", (work, case["id"], "queued", due))
        db.execute("UPDATE cases SET status='in_progress' WHERE id=?", (case["id"],))
        mark(db, "work.queued", {"id": work, "case": case["id"], "due": due}, case["stay"], case["room"])
        return {"id": work, "status": "queued"}
    if path.startswith("/v1/work/"):
        scope(role, "staff")
        parts = path.split("/")
        need(len(parts) == 5 and parts[4] in ("claim", "complete"), 404, "unknown_work_action")
        task = one(db, """SELECT w.*,c.stay,c.room FROM work w JOIN cases c ON c.id=w.case_id
                         WHERE w.id=?""", parts[3])
        if parts[4] == "claim":
            if task["assignee"] == actor and task["status"] == "claimed":
                return {"status": "claimed"}
            need(task["status"] in ("queued", "escalated"), 409, "work_unavailable")
            db.execute("UPDATE work SET status='claimed',assignee=? WHERE id=?", (actor, task["id"]))
            mark(db, "work.claimed", {"id": task["id"], "case": task["case_id"]}, task["stay"], task["room"])
            return {"status": "claimed"}
        need(task["assignee"] == actor and task["status"] in ("claimed", "completed"), 409, "claim_required")
        if task["status"] != "completed":
            db.execute("UPDATE work SET status='completed' WHERE id=?", (task["id"],))
            db.execute("UPDATE cases SET status='completed' WHERE id=?", (task["case_id"],))
            mark(db, "work.completed", {"id": task["id"], "case": task["case_id"]}, task["stay"], task["room"])
            trace(db, "work.complete", "staff_confirmed", task["stay"], task["room"], task["case_id"])
        return {"status": "completed"}
    if path == "/v1/actions":
        scope(role, "guest")
        room_scope(body, room)
        key, value, capability = key_from(body), body.get("value"), body.get("capability")
        need(type(value) is bool and isinstance(capability, str) and 0 < len(capability) <= 80,
             400, "invalid_capability_arguments")
        prior = db.execute("SELECT id,value,capability,status FROM actions WHERE stay=? AND request_key=?",
                           (stay, key)).fetchone()
        if prior:
            need(prior["value"] == value and prior["capability"] == capability, 409, "request_key_reused")
            return {"id": prior["id"], "status": prior["status"]}
        action = new_id()
        state = "queued" if capability == "light.set" else "capability_missing"
        db.execute("INSERT INTO actions VALUES(?,?,?,?,?,?,?,NULL,NULL,NULL)",
                   (action, stay, room, key, capability, value, state))
        mark(db, f"action.{state}", {"id": action, "capability": capability}, stay, room)
        trace(db, "room.light.set" if state == "queued" else None,
              "arguments_validated" if state == "queued" else state, stay, room, action)
        return {"id": action, "status": state}
    if path == "/v1/worker/lease":
        scope(role, "room")
        running = db.execute("SELECT 1 FROM actions WHERE room=? AND status='leased' AND until>?", (room, time())).fetchone()
        if running:
            return {"job": None}
        candidate = db.execute("""SELECT id,value,capability FROM actions WHERE room=? AND
            (status='queued' OR (status='leased' AND until<=?)) ORDER BY rowid LIMIT 1""", (room, time())).fetchone()
        if not candidate:
            return {"job": None}
        lease = new_id()
        db.execute("UPDATE actions SET status='leased',lease=?,until=? WHERE id=?", (lease, time() + 20, candidate["id"]))
        return {"job": {**dict(candidate), "lease": lease}}
    if path == "/v1/worker/complete":
        scope(role, "room")
        row = one(db, "SELECT * FROM actions WHERE id=? AND room=?", body.get("id"), room)
        need(row["status"] == "leased" and row["lease"] == body.get("lease") and row["until"] > time(),
             409, "lease_lost")
        result = body.get("observed")
        verified = type(result) is bool and row["value"] == result
        state = "completed" if verified else "unconfirmed"
        db.execute("UPDATE actions SET status=?,verified=?,lease=NULL WHERE id=?", (state, verified, row["id"]))
        mark(db, f"action.{state}", {"id": row["id"], "verified": verified,
             "observed": result if type(result) is bool else None}, row["stay"], room)
        trace(db, "room.light.set", "completion_verified" if verified else "unconfirmed",
              row["stay"], room, row["id"])
        return {"status": state}
    if path == "/v1/worker/observe":
        scope(role, "room")
        sensors = {}
        for name in ("temperature", "door"):
            item = body.get(name)
            need(isinstance(item, dict) and item.get("status") in ("ok", "offline"), 400, "invalid_observation")
            stamp, value = item.get("observed_at"), item.get("value")
            need(type(stamp) in (int, float) and 0 <= stamp <= time() + 10, 400, "invalid_observation_timestamp")
            valid = (type(value) in (int, float) and -60 <= value <= 100) if name == "temperature" else type(value) is bool
            need(valid if item["status"] == "ok" else value is None, 400, "invalid_observation_value")
            sensors[name] = {"status": item["status"], "observed_at": stamp, "value": value,
                             "unit": "°C" if name == "temperature" else "open"}
        db.execute("INSERT INTO observations VALUES(?,?) ON CONFLICT(room) DO UPDATE SET data=excluded.data",
                   (room, json.dumps(sensors)))
        return {"accepted": True}
    if path == "/v1/telemetry/correction":
        scope(role, "reviewer", "operator")
        code = body.get("reason")
        need(code in ("tool_selection", "arguments", "state", "context"), 400, "invalid_correction")
        operation = body.get("operation")
        need(isinstance(operation, str) and len(operation) == 32, 400, "operation_required")
        target = db.execute("""SELECT stay,room FROM cases WHERE id=?
            UNION ALL SELECT stay,room FROM actions WHERE id=?""", (operation, operation)).fetchone()
        need(target is not None, 404, "operation_not_found")
        mark(db, "tool.staff_correction", {"reason": code, "operation": operation}, target["stay"], target["room"])
        return {"accepted": True}
    raise Problem(404, "endpoint_not_found")


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.handle_request()

    def do_POST(self):
        self.handle_request()

    def handle_request(self):
        path = urlsplit(self.path)
        db = connect()
        code = 200
        try:
            size = int(self.headers.get("Content-Length", "0"))
            need(0 <= size <= 8192, 413, "payload_too_large")
            body = json.loads(self.rfile.read(size)) if self.command == "POST" and size else {}
            need(isinstance(body, dict), 400, "object_required")
            with db:
                if self.command == "POST":
                    db.execute("BEGIN IMMEDIATE")
                    expire(db)
                result = dispatch(db, self.command, path.path, parse_qs(path.query), body,
                                  self.headers.get("Authorization", ""))
        except Problem as exc:
            code, result = exc.status, {"error": exc.reason}
            if code in (401, 403):
                with db:
                    trace(db, "permission", "access_denied")
        except (ValueError, TypeError, sqlite3.InterfaceError, sqlite3.ProgrammingError):
            code, result = 400, {"error": "malformed_input"}
        except Exception:
            logging.exception("Unhandled pilot request")
            code, result = 500, {"error": "internal_error"}
        finally:
            db.close()
        raw = json.dumps(result).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def log_message(self, *_):
        pass


def main():
    DB.parent.mkdir(parents=True, exist_ok=True)
    with connect() as db:
        db.executescript(SCHEMA)
    ThreadingHTTPServer((os.getenv("PILOT_BIND", "127.0.0.1"), 8777), Handler).serve_forever()


if __name__ == "__main__":
    main()
