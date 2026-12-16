"""Passkey registration and per-person grants for the named local desk."""
import json
import re
import secrets
from time import time
from uuid import uuid4

from fido2.utils import websafe_decode, websafe_encode
from fido2.webauthn import AttestedCredentialData, PublicKeyCredentialUserEntity

from security.identity import SERVER, UV, IdentityError, digest

SCHEMA = """
CREATE TABLE IF NOT EXISTS hotel_people (
  id TEXT PRIMARY KEY, username TEXT UNIQUE NOT NULL, display_name TEXT NOT NULL,
  role TEXT NOT NULL CHECK (role IN ('guest','staff','operator')),
  profile TEXT, credential BYTEA, credential_id BYTEA UNIQUE, revoked_at DOUBLE PRECISION
);
CREATE TABLE IF NOT EXISTS hotel_stay_members (
  person TEXT REFERENCES hotel_people(id), stay TEXT REFERENCES stays(id), PRIMARY KEY(person,stay)
);
CREATE TABLE IF NOT EXISTS hotel_registration_invites (
  hash TEXT PRIMARY KEY, person TEXT NOT NULL REFERENCES hotel_people(id), stay TEXT REFERENCES stays(id),
  expires DOUBLE PRECISION NOT NULL
);
CREATE TABLE IF NOT EXISTS hotel_identity_challenges (
  id TEXT PRIMARY KEY, person TEXT NOT NULL REFERENCES hotel_people(id), purpose TEXT NOT NULL,
  invite TEXT, state TEXT NOT NULL, expires DOUBLE PRECISION NOT NULL
);
CREATE TABLE IF NOT EXISTS hotel_identity_sessions (
  hash TEXT PRIMARY KEY, person TEXT NOT NULL REFERENCES hotel_people(id), stay TEXT REFERENCES stays(id),
  expires DOUBLE PRECISION NOT NULL
);
CREATE TABLE IF NOT EXISTS hotel_case_owners (
  case_id TEXT PRIMARY KEY REFERENCES cases(id), person TEXT NOT NULL REFERENCES hotel_people(id)
);
CREATE TABLE IF NOT EXISTS hotel_setup_completed (
  operator TEXT PRIMARY KEY REFERENCES hotel_people(id)
);
"""


def require(condition, code, reason):
    if not condition:
        raise IdentityError(code, reason)


def username_for(value):
    require(isinstance(value, str) and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{2,39}", value.strip()),
            400, "invalid_username")
    return value.strip().lower()


def lookup(db, username):
    return db.execute("SELECT * FROM hotel_people WHERE username=%s", (username,)).fetchone()


def available_stay(db, person):
    return db.execute("""SELECT s.id,s.room,s.expires FROM stays s
        JOIN hotel_stay_members m ON m.stay=s.id WHERE m.person=%s AND s.active=1 AND s.expires>%s""",
                      (person, time())).fetchone()


def invite(db, body, role, *, profile=None, stay=None):
    username = username_for(body.get("username"))
    display_name = body.get("display_name")
    require(isinstance(display_name, str) and 0 < len(display_name.strip()) <= 80
            and display_name.isprintable(), 400, "invalid_display_name")
    person = lookup(db, username)
    if person:
        require(person["revoked_at"] is None and person["role"] == role and person["profile"] == profile
                and person["display_name"] == display_name.strip(), 409, "identity_already_exists")
    if not person:
        person = db.execute("""INSERT INTO hotel_people(id,username,display_name,role,profile)
            VALUES(%s,%s,%s,%s,%s) RETURNING *""",
                            (uuid4().hex, username, display_name.strip(), role, profile)).fetchone()
    if stay:
        current = available_stay(db, person["id"])
        require(not current or current["id"] == stay, 409, "guest_already_bound_to_active_stay")
        db.execute("INSERT INTO hotel_stay_members VALUES(%s,%s) ON CONFLICT DO NOTHING",
                   (person["id"], stay))
    if person["credential"]:
        require(role == "guest", 409, "identity_already_registered")
        return {"username": username, "registered": True}
    code = secrets.token_urlsafe(32)
    db.execute("DELETE FROM hotel_registration_invites WHERE person=%s OR expires<=%s", (person["id"], time()))
    db.execute("INSERT INTO hotel_registration_invites VALUES(%s,%s,%s,%s)",
               (digest(code), person["id"], stay, time() + 600))
    return {"username": username, "code": code, "expires_in": 600}


