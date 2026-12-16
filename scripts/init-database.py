#!/usr/bin/env python3
"""Create local PostgreSQL credentials once without printing or overwriting them."""
from pathlib import Path
import os
import secrets
import sys

os.umask(0o077)
root = Path(sys.argv[1])
root.mkdir(parents=True, exist_ok=True)
for name in ("postgres.password", "audit-postgres.password"):
    try:
        with (root / name).open("x") as file:
            file.write(secrets.token_urlsafe(32))
    except FileExistsError:
        pass
    if not (root / name).read_text().strip():
        sys.exit(f"Missing database credential in {name}")
