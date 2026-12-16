#!/usr/bin/env python3
"""One-way personal pilot connector. PostgreSQL → private GitHub Issues → Projects."""
import argparse
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import time

ROOT = Path(__file__).resolve().parents[1]
pub = runpy.run_path(str(ROOT / "scripts/publish-property.py"))
prepare = pub["PREPARE"]
gh = pub["gh_json"]
workspace = prepare.read_json(ROOT / "config/london/workspace.json")

# No text, actions, actors, guests, raw event payloads or stay identifiers.
SQL = """
BEGIN READ ONLY;
SET LOCAL statement_timeout = '5s';
SELECT json_build_object('property',(SELECT property_id FROM workflow_property),
 'seq',(SELECT coalesce(max(seq),0) FROM events),
 'rows',coalesce(json_agg(json_build_object(
 'case',c.id,'room',c.room,'state',c.status,'work',w.id,'delivery',w.status,
 'due',w.due,'handoff',h.work_id IS NOT NULL,'desk',r.state='front_desk')
 ORDER BY c.id),'[]'::json))
FROM cases c LEFT JOIN work w ON w.case_id=c.id
LEFT JOIN handoffs h ON h.work_id=w.id LEFT JOIN request_reviews r ON r.case_id=c.id;
COMMIT;
"""
STATES = {"received": "Received", "in_progress": "In progress", "queued": "Queued",
          "claimed": "Claimed", "escalated": "Escalated", "completed": "Completed",
          "cancelled": "Closed"}


def snapshot(key):
    container = f"limi-hotel-{workspace['name']}-{key}-desk-rehearsal-postgres-1"
    raw = subprocess.check_output(["docker", "exec", "-i", container, "psql", "-XqAt",
                                   "-v", "ON_ERROR_STOP=1", "-U", "hotel", "-d", "hotel"],
                                  input=SQL, text=True, timeout=15)
    data = json.loads(raw)
    if data["property"] != key or type(data["seq"]) is not int:
        raise ValueError("Unexpected database identity or event cursor.")
    return data


def cards(key, data):
    config, _, _ = prepare.property_source(key)
    for row in data["rows"]:
        room = row["room"]
        floor = config["rooms"][room]["floor"]
        if not re.fullmatch("[0-9]{3}", room) or not re.fullmatch("[0-9]{2}", floor):
            raise ValueError("Unapproved room or floor format")
        opaque = hashlib.sha256(json.dumps([key, row["case"]]).encode()).hexdigest()[:24]
        for kind, status in (("Request", row["state"]), ("Work order", row["delivery"])):
            if kind == "Work order" and not row["work"]:
                continue
            state = STATES[status]
            if state not in ("Closed", "Completed"):
                if kind == "Work order" and row["handoff"]:
                    state = "Handoff pending"
                elif row["desk"] or row["delivery"] == "escalated":
                    state = "Escalated"
            fields = dict(Kind=kind, Case=opaque, Room=room, Floor=floor, State=state)
            if kind == "Work order" and row["due"] is not None:
                fields["Due"] = datetime.fromtimestamp(row["due"], timezone.utc).date().isoformat()
            yield fields


def private_repo(owner, key, name):
    info = pub["repository"](owner, name)
    found = re.fullmatch(r"LIMI automated handoff; property=([a-z0-9-]+); source=([0-9a-f]{40})",
                         info.get("description") or "")
    if (not found or found[1] != key or not info["private"] or info["archived"]
            or info["full_name"] != f"{owner}/{name}" or not info["permissions"]["admin"]):
        raise ValueError("Unverified target repository")
    return found[2]


def board(owner, key, create):
    config, _, _ = prepare.property_source(key)
    stem = prepare.prefix(key)
    site = "limi-hotel-" + key
    repos = [site, stem + "-template", *(stem + "-" + room for room in config["rooms"])]
    source = private_repo(owner, key, site)
    manifest = {"property": key, "source_commit": source}
    project = prepare.project_contract(config, list(config["rooms"]), repos)
    selected = pub["matching_project"](owner, project["title"], manifest)
    if create:
        central = pub["repository"](owner, prepare.CENTRAL)
        if not central["private"] or not central["permissions"]["admin"]:
            raise ValueError("Deployment repo must be private and self-administered")
        if any(private_repo(owner, key, repo) != source for repo in repos[1:]):
            raise ValueError("Property handoffs disagree")
        pub["ensure_project"](owner, manifest, project, selected)
        selected = pub["matching_project"](owner, project["title"], manifest)
    if not selected:
        raise ValueError("Private board missing. Run --setup-boards first.")
    fields = gh("project", "field-list", str(selected["number"]), "--owner", owner,
                "--limit", "100", "--format", "json")["fields"]
    return selected, {field["name"]: field for field in fields}


def project_card(owner, target, issue, fields, seq):
    project, definitions = target
    item = gh("project", "item-add", str(project["number"]), "--owner", owner,
              "--url", issue["html_url"], "--format", "json")
    for key, value in dict(fields, Event=seq).items():
        spec = definitions[key]
        flag = {"Event": "--number", "Due": "--date"}.get(key, "--text")
        if "options" in spec:
            flag = "--single-select-option-id"
            value = next(opt["id"] for opt in spec["options"] if opt["name"] == value)
        pub["run"](["gh", "project", "item-edit", "--project-id", project["id"],
                    "--id", item["id"], "--field-id", spec["id"], flag, str(value)])


