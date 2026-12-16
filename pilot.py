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
from threading import Thread
from time import monotonic, sleep, time
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

import agent_review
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
ROUTING = json.loads((ROOT / "config/request-routing.json").read_text())
REVIEW_TOOLS = WORKSPACES["reviewer_agent"]["tools"]
LEGACY_REQUEST = TOOLS["tools"]["case.submit"]["legacy_fields"]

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
CREATE INDEX IF NOT EXISTS events_stay_seq ON events(stay, seq);
CREATE TABLE IF NOT EXISTS request_reviews (
  case_id TEXT PRIMARY KEY REFERENCES cases(id), message TEXT NOT NULL,
  state TEXT NOT NULL, lease TEXT, lease_until REAL, reason TEXT, service TEXT, queue TEXT
);
CREATE INDEX IF NOT EXISTS request_review_pending ON request_reviews(state, lease_until);
CREATE TABLE IF NOT EXISTS review_trace (
  case_id TEXT PRIMARY KEY REFERENCES request_reviews(case_id), details TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS case_responses (
  case_id TEXT PRIMARY KEY REFERENCES cases(id), message TEXT NOT NULL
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


def services_for(room):
    floor = PROPERTY["rooms"][room]["floor"]
    return {name: route for name, route in ROUTING["services"].items() if floor in route["queues"]}


def queue_for(room, route):
    return route["queues"][PROPERTY["rooms"][room]["floor"]]


def dispatch_review(db, case, service, route, source):
    queue = queue_for(case["room"], route)
    work = approve_case(db, case)
    db.execute("""UPDATE request_reviews SET state='dispatched', service=?, queue=?,
                  lease=NULL, lease_until=NULL, reason=NULL WHERE case_id=?""",
               (service, queue, case["id"]))
    mark(db, "review.dispatched",
         {"id": work["id"], "case": case["id"], "tool": source,
          "routing_version": ROUTING["version"], "service": service, "queue": queue},
         case["stay"], case["room"])
    return work


def save_review_trace(db, case_id, trace):
    db.execute("""INSERT INTO review_trace VALUES(?,?)
                  ON CONFLICT(case_id) DO UPDATE SET details=excluded.details""",
               (case_id, json.dumps(trace)))


def claim_review(db):
    with db:
        db.execute("BEGIN IMMEDIATE")
        now = time()
        row = db.execute("""SELECT c.*,r.message FROM request_reviews r
            JOIN cases c ON c.id=r.case_id JOIN stays s ON s.id=c.stay AND s.room=c.room
            WHERE r.state='pending' AND (r.lease IS NULL OR r.lease_until<=?)
              AND c.status='received' AND s.active=1 AND s.expires>?
            ORDER BY c.created,c.id LIMIT 1""", (now, now)).fetchone()
        if row is None:
            return None
        lease = new_id()
        db.execute("UPDATE request_reviews SET lease=?, lease_until=? WHERE case_id=?",
                   (lease, now + agent_review.TIMEOUT + 15, row["id"]))
        services = {}
        if agent_review.DISPATCH in REVIEW_TOOLS:
            services = {key: route["description"] for key, route in services_for(row["room"]).items()}
        issue = None
        if agent_review.REFER not in REVIEW_TOOLS:
            issue = "tool_not_allowed"
        elif not agent_review.URL or not agent_review.MODEL:
            issue = "model_unavailable"
        tools = {} if issue else agent_review.review_tools(services)
        offered = []
        for name, schema in tools.items():
            argument, choices = agent_review.tool_options(schema)
            offered.append({"tool": name, "argument": argument, "choices": choices})
        trace = {"model": agent_review.MODEL if tools else None, "offered": offered,
                 "state": "choosing" if tools else "fallback", "issue": issue}
        save_review_trace(db, row["id"], trace)
        mark(db, "review.started", {"case": row["id"], "model": trace["model"], "tools": offered,
                                    "routing_version": ROUTING["version"]},
             row["stay"], row["room"])
        return {**dict(row), "lease": lease, "services": services, "tools": tools, "trace": trace}


def finish_review(db, case, tool, value):
    with db:
        db.execute("BEGIN IMMEDIATE")
        current = db.execute("""SELECT 1 FROM request_reviews r
            JOIN cases c ON c.id=r.case_id JOIN stays s ON s.id=c.stay AND s.room=c.room
            WHERE r.case_id=? AND r.state='pending' AND r.lease=? AND r.lease_until>?
              AND c.status='received' AND s.active=1 AND s.expires>?""",
                             (case["id"], case["lease"], time(), time())).fetchone()
        if current is None:
            return
        trace = case["trace"]
        if tool:
            argument, _ = agent_review.tool_options(case["tools"][tool])
            selection = {"tool": tool, "argument": argument, "value": value}
            if tool == agent_review.DISPATCH:
                trace["service_rule"] = case["services"][value]
            trace.update(state="selected", selected=selection)
            mark(db, "review.tool_selected", {"case": case["id"], **selection}, case["stay"], case["room"])
        else:
            trace.update(state="fallback", issue=value)
        save_review_trace(db, case["id"], trace)
        if tool == agent_review.DISPATCH:
            route = services_for(case["room"]).get(value)
            if route and tool in REVIEW_TOOLS:
                dispatch_review(db, case, value, route, tool)
                return
            value = "tool_not_allowed"
        queue = ROUTING["review_queue"]
        db.execute("""UPDATE request_reviews SET state='front_desk', queue=?, reason=?,
                      lease=NULL, lease_until=NULL WHERE case_id=?""", (queue, value, case["id"]))
        mark(db, "review.referred", {"case": case["id"], "queue": queue, "reason": value,
                                     "tool": tool if tool == agent_review.REFER else None},
             case["stay"], case["room"])


def run_reviewer():
    while True:
        sleep(1)
        db = connect()
        try:
            case = claim_review(db)
            if case is None:
                continue
            if case["tools"]:
                tool, value = agent_review.propose(case["message"], case["services"], case["tools"])
            else:
                tool, value = None, case["trace"]["issue"]
            finish_review(db, case, tool, value)
        except sqlite3.Error:
            logging.exception("Could not advance the request review")
        finally:
            db.close()


def service_staff(service):
    if service is None:
        return PROPERTY["staff"]
    return ROUTING["services"].get(service, {}).get("staff", ())


def work_cards(db, actor, role):
    shifts = roster(db)
    rows = db.execute("""SELECT w.id,w.status,w.assignee,w.due,c.room,c.quantity,c.id AS case_id,
            h.target AS handoff_to, n.work_id IS NOT NULL AS overdue,
            r.message AS request, r.service, r.queue
        FROM work w JOIN cases c ON c.id=w.case_id
        LEFT JOIN handoffs h ON h.work_id=w.id
        LEFT JOIN request_reviews r ON r.case_id=c.id
        LEFT JOIN deadline_notices n ON n.work_id=w.id
        WHERE w.status IN ('queued','escalated','claimed') ORDER BY w.due,w.id""")
    cards = []
    for row in rows:
        card = dict(row)
        floor = PROPERTY["rooms"][card["room"]]["floor"]
        card.update(floor=floor, queue=card["queue"] or PROPERTY["floors"][floor]["housekeeping_queue"])
        eligible = [name for name, entry in shifts["staff"].items()
                    if entry["active"] and floor in entry["floors"] and name in service_staff(card["service"])]
        if role == "reviewer":
            card["eligible_staff"] = eligible
            card["actions"] = ["handoff"] if card["status"] == "claimed" else []
        else:
            if actor not in eligible:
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
    need(target in service_staff(task["service"]), 403, "service_scope_denied")
    if target != task["handoff_to"]:
        db.execute("""INSERT INTO handoffs VALUES(?,?)
                      ON CONFLICT(work_id) DO UPDATE SET target=excluded.target""", (task["id"], target))
        mark(db, "work.handoff_requested",
             {"id": task["id"], "case": task["case_id"],
              "staff": {"from": task["assignee"], "to": target}}, task["stay"], task["room"])
    return {"status": "handoff_pending"}


def change_work(db, actor, role, work, action, body):
    scope(role, "reviewer" if action == "handoff" else "staff")
    task = one(db, """SELECT w.*,c.stay,c.room,r.service,h.target AS handoff_to FROM work w
        JOIN cases c ON c.id=w.case_id LEFT JOIN handoffs h ON h.work_id=w.id
        LEFT JOIN request_reviews r ON r.case_id=c.id
        WHERE w.id=?""", work)
    floor = PROPERTY["rooms"][task["room"]]["floor"]
    if action == "handoff":
        target = body.get("target")
        need(isinstance(target, str) and target in PROPERTY["staff"], 400, "staff_target_unknown")
        return handoff(db, task, target, floor)
    staff_scope(roster(db), actor, floor)
    need(actor in service_staff(task["service"]), 403, "service_scope_denied")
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
    open_requests = db.execute("""SELECT c.id,w.id AS work FROM cases c
        JOIN request_reviews r ON r.case_id=c.id LEFT JOIN work w ON w.case_id=c.id
        WHERE c.stay=? AND c.status IN ('received','in_progress')""", (stay,)).fetchall()
    for case in open_requests:
        db.execute("UPDATE cases SET status='cancelled' WHERE id=?", (case["id"],))
        db.execute("""UPDATE request_reviews SET state='cancelled', lease=NULL, lease_until=NULL
                      WHERE case_id=?""", (case["id"],))
        if case["work"]:
            db.execute("UPDATE work SET status='cancelled' WHERE id=?", (case["work"],))
            db.execute("DELETE FROM handoffs WHERE work_id=?", (case["work"],))
        mark(db, "case.cancelled", {"id": case["id"], "reason": reason}, stay, room)
    mark(db, "stay.ended", {"reason": reason}, stay, room)


def request_history(db, stay):
    # Link older escalation/cancellation records using their work or case ID.
    rows = db.execute("""SELECT e.kind,e.at,COALESCE(json_extract(e.data,'$.case'),
        w.case_id,json_extract(e.data,'$.id')) AS case_id,
        CASE WHEN e.kind IN ('review.dispatched','review.referred')
          THEN json_extract(e.data,'$.queue') END AS queue
        FROM events e LEFT JOIN work w ON e.kind='work.escalated' AND w.id=json_extract(e.data,'$.id')
        WHERE e.stay=? AND e.kind IN ('review.dispatched','review.referred','review.resolved',
          'work.claimed','work.completed','work.escalated','work.handoff_requested',
          'work.handoff_accepted','case.cancelled') ORDER BY e.seq""", (stay,))
    history = {}
    for row in rows:
        event = {"kind": row["kind"], "at": row["at"]}
        if row["queue"]:
            event["queue"] = row["queue"]
        history.setdefault(row["case_id"], []).append(event)
    return history


def status_cursor(query):
    try:
        return max(0, int(query.get("after", ["0"])[0]))
    except ValueError as exc:
        raise Problem(400, "invalid_cursor") from exc


def status(db, role, stay, query):
    after = status_cursor(query)
    if role == "guest":
        rows = db.execute("""SELECT seq,kind,data,at FROM events WHERE stay=? AND seq>?
                             AND kind NOT LIKE 'tool.%' ORDER BY seq LIMIT 100""", (stay, after))
        cases = db.execute("""SELECT c.id,c.quantity,c.status,r.message AS request,r.state AS review,
            r.queue AS review_queue,r.reason AS review_reason,t.details AS reviewer_trace,a.message AS response,
            CASE WHEN h.work_id IS NOT NULL THEN 'handoff_pending' ELSE w.status END AS delivery
            FROM cases c LEFT JOIN work w ON w.case_id=c.id
            LEFT JOIN request_reviews r ON r.case_id=c.id
            LEFT JOIN review_trace t ON t.case_id=c.id
            LEFT JOIN case_responses a ON a.case_id=c.id
            LEFT JOIN handoffs h ON h.work_id=w.id WHERE c.stay=? ORDER BY c.created""", (stay,))
    else:
        rows = db.execute("SELECT seq,kind,data,at,room FROM events WHERE seq>? ORDER BY seq LIMIT 100", (after,))
        cases = [{**dict(row), "available_services": list(services_for(row["room"]))}
                 for row in db.execute("""SELECT c.id,c.room,c.quantity,c.status,r.message AS request,
                     r.state AS review,r.reason,r.queue,r.service,a.message AS response FROM cases c
                     LEFT JOIN request_reviews r ON r.case_id=c.id
                     LEFT JOIN case_responses a ON a.case_id=c.id ORDER BY c.created""")]
    events = [{**dict(row), "data": json.loads(row["data"])} for row in rows]
    if role == "guest":
        for event in events:
            event["data"].pop("staff", None)
        history = request_history(db, stay)
        cases = [dict(case) for case in cases]
        for case in cases:
            case["history"] = history.get(case["id"], [])
            if case["reviewer_trace"]:
                case["reviewer_trace"] = json.loads(case["reviewer_trace"])
    return {"cursor": events[-1]["seq"] if events else after, "events": events,
            "cases": [dict(case) for case in cases]}


def wait_for_status(db, role, stay, query, authorization):
    try:
        wait = min(10, max(0, int(query.get("wait", ["0"])[0])))
    except ValueError as exc:
        raise Problem(400, "invalid_wait") from exc
    if not wait:
        return status(db, role, stay, query)
    after = status_cursor(query)
    deadline = monotonic() + wait
    sql = "SELECT 1 FROM events WHERE seq>?"
    params = (after,)
    if role == "guest":
        sql += " AND stay=? AND kind NOT LIKE 'tool.%'"
        params += (stay,)
    while True:
        authenticate(db, authorization)
        if db.execute(sql + " LIMIT 1", params).fetchone() or monotonic() >= deadline:
            return status(db, role, stay, query)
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
    if path in ("/v1/requests", "/v1/agent/intake"):
        scope(role, "guest")
        room_scope(body, room)
        need("case.submit" in WORKSPACES["guest"]["tools"], 403, "tool_not_allowed")
        if path == "/v1/agent/intake":
            need(AUTO_REVIEW, 404, "agent_not_configured")
        result = submit_request(db, body, stay, room)
        if path == "/v1/agent/intake":
            return {**result, "case": result["id"], "outcome": "case_created"}
        return result
    if path.startswith("/v1/cases/") and len(parts) == 5 and parts[4] in ("approve", "resolve"):
        scope(role, "reviewer")
        case = one(db, "SELECT * FROM cases WHERE id=?", parts[3])
        review = db.execute("SELECT state,service FROM request_reviews WHERE case_id=?", (case["id"],)).fetchone()
        action = parts[4]
        if action == "approve" and (review is None or review["state"] == "dispatched"):
            return approve_case(db, case)
        if action == "resolve" and review and review["state"] == "resolved":
            prior = one(db, "SELECT message FROM case_responses WHERE case_id=?", case["id"])
            body_message = body.get("message")
            need(isinstance(body_message, str) and body_message.strip() == prior["message"],
                 409, "already_resolved")
            return {"status": "completed"}
        need(review is not None and review["state"] == "front_desk", 409, "request_not_in_front_desk")
        need(db.execute("SELECT 1 FROM stays WHERE id=? AND active=1 AND expires>?",
                        (case["stay"], time())).fetchone() is not None, 409, "stay_inactive")
        if action == "resolve":
            message = body.get("message")
            need(isinstance(message, str) and 0 < len(message.strip()) <= 500, 400, "message_required")
            db.execute("INSERT INTO case_responses VALUES(?,?)", (case["id"], message.strip()))
            db.execute("UPDATE request_reviews SET state='resolved' WHERE case_id=?", (case["id"],))
            db.execute("UPDATE cases SET status='completed' WHERE id=?", (case["id"],))
            mark(db, "review.resolved", {"case": case["id"], "tool": "case.resolve"}, case["stay"], case["room"])
            return {"status": "completed"}
        service = body.get("service")
        route = services_for(case["room"]).get(service) if isinstance(service, str) else None
        need(route is not None, 400, "configured_service_required")
        return dispatch_review(db, case, service, route, "case.approve")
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


def legacy_quantity(body):
    quantity = body.get("quantity")
    limits = LEGACY_REQUEST["quantity"]
    need(body.get("kind") in LEGACY_REQUEST["kind"]["enum"] and type(quantity) is int
         and limits["minimum"] <= quantity <= limits["maximum"], 400, "invalid_towel_request")
    return quantity


def submit_request(db, body, stay, room):
    key = key_from(body)
    if AUTO_REVIEW:
        message = body.get("message")
        need(isinstance(message, str) and 0 < len(message.strip()) <= 500, 400, "message_required")
        message, quantity = message.strip(), None
    else:
        message, quantity = None, legacy_quantity(body)
    prior = db.execute("""SELECT c.id,c.status,c.quantity,r.message,r.state AS review FROM cases c
                          LEFT JOIN request_reviews r ON r.case_id=c.id
                          WHERE c.stay=? AND c.request_key=?""", (stay, key)).fetchone()
    if prior:
        need(prior["message"] == message and prior["quantity"] == quantity, 409, "request_key_reused")
        if message is None:
            return {key: prior[key] for key in ("id", "status", "quantity")}
        return {key: prior[key] for key in ("id", "status", "review")}
    case = new_id()
    db.execute("INSERT INTO cases VALUES(?,?,?,?,?,?,?)", (case, stay, room, key, quantity, "received", time()))
    result = {"id": case, "status": "received"}
    event = {"id": case}
    if message is not None:
        db.execute("INSERT INTO request_reviews(case_id,message,state) VALUES(?,?,'pending')", (case, message))
        result["review"] = "pending"
    else:
        event["quantity"] = quantity
    mark(db, "case.received", event, stay, room)
    trace(db, "case.submit", "arguments_validated", stay, room, case)
    return result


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
        if SECURE:
            if "session_expires" not in {row["name"] for row in db.execute("PRAGMA table_info(stays)")}:
                db.execute("ALTER TABLE stays ADD COLUMN session_expires REAL")
            db.executescript(staff_identity.SCHEMA)
            db.execute(audit.OUTBOX)
    Thread(target=run_workflows, daemon=True).start()
    if AUTO_REVIEW:
        for service, route in ROUTING["services"].items():
            if not route["description"].strip() or not route["queues"] or not route["staff"]:
                raise ValueError(f"Incomplete request routing service {service!r}")
            if set(route["queues"]) - PROPERTY["floors"].keys() or set(route["staff"]) - PROPERTY["staff"].keys():
                raise ValueError(f"Unknown floor or staff in request routing service {service!r}")
        Thread(target=run_reviewer, daemon=True).start()
    server_class = TLSServer if SECURE else ThreadingHTTPServer
    server = server_class((os.getenv("PILOT_BIND", "127.0.0.1"), 8777), Handler)
    if SECURE:
        Thread(target=audit.deliver, args=(connect,), daemon=True).start()
        protect(server, certificate_required=False)
    server.serve_forever()


if __name__ == "__main__":
    main()
