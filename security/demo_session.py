"""Local synthetic FlowFuse sessions issued through the secure passkey API."""
import json
import os
from pathlib import Path
from time import sleep
from urllib.request import Request

from security.software_passkey import SoftwarePasskey
from security.transport import client_opener


def main():
    os.umask(0o077)
    config = json.loads(Path("/app/config/property.json").read_text())
    actors = ("operator", "reviewer", *config["staff"])
    public = client_opener(certificate=False)
    registrar = client_opener()

    def call(client, action, payload):
        request = Request("https://harness:8777/v1/security/" + action,
                          json.dumps(payload).encode(), {"Content-Type": "application/json"})
        with client.open(request, timeout=5) as response:
            return json.load(response)

    def flow(actor, key, purpose, client):
        body = {"actor": actor}
        start = call(client, purpose + "/begin", body)
        return call(client, purpose + "/finish", {**body, "challenge_id": start["challenge_id"],
                    "credential": key.answer(start["options"], purpose, origin=os.environ["HOTEL_ORIGIN"])})

    keys = {}
    for actor in actors:
        call(registrar, "revoke", {"actor": actor})
        key = SoftwarePasskey()
        flow(actor, key, "enroll", registrar)
        keys[actor] = key

    while True:
        for actor, key in keys.items():
            token = flow(actor, key, "login", public)["token"]
            session_dir = Path("/run/demo-sessions")
            targets = [session_dir / (actor + ".token")]
            # The shared rehearsal kitchen receives only the kitchen actor's grant.
            if actor == "staff-kitchen" and (session_dir / "kitchen").is_dir():
                targets.append(session_dir / "kitchen" / "grant")
            for target in targets:
                temporary = target.with_suffix(".next")
                temporary.write_text(token)
                temporary.replace(target)
        sleep(60)


if __name__ == "__main__":
    main()
