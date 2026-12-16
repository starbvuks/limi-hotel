#!/usr/bin/env python3
"""Loopback-only alternate launcher for the synthetic staff rehearsal, without Docker."""
import argparse
import hashlib
import json
import os
from pathlib import Path
from urllib.request import ProxyHandler, Request, build_opener
from urllib.error import URLError
import runpy
import secrets
import signal
import socket
import subprocess as sp
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
workspace = runpy.run_path(str(ROOT / "scripts/staff-workspace.py"))
prepare = workspace["prepare"]


def secret(path, size=32):
    if not path.exists():
        with path.open("xb") as stream:
            stream.write(secrets.token_bytes(size))
    return str(path)


def cluster(directory, prefix, processes):
    # Private socket paths must fit the OS's sockaddr_un.
    sock = ROOT / ".pilot" / ("pg-" + hashlib.sha256(str(directory).encode()).hexdigest()[:10])
    sock.mkdir(exist_ok=True, mode=0o700)
    data, pw = directory / "postgres", directory / "password"
    directory.mkdir(exist_ok=True)
    if not data.exists():
        if not pw.exists():
            pw.write_text(secrets.token_hex(32))
        sp.run(["initdb", "-D", data, "-U", "hotel", "--pwfile", pw,
                "--auth-local=scram-sha-256", "--auth-host=reject",
                "--encoding=UTF8", "--locale=C"], check=True, stdout=sp.DEVNULL)
    proc = launch(directory, prefix, ["postgres", "-D", data, "-k", sock,
                  "-c", "listen_addresses=", "-c", "shared_buffers=16MB"], {}, processes)
    for _ in range(100):
        if proc.poll() is not None:
            raise RuntimeError(f"Postgres failed, see {directory}")
        if (sock / ".s.PGSQL.5432").exists() and not sp.call(
                ["pg_isready", "-h", sock, "-U", "hotel", "-d", "postgres"], stdout=sp.DEVNULL):
            return dict(HOTEL_DB_HOST=str(sock), HOTEL_DB_NAME="postgres", HOTEL_DB_PASSWORD_FILE=str(pw))
        time.sleep(.1)
    raise TimeoutError("PostgreSQL did not become ready")


def launch(directory, name, args, env, processes):
    with (directory / (name + ".log")).open("ab") as logfile:
        base = {k: os.environ[k] for k in ("HOME", "PATH", "LANG", "TMPDIR") if k in os.environ}
        p = sp.Popen(args, env={**base, **env}, stdout=logfile, stderr=sp.STDOUT, stdin=sp.DEVNULL)
    processes.append(p)
    return p


