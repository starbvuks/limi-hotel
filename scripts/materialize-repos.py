#!/usr/bin/env python3
"""Prepare private local Git repositories for the approved GitHub bootstrap."""
from pathlib import Path
import shutil
import subprocess

root = Path(__file__).resolve().parents[1]
sources = {
    "limi-hotel-room-template": root / "room-template",
    "limi-hotel-room-201": root / "rooms/201",
    "limi-hotel-room-202": root / "rooms/202",
    "limi-hotel-room-301": root / "rooms/301",
}
destinations = root / ".pilot/repositories"
destinations.mkdir(parents=True, exist_ok=True)
for name, source in sources.items():
    target = destinations / name
    if target.exists():
        tracked = subprocess.check_output(["git", "-C", str(target), "status", "--porcelain"], text=True)
        if tracked:
            raise SystemExit(f"Review pending edits in {name} before rematerializing.")
        for path in source.rglob("*"):
            if path.is_file() and "__pycache__" not in path.parts:
                counterpart = target / path.relative_to(source)
                if not counterpart.is_file() or counterpart.read_bytes() != path.read_bytes():
                    raise SystemExit(f"{name} already exists with different contents. Update it through Git.")
        print(f"Already prepared: {name}")
        continue
    shutil.copytree(source, target, ignore=shutil.ignore_patterns("__pycache__"))
    for command in (["init", "-b", "main"], ["add", "."], ["commit", "-m", "Initialize hotel room configuration"]):
        subprocess.run(["git", "-C", str(target), *command], check=True)
print("Room repositories are ready in .pilot/repositories/.")
