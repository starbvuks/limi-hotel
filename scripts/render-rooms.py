#!/usr/bin/env python3
import argparse
import json
from pathlib import Path
import shutil
import sys

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "room-template"))
from validate_room import validate

parser = argparse.ArgumentParser()
parser.add_argument("--check", action="store_true")
args = parser.parse_args()
property_config = json.loads((root / "config/property.json").read_text())
template = root / "room-template"
for room, entry in property_config["rooms"].items():
    floor = entry["floor"]
    assert floor in property_config["floors"], f"Room {room}: unknown floor {floor}"
    data = {"room": room, "property": property_config["property"], "floor": floor,
            **entry, "deployment": {"room_runtime_per_room": True, "placement": f"floor-{floor}"}}
    validate(data)
    target = root / "rooms" / room
    if not args.check:
        shutil.copytree(template, target, dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__"))
        (target / "room.json").write_text(json.dumps(data, indent=2) + "\n")
    assert json.loads((target / "room.json").read_text()) == data, f"Room {room}: manifest drift"
    for path in template.rglob("*"):
        if path.is_file() and "__pycache__" not in path.parts:
            assert (target / path.relative_to(template)).read_bytes() == path.read_bytes(), path
print("All room repositories match their template and property manifest.")
