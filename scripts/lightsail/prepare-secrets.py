#!/usr/bin/env python3
"""Prepare private trial env files or compare the owner secret; never deploys."""
import argparse
import getpass
import hmac
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys
import tempfile
from urllib.parse import quote, unquote, urlsplit

import session


def local_owner(config, directory):
    path = directory / "migration.env"
    session.private_file(path)
    values = dict(line.split("=", 1) for line in path.read_text().splitlines() if line)
    url = urlsplit(values.get("DB_URL", ""))
    if (set(values) != {"DB_URL"} or url.scheme not in ("postgres", "postgresql")
            or url.hostname != config["database_host"] or url.username != "cybersim_owner"
            or url.path != "/cybersim_lightsail_test" or not url.password
            or url.query or url.fragment or url.port not in (None, 5432)):
        raise ValueError("The local file must identify the isolated trial owner connection")
    return unquote(url.password)


def current_owner(config):
    """Retrieve only the verified private trial database's current secret."""
    session.verify_cloud(config)
    db = session.aws("rds", "describe-db-instances", "--db-instance-identifier", "cybersim-lightsail-test")["DBInstances"][0]
    secret = db.get("MasterUserSecret", {})
    arn = secret.get("SecretArn", "")
    if (db.get("DBInstanceIdentifier") != "cybersim-lightsail-test"
            or db.get("MasterUsername") != "cybersim_owner"
            or db.get("DBName") != "cybersim_lightsail_test" or db.get("PubliclyAccessible") is not False
            or db.get("Endpoint", {}).get("Address") != config["database_host"]
            or secret.get("SecretStatus") != "active"
            or not re.fullmatch(r"arn:aws:secretsmanager:us-east-1:592016371171:secret:rds!db-[A-Za-z0-9-]+", arn)):
        raise ValueError("An active secret for the exact private test RDS owner is required")
    response = session.aws("secretsmanager", "get-secret-value", "--secret-id", arn,
                           "--version-stage", "AWSCURRENT")
    current = json.loads(response["SecretString"])
    if (current.get("username") != "cybersim_owner" or not isinstance(current.get("password"), str)
            or not current["password"] or any(c in current["password"] for c in "\r\n\0")):
        raise ValueError("Unexpected test owner secret format")
    return current["password"]


def check_owner(config, directory):
    """Owner-run, read-only comparison; secret values never reach output."""
    local = local_owner(config, directory)
    current = current_owner(config)
    matches = hmac.compare_digest(local.encode(), current.encode())
    print("Local migration credential matches the current test-RDS secret:", "YES" if matches else "NO")
    print("No values displayed, files changed, uploads or database connections performed.")
    return matches


def replace_private_file(path, content):
    session.private_file(path)
    descriptor, temporary = tempfile.mkstemp(prefix="." + path.stem + "-", dir=path.parent)
    temporary = Path(temporary)
    try:
        with os.fdopen(descriptor, "w") as handle:
            os.fchmod(handle.fileno(), 0o600)
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def refresh_owner(config, directory):
    """Atomically refresh only an existing, validated private migration file."""
    local_owner(config, directory)
    password = current_owner(config)
    url = (f"postgresql://cybersim_owner:{quote(password, safe='')}@"
           f"{config['database_host']}:5432/cybersim_lightsail_test")
    replace_private_file(directory / "migration.env", "DB_URL=" + url + "\n")
    print("Local migration.env refreshed from the current test-RDS secret (0600); values withheld.")
    print("Runtime credentials unchanged. No upload, database password change or migration performed.")


def runtime_file(config, directory):
    path = directory / "runtime.env"
    session.private_file(path)
    text = path.read_text()
    lines = text.splitlines(keepends=True)
    entries = [line.rstrip("\r\n").split("=", 1) for line in lines if line.strip() and not line.startswith("#")]
    values = dict(entries)
    url = urlsplit(values.get("DB_URL", ""))
    if (len(entries) != len(values) or not values.get("IMPORT_PASSWORD")
            or url.scheme not in ("postgres", "postgresql") or url.hostname != config["database_host"]
            or url.username != "cybersim_app" or not url.password or url.path != "/cybersim_lightsail_test"
            or url.query or url.fragment or url.port not in (None, 5432)):
        raise ValueError("An existing private trial app runtime file is required")
    return path, lines, url


def copy_app_password(config, directory):
    """Owner-run Mac clipboard copy; never prints the secret or changes files."""
    if sys.platform != "darwin":
        raise ValueError("This explicit clipboard action is for the operator's Mac")
    _, _, url = runtime_file(config, directory)
    password = unquote(url.password)
    if any(c in password for c in "\r\n\0"):
        raise ValueError("Unexpected app password format")
    subprocess.run(["pbcopy"], input=password, text=True, capture_output=True, check=True)
    print("Saved app DB password copied to this Mac's clipboard; values withheld.")
    print("Paste it at the existing psql new-password and confirmation prompts. No files or AWS resources changed.")


