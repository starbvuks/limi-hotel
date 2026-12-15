"""Operate synthetic fixtures and exercise the supported guest/staff flow."""
import json
import os
from pathlib import Path
import subprocess
import sys
from time import monotonic, sleep
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlsplit
from urllib.request import build_opener, ProxyHandler, Request
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / os.environ["PILOT_STATE_DIR"]
HARNESS = "http://127.0.0.1:" + os.environ["PILOT_PORT"]
DEVICES = json.loads((ROOT / "config/commissioning-devices.json").read_text())["sensors"]
LOCAL = build_opener(ProxyHandler({}))

def token(actor):
    return (STATE / f"{actor}.token").read_text().strip()

def exchange(base, path, grant, payload=None, expected=200):
    request = Request(base + path, None if payload is None else json.dumps(payload).encode(),
                      {"Authorization": "Bearer " + grant, "Content-Type": "application/json"})
    try:
        response = LOCAL.open(request, timeout=5)
    except HTTPError as exc:
        response = exc
    with response:
        result = json.load(response)
        if response.status != expected:
            raise RuntimeError(f"{path.split('?')[0]} returned HTTP {response.status}. "
                               "Check stack health and whether the dashboard already has an active test stay.")
        return result

def call(path, grant="", payload=None, expected=200):
    return exchange(HARNESS, path, grant, payload, expected)

def ha(path, payload=None):
    container = os.environ["COMPOSE_PROJECT_NAME"] + "-home-assistant-1"
    result = subprocess.run(
        ["docker", "exec", "-i", container, "python3", "/opt/ha_fixture.py"],
        input=json.dumps({"path": path, "payload": payload, "token": token("operator-ha")}),
        capture_output=True, text=True, timeout=10,
    )
    if result.returncode:
        raise RuntimeError("Unable to access Home Assistant through the local operator interface.")
    return json.loads(result.stdout)

def wait_for(operation, description, seconds=55):
    deadline = monotonic() + seconds
    while monotonic() < deadline:
        try:
            result = operation()
            if result:
                return result
        except URLError:
            pass
        sleep(0.5)
    raise RuntimeError(f"Timed out waiting for {description}.")

def sensor_view():
    return call("/v1/commission/devices?room=201", token("operator"))["sensors"]

def fixture(name, value):
    if name in ("online", "lamp"):
        if value not in ("on", "off"):
            raise ValueError("Expected on or off.")
        helper = "pilot_201_online" if name == "online" else "pilot_201_lamp_source"
    else:
        spec = DEVICES.get(name)
        if spec is None:
            raise ValueError("Unknown fixture.")
        helper = f"pilot_201_{name}_source"
        if "unit" in spec:
            number = float(value)
            if not spec.get("min_fixture", spec["min"]) <= number <= spec.get("max_fixture", spec["max"]):
                raise ValueError("Number outside the fixture range.")
            ha("/services/input_number/set_value", {"entity_id": "input_number." + helper, "value": number})
            return
        if value not in ("on", "off"):
            raise ValueError("Expected on or off.")
    ha("/services/input_boolean/turn_" + value, {"entity_id": "input_boolean." + helper})

def ready():
    def reporting():
        result = sensor_view()
        if result and all(item["status"] == "ok" for item in result.values()):
            return result
        return None

    sensors = wait_for(reporting, "all configured sensors to report through Home Assistant")
    if set(sensors) != DEVICES.keys():
        raise RuntimeError("Room sensors do not match the versioned catalog.")
    print(f"Home Assistant link ready. {len(sensors)} simulated sensors reporting through the scoped gateway.")

def demo():
    operator, reviewer, staff = (token(role) for role in ("operator", "reviewer", "staff"))
    entry = call("/v1/stays/invite", operator, {"room": "201"})
    try:
        code = parse_qs(urlsplit(entry["qr_payload"]).query)["code"][0]
        guest = call("/v1/join", payload={"code": code})["token"]
        call("/v1/join", payload={"code": code}, expected=401)
        call("/v1/commission/devices", guest, expected=403)
        call("/v1/actions", guest, {"key": uuid4().hex, "room": "202", "capability": "light.set", "value": True}, 403)
        queue = {"kind": "towels", "quantity": 2, "key": uuid4().hex}
        case = call("/v1/requests", guest, queue)["id"]
        call(f"/v1/cases/{case}/approve", guest, {}, 403)
        work = call(f"/v1/cases/{case}/approve", reviewer, {})["id"]
        call("/v1/rehearsal/clock", operator, {"phase": "day"})
        call(f"/v1/work/{work}/claim", staff, {})
        original = ha("/states/light.pilot_201_lamp")["state"]
        target = original != "on"
        lamp = {"key": uuid4().hex, "capability": "light.set", "value": target}
        action = call("/v1/actions", guest, lamp)["id"]

        def action_event(action_id, kind):
            return next((event for event in call("/v1/status?after=0", guest)["events"]
                         if event["kind"] == kind and event["data"].get("id") == action_id), None)

        event = wait_for(lambda: action_event(action, "action.completed"), "verified lamp command")
        physical = ha("/states/light.pilot_201_lamp")["state"]
        if event["data"]["observed"] is not target or physical != ("on" if target else "off"):
            raise RuntimeError("Harness result did not match Home Assistant read-back.")
        print("Verified lamp command through the private gateway and Home Assistant state read-back.")

        fixture("online", "off")
        try:
            wait_for(lambda: all(item["status"] == "offline" for item in sensor_view().values()),
                     "unavailable sensor notification")
            unavailable = call("/v1/actions", guest, {**lamp, "key": uuid4().hex, "value": not target})["id"]
            wait_for(lambda: action_event(unavailable, "action.unconfirmed"), "unavailable lamp result")
            call(f"/v1/work/{work}/complete", staff, {})
            view = call("/v1/status", guest)
            if not any(record["id"] == case and record["status"] == "completed" for record in view["cases"]):
                raise RuntimeError("Guest completion status missing.")
            print("Unavailable devices reported offline and the lamp result stayed unconfirmed. Housekeeping completed.")
        finally:
            fixture("online", "on")
            fixture("lamp", original)
        ready()
    finally:
        call("/v1/stays/checkout", operator, {"stay": entry["stay"]})
    call("/v1/context", guest, expected=401)
    print("One-use invite, staff review, room scope and checkout revocation verified.")

if __name__ == "__main__":
    operation, *args = sys.argv[1:]
    try:
        if operation == "ready":
            ready()
        elif operation == "sensors":
            print(json.dumps(sensor_view(), ensure_ascii=False, indent=2))
        elif operation == "fixture":
            fixture(*args)
        elif operation == "demo":
            demo()
        else:
            raise ValueError("Unknown commissioning command.")
    except (ValueError, TypeError, OSError, RuntimeError) as exc:
        print(f"Commissioning: {exc}", file=sys.stderr)
        sys.exit(1)
