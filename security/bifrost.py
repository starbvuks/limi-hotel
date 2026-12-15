"""Local Bifrost boundary. Production must replace this property-local issuer."""
import secrets
from time import time

GUEST_TTL = 300


def issue(db, stay, expires, digest):
    token = secrets.token_urlsafe(32)
    deadline = min(time() + GUEST_TTL, expires)
    db.execute("UPDATE stays SET invite=NULL,session=?,session_expires=? WHERE id=?",
               (digest(token), deadline, stay))
    return token, deadline


def resolve(db, token_hash):
    now = time()
    return db.execute("""SELECT id,room FROM stays WHERE session=? AND active=1
                         AND expires>? AND session_expires>?""", (token_hash, now, now)).fetchone()
