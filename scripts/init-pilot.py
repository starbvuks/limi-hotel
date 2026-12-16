#!/usr/bin/env python3
"""Create private local grants once. The output directory is git-ignored."""
import hashlib
import json
import os
from pathlib import Path
import secrets

os.umask(0o077)
project = Path(__file__).resolve().parents[1]
root = project / os.environ.get("PILOT_STATE_DIR", ".pilot")
root.mkdir(parents=True, exist_ok=True)
property_config = json.loads(Path(os.getenv("PILOT_PROPERTY_FILE", project / "config/property.json")).read_text())
actors = [("operator", "operator", None), ("reviewer", "reviewer", None)]
actors.extend((actor, "staff", None) for actor in property_config["staff"])
actors.extend((f"room-{room}", "room", room) for room in property_config["rooms"])
identities = {}
for actor, role, room in actors:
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
old = json.loads(path.read_text()) if path.exists() else {}
if any(identities.get(actor) != entry for actor, entry in old.items()):
    raise SystemExit("Stored grant definitions differ. Stop and reconcile the existing pilot credentials.")
if identities != old:
    candidate = path.with_suffix(".new")
    candidate.write_text(data)
    candidate.replace(path)
try:
    with (root / "ha.token").open("x"):
        pass
except FileExistsError:
    pass
print("Local pilot grants ready.")
