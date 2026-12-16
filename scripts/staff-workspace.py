#!/usr/bin/env python3
"""Compose independent property desks and a loopback-only FlowFuse workspace."""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def read(path):
    return json.loads(Path(path).read_text())


def write(path, data, public=False):
    path.write_text(json.dumps(data, indent=2) + "\n")
    path.chmod(0o644 if public else 0o600)


def prepare(config, *, render=True):
    sites, name = config["properties"], config["name"]
    if not sites or not re.fullmatch("[a-z][a-z0-9-]{0,23}", name):
        raise ValueError("Choose a workspace name and at least one property")
    ports = [config["port"]] + [p["api_port"] for p in sites]
    subnets = [p["subnet"] for p in sites]
    if len(set(ports)) != len(ports) or not all(type(p) is int and 1024 <= p <= 65535 for p in ports):
        raise ValueError("Each listener needs a distinct non-privileged port")
    if len(set(subnets)) != len(subnets) or not all(type(n) is int and 1 <= n <= 254 for n in subnets):
        raise ValueError("Each property needs a distinct subnet octet")
    if len({p["id"] for p in sites}) != len(sites) or len({p["label"] for p in sites}) != len(sites):
        raise ValueError("Property identifiers and visible labels must be unique")
    directory, networks, mounts, deployments = [], {}, [], []
    project = f"limi-hotel-{name}-workspace-rehearsal"
    state = ROOT / ".pilot" / project
    state.mkdir(parents=True, exist_ok=True)
    for site in sites:
        key, label = site["id"], site["label"]
        if not re.fullmatch("[a-z][a-z0-9-]{0,39}", key) or not re.fullmatch(r"[\w .&’'-]{1,64}", label) or not label.strip():
            raise ValueError("Invalid property identity")
        directory.append(dict(id=key, label=label))
        desk = f"limi-hotel-{name}-{key}-desk-rehearsal"
        private = ROOT / ".pilot" / desk
        private.mkdir(parents=True, exist_ok=True)
        catalog = config["catalogs"][site["catalog"]]
        prop = read(site.get("property_manifest", "config/property.json"))
        routing = read(site.get("routing_manifest", "config/request-routing.json"))
        prop["property"] = key
        prop["staff"].update(catalog["profiles"])
        routing["services"].update(catalog["services"])
        if render:
            write(private / "property.json", prop)
            write(private / "routing.json", routing)
        networks[key] = {"external": True, "name": desk + "_ingress"}
        mounts.append(f"{state}/{key}.pem:/run/properties/{key}.pem:ro")
        deployments.append(dict(HOTEL_SECURE_STATION=key, HOTEL_DESK_PROJECT=desk,
            HOTEL_DESK_INGRESS_ALIAS="desk-ingress-" + key, HOTEL_NAMED_IDENTITY="1",
            HOTEL_BROWSER_BOOTSTRAP="1", PILOT_STATE_DIR=str(private),
            HOTEL_SECURE_DASHBOARD_PORT=str(config["port"]), PILOT_PORT=str(site["api_port"]),
            HOTEL_WORKSPACE_SUBNET=str(site["subnet"]), HOTEL_PROPERTY_MANIFEST=str(private / "property.json"),
            HOTEL_ROUTING_MANIFEST=str(private / "routing.json")))
    if not render:
        return state, deployments
    flow = subprocess.check_output(["jq", "--argjson", "directory", json.dumps(directory),
        "--rawfile", "identity_ui", "dashboard/identity.vue", "--rawfile", "identity_proxy", "dashboard/identity-proxy.js",
        "--rawfile", "relay", "dashboard/workspace-relay.js", "-f", "dashboard/identity.jq", "dashboard/flows.json"])
    write(state / "flows.json", json.loads(flow), public=True)
    workspace = dict(image=f"{project}:local", build=str(ROOT / "dashboard"),
        user="1000:1000", mem_limit="384m", networks=list(networks), ports=[f"127.0.0.1:{config['port']}:1880"],
        command=["--settings", "/run/settings.js", "/opt/hotel-dashboard/flows.json"],
        environment={"HOTEL_SECURE_DASHBOARD_PORT": str(config["port"]),
                     "HOTEL_DASHBOARD_REVISION": hashlib.sha256(flow).hexdigest()},
        volumes=mounts + [f"{state}/flows.json:/opt/hotel-dashboard/flows.json:ro",
                          f"{ROOT}/dashboard/kitchen-settings.js:/run/settings.js:ro"],
        tmpfs=["/data:uid=1000,gid=1000,mode=0700", "/tmp"], cap_drop=["ALL"],
        security_opt=["no-new-privileges:true"], restart="unless-stopped",
        labels={"limi.owner": f"limi-hotel/{name}-workspace"})
    write(state / "compose.json", dict(name=project, services=dict(workspace=workspace), networks=networks))
    return state, deployments


