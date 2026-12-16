#!/usr/bin/env python3
"""Optionally publish a verified property handoff through a scoped GitHub App."""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("prepare_property", ROOT / "scripts/prepare-property.py")
PREPARE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(PREPARE)
OWNER_RE = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?")
AUTHORIZATION = "CREATE_PRIVATE_PROPERTY_RESOURCES"


def run(command, *, check=True, env=None):
    result = subprocess.run(command, text=True, capture_output=True, env=env)
    if check and result.returncode:
        detail = result.stderr.strip() or result.stdout.strip()
        raise SystemExit(f"Command failed: {' '.join(command[:3])}\n{detail}")
    return result


def gh_json(*args):
    result = run(["gh", *args])
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError as error:
        raise SystemExit(f"GitHub returned invalid JSON for {args[0]} {args[1]}.") from error


def repository(owner, name, missing_ok=False):
    result = run(["gh", "api", f"repos/{owner}/{name}"], check=False)
    if result.returncode:
        if missing_ok and ("HTTP 404" in result.stderr or "Not Found" in result.stderr):
            return None
        raise SystemExit(f"Could not inspect {owner}/{name}: {result.stderr.strip()}")
    return json.loads(result.stdout)


def has_main_branch(owner, name):
    result = run(["gh", "api", f"repos/{owner}/{name}/git/ref/heads/main"], check=False)
    if result.returncode == 0:
        return True
    if "HTTP 404" in result.stderr or "HTTP 409" in result.stderr:
        return False
    raise SystemExit(f"Could not verify the main branch for {owner}/{name}: {result.stderr.strip()}")


def marker(manifest):
    return f"LIMI automated handoff; property={manifest['property']}; source={manifest['source_commit']}"


def compare_repository(source, clone):
    expected = PREPARE.source_files(source)
    actual = {
        path.relative_to(clone): path
        for path in clone.rglob("*")
        if ".git" not in path.relative_to(clone).parts and path.is_file()
    }
    if set(actual) != set(expected):
        raise SystemExit(f"Existing repository content differs from {source.name}.")
    for relative, source_path in expected.items():
        target = actual[relative]
        if target.is_symlink() or target.read_bytes() != source_path.read_bytes():
            raise SystemExit(f"Existing repository content differs at {relative}.")


def preflight_repositories(owner, manifest, handoff):
    expected_names = {entry["name"] for entry in manifest["repositories"]}
    central = repository(owner, PREPARE.CENTRAL, missing_ok=True)
    if central is None or not central.get("private") or central.get("archived"):
        raise SystemExit("The approved owner must already have a private, active deployment repository.")
    states = {}
    with tempfile.TemporaryDirectory(prefix="limi-property-preflight-") as temporary:
        for entry in manifest["repositories"]:
            name = entry["name"]
            current = repository(owner, name, missing_ok=True)
            if current is None:
                states[name] = {"state": "absent"}
                continue
            if not current.get("private") or current.get("archived"):
                raise SystemExit(f"Existing repository must be private and active: {owner}/{name}")
            if current.get("description") != marker(manifest):
                raise SystemExit(f"Existing repository lacks this handoff's ownership marker: {owner}/{name}")
            if current.get("default_branch") != "main":
                raise SystemExit(f"Existing repository must use main: {owner}/{name}")
            empty = not has_main_branch(owner, name)
            if not empty:
                clone = Path(temporary) / name
                run(["gh", "repo", "clone", f"{owner}/{name}", str(clone), "--", "--depth=1", "--branch=main"])
                compare_repository(handoff / entry["path"], clone)
            states[name] = {
                "state": "empty" if empty else "matching",
                "is_template": current.get("is_template", False),
            }
    if set(states) != expected_names:
        raise SystemExit("Repository preflight did not cover the complete handoff.")
    return states


def matching_project(owner, title, manifest):
    listing = gh_json("project", "list", "--owner", owner, "--limit", "1000", "--format", "json")
    matches = [project for project in listing.get("projects", []) if project.get("title") == title]
    if len(matches) > 1:
        raise SystemExit(f"Multiple Projects boards have the reserved title {title!r}.")
    if not matches:
        return None
    project = matches[0]
    if project.get("public") is not False or project.get("shortDescription") != marker(manifest):
        raise SystemExit("An existing Projects board has the reserved title but not this handoff's private marker.")
    if project.get("closed"):
        raise SystemExit("The matching Projects board is closed; reopen it through an approved manual change.")
    return project


