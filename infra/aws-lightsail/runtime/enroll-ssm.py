#!/usr/bin/env python3
"""One-time, interactive trial enrollment. Never place activation values in user data."""
import getpass
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import urllib.request

BASE = Path("/opt/cybersim")
REGION = "us-east-1"
ORIGIN = "https://amazon-ssm-us-east-1.s3.us-east-1.amazonaws.com"
INSTALLER = ORIGIN + "/latest/debian_amd64/ssm-setup-cli"


def download(url, target):
    with urllib.request.urlopen(url, timeout=60) as response:
        if not response.url.startswith(ORIGIN + "/"):
            raise ValueError("Unexpected installer download origin")
        target.write_bytes(response.read())


def verified_installer(directory):
    installer = directory / "ssm-setup-cli"
    signature = directory / "ssm-setup-cli.sig"
    keyring = directory / "gnupg"
    keyring.mkdir(mode=0o700)
    download(INSTALLER, installer)
    download(INSTALLER + ".sig", signature)
    # Only the vendor public keys inspected with this release enter this keyring.
    for args in (
        ["--import", str(BASE / "ssm-setup-public.asc")],
        ["--verify", str(signature), str(installer)],
    ):
        subprocess.run(
            ["gpg", "--batch", "--homedir", str(keyring), *args],
            check=True, capture_output=True,
        )
    installer.chmod(0o700)
    return installer


def register(code, activation_id, directory):
    installer = verified_installer(directory)
    # Omitting -version reuses an installed agent (including Ubuntu's Snap).
    # AWS defaults to stable only when no agent is installed. Forcing stable
    # can request a downgrade from the image's newer, already installed agent.
    result = subprocess.run(
        [str(installer), "-register", "-activation-code", code,
         "-activation-id", activation_id, "-region", REGION],
        capture_output=True, text=True,
    )
    # Installer output can include supplied arguments. Never echo it on failure.
    if result.returncode:
        raise ValueError("SSM registration failed; activation values were not echoed")


def main():
    os.umask(0o077)
    if os.geteuid() != 0 or Path("/etc/cybersim-environment").read_text().strip() != "test":
        raise ValueError("Root on the isolated test host is required")
    instance = (BASE / "lightsail-instance").read_text().strip()
    if not re.fullmatch(r"cybersim-lightsail-test-[0-9]{2,4}", instance):
        raise ValueError("Unexpected Lightsail identity")
    registration = Path("/var/lib/amazon/ssm/registration")
    if registration.exists() or (BASE / "ssm-node.json").exists():
        raise ValueError("Registration already exists; inspect it instead of overwriting")
    if not sys.stdin.isatty():
        raise ValueError("An interactive terminal with hidden prompts is required")
    activation_id = getpass.getpass("Activation ID (hidden): ").strip()
    code = getpass.getpass("Activation code (hidden): ").strip()
    if not re.fullmatch(r"[a-f0-9-]{36}", activation_id) or not re.fullmatch(r"[A-Za-z0-9+/=_-]{10,256}", code):
        raise ValueError("Invalid activation format")
    with tempfile.TemporaryDirectory(prefix="ssm-", dir="/tmp") as directory:
        register(code, activation_id, Path(directory))
    data = json.loads(registration.read_text())
    node = data.get("ManagedInstanceID", "")
    if not re.fullmatch(r"mi-[a-f0-9]{17}", node) or data.get("Region") != REGION:
        raise ValueError("Unexpected managed-node identity after enrollment")
    (BASE / "ssm-node.json").write_text(json.dumps({
        "node_id": node, "region": REGION, "instance": instance, "environment": "test",
    }) + "\n")
    print("SSM registration completed:", node)
    print("Verify this node from the operator CLI before closing console enrollment.")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        # Do not print tracebacks, subprocess argv, activation values or raw logs.
        print("Trial enrollment did not complete. No activation values were displayed.", file=sys.stderr)
        sys.exit(1)
