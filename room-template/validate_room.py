"""Validate room identity and entity binding shape."""
import json
import re
from pathlib import Path


def validate(room):
    assert re.fullmatch(r"[0-9]{3}", room["room"])
    assert room["area"] == f"pilot_room_{room['room']}"
    entities = room["entities"]
    assert set(entities) == {"light", "temperature", "door"}
    for key, domain in (("light", "light"), ("temperature", "sensor"), ("door", "binary_sensor")):
        assert re.fullmatch(rf"{domain}\.[a-z][a-z0-9_]*", entities[key])
    assert re.fullmatch(r"[0-9]{2}", room["floor"])
    assert room["deployment"]["placement"] == f"floor-{room['floor']}"
    assert room["property"] == "pilot-hotel"
    assert room["deployment"]["room_runtime_per_room"] is True


if __name__ == "__main__":
    validate(json.loads(Path("room.json").read_text()))
    print("Room binding is valid.")