def check_capacity(count):
    # Read the Linux engine's headroom. Host RAM is misleading on Docker Desktop.
    config = subprocess.check_output(["docker", "compose", "-f", "compose.yaml",
                                      "config", "--format", "json", "postgres"], timeout=30)
    image = json.loads(config)["services"]["postgres"]["image"]
    info = subprocess.check_output([
        "docker", "run", "--rm", "--network=none", "--read-only", "--cap-drop=ALL",
        "--label", "limi.owner=limi-hotel/workspace-preflight", "--entrypoint", "cat",
        image, "/proc/meminfo"], text=True, timeout=120)
    available = int(re.search(r"^MemAvailable:\s+(\d+)", info, re.M)[1]) // 1024
    # Rehearsal admission budget, including build and dashboard headroom.
    required = 768 + count * 256
    print(f"Docker VM has {available} MiB available. Startup needs {required} MiB.", flush=True)
    if available < required:
        raise SystemExit("Low Docker memory. Check docker compose ls and docker stats --no-stream. "
                         "Stop unused rehearsals or increase VM memory before starting this workspace.")


def require_services(project, services):
    rows = subprocess.check_output([
        "docker", "ps", "--filter", f"label=com.docker.compose.project={project}",
        "--filter", "status=running", "--format", '{{.Label "com.docker.compose.service"}}'],
        text=True, timeout=20)
    missing = Counter(services) - Counter(rows.splitlines())
    if missing:
        raise SystemExit(f"{project} missing running containers: {dict(missing)}")
    print(f"{project}: {len(services)} expected containers running")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["prepare", "up", "check", "stop"])
    parser.add_argument("--config", default="config/london/workspace.json")
    args = parser.parse_args()
    os.chdir(ROOT)
    os.umask(0o077)
    os.environ.setdefault("COMPOSE_PARALLEL_LIMIT", "2")
    config = read(args.config)
    state, desks = prepare(config, render=args.action in {"up", "prepare"})
    compose = ["docker", "compose", "-f", str(state / "compose.json")]
    subprocess.run(compose + ["config", "--quiet"], check=True)
    if args.action == "prepare":
        print(state)
        return
    if args.action == "up":
        check_capacity(len(desks))
        # Build both images before starting any DB. All desks run the same code.
        subprocess.run(compose + ["build", "workspace"], check=True)
        image = state.name + "-security:local"
        subprocess.run(["docker", "build", "--target", "security", "-t", image, "."], check=True)
        for desk in desks:
            desk["HOTEL_WORKSPACE_IMAGE"] = image
    if args.action == "stop":
        subprocess.run(compose + ["stop"], check=True)
    for desk in desks:
        subprocess.run(["bash", "scripts/secure-desk.sh", args.action], env={**os.environ, **desk}, check=True)
        if args.action == "up":
            cert = state / (desk["HOTEL_SECURE_STATION"] + ".pem")
            cert.write_bytes((Path(desk["PILOT_STATE_DIR"]) / "pki/ingress/ca.pem").read_bytes())
            cert.chmod(0o644)
    if args.action == "up":
        subprocess.run(compose + ["up", "--no-build", "--wait", "--wait-timeout", "90", "-d"], check=True)
    if args.action != "stop":
        require_services(state.name, ["workspace"])
        replicas = int(os.environ.get("HOTEL_REVIEWER_REPLICAS") or 1)
        for desk in desks:
            require_services(desk["HOTEL_DESK_PROJECT"],
                             ["postgres", "audit-db", "audit", "harness", "ingress"] +
                             ["request-reviewer"] * replicas)
        origin = f"http://localhost:{config['port']}"
        for desk in desks:
            raw = subprocess.check_output(["curl", "--noproxy", "*", "-fsS", "--max-time", "8",
                "-H", "X-Hotel-Property: " + desk["HOTEL_SECURE_STATION"], origin + "/identity-api/identity/setup"])
            if type(json.loads(raw)["needs_setup"]) is not bool:
                raise RuntimeError("Invalid property setup response")
        print(origin + "/hotel/guest")


if __name__ == "__main__":
    main()
