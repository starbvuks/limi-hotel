"""Generate explicit simulated entities with no discovery or hardware configuration."""
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
DEVICES = json.loads((ROOT / "config/commissioning-devices.json").read_text())
PROPERTY = json.loads((ROOT / "config/property.json").read_text())

def entity(room, name, spec=None):
    domain = "light" if spec is None else "sensor" if "unit" in spec else "binary_sensor"
    return f"{domain}.pilot_{room}_{name}"

def configuration(rooms):
    booleans, numbers, published = {}, {}, {"light": [], "sensor": [], "binary_sensor": []}
    for room in rooms:
        prefix = f"pilot_{room}_"
        connected = f"input_boolean.{prefix}online"
        availability = "{{ is_state('" + connected + "', 'on') }}"
        booleans[prefix + "online"] = {"name": f"SIM {room} · device network online", "initial": True}
        lamp = f"input_boolean.{prefix}lamp_source"
        booleans[prefix + "lamp_source"] = {"name": f"SIM {room} · physical lamp switch"}
        published["light"].append({
            "name": f"SIM {room} · {DEVICES['light']['label']}",
            "default_entity_id": entity(room, "lamp"), "unique_id": prefix + "lamp",
            "availability": availability, "state": "{{ is_state('" + lamp + "', 'on') }}",
            "turn_on": [{"action": "input_boolean.turn_on", "target": {"entity_id": lamp}}],
            "turn_off": [{"action": "input_boolean.turn_off", "target": {"entity_id": lamp}}],
        })
        for name, spec in DEVICES["sensors"].items():
            helper = prefix + name + "_source"
            label = f"SIM {room} · {spec['label']}"
            sensor = {
                "name": label, "default_entity_id": entity(room, name, spec),
                "unique_id": prefix + name, "device_class": spec["class"],
                "availability": availability,
            }
            if "unit" in spec:
                numbers[helper] = {
                    "name": label + " fixture", "min": spec.get("min_fixture", spec["min"]),
                    "max": spec.get("max_fixture", spec["max"]), "step": spec["step"],
                    "initial": spec["initial"], "unit_of_measurement": spec["unit"],
                }
                sensor["unit_of_measurement"] = spec["unit"]
                sensor["state"] = "{{ states('input_number." + helper + "') }}"
                published["sensor"].append(sensor)
            else:
                booleans[helper] = {"name": label + " fixture", "initial": spec["initial"]}
                sensor["state"] = "{{ is_state('input_boolean." + helper + "', 'on') }}"
                published["binary_sensor"].append(sensor)
    return {
        "homeassistant": {"name": "LIMI Commissioning · Simulated devices", "time_zone": "America/Chicago", "unit_system": "metric"},
        "frontend": {}, "config": {}, "api": {},
        "http": {"ssl_certificate": "/run/hotel-tls/server.pem", "ssl_key": "/run/hotel-tls/server.key"}
        if os.getenv("HOTEL_SECURE") == "1" else {},
        "input_boolean": booleans, "input_number": numbers, "template": [published],
    }

if __name__ == "__main__":
    target = Path(sys.argv[1])
    rooms = sys.argv[2:]
    if len(set(rooms)) != len(rooms) or not rooms or set(rooms) - PROPERTY["rooms"].keys():
        raise SystemExit("Supply unique configured room IDs.")
    payload = json.dumps(configuration(rooms), ensure_ascii=False, indent=2) + "\n"
    if target.exists() and target.read_text() == payload:
        print("unchanged")
    else:
        candidate = target.with_suffix(".new")
        candidate.write_text(payload)
        candidate.replace(target)
        print("changed")
