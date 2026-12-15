"""Room receiver and device adapter. A worker only holds its own room grant."""
from datetime import datetime
from functools import lru_cache
import json
import os
from pathlib import Path
import sys
from time import monotonic, sleep, time
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from pilot import PROPERTY
from security.transport import SECURE, client_opener

secure_opener = lru_cache(maxsize=2)(client_opener)


def request(url, token, body=None, *, timeout=3, certificate=True):
    data = json.dumps(body).encode() if body is not None else None
    req = Request(url, data, {"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
    open_url = secure_opener(certificate=certificate).open if SECURE else urlopen
    with open_url(req, timeout=timeout) as response:
        return json.load(response)


class Devices:
    def __init__(self, room):
        self.room = PROPERTY["rooms"][room]
        self.backend = os.getenv("DEVICE_BACKEND", "simulator")
        if self.backend not in ("simulator", "home-assistant", "gateway"):
            raise ValueError("Unknown DEVICE_BACKEND")
        self.state_path = Path("/data/light.json")
        self.ha_url = os.getenv("HA_URL", "")
        self.token_path = Path("/run/pilot/ha.token")
        self.gateway_url = os.getenv("ROOM_GATEWAY_URL", "")

    def ha(self, path, body=None):
        token = self.token_path.read_text().strip()
        if not token:
            raise ValueError("Home Assistant token is missing")
        return request(self.ha_url + "/api/" + path, token, body)

    def set_light(self, value, job, room_token):
        if self.backend == "gateway":
            command = {"id": job["id"], "lease": job["lease"]}
            return request(self.gateway_url + "/light", room_token, command, timeout=15 if SECURE else 3)["observed"]
        entity = self.room["entities"]["light"]
        if self.backend == "simulator":
            temporary = self.state_path.with_suffix(".tmp")
            temporary.write_text(json.dumps({"entity": entity, "on": value}))
            temporary.replace(self.state_path)
            return json.loads(self.state_path.read_text())["on"]
        expected = "on" if value else "off"
        current = self.ha("states/" + entity)["state"]
        if current in ("unknown", "unavailable"):
            return None
        if current != expected:
            service = "turn_on" if value else "turn_off"
            self.ha("services/light/" + service, {"entity_id": entity})
        for _ in range(3):
            state = self.ha("states/" + entity)["state"]
            if state == expected:
                return state == "on"
            sleep(0.2)
        return None

    def observe(self, room_token):
        if self.backend == "gateway":
            return request(self.gateway_url + "/sensors", room_token, timeout=5)
        sensors = {}
        for name in ("temperature", "door"):
            try:
                if self.backend == "simulator":
                    value = self.room["baseline_temperature_c"] if name == "temperature" else False
                    stamp = time()
                else:
                    state = self.ha("states/" + self.room["entities"][name])
                    raw = state["state"]
                    if raw in ("unknown", "unavailable"):
                        raise ValueError("entity unavailable")
                    if name == "temperature":
                        if state["attributes"].get("unit_of_measurement") != "°C":
                            raise ValueError("unexpected temperature unit")
                        value = float(raw)
                    else:
                        if raw not in ("on", "off"):
                            raise ValueError("unexpected door state")
                        value = raw == "on"
                    stamp = datetime.fromisoformat(state.get("last_reported") or state["last_updated"]).timestamp()
                sensors[name] = {"value": value, "status": "ok", "observed_at": stamp}
            except (OSError, ValueError, KeyError):
                sensors[name] = {"value": None, "status": "offline", "observed_at": time()}
        return sensors


def main(room):
    devices = Devices(room)
    token = "" if SECURE else Path("/run/pilot/room.token").read_text().strip()
    api = os.getenv("PILOT_API", "http://harness:8777") + "/v1/worker/"
    next_observation = 0
    while True:
        try:
            if not SECURE and monotonic() >= next_observation:
                request(api + "observe", token, devices.observe(token))
                next_observation = monotonic() + 10
            job = request(api + "lease", token, {})["job"]
            if job and SECURE:
                devices.set_light(bool(job["value"]), job, token)
            elif job:
                try:
                    observed = devices.set_light(bool(job["value"]), job, token)
                except (OSError, ValueError, KeyError):
                    observed = None
                try:
                    request(api + "complete", token, {"id": job["id"], "lease": job["lease"], "observed": observed})
                except HTTPError as exc:
                    if exc.code != 409:
                        raise
        except (OSError, ValueError) as exc:
            print("Room adapter or harness unavailable:", type(exc).__name__, flush=True)
        sleep(1)


if __name__ == "__main__":
    main(sys.argv[1])
