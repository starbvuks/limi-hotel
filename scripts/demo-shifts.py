#!/usr/bin/env python3
"""Replay the two-floor simulation through the local pilot's HTTP and Docker entry points."""
from contextlib import ExitStack
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

from demo import call, compose, grant, wait_for


def check_in(cleanup, operator, room):
    reservation = call("/v1/stays/invite", operator, {"room": room})
    cleanup.callback(call, "/v1/stays/checkout", operator, {"stay": reservation["stay"]})
    code = parse_qs(urlsplit(reservation["qr_payload"]).query)["code"][0]
    return call("/v1/join", body={"code": code})["token"]


def dispatch(guest, reviewer):
    request = {"kind": "towels", "quantity": 2, "key": uuid4().hex}
    case = call("/v1/requests", guest, request)["id"]
    assert call("/v1/requests", guest, request)["id"] == case
    work = call(f"/v1/cases/{case}/approve", reviewer, {})["id"]
    return case, f"/v1/work/{work}", work


def cards(staff):
    return {card["id"]: card for card in call("/v1/work", staff)["cards"]}


def main():
    operator, reviewer, day02, day03, evening = map(
        grant, ("operator", "reviewer", "staff", "staff-floor03", "staff-evening"))
    clock = "/v1/rehearsal/clock"
    with ExitStack() as cleanup:
        cleanup.callback(call, clock, operator, {"phase": "day"})
        call(clock, operator, {"phase": "day"})
        assert call(clock, day02, {"phase": "overlap"}, 403)["error"] == "role_scope_denied"
        guest02 = check_in(cleanup, operator, "202")
        guest03 = check_in(cleanup, operator, "301")
        case02, job02, id02 = dispatch(guest02, reviewer)
        case03, job03, id03 = dispatch(guest03, reviewer)

        assert cards(day02)[id02]["queue"] == "floor-02-housekeeping"
        assert cards(day03)[id03]["queue"] == "floor-03-housekeeping"
        assert id03 not in cards(day02) and id02 not in cards(day03)
        assert call(job02 + "/claim", day03, {}, 403)["error"] == "floor_scope_denied"
        assert call(job03 + "/claim", evening, {}, 403)["error"] == "shift_inactive"
        assert call(job02 + "/claim", day02, {})["status"] == "claimed"
        assert call(job02 + "/handoff", reviewer, {"target": "staff-evening"}, 403)["error"] == "shift_inactive"
        print("Concurrent stays on two floors use isolated queues and identity-scoped claims.", flush=True)

        call(clock, operator, {"phase": "overlap"})
        assert call(job02 + "/claim", evening, {}, 409)["error"] == "work_unavailable"
        original = cards(reviewer)[id02]
        offer = {"target": "staff-evening"}
        for _ in range(2):
            assert call(job02 + "/handoff", reviewer, offer)["status"] == "handoff_pending"
        pending = cards(reviewer)[id02]
        assert pending["assignee"] == "staff" and pending["due"] == original["due"]
        assert cards(evening)[id02]["actions"] == ["accept"]
        assert call(job02 + "/accept", day02, {}, 403)["error"] == "handoff_target_required"
        assert call(job02 + "/complete", day02, {}, 409)["error"] == "handoff_pending"
        call(clock, operator, {"phase": "evening"})
        assert call(job02 + "/complete", day02, {}, 403)["error"] == "shift_inactive"
        for _ in range(2):
            assert call(job02 + "/accept", evening, {})["status"] == "claimed"
        accepted = cards(reviewer)[id02]
        assert accepted["assignee"] == "staff-evening" and accepted["due"] == original["due"]
        print("A claim survives shift change and transfers once, upon acceptance, with the original deadline.", flush=True)

        cleanup.callback(compose, "start", "room-202")
        compose("stop", "room-202")
        cursor = call("/v1/status", guest02)["cursor"]
        lamp = call("/v1/actions", guest02, {"capability": "light.set", "value": True, "key": uuid4().hex})
        assert lamp["status"] == "queued"
        assert call(job02 + "/complete", evening, {})["status"] == "completed"
        state = call(f"/v1/status?after={cursor}", guest02)
        assert any(case["id"] == case02 and case["status"] == "completed" for case in state["cases"])
        assert all("staff" not in event["data"] for event in state["events"])
        assert not any(event["kind"] == "action.completed" for event in state["events"])
        compose("start", "room-202")
        recovered = wait_for(lambda: next((event for event in
            call(f"/v1/status?after={cursor}", guest02)["events"]
            if event["kind"] == "action.completed" and event["data"]["id"] == lamp["id"]), None))
        assert recovered["data"]["verified"] and recovered["data"]["observed"]
        print("Housekeeping completed while the room worker was down. The queued lamp was verified after recovery.", flush=True)

        overdue = wait_for(lambda: cards(reviewer)[id03]["status"] == "escalated", timeout=55)
        assert overdue and cards(reviewer)[id03]["overdue"]
        events = call("/v1/status", guest03)["events"]
        assert sum(event["kind"] == "work.escalated" and event["data"]["id"] == id03 for event in events) == 1
        call(job03 + "/claim", evening, {})
        call(job03 + "/complete", evening, {})
        assert any(case["id"] == case03 and case["status"] == "completed"
                   for case in call("/v1/status", guest03)["cases"])
        print("The scheduler escalated the unclaimed job once. Evening housekeeping resolved it on Floor 03.", flush=True)

    for guest in (guest02, guest03):
        assert call("/v1/status", guest, expected=401)["error"] == "grant_invalid_or_expired"
    print("Both guest sessions were revoked at checkout.")


if __name__ == "__main__":
    main()