def run(args, processes):
    config = json.loads(Path(args.config).read_text())
    config["name"] = "host-" + config["name"]
    state, desks = prepare(config, render=False)
    runtime = Path(args.modules).resolve()
    reviewer_key = Path(os.environ["HOTEL_OPENAI_KEY_FILE"]).resolve()
    if not reviewer_key.is_file() or not (runtime / ".bin/node-red").is_file():
        raise ValueError("Supply the review key and install the dashboard modules")
    origin = f"http://localhost:{config['port']}"
    endpoints = {}
    # Fail before opening any desk if a configured listener is already owned.
    for port in [config["port"]] + [p["api_port"] for p in config["properties"]]:
        with socket.socket() as s:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            s.bind(("127.0.0.1", port))
    workspace["build_dashboard"]()
    state, desks = prepare(config)
    for desk in desks:
        private = Path(desk["PILOT_STATE_DIR"])
        site, api = desk["HOTEL_SECURE_STATION"], desk["PILOT_PORT"]
        sp.run(["bash", "-c", 'source security/pki.sh "$1"; issue request-reviewer peer',
                "_", private], check=True)
        endpoints[site] = dict(port=int(api), ca=str(private / "pki/harness/ca.pem"))
        logs = cluster(private / "audit-data", "audit-pg", processes)
        hotel = cluster(private / "desk-data", "desk-pg", processes)
        with socket.socket() as s:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            s.bind(("127.0.0.1", 0))
            audit = str(s.getsockname()[1])
        base = dict(HOTEL_SECURE="1", HOTEL_NAMED_IDENTITY="1", HOTEL_ORIGIN=origin)
        launch(private, "audit", [sys.executable, "-m", "security.audit"], dict(
            **logs, HOTEL_TLS_DIR=str(private / "pki/audit"), HOTEL_LOCAL_AUDIT_PORT=audit,
            HOTEL_AUDIT_KEY_FILE=secret(private / "audit-key")), processes)
        launch(private, "desk", [sys.executable, "pilot.py"], dict(**base, **hotel,
            HOTEL_WORKSPACE_PROPERTY=site, HOTEL_BROWSER_BOOTSTRAP="1",
            HOTEL_TLS_DIR=str(private / "pki/harness"), PILOT_BIND="127.0.0.1",
            PILOT_LISTEN_PORT=api, PILOT_AUTO_REVIEW="1",
            HOTEL_PSEUDONYM_KEY_FILE=secret(private / "pseudonym-key"),
            HOTEL_AUDIT_URL="https://127.0.0.1:" + audit + "/entries",
            PILOT_PROPERTY_FILE=desk["HOTEL_PROPERTY_MANIFEST"],
            PILOT_REQUEST_ROUTING_FILE=desk["HOTEL_ROUTING_MANIFEST"]), processes)
        launch(private, "reviewer", [sys.executable, "-m", "security.reviewer"], dict(
            HOTEL_TLS_DIR=str(private / "pki/request-reviewer"), HOTEL_LOCAL_HARNESS_PORT=api,
            OPENAI_API_KEY_FILE=str(reviewer_key)), processes)
    user = state / "node-red"
    user.mkdir(exist_ok=True)
    if not (user / "node_modules").exists():
        (user / "node_modules").symlink_to(runtime, target_is_directory=True)
    web = json.dumps(str(ROOT / "dashboard/desk/dist"))
    settings = state / "settings.js"
    settings.write_text("module.exports = {...require(" + json.dumps(str(ROOT / "dashboard/settings.js")) +
                        "), uiHost:'127.0.0.1',uiPort:" + str(config["port"]) +
                        ",httpStatic:[{root:'/desk-assets',path:" + web + "}]" +
                        ",functionGlobalContext:{deskWeb:" + web + ",fs:require('node:fs/promises'),https:require('node:https'),propertyEndpoints:" +
                        json.dumps(endpoints) + "}};\n")
    launch(state, "dashboard", [runtime / ".bin/node-red", "--settings", settings, "--userDir", user,
          state / "flows.json"], {"HOTEL_SECURE_DASHBOARD_PORT": str(config["port"])}, processes)
    print("Starting", origin + "/hotel/guest", "logs in", state, flush=True)
    http = build_opener(ProxyHandler({}))
    for _ in range(60):
        if any(p.poll() is not None for p in processes):
            raise RuntimeError("Startup failed. Check the private logs under .pilot/")
        try:
            for site in endpoints:
                request = Request(origin + "/identity-api/identity/setup", headers={"X-Hotel-Property": site})
                with http.open(request, timeout=3) as res:
                    if type(json.load(res).get("needs_setup")) is not bool:
                        raise RuntimeError("Invalid setup response")
            print("Ready", origin + "/hotel/guest", flush=True)
            break
        except (URLError, TimeoutError):
            time.sleep(.5)
    else:
        raise TimeoutError("Check all desk and dashboard logs under .pilot/")
    while all(p.poll() is None for p in processes):
        time.sleep(1)
    raise RuntimeError("A workspace process exited. Check the private logs under .pilot/")


if __name__ == "__main__":
    os.chdir(ROOT)
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="config/london/workspace.json")
    parser.add_argument("--modules", default=".pilot/host/node_modules")
    children = []
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    try:
        run(parser.parse_args(), children)
    finally:
        for child in reversed(children):
            if child.poll() is None:
                child.terminate()
                child.wait(timeout=15)
