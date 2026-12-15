#!/usr/bin/env python3
"""Run the local pilot with provisioned synthetic grants and close the demo stay."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess
from time import monotonic, sleep
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlsplit
from urllib.request import Request, urlopen
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
API = "http://127.0.0.1:" + os.getenv("PILOT_PORT", "18777")


def grant(actor):
    return (ROOT / os.getenv("PILOT_STATE_DIR", ".pilot") / f"{actor}.token").read_text()


def call(path, token="", body=None, expected=200):
    request = Request(API + path, json.dumps(body).encode() if body is not None else None,
                      {"Authorization": "Bearer " + token, "Content-Type": "application/json"})
    try:
        response = urlopen(request, timeout=5)
    except HTTPError as exc:
        response = exc
    with response:
        result = json.load(response)
        assert response.code == expected, (path, response.code, result)
        return result


def compose(*args):
    subprocess.run(["docker", "compose", *args], cwd=ROOT, check=True)


def wait_for(fetch, timeout=32):
    end = monotonic() + timeout
    while monotonic() < end:
        if result := fetch():
            return result
        sleep(0.5)
    raise AssertionError("Pilot state did not arrive in time")


def main():
    operator, reviewer, staff = map(grant, ("operator", "reviewer", "staff"))
    invitation = call("/v1/stays/invite", operator, {"room": "201"})
    stay = invitation["stay"]
    try:
        code = parse_qs(urlsplit(invitation["qr_payload"]).query)["code"][0]
        guest = call("/v1/join", body={"code": code})["token"]
        call("/v1/join", body={"code": code}, expected=401)
        context = wait_for(lambda: (ctx if (ctx := call("/v1/context", guest))["sensors"]["temperature"]["status"] == "ok" else None))
        assert context["room"] == "201"
        print("Stay invite consumed once. Scoped room sensor context is available.")
        towels = {"kind": "towels", "quantity": 2, "key": uuid4().hex}
        case = call("/v1/requests", guest, towels)["id"]
        assert call("/v1/requests", guest, towels)["id"] == case
        call(f"/v1/cases/{case}/approve", guest, {}, expected=403)
        work = call(f"/v1/cases/{case}/approve", reviewer, {})["id"]
        card = next(card for card in call("/v1/work", staff)["cards"] if card["id"] == work)
        assert card["case_id"] == case and card["room"] == "201"
        call(f"/v1/work/{work}/claim", staff, {})
        print("One case was recorded, independently reviewed and claimed by staff.")
        light = {"capability": "light.set", "value": True, "key": uuid4().hex}
        call("/v1/actions", guest, {**light, "room": "202"}, expected=403)
        unsupported = call("/v1/actions", guest, {**light, "capability": "climate.set"})
        assert unsupported["status"] == "capability_missing"
        cursor = call("/v1/status", guest)["cursor"]
        compose("stop", "room-201")
        action = call("/v1/actions", guest, {**light, "key": uuid4().hex})
        assert action["status"] == "queued"
        try:
            compose("up", "-d", "--force-recreate", "room-201")
        finally:
            compose("up", "-d", "room-201")
        status = wait_for(lambda: next((e for e in call(f"/v1/status?after={cursor}", guest)["events"]
                          if e["kind"] == "action.completed" and e["data"]["id"] == action["id"]), None))
        assert status["data"]["verified"] is True and status["data"]["observed"] is True
        assert any(c["id"] == work and c["status"] == "claimed" for c in call("/v1/work", staff)["cards"])
        current = call(f"/v1/status?after={cursor}", guest)["cursor"]
        with ThreadPoolExecutor(max_workers=1) as relay:
            pending = relay.submit(call, f"/v1/status?after={current}&wait=3", guest)
            sleep(0.4)
            assert not pending.done(), "Expected the status relay to wait for a new event"
            call(f"/v1/work/{work}/complete", staff, {})
            view = pending.result(timeout=4)
        assert any(c["id"] == case and c["status"] == "completed" for c in view["cases"])
        assert any(e["kind"] == "work.completed" for e in view["events"])
        correction = {"reason": "arguments", "operation": action["id"]}
        assert call("/v1/telemetry/correction", reviewer, correction)["accepted"] is True
        print("Replacement room worker verified the lamp. The existing claim and guest cursor survived.")
    finally:
        call("/v1/stays/checkout", operator, {"stay": stay})
    call("/v1/context", guest, expected=401)
    assert call("/v1/status", guest, expected=401)["error"] == "grant_invalid_or_expired"
    print("Checkout revoked guest tool access and status replay.")


if __name__ == "__main__":
    main()
