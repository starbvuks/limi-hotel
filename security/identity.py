"""Individual WebAuthn credentials and short-lived staff sessions."""
import hashlib
import json
import os
import secrets
from time import time
from urllib.parse import urlsplit

from fido2.server import Fido2Server
from fido2.webauthn import AttestedCredentialData, PublicKeyCredentialRpEntity, PublicKeyCredentialUserEntity, UserVerificationRequirement

ORIGIN = os.getenv("HOTEL_ORIGIN", "https://localhost:18791")
RP = urlsplit(ORIGIN).hostname
SERVER = Fido2Server(PublicKeyCredentialRpEntity(id=RP, name="LIMI Hotel"),
                     verify_origin=lambda origin: origin == ORIGIN)
UV = UserVerificationRequirement.REQUIRED
CHALLENGE_TTL = 90
STAFF_TTL = 300

SCHEMA = """
CREATE TABLE IF NOT EXISTS staff_credentials (
  actor TEXT PRIMARY KEY, credential BYTEA NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS staff_challenges (
  id TEXT PRIMARY KEY, actor TEXT NOT NULL, purpose TEXT NOT NULL, state TEXT NOT NULL, expires DOUBLE PRECISION NOT NULL
);
CREATE TABLE IF NOT EXISTS staff_sessions (
  hash TEXT PRIMARY KEY, actor TEXT NOT NULL, expires DOUBLE PRECISION NOT NULL
);
"""


class IdentityError(Exception):
    def __init__(self, status, reason):
        self.status, self.reason = status, reason


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def resolve(db, token):
    row = db.execute("SELECT actor FROM staff_sessions WHERE hash=%s AND expires>%s", (digest(token), time())).fetchone()
    return row["actor"] if row else None


def handle(db, path, body, peer, directory):
    actor = body.get("actor")
    if not isinstance(actor, str) or actor not in directory:
        raise IdentityError(401, "identity_unavailable")
    action = path.removeprefix("/v1/security/")
    if action not in {"enroll/begin", "enroll/finish", "login/begin", "login/finish", "revoke"}:
        raise IdentityError(404, "identity_operation_unknown")
    if action.startswith("enroll/") or action == "revoke":
        if peer != "registrar":
            raise IdentityError(403, "registrar_certificate_required")
    if action == "revoke":
        db.execute("DELETE FROM staff_sessions WHERE actor=%s", (actor,))
        db.execute("DELETE FROM staff_challenges WHERE actor=%s", (actor,))
        db.execute("DELETE FROM staff_credentials WHERE actor=%s", (actor,))
        return {"revoked": True}

    purpose, phase = action.split("/")
    row = db.execute("SELECT credential FROM staff_credentials WHERE actor=%s", (actor,)).fetchone()
    credentials = [AttestedCredentialData(row["credential"])] if row else []
    if purpose == "enroll" and credentials:
        raise IdentityError(409, "credential_already_enrolled")
    if purpose == "login" and not credentials:
        raise IdentityError(401, "identity_unavailable")
    now = time()
    if phase == "begin":
        db.execute("DELETE FROM staff_challenges WHERE expires<=%s", (now,))
        if db.execute("SELECT count(*) AS total FROM staff_challenges WHERE actor=%s", (actor,)).fetchone()["total"] >= 8:
            raise IdentityError(429, "challenge_limit")
        if purpose == "enroll":
            user = PublicKeyCredentialUserEntity(id=actor.encode(), name=actor, display_name=actor)
            options, state = SERVER.register_begin(user, user_verification=UV)
        else:
            options, state = SERVER.authenticate_begin(credentials, user_verification=UV)
        challenge = secrets.token_urlsafe(24)
        db.execute("INSERT INTO staff_challenges VALUES(%s,%s,%s,%s,%s)",
                   (challenge, actor, purpose, json.dumps(state), now + CHALLENGE_TTL))
        return {"challenge_id": challenge, "options": dict(options)}

    challenge = body.get("challenge_id")
    if not isinstance(challenge, str) or len(challenge) > 64:
        raise IdentityError(401, "challenge_invalid_or_used")
    saved = db.execute("DELETE FROM staff_challenges WHERE id=%s AND actor=%s AND purpose=%s AND expires>%s RETURNING state",
                       (challenge, actor, purpose, now)).fetchone()
    if not saved:
        raise IdentityError(401, "challenge_invalid_or_used")
    state = json.loads(saved["state"])
    try:
        if purpose == "enroll":
            verified = SERVER.register_complete(state, body["credential"])
            added = db.execute("INSERT INTO staff_credentials VALUES(%s,%s) ON CONFLICT DO NOTHING",
                               (actor, bytes(verified.credential_data)))
            if not added.rowcount:
                raise IdentityError(409, "credential_already_enrolled")
            return {"enrolled": True}
        SERVER.authenticate_complete(state, credentials, body["credential"])
    except (ValueError, KeyError, TypeError, AttributeError, IndexError) as exc:
        raise IdentityError(401, "passkey_verification_failed") from exc

    db.execute("DELETE FROM staff_sessions WHERE expires<=%s", (now,))
    token = secrets.token_urlsafe(32)
    db.execute("INSERT INTO staff_sessions VALUES(%s,%s,%s)", (digest(token), actor, now + STAFF_TTL))
    return {"token": token, "expires": now + STAFF_TTL}