def initialize_and_push(owner, entry, handoff, manifest, temporary):
    source = handoff / entry["path"]
    work = Path(temporary) / entry["name"]
    shutil.copytree(source, work)
    run(["git", "-C", str(work), "init", "-b", "main"])
    run(["git", "-C", str(work), "add", "--all"])
    commit_date = run(["git", "-C", str(ROOT), "show", "-s", "--format=%cI", manifest["source_commit"]]).stdout.strip()
    commit_env = os.environ.copy()
    commit_env.update({"GIT_AUTHOR_DATE": commit_date, "GIT_COMMITTER_DATE": commit_date})
    run([
        "git", "-C", str(work),
        "-c", "user.name=LIMI Property Provisioner",
        "-c", "user.email=limi-property-provisioner@users.noreply.github.com",
        "commit", "-m", f"Initialize {manifest['property']} room configuration",
    ], env=commit_env)
    run([
        "git", "-C", str(work),
        "-c", "credential.helper=",
        "-c", "credential.helper=!gh auth git-credential",
        "push", "--set-upstream", f"https://github.com/{owner}/{entry['name']}.git", "main",
    ])


def publish_repositories(owner, manifest, handoff, states):
    ownership_marker = marker(manifest)
    with tempfile.TemporaryDirectory(prefix="limi-property-publish-") as temporary:
        for entry in manifest["repositories"]:
            name = entry["name"]
            state = states[name]["state"]
            if state == "absent":
                run([
                    "gh", "repo", "create", f"{owner}/{name}", "--private", "--disable-wiki",
                    "--description", ownership_marker,
                ])
            if state in {"absent", "empty"}:
                initialize_and_push(owner, entry, handoff, manifest, temporary)
            else:
                print(f"Already matches handoff: {owner}/{name}")
            if entry["kind"] == "template" and not states[name].get("is_template"):
                run(["gh", "api", "--method", "PATCH", f"repos/{owner}/{name}", "-F", "is_template=true"])
            current = repository(owner, name)
            if not current.get("private") or current.get("description") != ownership_marker:
                raise SystemExit(f"Post-publish verification failed for {owner}/{name}")
            if not has_main_branch(owner, name):
                raise SystemExit(f"Repository is still empty after publishing: {owner}/{name}")
            if entry["kind"] == "template" and not current.get("is_template"):
                raise SystemExit("Template repository verification failed.")
            print(f"Verified private repository: {current['html_url']}")


def ensure_fields(owner, number, project):
    project_id = gh_json("project", "view", str(number), "--owner", owner, "--format", "json")["id"]
    query = """query($id:ID!){node(id:$id){... on ProjectV2{fields(first:100){nodes{
      ... on ProjectV2FieldCommon {name dataType}
      ... on ProjectV2SingleSelectField {options {name}}
    }}}}}"""
    existing_list = gh_json("api", "graphql", "-f", f"query={query}", "-f",
                            f"id={project_id}")["data"]["node"]["fields"]["nodes"]
    existing = {field["name"]: field for field in existing_list}
    for name, definition in project["fields"].items():
        data_type = definition["type"]
        options = definition.get("options", [])
        if name in existing:
            field = existing[name]
            if field.get("dataType") != data_type:
                raise SystemExit(f"Projects field {name!r} has the wrong type.")
            existing_options = [option["name"] for option in field.get("options", [])]
            if data_type == "SINGLE_SELECT" and existing_options != options:
                raise SystemExit(f"Projects field {name!r} has different options.")
            continue
        command = [
            "gh", "project", "field-create", str(number), "--owner", owner,
            "--name", name, "--data-type", data_type, "--format", "json",
        ]
        if data_type == "SINGLE_SELECT":
            if not options or any("," in option for option in options):
                raise SystemExit(f"Projects field {name!r} has invalid options.")
            command.extend(["--single-select-options", ",".join(options)])
        gh_json(*command[1:])