def subject(row, stay=None, room=None):
    return {"id": row["id"], "username": row["username"], "display_name": row["display_name"],
            "role": row["role"], "stay": stay, "room": room}


def resolve(db, token):
    return db.execute("""SELECT p.id,p.username,p.display_name,p.role,p.profile,t.stay,s.room,t.expires
        FROM hotel_identity_sessions t JOIN hotel_people p ON p.id=t.person
        LEFT JOIN stays s ON s.id=t.stay
        LEFT JOIN hotel_stay_members m ON m.stay=t.stay AND m.person=p.id
        WHERE t.hash=%s AND t.expires>%s AND p.revoked_at IS NULL
        AND (p.role<>'guest' OR (s.active=1 AND s.expires>%s AND m.person IS NOT NULL))""",
                      (digest(token), time(), time())).fetchone()


def close_stay(db, stay):
    for table in ("hotel_identity_sessions", "hotel_registration_invites"):
        db.execute(f"DELETE FROM {table} WHERE stay=%s", (stay,))


def revoke_staff(db, body):
    person = lookup(db, username_for(body.get("username")))
    require(person and person["role"] == "staff" and person["revoked_at"] is None, 404, "staff_identity_unknown")
    db.execute("UPDATE hotel_people SET revoked_at=%s WHERE id=%s", (time(), person["id"]))
    for table in ("hotel_identity_sessions", "hotel_registration_invites", "hotel_identity_challenges"):
        db.execute(f"DELETE FROM {table} WHERE person=%s", (person["id"],))
    return person["id"]


def usable_invite(db, person, code):
    return db.execute("""SELECT i.hash FROM hotel_registration_invites i LEFT JOIN stays s ON s.id=i.stay
        LEFT JOIN hotel_stay_members m ON m.person=i.person AND m.stay=i.stay
        WHERE i.hash=%s AND i.person=%s AND i.expires>%s
        AND (i.stay IS NULL OR (s.active=1 AND s.expires>%s AND m.person IS NOT NULL))""",
                      (code, person, time(), time())).fetchone()


def setup_needed(db):
    return not db.execute("""SELECT 1 FROM hotel_setup_completed UNION ALL
        SELECT 1 FROM hotel_people WHERE role='operator' AND credential IS NOT NULL AND revoked_at IS NULL
        LIMIT 1""").fetchone()


def issue_operator(db, body, *, browser=False):
    require(setup_needed(db), 409, "desk_already_set_up")
    if browser:
        pending = db.execute("""SELECT 1 FROM hotel_registration_invites i
            JOIN hotel_people p ON p.id=i.person WHERE p.role='operator' AND i.expires>%s""", (time(),)).fetchone()
        require(not pending, 409, "setup_in_progress")
    prior = db.execute("""SELECT username FROM hotel_people
        WHERE role='operator' AND revoked_at IS NULL""").fetchone()
    require(not prior or prior["username"] == username_for(body.get("username")), 409, "setup_already_started")
    return invite(db, body, "operator")


