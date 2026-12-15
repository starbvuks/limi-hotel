"""Encrypt synthetic hotel state and rehearse its offline recovery."""
from base64 import b64decode
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import mkdtemp, TemporaryDirectory


SNAPSHOT = """
from contextlib import closing
from pathlib import Path
import sqlite3, sys, tempfile
with tempfile.TemporaryDirectory(dir="/tmp") as scratch:
    snapshot = Path(scratch, "snapshot.sqlite")
    with closing(sqlite3.connect(sys.argv[1], timeout=10)) as live, closing(sqlite3.connect(snapshot)) as copy:
        live.backup(copy)
        if copy.execute("PRAGMA journal_mode=DELETE").fetchone()[0] != "delete":
            raise SystemExit("Could not produce a standalone snapshot")
        if copy.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise SystemExit("Snapshot integrity check failed")
    sys.stdout.buffer.write(snapshot.read_bytes())
"""

CHECK_AUDIT = """
import json, sqlite3, sys
from security.audit import KEY, verify
with sqlite3.connect(":memory:") as copy:
    checkpoint = json.loads(sys.stdin.buffer.readline())
    copy.deserialize(sys.stdin.buffer.read())
    print(json.dumps(verify(copy, KEY.read_bytes(), checkpoint)))
"""
KEYCHAIN_ITEM = "limi-hotel/lab-recovery-age"


def run(*command, payload=None):
    return subprocess.run(command, input=payload, capture_output=True, check=True).stdout


def rehearse_harness(blob):
    with closing(sqlite3.connect(":memory:")) as db:
        db.deserialize(blob)
        work = db.execute("SELECT id,status,assignee,due FROM work ORDER BY id").fetchall()
        with db:
            db.execute("UPDATE stays SET active=0, invite=NULL, session=NULL, session_expires=NULL")
            db.execute("UPDATE actions SET status='cancelled', lease=NULL, until=NULL WHERE status IN ('queued','leased')")
            for table in ("staff_sessions", "staff_challenges", "staff_credentials"):
                db.execute("DELETE FROM " + table)
        for statement in (
            "SELECT 1 FROM stays WHERE active=1 OR invite IS NOT NULL OR session IS NOT NULL",
            "SELECT 1 FROM actions WHERE status IN ('queued','leased')",
            "SELECT 1 FROM staff_sessions UNION ALL SELECT 1 FROM staff_challenges UNION ALL SELECT 1 FROM staff_credentials",
        ):
            if db.execute(statement).fetchone() is not None:
                raise ValueError("Recovered authorization or pending device work remained active")
        if work != db.execute("SELECT id,status,assignee,due FROM work ORDER BY id").fetchall():
            raise ValueError("Recovered work state differs from the backup")
        return len(work)


def recovery_identity():
    mounted = os.getenv("HOTEL_RECOVERY_IDENTITY_FILE")
    if mounted:
        return Path(mounted).read_bytes()
    if sys.platform != "darwin":
        raise ValueError("Mount a recovery identity and set HOTEL_RECOVERY_IDENTITY_FILE")
    if KEYCHAIN_ITEM not in run("secret", "list", KEYCHAIN_ITEM).decode().splitlines():
        with TemporaryDirectory() as scratch:
            temp = Path(scratch, "local-recovery.agekey")
            temp.write_bytes(run("age-keygen"))
            run("secret", "put-file", KEYCHAIN_ITEM, str(temp))
    stored = run("/usr/bin/security", "find-generic-password", "-s", KEYCHAIN_ITEM, "-w")
    return b64decode(stored.strip(), validate=True)


def rehearse(root, compose):
    identity = recovery_identity()
    recipient = run("age-keygen", "-y", payload=identity).decode().strip()
    parent = root / "recovery"
    parent.mkdir(exist_ok=True)
    target = Path(mkdtemp(prefix="drill-", dir=parent))
    checkpoint = run(*compose, "exec", "-T", "audit", "python", "-m", "security.audit", "verify")
    (target / "audit-checkpoint.json").write_bytes(checkpoint)

    def round_trip(service, path):
        blob = run(*compose, "exec", "-T", service, "python", "-c", SNAPSHOT, path)
        destination = target / (service + ".sqlite.age")
        destination.write_bytes(run("age", "--recipient", recipient, payload=blob))
        return run("age", "--decrypt", "--identity", "-", str(destination), payload=identity)

    work = rehearse_harness(round_trip("harness", "/data/hotel.db"))
    audit = round_trip("audit", "/audit/events.sqlite")
    verified = json.loads(run(*compose, "exec", "-T", "audit", "python", "-c", CHECK_AUDIT,
                              payload=checkpoint + audit))
    print(f"PASS  Encrypted recovery retained {work} work records and {verified['entries']} audit entries.")
    print("PASS  Restored stays and staff credentials are revoked. Pending device writes are cancelled.")
    print(f"Local rehearsal evidence: {target}")


if __name__ == "__main__":
    os.umask(0o077)
    try:
        rehearse(Path(sys.argv[1]), sys.argv[2:])
    except subprocess.CalledProcessError as exc:
        sys.exit("Recovery subprocess failed: " + exc.stderr.decode(errors="replace").strip())
    except (ValueError, OSError, sqlite3.Error) as exc:
        sys.exit(f"Recovery rehearsal failed: {exc}")
