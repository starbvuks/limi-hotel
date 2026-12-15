"""Private commissioning gateway. The device network and HA token terminate here."""
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import math
import os
from pathlib import Path
from threading import Lock, Thread
from time import sleep, time
from urllib.error import HTTPError

from pilot import PROPERTY, DEVICE_SENSORS
from worker import request
from security.transport import SECURE, TLSServer, principal, protect

HA_URL = os.environ["HA_URL"] + "/api/"
HARNESS = os.environ["PILOT_API"] + "/v1/worker/"
TOKEN_PATH = Path("/run/gateway/ha.token")
WRITE_LOCK = Lock()

def authorize(header, operation, body=None):
    if SECURE:
        return request(HARNESS + operation, "", body)
    if not header.startswith("Bearer ") or not header[7:]:
        raise HTTPError("", 401, "", {}, None)
    return request(HARNESS + operation, header[7:], body)

def ha(path, body=None):
    try:
        token = TOKEN_PATH.read_text().strip()
        return request(HA_URL + path, token, body, certificate=False)
    except HTTPError as exc:
        if exc.code == 404:
            raise KeyError("Home Assistant entity missing") from exc
        raise ConnectionError("Home Assistant request failed") from exc
    except OSError as exc:
        raise ConnectionError("Home Assistant unavailable") from exc

def read_sensors(room):
    result = {}
    connected = True
    for name, spec in DEVICE_SENSORS.items():
        result[name] = {"status": "offline", "value": None, "observed_at": time()}
        if not connected:
            continue
        domain = "sensor" if "unit" in spec else "binary_sensor"
        binding = PROPERTY["rooms"][room]["entities"].get(name, f"{domain}.pilot_{room}_{name}")
        try:
            state = ha("states/" + binding)
            raw = state["state"]
            if raw in ("unknown", "unavailable"):
                raise ValueError("entity unavailable")
            if "unit" in spec:
                if state["attributes"].get("unit_of_measurement") != spec["unit"]:
                    raise ValueError("unexpected unit")
                value = float(raw)
                if not math.isfinite(value) or not spec["min"] <= value <= spec["max"]:
                    raise ValueError("out of range")
            elif raw in ("on", "off"):
                value = raw == "on"
            else:
                raise ValueError("invalid binary state")
            # Live fixture availability is our rehearsal heartbeat. Production bindings
            # must supply device-native freshness or an approved heartbeat contract.
            reported = datetime.fromisoformat(state.get("last_reported") or state["last_updated"]).timestamp()
            result[name] = {"status": "ok", "value": value, "observed_at": time(), "source_reported_at": reported}
        except ConnectionError:
            connected = False
        except (ValueError, KeyError):
            continue
    return result

def read_back(header, body, grant):
    entity = PROPERTY["rooms"][grant["room"]]["entities"]["light"]
    expected = "on" if grant["value"] else "off"
    raw = ha("states/" + entity)["state"]
    if raw not in ("on", "off"):
        return None
    if raw != expected:
        authorize(header, "verify", body)
        ha("services/light/" + ("turn_on" if grant["value"] else "turn_off"), {"entity_id": entity})
    for _ in range(3):
        if ha("states/" + entity)["state"] == expected:
            return grant["value"]
        sleep(0.2)
    return None


def apply_light(header, body):
    with WRITE_LOCK:
        grant = authorize(header, "verify", body)
        try:
            observed = read_back(header, body, grant)
        except (ConnectionError, KeyError, ValueError):
            if not SECURE:
                raise
            observed = None
        if SECURE:
            authorize(header, "complete", {**body, "observed": observed})
        elif observed is not None:
            authorize(header, "verify", body)
        return observed


def observe():
    while True:
        try:
            authorize("", "observe", read_sensors("201"))
        except (OSError, ValueError):
            pass
        sleep(5)


class Gateway(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(8)

    def log_message(self, *_):
        pass

    def respond(self, status, data):
        payload = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        if SECURE or self.path != "/sensors":
            self.respond(404, {"error": "unknown_route"})
            return
        try:
            grant = authorize(self.headers.get("Authorization", ""), "scope")
            self.respond(200, read_sensors(grant["room"]))
        except HTTPError as exc:
            self.respond(exc.code, {"error": "scope_denied"})
        except (OSError, ValueError, KeyError):
            self.respond(503, {"error": "gateway_unavailable"})

    def do_POST(self):
        if self.path != "/light":
            self.respond(404, {"error": "unknown_route"})
            return
        if SECURE and principal(self.connection) != "room-201":
            self.respond(403, {"error": "room_certificate_required"})
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 1024:
                raise ValueError("invalid body length")
            body = json.loads(self.rfile.read(size))
            if not isinstance(body, dict) or set(body) != {"id", "lease"} or any(
                not isinstance(value, str) or not 1 <= len(value) <= 64 for value in body.values()
            ):
                raise ValueError("invalid action or lease")
            observed = apply_light(self.headers.get("Authorization", ""), body)
            self.respond(200, {"observed": observed})
        except HTTPError as exc:
            self.respond(exc.code, {"error": "lease_or_scope_denied"})
        except ValueError:
            self.respond(400, {"error": "invalid_payload"})
        except (OSError, KeyError):
            self.respond(503, {"error": "gateway_unavailable"})

if __name__ == "__main__":
    server_class = TLSServer if SECURE else ThreadingHTTPServer
    server = server_class(("0.0.0.0", 8780), Gateway)
    if SECURE:
        protect(server)
        Thread(target=observe, daemon=True).start()
    server.serve_forever()
