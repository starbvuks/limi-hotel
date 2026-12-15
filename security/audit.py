"""Authenticated append-only audit collector with replay-safe delivery."""
from contextlib import closing
import hashlib
import hmac
from http.server import BaseHTTPRequestHandler
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
from time import sleep, time
from urllib.request import Request
from uuid import uuid4

from security.transport import TLSServer, client_opener, principal, protect

STORE = Path("/audit/events.sqlite")
KEY = Path("/run/audit-key")
PSEUDONYM_KEY = Path("/run/audit-pseudonym-key")
ZERO = "0" * 64
OUTBOX = """CREATE TABLE IF NOT EXISTS security_outbox (
  id INTEGER PRIMARY KEY AUTOINCREMENT, body TEXT NOT NULL
)"""
SCHEMA = """
PRAGMA journal_mode=WAL;
CREATE TABLE IF NOT EXISTS entries (
  id INTEGER PRIMARY KEY AUTOINCREMENT, event TEXT NOT NULL UNIQUE, payload TEXT NOT NULL, mac TEXT NOT NULL
);
CREATE TRIGGER IF NOT EXISTS no_audit_update BEFORE UPDATE ON entries
  BEGIN SELECT RAISE(ABORT,'append only'); END;
CREATE TRIGGER IF NOT EXISTS no_audit_delete BEFORE DELETE ON entries
  BEGIN SELECT RAISE(ABORT,'append only'); END;
"""
ROUTES = {
    "/v1/join": "guest.join", "/v1/security/renew": "guest.renew",
    "/v1/security/enroll/begin": "staff.enroll.begin", "/v1/security/enroll/finish": "staff.enroll.finish",
    "/v1/security/login/begin": "staff.login.begin", "/v1/security/login/finish": "staff.login.finish",
    "/v1/security/revoke": "staff.revoke", "/v1/stays/invite": "stay.invite",
    "/v1/stays/checkout": "stay.checkout", "/v1/requests": "case.submit",
    "/v1/actions": "device.queue", "/v1/worker/complete": "device.result",
    "/v1/telemetry/correction": "staff.correction", "/v1/rehearsal/clock": "clock.change",
}
DYNAMIC = {"approve", "claim", "complete", "handoff", "accept"}


def canonical(data):
    return json.dumps(data, sort_keys=True, separators=(",", ":"))


def record(db, method, path, status, role=None, actor=None):
    operation = ROUTES.get(path)
    parts = path.split("/")
    if operation is None and len(parts) == 5 and parts[1:3] in (["v1", "cases"], ["v1", "work"]):
        if parts[4] in DYNAMIC:
            operation = "workflow." + parts[4]
    if status < 400 and (method != "POST" or operation is None):
        return
    if operation is None and status not in (401, 403):
        return
    body = {"event": uuid4().hex, "at": int(time()), "operation": operation or "access",
            "status": status, "role": role or "unknown",
            "actor_ref": hmac.digest(PSEUDONYM_KEY.read_bytes(), actor.encode(), "sha256").hex()[:24] if actor else None}
    db.execute("INSERT INTO security_outbox(body) VALUES(?)", (canonical(body),))


def deliver(connect):
    opener = client_opener()
    url = os.environ["HOTEL_AUDIT_URL"]
    while True:
        with closing(connect()) as db:
            rows = db.execute("SELECT id,body FROM security_outbox ORDER BY id LIMIT 32").fetchall()
            for row in rows:
                try:
                    with opener.open(Request(url, row["body"].encode(),
                                             {"Content-Type": "application/json"}), timeout=3) as response:
                        if response.status != 204:
                            break
                except OSError:
                    break
                with db:
                    db.execute("DELETE FROM security_outbox WHERE id=?", (row["id"],))
        sleep(0.5)


def mac(key, previous, payload):
    return hmac.digest(key, bytes.fromhex(previous) + payload.encode(), "sha256").hex()


def append(db, key, payload):
    text = canonical(payload)
    db.execute("BEGIN IMMEDIATE")
    old = db.execute("SELECT payload FROM entries WHERE event=?", (payload["event"],)).fetchone()
    if old:
        return old[0] == text
    before = db.execute("SELECT mac FROM entries ORDER BY id DESC LIMIT 1").fetchone()
    db.execute("INSERT INTO entries(event,payload,mac) VALUES(?,?,?)",
               (payload["event"], text, mac(key, before[0] if before else ZERO, text)))
    return True


def verify(db, key, checkpoint=None):
    prefix = ZERO
    count, head = 0, ZERO
    for row_id, payload, value in db.execute("SELECT id,payload,mac FROM entries ORDER BY id"):
        if row_id != count + 1 or not hmac.compare_digest(mac(key, head, payload), value):
            raise ValueError("Audit chain verification failed")
        count, head = row_id, value
        if checkpoint and count == checkpoint["entries"]:
            prefix = head
    if checkpoint and (count < checkpoint["entries"] or not hmac.compare_digest(prefix, checkpoint["head"])):
        raise ValueError("Audit checkpoint does not match the retained prefix")
    return {"entries": count, "head": head}


class Collector(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(4)

    def do_POST(self):
        status = 403
        if self.path == "/entries" and principal(self.connection) == "harness":
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 1 <= size <= 2048:
                    raise ValueError("payload size")
                item = json.loads(self.rfile.read(size))
                if (not isinstance(item, dict) or set(item) != {"event", "at", "operation", "status", "role", "actor_ref"}
                    or not isinstance(item["event"], str) or len(item["event"]) != 32
                    or (item["actor_ref"] is not None and not re.fullmatch("[0-9a-f]{24}", item["actor_ref"]))
                    or type(item["status"]) is not int or type(item["at"]) is not int
                    or item["role"] not in {"operator", "staff", "reviewer", "guest", "room", "gateway", "registrar", "unknown"}
                    or item["operation"] not in {*ROUTES.values(), "access", *("workflow." + n for n in DYNAMIC)}):
                    raise ValueError("invalid event")
                with closing(sqlite3.connect(STORE)) as db, db:
                    status = 204 if append(db, KEY.read_bytes(), item) else 409
            except (ValueError, TypeError):
                status = 400
        self.send_response(status)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def log_message(self, *_):
        pass


def main():
    os.umask(0o077)
    with closing(sqlite3.connect(STORE)) as db:
        if len(sys.argv) > 1 and sys.argv[1] == "verify":
            checkpoint = json.load(sys.stdin) if len(sys.argv) > 2 and sys.argv[2] == "--checkpoint" else None
            print(json.dumps(verify(db, KEY.read_bytes(), checkpoint)))
            return
        db.executescript(SCHEMA)
        verify(db, KEY.read_bytes())
    protect(TLSServer(("0.0.0.0", 8781), Collector)).serve_forever()


if __name__ == "__main__":
    main()
