"""Provision the pilot's managed dashboard through Home Assistant's storage API."""

import asyncio
import json
import sys

import aiohttp
import yaml


DASHBOARD = "limi-floorplan"
RESOURCE = "/local/limi-floorplan/floorplan-v1.1.5.js"
BASE = "http://127.0.0.1:8123"


async def finish_onboarding(client, password):
    """Finish the stock UI setup on the network-isolated fixture instance."""
    async with client.get(f"{BASE}/api/onboarding") as response:
        if response.status == 404:
            return
        response.raise_for_status()
        pending = {step["step"] for step in await response.json() if not step["done"]}
    if not pending:
        return
    if "user" in pending:
        raise SystemExit("Commissioning must create its fixture operator first")

    async def post(path, **options):
        async with client.post(BASE + path, **options) as response:
            response.raise_for_status()
            return await response.json()

    client_id = BASE + "/"
    flow = await post("/auth/login_flow", json={
        "client_id": client_id, "handler": ["homeassistant", None], "redirect_uri": client_id,
    })
    result = await post(f"/auth/login_flow/{flow['flow_id']}", json={
        "client_id": client_id, "username": "limi-fixtures", "password": password,
    })
    session = await post("/auth/token", data={
        "grant_type": "authorization_code", "client_id": client_id, "code": result["result"],
    })
    headers = {"Authorization": "Bearer " + session["access_token"]}
    try:
        for step in ("core_config", "analytics", "integration"):
            if step not in pending:
                continue
            payload = {"client_id": client_id, "redirect_uri": client_id} if step == "integration" else {}
            await post(f"/api/onboarding/{step}", headers=headers, json=payload)
    finally:
        async with client.post(f"{BASE}/auth/token", data={
            "action": "revoke", "token": session["refresh_token"],
        }) as response:
            response.raise_for_status()


async def configure(action, card_yaml):
    credentials = json.load(sys.stdin)
    card = yaml.safe_load(card_yaml)
    config = {
        "title": "LIMI Lab Floor Plan",
        "views": [{
            "title": "Floor 02",
            "path": "floor-02",
            "type": "panel",
            "cards": [card],
        }],
    }

    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=15)) as client:
        if action == "install":
            await finish_onboarding(client, credentials["password"])
        async with client.ws_connect(f"{BASE}/api/websocket") as ws:
            await ws.receive_json(timeout=10)
            await ws.send_json({"type": "auth", "access_token": credentials["token"]})
            if (await ws.receive_json(timeout=10))["type"] != "auth_ok":
                raise SystemExit("Commissioning operator authentication failed")

            command_id = 0

            async def command(kind, **fields):
                nonlocal command_id
                command_id += 1
                await ws.send_json({"id": command_id, "type": kind, **fields})
                result = await ws.receive_json(timeout=10)
                if result.get("id") != command_id or not result.get("success"):
                    raise RuntimeError(f"{kind} failed: {result.get('error')}")
                return result.get("result")

            dashboards = await command("lovelace/dashboards/list")
            dashboard = next((item for item in dashboards if item["url_path"] == DASHBOARD), None)
            resources = await command("lovelace/resources/list")

            if action == "install":
                if dashboard is None:
                    dashboard = await command(
                        "lovelace/dashboards/create",
                        url_path=DASHBOARD,
                        title=config["title"],
                        icon="mdi:floor-plan",
                        show_in_sidebar=True,
                        require_admin=True,
                    )
                if not dashboard["require_admin"]:
                    raise SystemExit("The managed floor plan must be an admin-only dashboard")
                if not any(item["url"] == RESOURCE for item in resources):
                    await command("lovelace/resources/create", url=RESOURCE, res_type="module")
                await command("lovelace/config/save", url_path=DASHBOARD, config=config)

            if dashboard is None or not dashboard["require_admin"]:
                raise SystemExit("The admin-only floor plan is missing")
            if await command("lovelace/config", url_path=DASHBOARD) != config:
                raise SystemExit("The managed floor plan differs from the tracked configuration")
            entries = await command("lovelace/resources/list")
            if not any(item["url"] == RESOURCE and item["type"] == "module" for item in entries):
                raise SystemExit("The floor plan module is missing")
            states = {item["entity_id"]: item for item in await command("get_states")}
            for rule in card["config"]["rules"]:
                entity = rule["entity"]
                state = states[entity]
                print(f"{entity} = {state['state']} {state['attributes'].get('unit_of_measurement', '')}".rstrip())


if __name__ == "__main__":
    asyncio.run(configure(sys.argv[1], sys.argv[2]))
