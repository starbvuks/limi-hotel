"""Keep synthetic credentials out of argv, Docker configuration and output."""
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys

def write(path, content):
    scratch = path.with_suffix(".new")
    scratch.write_text(content)
    scratch.replace(path)

def main(root, command):
    if (root / "operator-ha.token").exists() and (root / "gateway-secrets/ha.token").exists():
        return
    os.umask(0o077)
    secrets_path = root / "fixture-credentials.json"
    if not secrets_path.exists():
        write(secrets_path, json.dumps({name: secrets.token_urlsafe(32) for name in ("operator", "gateway")}))
    result = subprocess.run(command, input=secrets_path.read_text(), text=True, stdout=subprocess.PIPE, check=True)
    tokens = json.loads(result.stdout)
    write(root / "operator-ha.token", tokens["operator"])
    write(root / "gateway-secrets/ha.token", tokens["gateway"])

if __name__ == "__main__":
    main(Path(sys.argv[1]), sys.argv[2:])
