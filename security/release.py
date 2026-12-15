"""Two-person approval for exact image IDs and locally retained release evidence."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

STATE = Path(os.environ["PILOT_STATE_DIR"])
SIGNERS = ("build", "security")
OPENSSL = os.environ["HOTEL_OPENSSL"]
BUILD_IMAGE = "limi-hotel-security:build"
DEPLOY_FILES = ("compose.yaml", "commissioning/compose.yaml", "security/compose.yaml", "security/local.env")
MATERIALS = ("configuration.yaml", "ha_bootstrap.py", "ha_fixture.py")


def run(*args, capture=False):
    return subprocess.run(args, check=True, text=True, stdout=subprocess.PIPE if capture else None)


def image_id(image):
    return run("docker", "image", "inspect", "--format", "{{.Id}}", image, capture=True).stdout.strip()


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def key_files(signer):
    return STATE / "release-keys" / (signer + ".pem"), STATE / "release-keys" / (signer + ".pub")


def rehearsal_keys():
    for signer in SIGNERS:
        private, public = key_files(signer)
        private.parent.mkdir(parents=True, exist_ok=True)
        if not private.exists() and not public.exists():
            run(OPENSSL, "genpkey", "-algorithm", "ED25519", "-out", str(private))
            run(OPENSSL, "pkey", "-in", str(private), "-pubout", "-out", str(public))
        if not private.exists() or not public.exists():
            raise ValueError("Rehearsal signer keypair is incomplete")
    if sha(key_files("build")[1]) == sha(key_files("security")[1]):
        raise ValueError("Build and security must use distinct trust keys")


def candidate(folder, tag):
    folder.mkdir()
    image = "limi-hotel-security:" + tag
    ha = os.environ["HA_IMAGE"]
    run("docker", "image", "tag", image_id(BUILD_IMAGE), image)
    sources = (STATE / MATERIALS[0], Path("commissioning") / MATERIALS[1], Path("commissioning") / MATERIALS[2])
    for source in sources:
        shutil.copyfile(source, folder / source.name)
    evidence = []
    for service, ref in (("runtime", image), ("home-assistant", ha)):
        name = service + ".spdx.json"
        cache = STATE / "sbom" / (image_id(ref).split(":")[1] + ".spdx.json")
        cache.parent.mkdir(exist_ok=True)
        if cache.is_file():
            shutil.copyfile(cache, folder / name)
        else:
            run("docker", "scout", "sbom", "--format", "spdx", "--output", str(folder / name), "local://" + ref)
        sbom = json.loads((folder / name).read_text())
        if not sbom.get("spdxVersion", "").startswith("SPDX-") or not sbom.get("packages"):
            raise ValueError("SBOM did not contain an SPDX package inventory")
        if not cache.exists():
            staged = cache.with_name(cache.name + f".{os.getpid()}")
            shutil.copyfile(folder / name, staged)
            staged.replace(cache)
        evidence.append(name)
    data = {"schema": 1, "profile": "limi-hotel-security", "tag": tag,
            "runtime": image_id(image), "home_assistant": ha, "home_assistant_id": image_id(ha),
            "materials": {name: sha(folder / name) for name in (*MATERIALS, *evidence)},
            "deploy": {name: sha(Path(name)) for name in DEPLOY_FILES}}
    (folder / "manifest.json").write_text(json.dumps(data, sort_keys=True, indent=2) + "\n")
    rehearsal_keys()
    print("Candidate sealed. Approve with both rehearsal signers before activation.")


def approve(folder, signer):
    if signer not in SIGNERS:
        raise ValueError("Unknown release signer")
    private, _ = key_files(signer)
    run(OPENSSL, "pkeyutl", "-sign", "-inkey", str(private), "-rawin",
        "-in", str(folder / "manifest.json"), "-out", str(folder / (signer + ".sig")))


def verify(folder, tag):
    manifest = folder / "manifest.json"
    signers = [key_files(signer)[1] for signer in SIGNERS]
    if sha(signers[0]) == sha(signers[1]):
        raise ValueError("Duplicate release approval key")
    for signer, public in zip(SIGNERS, signers):
        signature = folder / (signer + ".sig")
        if not signature.is_file():
            raise ValueError("Missing release approval: " + signer)
        run(OPENSSL, "pkeyutl", "-verify", "-pubin", "-inkey", str(public), "-rawin",
            "-in", str(manifest), "-sigfile", str(signature), capture=True)
    data = json.loads(manifest.read_text())
    if (data["schema"], data["profile"], data["tag"]) != (1, "limi-hotel-security", tag):
        raise ValueError("Release profile or tag mismatch")
    for name, path in {**{n: Path(n) for n in DEPLOY_FILES},
                       **{n: folder / n for n in (*MATERIALS, "runtime.spdx.json", "home-assistant.spdx.json")}}.items():
        mapping = data["deploy"] if name in DEPLOY_FILES else data["materials"]
        if sha(path) != mapping[name]:
            raise ValueError("Release material changed: " + name)
    image = "limi-hotel-security:" + tag
    if image_id(image) != data["runtime"]:
        raise ValueError("Runtime tag no longer points to the approved image")
    if os.environ["HA_IMAGE"] != data["home_assistant"] or image_id(data["home_assistant"]) != data["home_assistant_id"]:
        raise ValueError("Home Assistant image changed")
    print(image)


def main(action, tag, *args):
    if not re.fullmatch(r"[a-z0-9][a-z0-9_.-]{0,62}", tag) or tag == "build":
        raise ValueError("Use a unique lowercase release tag")
    parent = STATE / "releases"
    parent.mkdir(parents=True, exist_ok=True)
    folder = parent / tag
    if action == "new":
        if folder.exists():
            raise ValueError("Release tag already used")
    elif action == "candidate":
        candidate(folder, tag)
    elif action == "approve":
        approve(folder, *args)
    elif action == "verify":
        verify(folder, tag)
    else:
        raise ValueError("Unknown release operation")


if __name__ == "__main__":
    os.umask(0o077)
    try:
        main(*sys.argv[1:])
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        sys.exit(f"Release rejected: {exc}")
