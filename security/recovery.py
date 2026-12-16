"""Encrypt synthetic PostgreSQL state and verify isolated recovery."""
from base64 import b64decode
from contextlib import contextmanager
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import mkdtemp, TemporaryDirectory
from uuid import uuid4

KEYCHAIN_ITEM = "limi-hotel/lab-recovery-age"


def run(*command, payload=None):
    return subprocess.run(command, input=payload, capture_output=True, check=True).stdout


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


@contextmanager
def restore(compose, service, blob):
    prefix = (*compose, "exec", "-T", service)
    name = "recovery_" + uuid4().hex
    run(*prefix, "createdb", "-U", "hotel", name)
    try:
        run(*prefix, "pg_restore", "--no-owner", "--exit-on-error", "-U", "hotel", "-d", name, payload=blob)
        yield name
    finally:
        run(*prefix, "dropdb", "-U", "hotel", name)


def rehearse(root, compose):
    identity = recovery_identity()
    recipient = run("age-keygen", "-y", payload=identity).decode().strip()
    parent = root / "recovery"
    parent.mkdir(exist_ok=True)
    target = Path(mkdtemp(prefix="drill-", dir=parent))
    checkpoint = run(*compose, "exec", "-T", "audit", "python", "-m", "security.audit", "verify")
    (target / "audit-checkpoint.json").write_bytes(checkpoint)

    def round_trip(service):
        blob = run(*compose, "exec", "-T", service, "pg_dump", "-U", "hotel", "-d", "hotel", "--format=custom")
        destination = target / (service + ".pgdump.age")
        destination.write_bytes(run("age", "--recipient", recipient, payload=blob))
        return run("age", "--decrypt", "--identity", "-", str(destination), payload=identity)

    snapshot = round_trip("postgres")
    with restore(compose, "postgres", snapshot) as name:
        psql = (*compose, "exec", "-T", "postgres", "psql", "-At", "-v", "ON_ERROR_STOP=1", "-U", "hotel", "-d", name)
        query = "SELECT id,status,assignee,due FROM work ORDER BY id"
        work = run(*psql, "-c", query)
        run(*psql, "-c", """BEGIN;
            UPDATE stays SET active=0, invite=NULL, session=NULL, session_expires=NULL;
            UPDATE actions SET status='cancelled', lease=NULL, until=NULL WHERE status IN ('queued','leased');
            TRUNCATE staff_sessions,staff_challenges,staff_credentials;
            COMMIT;""")
        remaining = run(*psql, "-c", """SELECT
            (SELECT count(*) FROM stays WHERE active=1 OR invite IS NOT NULL OR session IS NOT NULL)
            + (SELECT count(*) FROM actions WHERE status IN ('queued','leased'))
            + (SELECT count(*) FROM staff_sessions)
            + (SELECT count(*) FROM staff_challenges)
            + (SELECT count(*) FROM staff_credentials)""").strip()
        if remaining != b"0" or work != run(*psql, "-c", query):
            raise ValueError("Recovered authorizations or work records did not match the recovery contract")

    with restore(compose, "audit-db", round_trip("audit-db")) as name:
        verified = json.loads(run(*compose, "exec", "-T", "-e", f"HOTEL_DB_NAME={name}", "audit",
                                  "python", "-m", "security.audit", "verify", "--checkpoint", payload=checkpoint))
    print(f"PASS  Encrypted recovery retained {len(work.splitlines())} work records and {verified['entries']} audit entries.")
    print("PASS  Restored stays and staff credentials are revoked. Pending device writes are cancelled.")
    print(f"Local rehearsal evidence: {target}")


if __name__ == "__main__":
    os.umask(0o077)
    try:
        rehearse(Path(sys.argv[1]), sys.argv[2:])
    except subprocess.CalledProcessError as exc:
        sys.exit("Recovery subprocess failed: " + exc.stderr.decode(errors="replace").strip())
    except (ValueError, OSError) as exc:
        sys.exit(f"Recovery rehearsal failed: {exc}")
