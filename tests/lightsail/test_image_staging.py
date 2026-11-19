"""Exercise the real staging shell with synthetic archives and a fake Docker CLI."""
import hashlib
import io
import json
import os
from pathlib import Path
import shlex
import subprocess
import tarfile
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
COMMIT = "1" * 40


class ImageStaging(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="cybersim-stage-")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.base = self.root / "runtime"
        (self.base / "releases").mkdir(parents=True)
        self.incoming = self.root / ("cybersim-incoming-" + "2" * 32)
        self.incoming.mkdir()
        self.log = self.root / "docker-calls"
        # Only host-specific guards/paths change; the staging branch is intact.
        source = (ROOT / "infra/aws-lightsail/runtime/release.sh").read_text()
        source = source.replace("base=/opt/cybersim", "base=" + shlex.quote(str(self.base)))
        source = source.replace('test "$(id -u)" = 0', "true")
        source = source.replace('test "$(cat /etc/cybersim-environment)" = test', "true")
        source = source.replace("/home/ubuntu/cybersim-incoming-", str(self.root) + "/cybersim-incoming-")
        self.script = self.root / "release.sh"
        self.script.write_text(source)
        docker = self.root / "docker"
        docker.write_text("""#!/usr/bin/env python3
import os,sys
with open(os.environ['TEST_DOCKER_LOG'],'a') as f: f.write(' '.join(sys.argv[1:])+'\\n')
if sys.argv[1:3]==['image','inspect']:
    print(os.environ['TEST_DOCKER_ID'],os.environ.get('TEST_DOCKER_PLATFORM','linux/amd64'))
elif sys.argv[1:3]!=['image','load']: sys.exit(2)
""")
        docker.chmod(0o700)

    def artifact(self, oci=True, architecture="amd64", bad_link=False, bad_tag=False):
        config = json.dumps({"os": "linux", "architecture": architecture}).encode()
        self.config_id = "sha256:" + hashlib.sha256(config).hexdigest()
        config_path = "blobs/sha256/" + self.config_id.split(":")[1]
        manifest = json.dumps({"schemaVersion": 2, "config": {
            "digest": "sha256:" + "0" * 64 if bad_link else self.config_id,
        }}).encode()
        self.manifest_id = "sha256:" + hashlib.sha256(manifest).hexdigest()
        files = {config_path: config, "manifest.json": json.dumps([{
            "Config": config_path, "RepoTags": ["other:latest" if bad_tag else "cybersim-backend:" + COMMIT[:12]],
            "Layers": [],
        }]).encode()}
        if oci:
            files["index.json"] = json.dumps({"manifests": [{"digest": self.manifest_id}]}).encode()
            files["blobs/sha256/" + self.manifest_id.split(":")[1]] = manifest
        archive = self.incoming / "backend.tar"
        with tarfile.open(archive, "w") as tar:
            for name, data in files.items():
                entry = tarfile.TarInfo(name)
                entry.size = len(data)
                tar.addfile(entry, io.BytesIO(data))
        self.release = {"schema": 1, "commit": COMMIT, "dirty": False,
                        "context_and_layers_checked": True, "platform": "linux/amd64",
                        "image_id": self.config_id,
                        "archive_sha256": hashlib.sha256(archive.read_bytes()).hexdigest()}
        self.write_manifest()

    def write_manifest(self):
        (self.incoming / "manifest.json").write_text(json.dumps(self.release))

    def stage(self, image_id, platform="linux/amd64"):
        return subprocess.run(["bash", str(self.script), "stage", str(self.incoming)],
                              capture_output=True, text=True, env={**os.environ,
                              "PATH": str(self.root) + os.pathsep + os.environ["PATH"],
                              "TEST_DOCKER_LOG": str(self.log), "TEST_DOCKER_ID": image_id,
                              "TEST_DOCKER_PLATFORM": platform})

    def test_classic_store_pins_config_digest(self):
        self.artifact(oci=False)
        result = self.stage(self.config_id)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("APP_IMAGE=" + self.config_id, (self.base / "releases" / COMMIT / "release.env").read_text())

    def test_migration_secret_removal_is_idempotent_and_preserves_runtime_and_releases(self):
        shared = self.base / "shared"
        shared.mkdir()
        for name in ("runtime.env", "migration.env", "migration.env.next", "rds-ca.pem"):
            (shared / name).write_text("SYNTHETIC-ONLY")
        retained = self.base / "releases" / "retained-release"
        retained.write_text("SYNTHETIC-ONLY")
        for _ in range(2):
            result = subprocess.run(["bash", str(self.script), "remove-migration-secret"],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertNotIn("SYNTHETIC-ONLY", result.stdout + result.stderr)
            self.assertFalse((shared / "migration.env").exists())
            self.assertFalse((shared / "migration.env.next").exists())
            self.assertEqual((shared / "runtime.env").read_text(), "SYNTHETIC-ONLY")
            self.assertTrue((shared / "rds-ca.pem").exists())
            self.assertTrue(retained.exists())

    def test_containerd_store_pins_manifest_digest_and_retry_is_idempotent(self):
        self.artifact()
        result = self.stage(self.manifest_id)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("APP_IMAGE=" + self.manifest_id, (self.base / "releases" / COMMIT / "release.env").read_text())
        again = self.stage(self.manifest_id)
        self.assertEqual(again.returncode, 0, again.stderr)
        self.assertIn("Identical release already staged", again.stdout)
        self.assertFalse(list((self.base / "releases").glob(".incoming-*")))

    def test_builder_can_also_record_manifest_digest(self):
        self.artifact()
        self.release["image_id"] = self.manifest_id
        self.write_manifest()
        self.assertEqual(self.stage(self.config_id).returncode, 0)

    def test_unrelated_loaded_digest_or_platform_is_rejected(self):
        self.artifact()
        for image_id, platform in (("sha256:" + "f" * 64, "linux/amd64"), (self.manifest_id, "linux/arm64")):
            with self.subTest(image_id=image_id, platform=platform):
                self.assertNotEqual(self.stage(image_id, platform).returncode, 0)
                self.assertFalse((self.base / "releases" / COMMIT).exists())
                self.assertFalse(list((self.base / "releases").glob(".incoming-*")))

    def test_invalid_archive_identity_fails_before_loading(self):
        for change in ({"bad_link": True}, {"bad_tag": True}, {"architecture": "arm64"}):
            with self.subTest(change=change):
                self.artifact(**change)
                self.assertNotEqual(self.stage(self.manifest_id).returncode, 0)
                self.assertFalse(self.log.exists())
        self.artifact()
        self.release["image_id"] = "sha256:" + "f" * 64
        self.write_manifest()
        self.assertNotEqual(self.stage(self.manifest_id).returncode, 0)
        self.assertFalse(self.log.exists())

    def test_corrupt_archive_fails_before_loading(self):
        self.artifact()
        with (self.incoming / "backend.tar").open("ab") as handle:
            handle.write(b"synthetic-corruption")
        self.assertNotEqual(self.stage(self.manifest_id).returncode, 0)
        self.assertFalse(self.log.exists())


if __name__ == "__main__":
    unittest.main()
