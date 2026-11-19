#!/usr/bin/env python3
"""Review or execute a guarded SSH/SCP action through the trial's SSM tunnel."""
import argparse
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import uuid
import session


def configuration(path):
    value = session.configuration(path)
    if (value.get("environment") != "test" or value.get("account_id") != "592016371171"
            or value.get("region") != "us-east-1"
            or value.get("database_name") != "cybersim_lightsail_test"
            or value.get("api_hostname") != "api-lightsail.cybersim.app"):
        raise SystemExit("Configuration does not identify the isolated trial.")
    if ipaddress.ip_address(value["host"]).version != 4:
        raise SystemExit("A static IPv4 target is required.")
    return value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["stage", "secrets", "remove-migration-secret", "migrate", "load-scenario", "deploy", "rollback", "status", "probe-db"])
    parser.add_argument("--config", type=Path, required=True, help="private management.json verified by session.py discover")
    parser.add_argument("--known-hosts", type=Path, required=True, help="Host key verified through a trusted channel")
    parser.add_argument("--artifact", type=Path)
    parser.add_argument("--secret-file", type=Path)
    parser.add_argument("--kind", choices=["runtime", "migration"])
    parser.add_argument("--commit")
    parser.add_argument("--execute", action="store_true", help="Perform the reviewed remote action; otherwise only summarize")
    args = parser.parse_args()
    config = configuration(args.config)
    command = ["sudo", "/opt/cybersim/bin/release.sh", args.action]
    uploads = []
    input_script = None
    incoming = f"/home/ubuntu/cybersim-incoming-{uuid.uuid4().hex}"
    if args.action == "stage":
        if args.artifact is None:
            parser.error("stage requires --artifact")
        manifest = json.loads((args.artifact / "manifest.json").read_text())
        if manifest.get("dirty") is not False or manifest.get("context_and_layers_checked") is not True:
            raise SystemExit("Only a clean, verified release artifact may be staged.")
        h = hashlib.sha256()
        with (args.artifact / "backend.tar").open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                h.update(chunk)
        if h.hexdigest() != manifest["archive_sha256"]:
            raise SystemExit("Image archive checksum mismatch.")
        uploads = [(args.artifact / name, name) for name in ("manifest.json", "backend.tar")]
        command += [incoming]
    elif args.action == "secrets":
        if args.secret_file is None or args.kind is None:
            parser.error("secrets requires --kind and --secret-file")
        if args.secret_file.is_symlink() or args.secret_file.stat().st_mode & 0o077:
            raise SystemExit("The local secret file must be a private regular file (0600).")
        uploads = [(args.secret_file, "secrets.env")]
        command += [args.kind, f"{incoming}/secrets.env"]
    elif args.action in ("deploy", "migrate", "load-scenario", "probe-db"):
        if not args.commit or not re.fullmatch("[a-f0-9]{40}", args.commit):
            parser.error("this action requires --commit with the full source revision")
        if args.action == "probe-db":
            command = ["sudo", "docker", "compose", "--project-directory", "/opt/cybersim",
                       "-f", "/opt/cybersim/compose.yaml", "--env-file", "/opt/cybersim/deployment.env",
                       "--env-file", f"/opt/cybersim/releases/{args.commit}/release.env",
                       "run", "--rm", "--no-deps", "-T", "backend", "node", "-", config["database_host"]]
            input_script = (Path(__file__).resolve().parent / "probe-runtime-db.cjs").read_text()
        else:
            command += [args.commit]
    node = config.get("managed_node_id", "")
    if not re.fullmatch(r"mi-[a-f0-9]{17}", node):
        raise SystemExit("Use session.py discover to prepare verified SSM management metadata first.")
    print(f"Trial action: {args.action}; SSM target: {node}; uploads: {len(uploads)}; execute={args.execute}")
    if not args.execute:
        print("No connection made. Execute only after approval of this exact trial action.")
        return
    if not args.known_hosts.is_file():
        raise SystemExit("A verified known-hosts file is required; automatic host-key acceptance is disabled.")
    session.verify_cloud(config)
    session.verify_node(config)
    options = session.ssh_options(args.known_hosts)
    host = f"ubuntu@{node}"

    def ssh(tokens, script=None):
        subprocess.run(["ssh", *options, host, shlex.join(tokens)], check=True,
                       input=script, text=True, env=session.aws_env())

    try:
        if uploads:
            ssh(["mkdir", "-m", "0700", incoming])
        for source, name in uploads:
            subprocess.run(["scp", *options, str(source.resolve()), f"{host}:{incoming}/{name}"], check=True, env=session.aws_env())
        ssh(command, input_script)
    finally:
        if uploads:
            # Only the unique directory just created by this invocation is
            # eligible for cleanup. Root-owned installed files are untouched.
            cleanup = ["rm", "-f", "--", *[f"{incoming}/{name}" for _, name in uploads]]
            try:
                ssh(cleanup)
                ssh(["rmdir", "--", incoming])
            except subprocess.CalledProcessError:
                print("Remote temporary-file cleanup needs operator attention; directory is private.")


if __name__ == "__main__":
    main()