def ceremony(db, body, purpose, step, audit_actor):
    username = username_for(body.get("username"))
    person = lookup(db, username)
    require(person and person["revoked_at"] is None, 401, "identity_unavailable")
    ident = person["id"]
    stored = person["credential"]
    claims = available_stay(db, ident) if person["role"] == "guest" else None
    require(person["role"] != "guest" or claims, 401, "identity_unavailable")
    code = None
    if purpose == "link":
        # Only a fresh local staff invitation can authorize a new property grant.
        require(person["role"] == "staff", 403, "staff_invite_required")
    if purpose in ("register", "link"):
        raw = body.get("code")
        if isinstance(raw, str) and 0 < len(raw) <= 100:
            code = digest(raw)
        require(not stored and code and usable_invite(db, ident, code), 401, "invite_invalid_or_used")
    else:
        require(stored, 401, "identity_unavailable")
    if step == "begin":
        now = time()
        db.execute("DELETE FROM hotel_identity_challenges WHERE expires<=%s", (now,))
        count = db.execute("SELECT count(*) AS n FROM hotel_identity_challenges WHERE person=%s", (ident,)).fetchone()
        require(count["n"] < 8, 429, "challenge_limit")
        if purpose == "register":
            user = PublicKeyCredentialUserEntity(id=bytes.fromhex(ident), name=username,
                                                display_name=person["display_name"])
            options, state = SERVER.register_begin(user, user_verification=UV)
        else:
            if purpose == "link":
                public = body.get("staff_key")
                require(isinstance(public, str) and 0 < len(public) <= 2048, 400, "invalid_staff_key")
                try:
                    key = AttestedCredentialData(websafe_decode(public))
                except (ValueError, TypeError, KeyError, IndexError, AttributeError, OverflowError) as exc:
                    raise IdentityError(400, "invalid_staff_key") from exc
            else:
                key = AttestedCredentialData(stored)
            options, state = SERVER.authenticate_begin([key], user_verification=UV)
            if purpose == "link":
                state["staff_key"] = websafe_encode(bytes(key))
        challenge = secrets.token_urlsafe(24)
        db.execute("INSERT INTO hotel_identity_challenges VALUES(%s,%s,%s,%s,%s,%s)",
                   (challenge, ident, purpose, code, json.dumps(state), now + 90))
        return {"challenge_id": challenge, "options": dict(options)}
    challenge = body.get("challenge_id")
    require(isinstance(challenge, str) and 0 < len(challenge) <= 64, 401, "challenge_invalid_or_used")
    saved = db.execute("""DELETE FROM hotel_identity_challenges WHERE id=%s AND person=%s AND purpose=%s
        AND invite IS NOT DISTINCT FROM %s AND expires>%s RETURNING state""",
                       (challenge, ident, purpose, code, time())).fetchone()
    require(saved, 401, "challenge_invalid_or_used")
    state = json.loads(saved["state"])
    try:
        if purpose == "register":
            credential = SERVER.register_complete(state, body["credential"]).credential_data
        else:
            # Complete against the exact public key bound to this one-use challenge.
            credential = AttestedCredentialData(websafe_decode(state.pop("staff_key")) if purpose == "link" else stored)
            SERVER.authenticate_complete(state, [credential], body["credential"])
    except (ValueError, TypeError, AttributeError, KeyError, IndexError) as exc:
        raise IdentityError(401, "passkey_verification_failed") from exc
    if purpose in ("register", "link"):
        require(credential is not None, 401, "passkey_verification_failed")
        require(not db.execute("SELECT 1 FROM hotel_people WHERE credential_id=%s",
                               (credential.credential_id,)).fetchone(), 409, "credential_already_registered")
        db.execute("UPDATE hotel_people SET credential=%s,credential_id=%s WHERE id=%s",
                   (bytes(credential), credential.credential_id, ident))
        db.execute("DELETE FROM hotel_registration_invites WHERE person=%s", (ident,))
        if person["role"] == "operator":
            db.execute("INSERT INTO hotel_setup_completed VALUES(%s)", (ident,))
    stay = claims["id"] if claims else None
    room = claims["room"] if claims else None
    now = time()
    expires = min(now + 900, claims["expires"]) if claims else now + 900
    token = secrets.token_urlsafe(32)
    db.execute("DELETE FROM hotel_identity_sessions WHERE expires<=%s", (now,))
    db.execute("INSERT INTO hotel_identity_sessions VALUES(%s,%s,%s,%s)", (digest(token), ident, stay, expires))
    audit_actor.update(role=person["role"], actor=ident)
    result = {"token": token, "expires": expires, "person": subject(person, stay, room)}
    if person["role"] == "staff":
        result["staff_key"] = websafe_encode(bytes(credential))
    return result


def bootstrap():
    import argparse

    from psycopg.rows import dict_row

    import database
    from security import audit

    parser = argparse.ArgumentParser(description="Issue the first named front desk invitation")
    parser.add_argument("username")
    parser.add_argument("display_name")
    args = parser.parse_args()
    with database.connect(dict_row) as db, db.transaction():
        database.lock_workflow(db)
        try:
            issued = issue_operator(db, vars(args))
        except IdentityError as exc:
            raise SystemExit(exc.reason) from exc
        audit.record(db, "POST", "", 200, role="local-bootstrap", operation="identity.bootstrap")
    print(issued["code"])


if __name__ == "__main__":
    bootstrap()
