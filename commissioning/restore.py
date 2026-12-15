"""Recover into a new offline SQLite copy and revoke recovered authorization."""
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import sys
from time import time

def recover(source, target):
    if not source.is_file():
        raise SystemExit("Backup file does not exist.")
    with closing(sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True)) as backup:
        if backup.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise SystemExit("Backup integrity check failed.")
        required = {"stays", "cases", "work", "actions", "events"}
        tables = {row[0] for row in backup.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if not required <= tables:
            raise SystemExit("Unrecognized commissioning database.")
        with target.open("xb"):
            pass
        with closing(sqlite3.connect(target)) as restored:
            backup.backup(restored)
            with restored:
                revoked = restored.execute("UPDATE stays SET active=0, invite=NULL, session=NULL WHERE active=1 OR invite IS NOT NULL OR session IS NOT NULL").rowcount
                cancelled = restored.execute("UPDATE actions SET status='cancelled',lease=NULL,until=NULL WHERE status IN ('queued','leased')").rowcount
                work = restored.execute("SELECT COUNT(*) FROM work").fetchone()[0]
                event = json.dumps({"stays_revoked": revoked, "commands_cancelled": cancelled})
                restored.execute("INSERT INTO events(stay,room,kind,data,at) VALUES(NULL,NULL,'recovery.staged',?,?)", (event, time()))
    print(f"Recovered {work} work records. Revoked {revoked} stay grants and cancelled {cancelled} pending device commands.")
    print(f"Offline recovery copy: {target}")

if __name__ == "__main__":
    os.umask(0o077)
    recover(Path(sys.argv[1]), Path(sys.argv[2]))
