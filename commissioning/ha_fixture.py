"""Use the operator fixture API inside the private Home Assistant container."""
import json
import os
import ssl
import re
import sys
from urllib.request import Request, urlopen

ALLOWED_SERVICES = {"/services/input_boolean/turn_on", "/services/input_boolean/turn_off",
                    "/services/input_number/set_value"}

def main(data):
    path = data["path"]
    payload = data["payload"]
    read = path == "/states/light.pilot_201_lamp" and payload is None
    write = path in ALLOWED_SERVICES and payload and re.fullmatch(
        r"input_(boolean|number)\.pilot_201_[a-z0-9_]+", payload.get("entity_id", "")
    )
    if not (read or write):
        raise ValueError("Unsupported fixture operation.")
    secure = os.getenv("HOTEL_SECURE") == "1"
    base = ("https" if secure else "http") + "://127.0.0.1:8123"
    req = Request(base + "/api" + path,
                  None if read else json.dumps(payload).encode(),
                  {"Authorization": "Bearer " + data["token"], "Content-Type": "application/json"})
    tls = ssl.create_default_context(cafile="/run/hotel-tls/ca.pem") if secure else None
    with urlopen(req, timeout=5, context=tls) as response:
        print(response.read().decode())

if __name__ == "__main__":
    main(json.load(sys.stdin))
