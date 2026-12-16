#!/usr/bin/env python3
"""Prepare owner-only host state for local Compose bind mounts."""

import os
from pathlib import Path
import stat
import sys
import tempfile


root = Path(sys.argv[1])
root.mkdir(mode=0o700, parents=True, exist_ok=True)
info = root.lstat()
if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
    sys.exit(f"Use an owner-only local state directory (chmod 700): {root}")
if sys.argv[2:] == ["--directory-only"]:
    sys.exit(0)

if sys.platform.startswith("linux"):
    # Native Linux retains host UID ownership on file binds. Containers with all
    # capabilities dropped can read these individual files through their mounts.
    # The host directory remains private and is never mounted as a directory.
    mounts = [*root.glob("*.token"), root / "postgres.password", root / "identity.json"]
    for path in mounts:
        if path.is_symlink() or not path.is_file():
            sys.exit(f"Expected a regular local Compose state file: {path.name}")
        path.chmod(0o644)

if len(sys.argv) > 2:
    source = Path(sys.argv[2])
    try:
        key = source.read_bytes().strip()
    except OSError:
        sys.exit("Could not read the OpenAI project key file.")
    if not key:
        sys.exit("The OpenAI project key file is empty.")
    with tempfile.NamedTemporaryFile(dir=root, delete=False) as target:
        target.write(key)
    prepared = Path(target.name)
    if sys.platform.startswith("linux"):
        prepared.chmod(0o644)
    prepared.replace(root / "openai.runtime.key")
