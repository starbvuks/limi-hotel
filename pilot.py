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
from threading import BoundedSemaphore, Thread
from time import monotonic, sleep, time
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

import agent_intake
from security.transport import SECURE, TLSServer, principal, protect

if SECURE:
    from security import audit, bifrost, identity as staff_identity

ROOT = Path(__file__).resolve().parent
PROPERTY = json.loads((ROOT / "config/property.json").read_text())
STAFF = {"operator": "operator", "reviewer": "reviewer", **dict.fromkeys(PROPERTY["staff"], "staff")}
TOOLS = json.loads((ROOT / "config/tools.json").read_text())
DEVICE_SENSORS = json.loads((ROOT / "config/commissioning-devices.json").read_text())["sensors"]
COMMISSIONING = os.getenv("PILOT_COMMISSIONING") == "1"
SENSOR_NAMES = tuple(DEVICE_SENSORS) if COMMISSIONING else ("temperature", "door")
WORKSPACES = json.loads((ROOT / "config/workspaces.json").read_text())["workspaces"]
IDENTITY = Path(os.getenv("PILOT_IDENTITY", "/run/pilot/identity.json"))
DB = Path(os.getenv("PILOT_DB", "/data/hotel.db"))
WORK_DEADLINE = int(os.getenv("PILOT_WORK_DEADLINE_SECONDS", PROPERTY["escalate_after_seconds"]))
AUTO_REVIEW = not SECURE and os.getenv("PILOT_AUTO_REVIEW") == "1"
AGENT_SLOT = BoundedSemaphore()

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
CREATE INDEX IF NOT EXISTS work_due ON work(status,due);
CREATE TABLE IF NOT EXISTS handoffs (work_id TEXT PRIMARY KEY, target TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS deadline_notices (work_id TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS property_clock (id INTEGER PRIMARY KEY CHECK(id=1), phase TEXT NOT NULL);
INSERT OR IGNORE INTO property_clock VALUES(1,'day');
CREATE TABLE IF NOT EXISTS actions (
  id TEXT PRIMARY KEY, stay TEXT, room TEXT, request_key TEXT, capability TEXT,
  value INTEGER, status TEXT, lease TEXT, until REAL, verified INTEGER,
  UNIQUE(stay, request_key)
);
CREATE TABLE IF NOT EXISTS observations (room TEXT PRIMARY KEY, data TEXT);
CREATE TABLE IF NOT EXISTS events (
  seq INTEGER PRIMARY KEY AUTOINCREMENT, stay TEXT, room TEXT, kind TEXT, data TEXT, at REAL
);
CREATE TABLE IF NOT EXISTS agent_runs (
  id TEXT PRIMARY KEY, stay TEXT, request_key TEXT, started REAL, result TEXT,
  UNIQUE(stay, request_key)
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


def authenticate(db, header, peer=None):
    if SECURE and peer in ("device-gateway", "room-201"):
        return peer, "gateway" if peer == "device-gateway" else "room", "201", None
    token = header.removeprefix("Bearer ") if header.startswith("Bearer ") else ""
    need(0 < len(token) <= 128, 401, "grant_required")
    if SECURE:
        actor = staff_identity.resolve(db, token)
        if actor in STAFF:
            return actor, STAFF[actor], None, None
        row = bifrost.resolve(db, digest(token))
    else:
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
        SELECT w.id,w.status,c.stay,c.room FROM work w JOIN cases c ON c.id=w.case_id
        WHERE w.status IN ('queued','claimed') AND w.due<=?
        AND NOT EXISTS (SELECT 1 FROM deadline_notices n WHERE n.work_id=w.id)
    """, (now,)).fetchall()
    for task in overdue:
        if task["status"] == "queued":
            db.execute("UPDATE work SET status='escalated' WHERE id=?", (task["id"],))
        db.execute("INSERT INTO deadline_notices VALUES(?)", (task["id"],))
        mark(db, "work.escalated", {"id": task["id"], "to": "reviewer"}, task["stay"], task["room"])


def run_workflows():
    while True:
        sleep(1)
        db = connect()
        try:
            with db:
                db.execute("BEGIN IMMEDIATE")
                expire(db)
                if AUTO_REVIEW:
                    review_towel_cases(db)
        except sqlite3.Error:
            logging.exception("Could not advance pilot workflows")
        finally:
            db.close()


def roster(db):
    phase = one(db, "SELECT phase FROM property_clock WHERE id=1")["phase"]
    minute = PROPERTY["rehearsal_clock"][phase]
    return {
        "phase": phase,
        "clock": f"{minute // 60:02d}:{minute % 60:02d}",
        "staff": {
            actor: {**entry, "active": entry["starts"] <= minute < entry["ends"]}
            for actor, entry in PROPERTY["staff"].items()
        },
    }


def staff_scope(shifts, actor, floor):
    entry = shifts["staff"].get(actor)
    need(entry is not None, 403, "staff_grant_unknown")
    need(entry["active"], 403, "shift_inactive")
    need(floor in entry["floors"], 403, "floor_scope_denied")


def approve_case(db, case):
    prior = db.execute("SELECT id,status FROM work WHERE case_id=?", (case["id"],)).fetchone()
    if prior:
        return dict(prior)
    work, due = new_id(), time() + WORK_DEADLINE
    db.execute("INSERT INTO work VALUES(?,?,?,NULL,?)", (work, case["id"], "queued", due))
    db.execute("UPDATE cases SET status='in_progress' WHERE id=?", (case["id"],))
    mark(db, "work.queued", {"id": work, "case": case["id"], "due": due}, case["stay"], case["room"])
    return {"id": work, "status": "queued"}


def review_towel_cases(db):
    policy = WORKSPACES["reviewer_agent"]
    if "case.approve" not in policy["tools"]:
        return
    # The current case contract admits only validated towel requests.
    cases = db.execute("""SELECT c.* FROM cases c JOIN stays s ON s.id=c.stay AND s.room=c.room
                          WHERE c.status='received' AND s.active=1 AND s.expires>?
                          ORDER BY c.created, c.id""", (time(),)).fetchall()
    quantity = TOOLS["tools"]["case.submit"]["fields"]["quantity"]
    for case in cases:
        floor = PROPERTY["rooms"].get(case["room"], {}).get("floor")
        queue = PROPERTY["floors"].get(floor, {}).get("housekeeping_queue")
        if not queue or not quantity["minimum"] <= case["quantity"] <= quantity["maximum"]:
            continue
        work = approve_case(db, case)
        mark(db, "review.dispatched",
             {"id": work["id"], "case": case["id"], "tool": "case.approve",
              "policy": policy["policy"], "floor": floor, "queue": queue}, case["stay"], case["room"])


def work_cards(db, actor, role):
    shifts = roster(db)
    rows = db.execute("""SELECT w.id,w.status,w.assignee,w.due,c.room,c.quantity,c.id AS case_id,
            h.target AS handoff_to, n.work_id IS NOT NULL AS overdue
        FROM work w JOIN cases c ON c.id=w.case_id
        LEFT JOIN handoffs h ON h.work_id=w.id
        LEFT JOIN deadline_notices n ON n.work_id=w.id
        WHERE w.status IN ('queued','escalated','claimed') ORDER BY w.due,w.id""")
    cards = []
    for row in rows:
        card = dict(row)
        floor = PROPERTY["rooms"][card["room"]]["floor"]
        card.update(floor=floor, queue=PROPERTY["floors"][floor]["housekeeping_queue"])
        if role == "reviewer":
            card["actions"] = ["handoff"] if card["status"] == "claimed" else []
        else:
            entry = shifts["staff"][actor]
            if not entry["active"] or floor not in entry["floors"]:
                continue
            if card["status"] in ("queued", "escalated"):
                card["actions"] = ["claim"]
            elif card["handoff_to"] == actor:
                card["actions"] = ["accept"]
            elif card["assignee"] == actor:
                card["actions"] = [] if card["handoff_to"] else ["complete"]
            else:
                continue
        cards.append(card)
    return {"cards": cards, "phase": shifts["phase"], "clock": shifts["clock"],
            "coverage": shifts["staff"].get(actor) if role == "staff" else shifts["staff"]}


def handoff(db, task, target, floor):
    need(task["status"] == "claimed", 409, "claim_required")
    need(target != task["assignee"], 409, "already_assigned")
    staff_scope(roster(db), target, floor)
    if target != task["handoff_to"]:
        db.execute("""INSERT INTO handoffs VALUES(?,?)
                      ON CONFLICT(work_id) DO UPDATE SET target=excluded.target""", (task["id"], target))
        mark(db, "work.handoff_requested",
             {"id": task["id"], "case": task["case_id"],
              "staff": {"from": task["assignee"], "to": target}}, task["stay"], task["room"])
    return {"status": "handoff_pending"}


def change_work(db, actor, role, work, action, body):
    scope(role, "reviewer" if action == "handoff" else "staff")
    task = one(db, """SELECT w.*,c.stay,c.room,h.target AS handoff_to FROM work w
        JOIN cases c ON c.id=w.case_id LEFT JOIN handoffs h ON h.work_id=w.id
        WHERE w.id=?""", work)
    floor = PROPERTY["rooms"][task["room"]]["floor"]
    if action == "handoff":
        target = body.get("target")
        need(isinstance(target, str) and target in PROPERTY["staff"], 400, "staff_target_unknown")
        return handoff(db, task, target, floor)
    staff_scope(roster(db), actor, floor)
    status = task["status"]
    if action == "claim":
        if task["assignee"] == actor and status == "claimed":
            return {"status": status}
        need(status in ("queued", "escalated"), 409, "work_unavailable")
        db.execute("UPDATE work SET status='claimed',assignee=? WHERE id=?", (actor, work))
        event, status = "work.claimed", "claimed"
    elif action == "accept":
        need(status == "claimed", 409, "claim_required")
        if task["handoff_to"] is None and task["assignee"] == actor:
            return {"status": status}
        need(task["handoff_to"] == actor, 403, "handoff_target_required")
        db.execute("UPDATE work SET assignee=? WHERE id=?", (actor, work))
        db.execute("DELETE FROM handoffs WHERE work_id=?", (work,))
        event = "work.handoff_accepted"
    else:
        need(task["assignee"] == actor and status in ("claimed", "completed"), 409, "claim_required")
        if status == "completed":
            return {"status": status}
        need(task["handoff_to"] is None, 409, "handoff_pending")
        db.execute("UPDATE work SET status='completed' WHERE id=?", (work,))
        db.execute("UPDATE cases SET status='completed' WHERE id=?", (task["case_id"],))
        trace(db, "work.complete", "staff_confirmed", task["stay"], task["room"], task["case_id"])
        event, status = "work.completed", "completed"
    mark(db, event, {"id": work, "case": task["case_id"], "staff": actor}, task["stay"], task["room"])
    return {"status": status}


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
        cases = db.execute("""SELECT c.id,c.quantity,c.status,
            CASE WHEN h.work_id IS NOT NULL THEN 'handoff_pending' ELSE w.status END AS delivery
            FROM cases c LEFT JOIN work w ON w.case_id=c.id
            LEFT JOIN handoffs h ON h.work_id=w.id WHERE c.stay=? ORDER BY c.created""", (stay,))
    else:
        rows = db.execute("SELECT seq,kind,data,at,room FROM events WHERE seq>? ORDER BY seq LIMIT 100", (after,))
        cases = db.execute("SELECT id,room,quantity,status FROM cases ORDER BY created")
    events = [{**dict(row), "data": json.loads(row["data"])} for row in rows]
    if role == "guest":
        for event in events:
            event["data"].pop("staff", None)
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


def room_observations(db, room, names):
    row = db.execute("SELECT data FROM observations WHERE room=?", (room,)).fetchone()
    saved = json.loads(row["data"]) if row else {}
    sensors = {}
    for name in names:
        sensor = saved.get(name, {"status": "offline", "value": None})
        if sensor.get("status") == "ok" and time() - sensor.get("observed_at", 0) > PROPERTY["sensor_max_age_seconds"]:
            sensor.update({"status": "stale", "value": None})
        sensors[name] = sensor
    return sensors

def dispatch(db, method, path, query, body, header, peer=None, audit_actor=None):
    if method == "GET" and path == "/health":
        return {"ok": db.execute("SELECT 1").fetchone()[0] == 1}
    if method == "POST" and path == "/v1/join":
        code = body.get("code")
        need(isinstance(code, str) and 0 < len(code) <= 100, 400, "invite_required")
        row = db.execute("""SELECT id,room,expires FROM stays WHERE invite=? AND active=1
                            AND invite_until>? AND expires>?""", (digest(code), time(), time())).fetchone()
        need(row is not None, 401, "invite_invalid_or_used")
        if SECURE:
            token, expires = bifrost.issue(db, row["id"], row["expires"], digest)
        else:
            token, expires = secrets.token_urlsafe(32), row["expires"]
            db.execute("UPDATE stays SET invite=NULL,session=? WHERE id=?", (digest(token), row["id"]))
        mark(db, "stay.joined", {}, row["id"], row["room"])
        return {"token": token, "stay": row["id"], "room": row["room"], "expires": expires}
    actor, role, room, stay = authenticate(db, header, peer)
    if audit_actor is not None:
        audit_actor.update(role=role, actor=actor if role in STAFF.values() else None)
    if SECURE and method == "POST" and path == "/v1/security/renew":
        scope(role, "guest")
        expires = one(db, "SELECT expires FROM stays WHERE id=?", stay)["expires"]
        token, deadline = bifrost.issue(db, stay, expires, digest)
        return {"token": token, "expires": deadline}

    if method == "GET" and path == "/v1/status":
        scope(role, "guest", "reviewer", "operator")
        return wait_for_status(db, role, stay, query, header)
    if method == "GET" and path == "/v1/context":
        scope(role, "guest")
        manifest = PROPERTY["rooms"][room]
        names = [name for name in SENSOR_NAMES if DEVICE_SENSORS[name].get("guest")]
        sensors = room_observations(db, room, names)
        return {"stay": stay, "room": room, "area": manifest["area"], "sensors": sensors,
                "tools": WORKSPACES["guest"]["tools"],
                "context_version": TOOLS["context_version"]}
    if COMMISSIONING and method == "GET" and path == "/v1/commission/devices":
        scope(role, "operator")
        selected = query.get("room", ["201"])[0]
        need(selected == "201", 404, "room_not_commissioned")
        return {"room": selected, "fixtures": True, "sensors": room_observations(db, selected, SENSOR_NAMES)}
    if COMMISSIONING and method == "GET" and path == "/v1/worker/scope":
        scope(role, "gateway" if SECURE else "room")
        need(room == "201", 403, "room_not_commissioned")
        return {"room": room}
    if method == "GET" and path == "/v1/wiki":
        scope(role, "guest", "staff", "reviewer")
        name = query.get("page", ["hotel"])[0]
        need(name in ("hotel", "room"), 404, "wiki_page_not_found")
        return {"page": name, "content": (ROOT / f"wiki/{name}.md").read_text()}
    if method == "GET" and path == "/v1/work":
        scope(role, "staff", "reviewer")
        return work_cards(db, actor, role)
    need(method == "POST", 404, "endpoint_not_found")
    parts = path.split("/")
    if path == "/v1/rehearsal/clock":
        scope(role, "operator")
        phase = body.get("phase")
        need(isinstance(phase, str) and phase in PROPERTY["rehearsal_clock"], 400, "unknown_shift_phase")
        db.execute("UPDATE property_clock SET phase=? WHERE id=1", (phase,))
        mark(db, "clock.rehearsed", {"phase": phase})
        return roster(db)
    if path == "/v1/stays/invite":
        scope(role, "operator")
        room = body.get("room")
        need(isinstance(room, str) and room in PROPERTY["rooms"], 400, "room_unknown")
        need(not COMMISSIONING or room == "201", 404, "room_not_commissioned")
        need(not db.execute("SELECT 1 FROM stays WHERE room=? AND active=1", (room,)).fetchone(),
             409, "room_has_active_stay")
        stay, code = new_id(), secrets.token_urlsafe(32)
        db.execute("INSERT INTO stays(id,room,invite,invite_until,session,expires,active) VALUES(?,?,?,?,?,?,1)",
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
        return approve_case(db, case)
    if path.startswith("/v1/work/"):
        need(len(parts) == 5 and parts[4] in ("claim", "complete", "handoff", "accept"),
             404, "unknown_work_action")
        return change_work(db, actor, role, parts[3], parts[4], body)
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
        scope(role, "gateway" if SECURE else "room")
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
    if COMMISSIONING and path == "/v1/worker/verify":
        scope(role, "gateway" if SECURE else "room")
        need(room == "201", 403, "room_not_commissioned")
        row = one(db, """SELECT a.room,a.value,a.capability FROM actions a JOIN stays s ON s.id=a.stay
            WHERE a.id=? AND a.room=? AND a.lease=? AND a.status='leased' AND a.until>?
            AND s.active=1 AND s.expires>? AND s.room=a.room""",
                  body.get("id"), room, body.get("lease"), time(), time())
        need(row["capability"] == "light.set", 403, "capability_scope_denied")
        return {"room": row["room"], "value": bool(row["value"])}
    if path == "/v1/worker/observe":
        scope(role, "gateway" if SECURE else "room")
        sensors = {}
        for name in SENSOR_NAMES:
            spec = DEVICE_SENSORS[name]
            item = body.get(name)
            need(isinstance(item, dict) and item.get("status") in ("ok", "offline"), 400, "invalid_observation")
            stamp, value = item.get("observed_at"), item.get("value")
            need(type(stamp) in (int, float) and 0 <= stamp <= time() + 10, 400, "invalid_observation_timestamp")
            valid = (type(value) in (int, float) and spec["min"] <= value <= spec["max"]) if "unit" in spec else type(value) is bool
            need(valid if item["status"] == "ok" else value is None, 400, "invalid_observation_value")
            sensors[name] = {"status": item["status"], "observed_at": stamp, "value": value,
                             "unit": spec.get("unit", "open" if name == "door" else None)}
            reported = item.get("source_reported_at")
            if type(reported) in (int, float) and 0 <= reported <= time() + 10:
                sensors[name]["source_reported_at"] = reported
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


def finish_agent_run(db, run, stay, room, outcome, **details):
    result = {"run": run, "outcome": outcome, **details}
    event = "agent.case_created" if "case" in details else "agent.no_action"
    mark(db, event, {"id": run, "outcome": outcome, **details}, stay, room)
    db.execute("UPDATE agent_runs SET result=? WHERE id=?", (json.dumps(result), run))
    return result


def run_agent_intake(db, body, authorization):
    need(not SECURE and agent_intake.URL and agent_intake.MODEL, 404, "agent_not_configured")
    _, role, room, stay = authenticate(db, authorization)
    scope(role, "guest")
    room_scope(body, room)
    tool = "case.submit"
    need(tool in WORKSPACES["guest"]["tools"], 403, "tool_not_allowed")
    key = key_from(body)
    message = body.get("message")
    need(isinstance(message, str) and 0 < len(message.strip()) <= 500, 400, "message_required")
    need(AGENT_SLOT.acquire(blocking=False), 503, "agent_busy")
    try:
        with db:
            db.execute("BEGIN IMMEDIATE")
            authenticate(db, authorization)
            prior = db.execute("SELECT * FROM agent_runs WHERE stay=? AND request_key=?", (stay, key)).fetchone()
            if prior:
                if prior["result"]:
                    return json.loads(prior["result"])
                if time() - prior["started"] < agent_intake.TIMEOUT + 8:
                    return {"run": prior["id"], "outcome": "running"}
                return finish_agent_run(db, prior["id"], stay, room, "interrupted")
            run = new_id()
            db.execute("INSERT INTO agent_runs VALUES(?,?,?,?,NULL)", (run, stay, key, time()))
            mark(db, "agent.started", {"id": run, "model": agent_intake.MODEL}, stay, room)

        fields = TOOLS["tools"][tool]["fields"]
        outcome, quantity = agent_intake.propose(message.strip(), fields["quantity"])
        with db:
            db.execute("BEGIN IMMEDIATE")
            if outcome == "tool_selected":
                mark(db, "agent.tool_selected",
                     {"id": run, "tool": tool, "quantity": quantity,
                      "model": agent_intake.MODEL, "tool_version": TOOLS["version"],
                      "context_version": TOOLS["context_version"]}, stay, room)
                try:
                    case = dispatch(db, "POST", TOOLS["tools"][tool]["path"], {},
                                    {"kind": "towels", "quantity": quantity, "key": f"agent-{run}"},
                                    authorization)
                except Problem as exc:
                    outcome = exc.reason
                else:
                    return finish_agent_run(db, run, stay, room, "case_created", case=case["id"], quantity=quantity)
            return finish_agent_run(db, run, stay, room, outcome)
    finally:
        AGENT_SLOT.release()


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(12)

    def do_GET(self):
        self.handle_request()

    def do_POST(self):
        self.handle_request()

    def handle_request(self):
        path = urlsplit(self.path)
        db = connect()
        code = 200
        peer = principal(self.connection) if SECURE else None
        audit_actor = {}
        try:
            size = int(self.headers.get("Content-Length", "0"))
            need(0 <= size <= 8192, 413, "payload_too_large")
            body = json.loads(self.rfile.read(size)) if self.command == "POST" and size else {}
            need(isinstance(body, dict), 400, "object_required")
            if self.command == "POST" and path.path == "/v1/agent/intake":
                result = run_agent_intake(db, body, self.headers.get("Authorization", ""))
            else:
                code, result = self.handle_workflow(db, path, body, peer, audit_actor)
        except Problem as exc:
            code, result = exc.status, {"error": exc.reason}
            if code in (401, 403):
                with db:
                    if SECURE:
                        audit.record(db, self.command, path.path, code, **audit_actor)
                    else:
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

    def handle_workflow(self, db, path, body, peer, audit_actor):
        code = 200
        with db:
            if self.command == "POST":
                db.execute("BEGIN IMMEDIATE")
            if SECURE and self.command == "POST" and path.path.startswith("/v1/security/") and path.path != "/v1/security/renew":
                if peer == "registrar":
                    audit_actor.update(role="registrar")
                try:
                    result = staff_identity.handle(db, path.path, body, peer, STAFF)
                    actor = body["actor"]
                    audit_actor.update(role=audit_actor.get("role", STAFF[actor]), actor=actor)
                except staff_identity.IdentityError as exc:
                    code, result = exc.status, {"error": exc.reason}
            else:
                result = dispatch(db, self.command, path.path, parse_qs(path.query), body,
                                  self.headers.get("Authorization", ""), peer, audit_actor)
            if SECURE:
                audit.record(db, self.command, path.path, code, **audit_actor)
        return code, result

    def log_message(self, *_):
        pass


def main():
    DB.parent.mkdir(parents=True, exist_ok=True)
    with connect() as db:
        db.executescript(SCHEMA)
        for run in db.execute("""SELECT a.id,a.stay,s.room FROM agent_runs a
                                JOIN stays s ON s.id=a.stay WHERE a.result IS NULL""").fetchall():
            finish_agent_run(db, run["id"], run["stay"], run["room"], "interrupted")
        if SECURE:
            if "session_expires" not in {row["name"] for row in db.execute("PRAGMA table_info(stays)")}:
                db.execute("ALTER TABLE stays ADD COLUMN session_expires REAL")
            db.executescript(staff_identity.SCHEMA)
            db.execute(audit.OUTBOX)
    Thread(target=run_workflows, daemon=True).start()
    server_class = TLSServer if SECURE else ThreadingHTTPServer
    server = server_class((os.getenv("PILOT_BIND", "127.0.0.1"), 8777), Handler)
    if SECURE:
        Thread(target=audit.deliver, args=(connect,), daemon=True).start()
        protect(server, certificate_required=False)
    server.serve_forever()


if __name__ == "__main__":
    main()
