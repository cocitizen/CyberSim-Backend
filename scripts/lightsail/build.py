#!/usr/bin/env python3
"""Build an inspected, pinned image archive locally. Never pushes or deploys."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile
import uuid

ROOT = Path(__file__).resolve().parents[2]
INPUTS = ["Dockerfile", ".dockerignore", "package.json", "package-lock.json",
          "index.js", "knexfile.js", "src", "migrations", "seeds/scenarios",
          "seeds/02_scenario_seed.js", "scripts/load-scenario-revision.js",
          "scripts/save-scenario-revision.js", "scripts/import-from-airtable.js",
          "scripts/lightsail/migrate.js"]


def command(args, capture=False):
    return subprocess.run(args, cwd=ROOT, check=True, text=True, capture_output=capture)


def checksum(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_layers(archive, marker):
    with tarfile.open(archive) as outer:
        manifest = json.load(outer.extractfile("manifest.json"))[0]
        found = set()
        for layer_name in manifest["Layers"]:
            with tarfile.open(fileobj=outer.extractfile(layer_name)) as layer:
                for member in layer:
                    name = member.name.lstrip("./")
                    if name.startswith("app/"):
                        found.add(name)
                        if name.startswith(("app/.env", "app/.npmrc", "app/infra/", "app/.claude/")):
                            raise SystemExit("A forbidden private path reached an image layer.")
                    if member.isfile():
                        handle = layer.extractfile(member)
                        tail = b""
                        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                            data = tail + chunk
                            if marker in data:
                                raise SystemExit("Synthetic private-file canary reached an image layer.")
                            tail = data[-len(marker):]
        for required in ("app/index.js", "app/knexfile.js", "app/src/databaseConfig.js",
                         "app/scripts/lightsail/migrate.js", "app/scripts/load-scenario-revision.js"):
            if required not in found:
                raise SystemExit(f"Required image input missing: {required}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="New, private output directory")
    parser.add_argument("--platform", default="linux/amd64", choices=["linux/amd64", "linux/arm64"])
    parser.add_argument("--allow-dirty-for-check", action="store_true", help="Produce a non-deployable verification artifact from uncommitted work")
    args = parser.parse_args()
    dirty = bool(command(["git", "status", "--porcelain"], True).stdout.strip())
    if dirty and not args.allow_dirty_for_check:
        raise SystemExit("Commit/review source first, or use --allow-dirty-for-check for a non-deployable check.")
    commit = command(["git", "rev-parse", "HEAD"], True).stdout.strip()
    args.output = args.output.resolve()
    args.output.mkdir(mode=0o700, parents=False, exist_ok=False)
    with tempfile.TemporaryDirectory(prefix="cybersim-build-context-") as tmp:
        context = Path(tmp)
        paths = command(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z", "--", *INPUTS], True).stdout
        for relative in sorted(set(paths.rstrip("\0").split("\0"))):
            source, target = ROOT / relative, context / relative
            if source.is_symlink() or not source.resolve().is_relative_to(ROOT):
                raise SystemExit("Runtime build inputs must not contain symlinks.")
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
        marker = f"CYBERSIM_SYNTHETIC_CANARY_{uuid.uuid4().hex}".encode()
        for relative in (".env", ".env.test", ".npmrc", "infra/terraform.tfstate",
                         "infra/test.tfvars", "deploy.zip", ".claude/session.json",
                         "node_modules/local-canary", "src/.env.local",
                         "src/private.key", "src/private.pem", "src/private.pfx", "src/.aws/credentials", "src/terraform.tfstate",
                         "seeds/scenarios/.env.production"):
            path = context / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(marker)
        tag = f"cybersim-backend:{commit[:12]}{'-check' if dirty else ''}"
        command(["docker", "build", "--platform", args.platform, "--tag", tag,
                 "--label", f"org.opencontainers.image.revision={commit}", str(context)])
    image_id = command(["docker", "image", "inspect", tag, "--format", "{{.Id}}"], True).stdout.strip()
    archive = args.output / "backend.tar"
    command(["docker", "image", "save", "--output", str(archive), tag])
    verify_layers(archive, marker)
    command(["docker", "run", "--rm", "--platform", args.platform, "--entrypoint", "node", image_id,
             "-e", "if(process.getuid()===0)process.exit(1); require('fs').accessSync('/app/migrations'); require('fs').accessSync('/app/seeds/scenarios');"])
    manifest = {"schema": 1, "commit": commit, "dirty": dirty, "platform": args.platform,
                "image_id": image_id, "archive_sha256": checksum(archive),
                "context_and_layers_checked": True}
    (args.output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    os.chmod(archive, 0o600)
    os.chmod(args.output / "manifest.json", 0o600)
    print(f"Image verified: {image_id}; deployable={not dirty}; artifact directory: {args.output}")


if __name__ == "__main__":
    main()
