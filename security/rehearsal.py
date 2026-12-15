"""Local commissioning checks with disposable software passkeys and synthetic stays."""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import secrets
import subprocess
from time import monotonic, sleep
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlsplit
from urllib.request import HTTPSHandler, ProxyHandler, Request, build_opener

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from fido2.cose import ES256
from fido2.utils import websafe_encode
from fido2.webauthn import Aaguid, AttestationObject, AttestedCredentialData, AuthenticatorData, CollectedClientData

from security.transport import client_opener

STATE = Path(os.environ["PILOT_STATE_DIR"])
ORIGIN = "https://localhost:" + os.environ["PILOT_PORT"]
CLIENT = client_opener(STATE / "pki/registrar", certificate=False)
REGISTRAR = client_opener(STATE / "pki/registrar")
ROOM_WORKER = client_opener(STATE / "pki/room-201")
GATEWAY = client_opener(STATE / "pki/device-gateway")
RP_HASH = hashlib.sha256(b"localhost").digest()


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def call(path, body=None, *, token=None, opener=CLIENT, status=200, reason=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    payload = json.dumps(body).encode() if body is not None else None
    try:
        with opener.open(Request(ORIGIN + path, payload, headers), timeout=6) as response:
            code, result = response.status, json.load(response)
    except HTTPError as exc:
        code, result = exc.code, json.load(exc)
    accepted = (status,) if isinstance(status, int) else status
    require(code in accepted, f"{path} returned {code}, expected {status}; code: {result.get('error', 'none')}")
    if reason:
        require(result.get("error") == reason, f"{path} returned the wrong denial reason")
    return result


class SoftwarePasskey:
    def __init__(self):
        self.key = ec.generate_private_key(ec.SECP256R1())
        self.id = secrets.token_bytes(24)

    def answer(self, options, purpose, *, origin=ORIGIN, uv=True):
        challenge = options["publicKey"]["challenge"]
        flags = AuthenticatorData.FLAG.UP
        if uv:
            flags |= AuthenticatorData.FLAG.UV
        if purpose == "enroll":
            client = CollectedClientData.create(CollectedClientData.TYPE.CREATE, challenge, origin)
            credential = AttestedCredentialData.create(Aaguid.NONE, self.id, ES256.from_cryptography_key(self.key.public_key()))
            data = AuthenticatorData.create(RP_HASH, flags | AuthenticatorData.FLAG.AT, 0, credential_data=credential)
            response = {"attestationObject": websafe_encode(AttestationObject.create("none", data, {}))}
        else:
            client = CollectedClientData.create(CollectedClientData.TYPE.GET, challenge, origin)
            data = AuthenticatorData.create(RP_HASH, flags, 1)
            signature = self.key.sign(data + client.hash, ec.ECDSA(hashes.SHA256()))
            response = {"authenticatorData": websafe_encode(data), "signature": websafe_encode(signature)}
        response["clientDataJSON"] = websafe_encode(client)
        return {"id": websafe_encode(self.id), "rawId": websafe_encode(self.id), "type": "public-key", "response": response}


def attempt(actor, key, purpose, **flags):
    opener = REGISTRAR if purpose == "enroll" else CLIENT
    started = call(f"/v1/security/{purpose}/begin", {"actor": actor}, opener=opener)
    return {"actor": actor, "challenge_id": started["challenge_id"],
            "credential": key.answer(started["options"], purpose, **flags)}


def enroll(actor):
    call("/v1/security/revoke", {"actor": actor}, opener=REGISTRAR)
    key = SoftwarePasskey()
    call("/v1/security/enroll/finish", attempt(actor, key, "enroll"), opener=REGISTRAR)
    return key


def login(actor, key):
    payload = attempt(actor, key, "login")
    session = call("/v1/security/login/finish", payload)
    call("/v1/security/login/finish", payload, status=401, reason="challenge_invalid_or_used")
    return session["token"]


def wait_for(fetch, condition, seconds=20):
    deadline = monotonic() + seconds
    while monotonic() < deadline:
        value = fetch()
        if condition(value):
            return value
        sleep(0.5)
    raise RuntimeError("Timed out waiting for verified pilot state")


def verify_isolation():
    project = os.environ["COMPOSE_PROJECT_NAME"]
    services = {
        "harness": {"ingress", "rooms", "audit"},
        "room-201": {"rooms"},
        "device-gateway": {"rooms", "devices"},
        "home-assistant": {"devices"},
        "audit": {"audit"},
    }

    def inspect(kind, *names):
        return json.loads(subprocess.check_output(["docker", kind, "inspect", *names], text=True))

    for network in inspect("network", *(f"{project}_{name}" for name in ("rooms", "devices", "audit"))):
        require(network["Internal"], "Protected network has external routing")
    workloads = inspect("container", *(f"{project}-{name}-1" for name in services))
    for name, data in zip(services, workloads):
        networks = data["NetworkSettings"]["Networks"]
        require(set(networks) == {f"{project}_{net}" for net in services[name]}, "Service network placement changed")
        bindings = data["HostConfig"].get("PortBindings") or {}
        if name == "harness":
            require(bindings == {"8777/tcp": [{"HostIp": "127.0.0.1", "HostPort": os.environ["PILOT_PORT"]}]},
                    "Harness has an unexpected published listener")
        else:
            require(not bindings, "Internal service has a published host port")
        if name != "home-assistant":
            require(data["HostConfig"]["ReadonlyRootfs"] and "ALL" in data["HostConfig"]["CapDrop"],
                    "Service lost its runtime hardening")
        if name == "room-201":
            require({mount["Destination"] for mount in data["Mounts"] if mount["Type"] == "bind"} == {"/run/hotel-tls"},
                    "Room worker holds unexpected host files")
    print("PASS  Docker trust zones, loopback-only ingress and room worker mounts")


def main():
    call("/health")
    verify_isolation()
    try:
        build_opener(ProxyHandler({}), HTTPSHandler()).open(ORIGIN + "/health", timeout=4)
    except URLError as exc:
        require("CERTIFICATE_VERIFY_FAILED" in str(exc), "Expected a certificate trust failure")
    else:
        raise RuntimeError("The rehearsal CA was trusted without opting in")
    call("/v1/security/enroll/begin", {"actor": "operator"}, status=403, reason="registrar_certificate_required")
    call("/v1/worker/lease", {}, status=401)
    call("/v1/worker/complete", {}, opener=ROOM_WORKER, status=403, reason="role_scope_denied")
    call("/v1/worker/lease", {}, opener=GATEWAY, status=403, reason="role_scope_denied")
    call("/v1/worker/lease", {}, opener=REGISTRAR, status=401)
    print("PASS  HTTPS trust, machine identity and separation of device execution from verification")

    keys = {actor: enroll(actor) for actor in ("operator", "reviewer", "staff", "staff-floor03")}
    for flags in ({"uv": False}, {"origin": "https://localhost:443"}):
        payload = attempt("staff", keys["staff"], "login", **flags)
        call("/v1/security/login/finish", payload, status=401, reason="passkey_verification_failed")
        call("/v1/security/login/finish", payload, status=401, reason="challenge_invalid_or_used")
    tokens = {actor: login(actor, key) for actor, key in keys.items()}
    operator, reviewer, staff = (tokens[name] for name in ("operator", "reviewer", "staff"))
    call("/v1/rehearsal/clock", {"phase": "day"}, token=operator)
    print("PASS  Individual WebAuthn logins, origin/user verification and challenge replay")

    saved = STATE / "rehearsal-stay"
    if saved.exists() and (previous := saved.read_text().strip()):
        call("/v1/stays/checkout", {"stay": previous}, token=operator, status=(200, 404))
    stay = call("/v1/stays/invite", {"room": "201"}, token=operator)
    saved.write_text(stay["stay"])
    try:
        code = parse_qs(urlsplit(stay["qr_payload"]).query)["code"][0]
        initially = call("/v1/join", {"code": code})["token"]
        call("/v1/join", {"code": code}, status=401, reason="invite_invalid_or_used")
        guest = call("/v1/security/renew", {}, token=initially)["token"]
        call("/v1/context", token=initially, status=401)
        call("/v1/actions", {"room": "301"}, token=guest, status=403)
        payload = {"kind": "towels", "quantity": 2, "room": "201", "key": "towels-rehearsal"}
        case = call("/v1/requests", payload, token=guest)["id"]
        require(call("/v1/requests", payload, token=guest)["id"] == case, "Case deduplication failed")
        approval = "/v1/cases/" + case + "/approve"
        call(approval, {}, token=guest, status=403)
        work = call(approval, {}, token=reviewer)["id"]
        path = "/v1/work/" + work
        call(path + "/claim", {}, token=tokens["staff-floor03"], status=403, reason="floor_scope_denied")
        call(path + "/claim", {}, token=staff)
        call(path + "/complete", {}, token=staff)
        events = call("/v1/status", token=guest)["events"]
        require(any(event["kind"] == "work.completed" and "staff" not in event["data"] for event in events),
                "Private guest work projection missing")
        call("/v1/security/revoke", {"actor": "staff"}, opener=REGISTRAR)
        call("/v1/work", token=staff, status=401)
        call("/v1/security/login/begin", {"actor": "staff"}, status=401)
        print("PASS  Guest token rotation and reuse denial, towel workflow, floor isolation and staff revocation")

        def observed(action, wanted):
            return any(event["kind"] == "action.completed" and event["data"]["id"] == action
                       and event["data"]["verified"] and event["data"]["observed"] is wanted
                       for event in call("/v1/status", token=guest)["events"])

        for wanted in (False, True):
            action = call("/v1/actions", {"capability": "light.set", "value": wanted,
                          "key": "light-" + str(wanted)}, token=guest)["id"]
            wait_for(lambda: observed(action, wanted), bool)
        sensors = wait_for(lambda: call("/v1/context", token=guest)["sensors"],
                           lambda values: values["temperature"]["status"] == "ok")
        require(sensors["temperature"]["unit"] == "°C" and "occupancy" not in sensors,
                "Incorrect sensor scope or units")
        print("PASS  Isolated Home Assistant light writes with gateway readback and scoped sensors")
    finally:
        call("/v1/stays/checkout", {"stay": stay["stay"]}, token=operator)
        saved.write_text("")
    call("/v1/status", token=guest, status=401)
    call("/v1/actions", {"capability": "light.set", "value": False, "key": "checkout"}, token=guest, status=401)
    print("PASS  Checkout invalidates guest status and new device requests")


if __name__ == "__main__":
    with (STATE / "rehearsal.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SystemExit("Another security rehearsal is already running") from None
        main()
