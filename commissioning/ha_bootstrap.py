"""Enroll only the isolated commissioning HA instance through its local APIs."""
import asyncio
import json
import os
import ssl
import sys

SECURE = os.getenv("HOTEL_SECURE") == "1"
BASE = ("https" if SECURE else "http") + "://127.0.0.1:8123"
CLIENT = BASE + "/"

async def main(credentials):
    from aiohttp import ClientSession, ClientTimeout, TCPConnector

    tls = ssl.create_default_context(cafile="/run/hotel-tls/ca.pem") if SECURE else True
    async with ClientSession(connector=TCPConnector(ssl=tls), timeout=ClientTimeout(total=20)) as session:
        async def post(path, *, form=None, payload=None):
            async with session.post(BASE + path, data=form, json=payload) as response:
                response.raise_for_status()
                return await response.json()

        async def exchange(code):
            data = await post("/auth/token", form={
                "grant_type": "authorization_code", "code": code, "client_id": CLIENT,
            })
            return data["access_token"]

        async def login(username, password):
            flow = await post("/auth/login_flow", payload={
                "client_id": CLIENT, "handler": ["homeassistant", None], "redirect_uri": CLIENT,
            })
            result = await post("/auth/login_flow/" + flow["flow_id"], payload={
                "client_id": CLIENT, "username": username, "password": password,
            })
            return await exchange(result["result"])

        async def connect(token):
            ws = await session.ws_connect(BASE + "/api/websocket")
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

        async with session.get(BASE + "/api/onboarding") as response:
            steps = await response.json() if response.status == 200 else []
        first_user = any(step["step"] == "user" and not step["done"] for step in steps)
        if first_user:
            result = await post("/api/onboarding/users", payload={
                "name": "LIMI Fixture Operator", "username": "limi-fixtures",
                "password": credentials["operator"], "client_id": CLIENT, "language": "en",
            })
            owner_access = await exchange(result["auth_code"])
        else:
            owner_access = await login("limi-fixtures", credentials["operator"])

        owner = await connect(owner_access)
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

if __name__ == "__main__":
    try:
        print(json.dumps(asyncio.run(main(json.load(sys.stdin)))))
    except Exception as exc:
        # Do not leak URLs, requests, credential payloads or response bodies.
        print(f"HA enrollment failed: {type(exc).__name__} ({getattr(exc, 'status', '')})", file=sys.stderr)
        if isinstance(exc, ValueError):
            print(str(exc), file=sys.stderr)
        sys.exit(1)