def ensure_project(owner, manifest, project, existing):
    title = project["title"]
    ownership_marker = marker(manifest)
    if existing is None:
        created = gh_json("project", "create", "--owner", owner, "--title", title, "--format", "json")
        number = created["number"]
        gh_json(
            "project", "edit", str(number), "--owner", owner,
            "--visibility", "PRIVATE", "--description", ownership_marker, "--format", "json",
        )
    else:
        number = existing["number"]
    current = gh_json("project", "view", str(number), "--owner", owner, "--format", "json")
    if current.get("public") is not False or current.get("shortDescription") != ownership_marker:
        raise SystemExit("Refusing to populate a Projects board until its private marker is verified.")
    ensure_fields(owner, number, project)
    for name in project["repositories"]:
        result = run([
            "gh", "project", "link", str(number), "--owner", owner, "--repo", f"{owner}/{name}",
        ], check=False)
        if result.returncode and "already linked" not in result.stderr.lower():
            raise SystemExit(f"Could not link {owner}/{name} to project {number}: {result.stderr.strip()}")
    print(f"Verified private Projects board: {current.get('url', f'number {number}')}")
    print("Saved views remain a manual step; use the filters in project.json.")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--handoff", type=Path, required=True)
    parser.add_argument("--owner", required=True)
    parser.add_argument("--confirm-property", required=True)
    parser.add_argument("--expected-source", required=True)
    parser.add_argument("--check", action="store_true", help="Validate and show the plan without credentials or network calls.")
    parser.add_argument("--personal", action="store_true",
                        help="Use the self-owned personal account in the local GitHub CLI only.")
    parser.add_argument("--repos-only", action="store_true",
                        help="Bootstrap private repos separately from Projects authorization.")
    args = parser.parse_args()
    if args.repos_only and not args.personal:
        parser.error("--repos-only requires --personal")
    if not OWNER_RE.fullmatch(args.owner):
        raise SystemExit("GitHub owner is invalid.")
    manifest = PREPARE.validate_handoff(args.handoff)
    project = PREPARE.read_json(args.handoff / manifest["project"])
    if args.confirm_property != manifest["property"]:
        raise SystemExit("Property confirmation does not exactly match the handoff.")
    if args.expected_source != manifest["source_commit"]:
        raise SystemExit("Expected source does not match the handoff.")
    if project.get("visibility") != "private":
        raise SystemExit("Refusing a non-private Projects contract.")
    print(f"Publishing plan: {args.owner}; {manifest['property']}; {len(manifest['repositories'])} private repositories.")
    print(f"Projects board: {project['title']}")
    if args.check:
        print("Offline check only; no credentials used and no remote calls made.")
        return
    if args.personal:
        if os.environ.get("CI") or os.environ.get("GITHUB_ACTIONS"):
            raise SystemExit("Personal provisioning is local only.")
        identity = gh_json("api", "user")
        if identity["type"] != "User" or identity["login"].casefold() != args.owner.casefold():
            raise SystemExit("Only the signed-in personal owner may provision this workspace.")
        if manifest["property"] not in PREPARE.inventory()[1]:
            raise SystemExit("Personal publishing requires a workspace property.")
    else:
        if args.repos_only or os.environ.get("HOTEL_PUBLISH_AUTHORIZATION") != AUTHORIZATION:
            raise SystemExit(f"Protected environment must set HOTEL_PUBLISH_AUTHORIZATION={AUTHORIZATION}.")
        if not os.environ.get("GH_TOKEN"):
            raise SystemExit("GH_TOKEN must be a short-lived token from the preconfigured scoped GitHub App.")
        organization = gh_json("api", f"orgs/{args.owner}")
        if organization.get("login", "").casefold() != args.owner.casefold():
            raise SystemExit("The configured owner is not the resolved GitHub organization.")
    current_source = run(["git", "-C", str(ROOT), "rev-parse", "HEAD"]).stdout.strip()
    if current_source != manifest["source_commit"]:
        raise SystemExit("Checked-out source does not match the handoff.")
    # Rebuild from the checked-out source before any writes. Checksums alone
    # cannot authenticate files supplied by the caller.
    if run(["git", "-C", str(ROOT), "status", "--porcelain", "--untracked-files=all",
            "--", "scripts", "room-template", "property-template", "rooms", "config", "wiki"]).stdout.strip():
        raise SystemExit("Provisioning inputs must match the checked-out commit.")
    with tempfile.TemporaryDirectory(prefix="limi-rebuild-") as temp:
        rebuilt = Path(temp)
        PREPARE.prepare(manifest["property"], ",".join(manifest["rooms"]), rebuilt)
        compare_repository(rebuilt, args.handoff)
    if args.personal:
        private_source = repository(args.owner, PREPARE.CENTRAL)
        if not private_source.get("private") or not private_source.get("permissions", {}).get("admin"):
            raise SystemExit("Expected a private deployment repository under your administration.")
        upstream = gh_json("api", f"repos/{args.owner}/{PREPARE.CENTRAL}/git/ref/heads/main")
        if upstream["object"]["sha"] != current_source:
            raise SystemExit("The personal deployment repository must hold this commit on main.")
    states = preflight_repositories(args.owner, manifest, args.handoff)
    if args.repos_only:
        publish_repositories(args.owner, manifest, args.handoff, states)
        print("Repository-only bootstrap complete. Projects remains separate.")
        return
    existing_project = matching_project(args.owner, project["title"], manifest)
    publish_repositories(args.owner, manifest, args.handoff, states)
    ensure_project(args.owner, manifest, project, existing_project)


if __name__ == "__main__":
    main()