def sync(owner, key, mode, *, rehearsal=None):
    if mode == "setup":
        board(owner, key, True)
        return
    data = snapshot(key) if rehearsal is None else rehearsal
    if data["property"] != key:
        raise ValueError("Cross-property snapshot refused")
    desired = list(cards(key, data))
    print(f"{key} · event {data['seq']} · {len(desired)} eligible cards · {mode}", flush=True)
    if mode == "preview":
        return
    target = board(owner, key, False) if mode == "projects" else None
    parents, existing = {}, {}
    for card in desired:
        repo = prepare.prefix(key) + "-" + card["Room"]
        path = f"repos/{owner}/{repo}/issues"
        if repo not in existing:
            private_repo(owner, key, repo)
            pages = gh("api", "--paginate", "--slurp", path + "?state=all&per_page=100")
            existing[repo] = [i for page in pages for i in page if "pull_request" not in i
                              and i["user"]["login"] == owner]
        ref, kind = card["Case"], card["Kind"]
        marker = f"<!-- limi/{key}/{ref}/{kind} -->"
        matches = [i for i in existing[repo] if (i.get("body") or "").startswith(marker)]
        if len(matches) > 1:
            raise ValueError("Duplicate issue marker. Reconcile before resuming.")
        prefix = "[Synthetic rehearsal] " if rehearsal is not None else ""
        title = f"{prefix}{kind} · {ref} · {card['State']}"
        body = marker + "\n" + "\n".join(f"- {k} · {v}" for k, v in card.items())
        if kind == "Work order":
            body += f"\n- Request #{parents[ref]}"
        state = "closed" if card["State"] in ("Closed", "Completed") else "open"
        # GitHub list responses can lag behind writes. Reuse the exact issue
        # URL on retry, even across process restarts, before considering creation.
        cache = ROOT / ".pilot" / "github-issues" / owner / repo
        cache.mkdir(parents=True, exist_ok=True, mode=0o700)
        pointer = cache / f"{ref}-{kind.replace(' ', '-')}.json"
        if pointer.exists():
            number = int(prepare.read_json(pointer)["number"])
            if matches and matches[0]["number"] != number:
                raise ValueError("Conflicting GitHub issue identity")
            issue = gh("api", path + "/" + str(number))
        elif matches:
            issue = matches[0]
        else:
            issue = gh("api", path, "-f", "title=" + title, "-f", "body=" + body)
        if (issue["user"]["login"] != owner or not (issue["body"] or "").startswith(marker)
                or issue["repository_url"] != f"https://api.github.com/repos/{owner}/{repo}"):
            raise ValueError("Issue identity has changed")
        if not pointer.exists():
            pending = pointer.with_suffix(".part")
            pending.write_text(json.dumps({"number": issue["number"]}))
            os.replace(pending, pointer)
        if (issue["title"], issue["body"], issue["state"]) != (title, body, state):
            issue = gh("api", "-X", "PATCH", path + "/" + str(issue["number"]),
                       "-f", "title=" + title, "-f", "body=" + body, "-f", "state=" + state)
        if kind == "Request":
            parents[ref] = issue["number"]
        if target:
            project_card(owner, target, issue, card, data["seq"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    for flag in ("issues", "projects", "setup-boards"):
        group.add_argument("--" + flag, action="store_true")
    parser.add_argument("--owner")
    parser.add_argument("--watch", type=int, help="Reconcile changed snapshots at this interval in seconds")
    args = parser.parse_args()
    mode = "setup" if args.setup_boards else "projects" if args.projects else "issues" if args.issues else "preview"
    if args.watch is not None and (args.watch < 30 or args.setup_boards):
        parser.error("Use at least 30 seconds between syncs. Setup runs once.")
    if mode != "preview" and (not args.owner or gh("api", "user")["login"] != args.owner):
        parser.error("Explicit signed-in personal owner required for writes")
    if args.watch and mode == "preview":
        parser.error("Use --issues or --projects when watching")
    state = ROOT / ".pilot"
    state.mkdir(exist_ok=True)
    with (state / "github-sync.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        applied = {}
        while True:
            failures = []
            for key in prepare.inventory()[1]:
                try:
                    if args.watch:
                        cursor = snapshot(key)["seq"]
                        if applied.get(key) == cursor:
                            continue
                    if mode != "preview" and gh("api", "user")["login"] != args.owner:
                        raise ValueError("Signed-in owner changed")
                    sync(args.owner, key, mode)
                    if args.watch:
                        applied[key] = cursor
                except (Exception, SystemExit) as exc:
                    failures.append(f"{key} · {type(exc).__name__} · sync incomplete")
            if failures:
                print("\n".join(failures), flush=True)
            if not args.watch:
                return int(bool(failures))
            print("Workspace reconciliation " + ("incomplete" if failures else "current"), flush=True)
            time.sleep(args.watch)


if __name__ == "__main__":
    raise SystemExit(main())
