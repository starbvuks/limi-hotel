#!/usr/bin/env python3
"""Create private local grants once. The output directory is git-ignored."""
import hashlib
import json
import os
from pathlib import Path
import secrets

os.umask(0o077)
root = Path(__file__).resolve().parents[1] / ".pilot"
root.mkdir(exist_ok=True)
identities = {}
for actor, role, room in (
    ("operator", "operator", None), ("reviewer", "reviewer", None),
    ("staff", "staff", None), ("room-201", "room", "201"), ("room-202", "room", "202"),
):
    path = root / (actor + ".token")
    try:
        with path.open("x") as handle:
            handle.write(secrets.token_urlsafe(32))
    except FileExistsError:
        pass
    token = path.read_text().strip()
    if not token:
        raise SystemExit(f"Incomplete grant file: {path.name}")
    entry = {"role": role, "hash": hashlib.sha256(token.encode()).hexdigest()}
    if room:
        entry["room"] = room
    identities[actor] = entry

path = root / "identity.json"
data = json.dumps(identities, indent=2)
if path.exists() and path.read_text() != data:
    raise SystemExit("Stored grant definitions differ. Stop and reconcile the existing pilot credentials.")
if not path.exists():
    path.write_text(data)
try:
    with (root / "ha.token").open("x"):
        pass
except FileExistsError:
    pass
print("Local pilot grants ready in .pilot/.")
