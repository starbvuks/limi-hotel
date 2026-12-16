#!/usr/bin/env python3
"""Build a reproducible, guest-data-free property repository handoff."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "room-template"))
from validate_room import validate as validate_room_manifest

CENTRAL = "limi-hotel-pilot"
ROOM_PREFIX = "limi-hotel-room"
COMMIT_RE = re.compile(r"[0-9a-f]{40}")


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def source_files(path):
    files = {}
    for candidate in path.rglob("*"):
        relative = candidate.relative_to(path)
        if "__pycache__" in relative.parts:
            continue
        if candidate.is_symlink():
            raise SystemExit(f"Refusing symbolic link in handoff source: {candidate}")
        if candidate.is_file():
            files[relative] = candidate
    return files


def copy_files(files, destination):
    for relative, source in files.items():
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)


def selected_rooms(property_config, value):
    available = property_config["rooms"]
    rooms = list(available) if not value.strip() else [part.strip() for part in value.split(",")]
    if not rooms or any(not room for room in rooms):
        raise SystemExit("Select at least one room.")
    if len(set(rooms)) != len(rooms):
        raise SystemExit("Room selections must be unique.")
    unknown = [room for room in rooms if room not in available]
    if unknown:
        raise SystemExit(f"Unknown rooms in checked-in property manifest: {', '.join(unknown)}")
    return rooms


def inventory():
    base = read_json(ROOT / "config/property.json")["property"]
    ids = [row["id"] for row in read_json(ROOT / "config/london/workspace.json")["properties"]]
    if (not ids or len(set([base, *ids])) != len(ids) + 1 or
            not all(re.fullmatch(r"[a-z][a-z0-9-]{0,47}", key) for key in [base, *ids])):
        raise SystemExit("Invalid or duplicate property identifier.")
    return base, ids


def property_source(key):
    """Resolve the same config as the desk. Only checked-in, scoped inputs are eligible."""
    base, sites = inventory()
    prefix(key)
    if key == base:
        return read_json(ROOT / "config/property.json"), ROOT / "wiki/hotel.md", True
    site = next(s for s in read_json(ROOT / "config/london/workspace.json")["properties"]
                if s["id"] == key)
    manifest = site.get("property_manifest", "config/property.json")
    page = site.get("hotel_wiki", "wiki/hotel.md")
    shared = manifest == "config/property.json"
    if not shared and "hotel_wiki" not in site:
        raise SystemExit("Custom property manifests require a scoped hotel_wiki page.")
    for name, folder, ext in ((manifest, "config", ".json"), (page, "wiki", ".md")):
        path = ROOT / name
        if (not path.resolve().is_relative_to(ROOT / folder) or path.suffix != ext or
                path.is_symlink() or not path.is_file() or path.resolve() != path):
            raise SystemExit("Invalid property source path.")
    config = read_json(ROOT / manifest)
    if not shared and config["property"] != key:
        raise SystemExit("Property manifest identity mismatch.")
    config["property"] = key
    return config, ROOT / page, shared


def prefix(key):
    base, sites = inventory()
    if key == base:
        return ROOM_PREFIX
    if key not in sites:
        raise SystemExit("Property is not in the workspace manifest.")
    return f"limi-hotel-{key}-room"


def project_contract(property_config, rooms, repository_names):
    project = read_json(ROOT / "config/project.json")
    if project.get("visibility") != "private":
        raise SystemExit("The Projects contract must be private.")
    selected_floors = {property_config["rooms"][room]["floor"] for room in rooms}
    views = [{"name": f"Room {room}", "filter": f"room:{room}"} for room in rooms]
    views.extend({"name": f"Floor {floor}", "filter": f"floor:{floor}"} for floor in sorted(selected_floors))
    for view in project["views"]:
        room_match = re.fullmatch(r"room:([0-9]{3})", view["filter"])
        floor_match = re.fullmatch(r"floor:([0-9]{2})", view["filter"])
        if room_match:
            continue
        if floor_match:
            continue
        views.append(view)
    project["title"] = f"{project['title']} · {property_config['property']}"
    project["repositories"] = [CENTRAL, *repository_names]
    project["views"] = views
    return project


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


def file_digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def validate_handoff(handoff):
    manifest = read_json(handoff / "handoff.json")
    if manifest.get("schema_version") != 1:
        raise SystemExit("Unsupported handoff schema.")
    if not COMMIT_RE.fullmatch(manifest.get("source_commit", "")):
        raise SystemExit("Handoff source commit is invalid.")
    if manifest.get("visibility") != "private" or manifest.get("default_branch") != "main":
        raise SystemExit("Handoff must require private repositories and a main branch.")
    if manifest.get("project") != "project.json" or manifest.get("guest_data") != "excluded":
        raise SystemExit("Handoff project path or guest-data policy is invalid.")

    if any(path.is_symlink() for path in handoff.rglob("*")):
        raise SystemExit("Handoff contains a symbolic link.")
    key = manifest["property"]
    stem = prefix(key)
    config, _, _ = property_source(key)
    room_ids = selected_rooms(config, ",".join(manifest["rooms"]))
    expected = [(f"{stem}-template", "template", None)]
    expected += [(f"{stem}-{room}", "room", room) for room in room_ids]
    if key != inventory()[0]:
        expected.insert(0, (f"limi-hotel-{key}", "property", None))
    if [(repo["name"], repo["kind"], repo["room"]) for repo in manifest["repositories"]] != expected:
        raise SystemExit("Incorrect repository inventory or room mapping.")
    if read_json(handoff / "project.json") != project_contract(config, room_ids, [r[0] for r in expected]):
        raise SystemExit("Project contract does not match the selected property.")
    expected_paths = {"handoff.json", "project.json"}
    for repository in manifest["repositories"]:
        name = repository["name"]
        if repository["path"] != f"repositories/{name}":
            raise SystemExit("Repository path escapes the handoff.")
        repository_root = handoff / repository["path"]
        for relative, expected_digest in repository["files"].items():
            relative_path = Path(relative)
            if relative_path.is_absolute() or ".." in relative_path.parts or relative_path.as_posix() != relative:
                raise SystemExit("Handoff contains an unsafe file path.")
            path = repository_root / relative_path
            if not path.is_file() or path.is_symlink():
                raise SystemExit(f"Missing or unsafe handoff file: {path}")
            if file_digest(path) != expected_digest:
                raise SystemExit(f"Handoff digest mismatch: {path}")
            expected_paths.add((Path(repository["path"]) / relative).as_posix())
        if repository["kind"] == "room":
            room = read_json(repository_root / "room.json")
            validate_room_manifest(room)
            if room["room"] != repository["room"] or room["property"] != manifest["property"]:
                raise SystemExit(f"Room identity mismatch in {repository['name']}")

    checksum_path = handoff / "SHA256SUMS"
    checksums = {}
    for line in checksum_path.read_text(encoding="utf-8").splitlines():
        digest, relative = line.split("  ", 1)
        checksum_path_part = Path(relative)
        if checksum_path_part.is_absolute() or ".." in checksum_path_part.parts or checksum_path_part.as_posix() != relative:
            raise SystemExit("SHA256SUMS contains an unsafe file path.")
        checksums[relative] = digest
    if set(checksums) != expected_paths:
        raise SystemExit("SHA256SUMS does not exactly cover the handoff files.")
    actual_paths = {
        path.relative_to(handoff).as_posix()
        for path in handoff.rglob("*")
        if path.is_file() and path.name != "SHA256SUMS"
    }
    if actual_paths != expected_paths:
        raise SystemExit("Handoff contains unaccounted files.")
    for relative, digest in checksums.items():
        path = handoff / relative
        if path.is_symlink() or file_digest(path) != digest:
            raise SystemExit(f"Handoff checksum mismatch: {relative}")
    return manifest


def prepare(property_id, rooms_value, output):
    property_config, hotel_wiki, shared = property_source(property_id)
    stem = prefix(property_id)
    base_id = inventory()[0]
    rooms = selected_rooms(property_config, rooms_value)
    source_commit = subprocess.check_output(
        ["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True
    ).strip()
    if not COMMIT_RE.fullmatch(source_commit):
        raise SystemExit("Could not resolve a full source commit.")
    if output.exists() and any(output.iterdir()):
        raise SystemExit(f"Refusing to overwrite non-empty output directory: {output}")

    template = ROOT / "room-template"
    template_files = source_files(template)
    repositories = []
    repository_names = []
    planned = []
    for room in rooms:
        expected = {
            "room": room,
            "property": property_id,
            "floor": property_config["rooms"][room]["floor"],
            **property_config["rooms"][room],
            "deployment": {
                "room_runtime_per_room": True,
                "placement": f"floor-{property_config['rooms'][room]['floor']}",
            },
        }
        validate_room_manifest(expected)
        source_room = ROOT / "rooms" / room / "room.json"
        if shared and read_json(source_room) != {**expected, "property": base_id}:
            raise SystemExit(f"Room {room}: generated manifest drift; run render-rooms.py --check.")
        planned.append((f"{stem}-{room}", "room", template_files, expected, room))

    planned.insert(0, (f"{stem}-template", "template", template_files, None, None))
    if property_id != base_id:
        planned.insert(0, (f"limi-hotel-{property_id}", "property", {
            **source_files(ROOT / "property-template"),
            Path("wiki/hotel.md"): hotel_wiki,
            Path(".github/ISSUE_TEMPLATE/operations.yml"): template / ".github/ISSUE_TEMPLATE/operations.yml",
        }, None, None))
    for name, kind, files, room_manifest, room in planned:
        repository_names.append(name)
        relative_root = Path("repositories") / name
        repository_root = output / relative_root
        copy_files(files, repository_root)
        if kind == "property":
            write_json(repository_root / "property.json", {
                "property": property_id, "source": source_commit,
                "rooms": {room_id: {"repository": f"{stem}-{room_id}",
                                    "floor": property_config["rooms"][room_id]["floor"]} for room_id in rooms},
            })
            write_json(repository_root / "project.json", project_contract(
                property_config, rooms, [item[0] for item in planned]))
        if room_manifest is not None:
            copy_files({Path("wiki/room.md"): ROOT / "wiki/room.md"}, repository_root)
            write_json(repository_root / "room.json", room_manifest)
        repository_files = source_files(repository_root)
        repositories.append({
            "name": name,
            "path": relative_root.as_posix(),
            "kind": kind,
            "room": room,
            "files": {
                relative.as_posix(): file_digest(path)
                for relative, path in sorted(repository_files.items())
            },
        })

    output.mkdir(parents=True, exist_ok=True)
    write_json(output / "project.json", project_contract(property_config, rooms, repository_names))
    manifest = {
        "schema_version": 1,
        "property": property_id,
        "source_commit": source_commit,
        "default_branch": "main",
        "visibility": "private",
        "guest_data": "excluded",
        "rooms": rooms,
        "repositories": repositories,
        "project": "project.json",
    }
    write_json(output / "handoff.json", manifest)
    checksum_paths = sorted(
        path for path in output.rglob("*") if path.is_file() and path.name != "SHA256SUMS"
    )
    (output / "SHA256SUMS").write_text(
        "".join(f"{file_digest(path)}  {path.relative_to(output).as_posix()}\n" for path in checksum_paths),
        encoding="utf-8",
    )
    validate_handoff(output)
    print(f"Validated {property_id}: {len(rooms)} rooms, {len(repositories)} repositories.")
    print(f"Source: {source_commit}")
    print(f"Handoff: {output}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--property-id")
    parser.add_argument("--workspace", action="store_true")
    parser.add_argument("--rooms", default="")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--verify", type=Path)
    args = parser.parse_args()
    if args.verify is not None:
        if args.output is not None or args.rooms:
            raise SystemExit("--verify cannot be combined with --output or --rooms.")
        manifest = validate_handoff(args.verify)
        print(f"Handoff verified: {manifest['property']} at {manifest['source_commit']}")
        return
    if args.output is None:
        parser.error("--output is required unless --verify is used")
    if args.workspace:
        if args.property_id or args.rooms:
            parser.error("--workspace builds all configured rooms and properties")
        for key in inventory()[1]:
            prepare(key, "", args.output / key)
        return
    if args.property_id is None:
        parser.error("--property-id is required unless --verify is used")
    prepare(args.property_id, args.rooms, args.output)


if __name__ == "__main__":
    main()