def update_app_password(config, directory):
    """Synchronize the local runtime URL with an app password already set in RDS."""
    path, lines, url = runtime_file(config, directory)
    if not sys.stdin.isatty():
        raise ValueError("An interactive terminal is required")
    password = getpass.getpass("Password already set for cybersim_app in PostgreSQL (hidden): ")
    confirm = getpass.getpass("Confirm that same existing app password (hidden): ")
    if len(password) < 24 or password != confirm or any(c in password for c in "\r\n\0"):
        raise ValueError("Matching app passwords of at least 24 characters required")
    value = (f"{url.scheme}://cybersim_app:{quote(password, safe='')}@"
             f"{url.hostname}:{url.port or 5432}/cybersim_lightsail_test")
    updated = "".join("DB_URL=" + value + "\n" if line.startswith("DB_URL=") else line for line in lines)
    replace_private_file(path, updated)
    print("Local runtime.env app DB password updated (0600); other entries preserved and values withheld.")
    print("No AWS calls, upload, database password change or service restart performed.")


def prepare(config, directory):
    host = config["database_host"]
    if not re.fullmatch(r"cybersim-lightsail-test\.[a-z0-9]+\.us-east-1\.rds\.amazonaws\.com", host):
        raise ValueError("The isolated trial RDS hostname is required")
    targets = [directory / "runtime.env", directory / "migration.env"]
    for path in targets:
        session.private_file(path)
        if path.exists():
            raise ValueError("Refusing to replace an existing credential file")
    if not sys.stdin.isatty():
        raise ValueError("An interactive terminal is required for hidden prompts")
    owner = getpass.getpass("Current trial RDS owner password (hidden): ")
    app = getpass.getpass("New trial app DB password from your password manager (hidden): ")
    confirm = getpass.getpass("Confirm new trial app DB password (hidden): ")
    if not owner or len(app) < 24 or app != confirm or any(c in owner + app for c in "\r\n\0"):
        raise ValueError("Nonempty owner password and matching app passwords of at least 24 characters required")

    def url(role, password):
        return f"postgresql://{role}:{quote(password, safe='')}@{host}:5432/cybersim_lightsail_test"

    contents = [
        "DB_URL=" + url("cybersim_app", app) + "\nIMPORT_PASSWORD=" + secrets.token_urlsafe(32) + "\n",
        "DB_URL=" + url("cybersim_owner", owner) + "\n",
    ]
    created = []
    try:
        for path, content in zip(targets, contents):
            # Exclusive creation avoids replacing existing credentials, even if
            # another process creates a file after the earlier existence check.
            descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            created.append(path)
            with os.fdopen(descriptor, "w") as handle:
                handle.write(content)
    except BaseException:
        for path in created:
            path.unlink(missing_ok=True)
        raise
    print("Private runtime.env and migration.env prepared (0600); values withheld.")
    print("No connection, upload, role creation or migration performed.")
    print("Keep the chosen app DB password for the later psql password prompts.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--check-owner", action="store_true", help="Read-only comparison with the current AWS-managed test owner secret")
    modes.add_argument("--refresh-owner", action="store_true", help="Refresh only existing local migration.env from the current test owner secret")
    modes.add_argument("--update-app-password", action="store_true", help="Set runtime.env to the app password already chosen in PostgreSQL; preserve the import secret")
    modes.add_argument("--copy-app-password", action="store_true", help="Copy the saved runtime app password to the Mac clipboard without displaying it")
    parser.add_argument("--execute", action="store_true", help="Perform the explicitly selected local preparation, comparison or migration-file refresh")
    args = parser.parse_args()
    config = session.configuration(args.config)
    if not args.execute:
        if args.check_owner:
            print("Would compare the local owner credential to the current test-RDS secret. No AWS calls or secret values read.")
        elif args.refresh_owner:
            print("Would refresh only local migration.env from the test-RDS secret. No AWS calls, values read or files changed.")
        elif args.update_app_password:
            print("Would update only the local runtime app DB password using hidden prompts. No values read, files changed or AWS calls.")
        elif args.copy_app_password:
            print("Would copy the saved runtime app password to the Mac clipboard. No values read or clipboard change performed.")
        else:
            print("Would prepare two new private trial credential files. No values requested or files written.")
        return
    os.umask(0o077)
    if args.check_owner:
        if not check_owner(config, args.output_dir):
            raise SystemExit(1)
    elif args.refresh_owner:
        refresh_owner(config, args.output_dir)
    elif args.update_app_password:
        update_app_password(config, args.output_dir)
    elif args.copy_app_password:
        copy_app_password(config, args.output_dir)
    else:
        prepare(config, args.output_dir)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        raise SystemExit("Trial credential preparation/check failed; values withheld. Check AWS access, target, private paths and prompts.")
