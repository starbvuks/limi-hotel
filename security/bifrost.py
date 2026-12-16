"""Local Bifrost boundary. Production must replace this property-local issuer."""
import secrets
from time import time

GUEST_TTL = 300


def issue(db, stay, expires, digest):
    token = secrets.token_urlsafe(32)
    deadline = min(time() + GUEST_TTL, expires)
    db.execute("UPDATE stays SET invite=NULL,session=%s,session_expires=%s WHERE id=%s",
               (digest(token), deadline, stay))
    return token, deadline


def resolve(db, token_hash):
    now = time()
    return db.execute("""SELECT id,room FROM stays WHERE session=%s AND active=1
                         AND expires>%s AND session_expires>%s""", (token_hash, now, now)).fetchone()
