"""Enroll only the isolated commissioning HA instance through its local APIs."""
import asyncio
import json
import os
import ssl
import sys
import time
from urllib.error import URLError
from urllib.request import ProxyHandler, HTTPSHandler, build_opener

SECURE = os.getenv("HOTEL_SECURE") == "1"
LOOPBACK = "://127.0.0.1:8123"
TLS_PATHS = {"ssl_certificate": "/run/hotel-tls/server.pem", "ssl_key": "/run/hotel-tls/server.key"}

async def main(credentials, *, secure=SECURE, tls_setup=False):
    from aiohttp import ClientSession, ClientTimeout, TCPConnector

    base = ("https" if secure else "http") + LOOPBACK
    client = base + "/"
    tls = ssl.create_default_context(cafile="/run/hotel-tls/ca.pem") if secure else True
    async with ClientSession(connector=TCPConnector(ssl=tls), timeout=ClientTimeout(total=20)) as session:
        async def post(path, *, form=None, payload=None):
            async with session.post(base + path, data=form, json=payload) as response:
                response.raise_for_status()
                return await response.json()

        async def exchange(code):
            data = await post("/auth/token", form={
                "grant_type": "authorization_code", "code": code, "client_id": client,
            })
            return data["access_token"]

        async def login(username, password):
            flow = await post("/auth/login_flow", payload={
                "client_id": client, "handler": ["homeassistant", None], "redirect_uri": client,
            })
            result = await post("/auth/login_flow/" + flow["flow_id"], payload={
                "client_id": client, "username": username, "password": password,
            })
            return await exchange(result["result"])

        async def connect(token):
            ws = await session.ws_connect(base + "/api/websocket")
            await ws.receive_json()
            await ws.send_json({"type": "auth", "access_token": token})
            if (await ws.receive_json())["type"] != "auth_ok":
                raise ValueError("Home Assistant rejected local enrollment")
            return ws

        command_id = 0

        async def command(ws, kind, **fields):
            nonlocal command_id
            command_id += 1
            await ws.send_json({"id": command_id, "type": kind, **fields})
            result = await ws.receive_json()
            if result.get("id") != command_id or not result.get("success"):
                raise ValueError(f"Home Assistant command {kind} failed: {result.get('error', {}).get('code', 'unknown')}")
            return result.get("result")

        async with session.get(base + "/api/onboarding") as response:
            steps = await response.json() if response.status == 200 else []
        first_user = any(step["step"] == "user" and not step["done"] for step in steps)
        if first_user:
            result = await post("/api/onboarding/users", payload={
                "name": "LIMI Fixture Operator", "username": "limi-fixtures",
                "password": credentials["operator"], "client_id": client, "language": "en",
            })
            owner_access = await exchange(result["auth_code"])
        else:
            owner_access = await login("limi-fixtures", credentials["operator"])

        owner = await connect(owner_access)
        if tls_setup:
            async with owner:
                http = await command(owner, "http/config")
                if secure:
                    active = http.get(http["active_config_type"]) or {}
                    if any(active.get(key) != path for key, path in TLS_PATHS.items()):
                        raise ValueError("Active Home Assistant TLS settings differ from the pilot")
                    if http["active_config_type"] == "pending":
                        await command(owner, "http/config/promote")
                else:
                    stable = {key: value for key, value in http["stable"].items()
                              if key not in ("created_at", "error", "error_message")}
                    await command(owner, "http/config/configure", config={**stable, **TLS_PATHS})
            return {}
        users = await command(owner, "config/auth/list")
        gateway = next((user for user in users if user["name"] == "LIMI Zone Gateway"), None)
        if gateway is None:
            gateway = (await command(owner, "config/auth/create", name="LIMI Zone Gateway",
                                     group_ids=["system-users"], local_only=True))["user"]
            await command(owner, "config/auth_provider/homeassistant/create", user_id=gateway["id"],
                          username="limi-zone-gateway", password=credentials["gateway"])
        if "system-admin" in gateway["group_ids"] or gateway.get("is_owner"):
            raise ValueError("Gateway account must be a non-admin")
        areas = await command(owner, "config/area_registry/list")
        area = next((area for area in areas if area["name"] == "Pilot Room 201"), None)
        if area is None:
            area = await command(owner, "config/area_registry/create", name="Pilot Room 201")
        entries = await command(owner, "config/entity_registry/list")
        for entry in entries:
            entity = entry["entity_id"]
            if entity.split(".", 1)[1].startswith("pilot_201_") and not entity.startswith("input_") and entry["area_id"] != area["area_id"]:
                await command(owner, "config/entity_registry/update", entity_id=entity, area_id=area["area_id"])
        operator_token = await command(owner, "auth/long_lived_access_token", client_name="LIMI fixture control", lifespan=30)
        await owner.close()

        device = await connect(await login("limi-zone-gateway", credentials["gateway"]))
        gateway_token = await command(device, "auth/long_lived_access_token", client_name="LIMI zone gateway", lifespan=30)
        await device.close()
        return {"operator": operator_token, "gateway": gateway_token}


def confirm_tls(credentials):
    # Home Assistant 2026.8+ automatically reverts unconfirmed HTTP settings.
    # Recover a previously reverted fixture only over its own container loopback.
    tls = ssl.create_default_context(cafile="/run/hotel-tls/ca.pem")
    probe = build_opener(ProxyHandler({}), HTTPSHandler(context=tls))
    deadline = time.monotonic() + 120
    staged = False
    while time.monotonic() < deadline:
        try:
            with probe.open("https" + LOOPBACK + "/", timeout=3):
                pass
        except URLError as exc:
            if isinstance(exc.reason, ssl.SSLError):
                if exc.reason.reason != "WRONG_VERSION_NUMBER":
                    raise
                if not staged:
                    try:
                        asyncio.run(main(credentials, secure=False, tls_setup=True))
                    except ValueError as error:
                        if not str(error).endswith(": not_running"):
                            raise
                    else:
                        staged = True
            time.sleep(2)
        else:
            return asyncio.run(main(credentials, tls_setup=True))
    raise ValueError("Home Assistant TLS did not become available")


if __name__ == "__main__":
    try:
        credentials = json.load(sys.stdin)
        if sys.argv[1:] == ["--confirm-tls"] and SECURE:
            confirm_tls(credentials)
        else:
            print(json.dumps(asyncio.run(main(credentials))))
    except Exception as exc:
        # Do not leak URLs, requests, credential payloads or response bodies.
        print(f"HA enrollment failed: {type(exc).__name__} ({getattr(exc, 'status', '')})", file=sys.stderr)
        if isinstance(exc, ValueError):
            print(str(exc), file=sys.stderr)
        sys.exit(1)
