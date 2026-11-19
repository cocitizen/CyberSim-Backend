"""Synthetic credential-file safety checks; no AWS calls or real credentials."""
import importlib.util
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock
from urllib.parse import quote, unquote, urlsplit

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("prepare_trial_secrets", ROOT / "scripts/lightsail/prepare-secrets.py")
sys.path.insert(0, str(ROOT / "scripts/lightsail"))
try:
    prepare = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(prepare)
finally:
    sys.path.pop(0)
CONFIG = {"database_host": "cybersim-lightsail-test.synthetic.us-east-1.rds.amazonaws.com"}
OWNER = "SYNTHETIC owner:@/?#%$ only"
APP = "SYNTHETIC app:@/?#%$ only; 24+ characters"


class PrepareSecrets(unittest.TestCase):
    def test_private_files_round_trip_special_characters_without_output(self):
        with tempfile.TemporaryDirectory() as directory, \
                mock.patch.object(prepare.sys.stdin, "isatty", return_value=True), \
                mock.patch.object(prepare.getpass, "getpass", side_effect=[OWNER, APP, APP]), \
                mock.patch("sys.stdout", new=io.StringIO()) as output:
            root = Path(directory)
            prepare.prepare(CONFIG, root)
            for name, password, username in (("runtime.env", APP, "cybersim_app"), ("migration.env", OWNER, "cybersim_owner")):
                path = root / name
                self.assertEqual(path.stat().st_mode & 0o777, 0o600)
                values = dict(line.split("=", 1) for line in path.read_text().splitlines())
                url = urlsplit(values["DB_URL"])
                self.assertEqual(unquote(url.password), password)
                self.assertEqual(url.username, username)
                self.assertEqual(url.hostname, CONFIG["database_host"])
                self.assertFalse(url.query)
                self.assertFalse(url.fragment)
                if name == "runtime.env":
                    self.assertGreaterEqual(len(values["IMPORT_PASSWORD"]), 40)
            self.assertNotIn(OWNER, output.getvalue())
            self.assertNotIn(APP, output.getvalue())

    def test_existing_files_symlinks_and_source_checkouts_are_rejected_before_prompt(self):
        with tempfile.TemporaryDirectory() as directory, mock.patch.object(prepare.getpass, "getpass") as prompt:
            root = Path(directory)
            (root / "migration.env").write_text("synthetic-existing")
            with self.assertRaises(ValueError):
                prepare.prepare(CONFIG, root)
            self.assertFalse((root / "runtime.env").exists())
            self.assertEqual((root / "migration.env").read_text(), "synthetic-existing")
            (root / "migration.env").unlink()
            (root / "runtime.env").symlink_to(root / "absent")
            with self.assertRaises(ValueError):
                prepare.prepare(CONFIG, root)
            (root / "runtime.env").unlink()
            (root / ".git").mkdir()
            with self.assertRaises(ValueError):
                prepare.prepare(CONFIG, root)
            prompt.assert_not_called()

    def test_production_host_and_noninteractive_input_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory, mock.patch.object(prepare.getpass, "getpass") as prompt:
            with self.assertRaises(ValueError):
                prepare.prepare({"database_host": "cybersim-prod-db.synthetic.us-east-1.rds.amazonaws.com"}, Path(directory))
            with mock.patch.object(prepare.sys.stdin, "isatty", return_value=False), self.assertRaises(ValueError):
                prepare.prepare(CONFIG, Path(directory))
            prompt.assert_not_called()

    def test_mismatched_or_multiline_passwords_create_no_files(self):
        for values in ([OWNER, APP, "different"], [OWNER + "\n", APP, APP], [OWNER, "short", "short"]):
            with self.subTest(values_type="synthetic-invalid"), tempfile.TemporaryDirectory() as directory, \
                    mock.patch.object(prepare.sys.stdin, "isatty", return_value=True), \
                    mock.patch.object(prepare.getpass, "getpass", side_effect=values):
                with self.assertRaises(ValueError):
                    prepare.prepare(CONFIG, Path(directory))
                self.assertFalse(list(Path(directory).glob("*.env")))

    def test_default_dry_run_never_prompts_or_writes(self):
        with mock.patch.object(sys, "argv", ["prepare-secrets.py", "--config", "synthetic.json",
                                           "--output-dir", "synthetic-output"]), \
                mock.patch.object(prepare.session, "configuration", return_value=CONFIG), \
                mock.patch.object(prepare, "prepare") as create, \
                mock.patch("sys.stdout", new=io.StringIO()):
            prepare.main()
            create.assert_not_called()

    def test_partial_write_failure_removes_only_new_files(self):
        with tempfile.TemporaryDirectory() as directory, \
                mock.patch.object(prepare.sys.stdin, "isatty", return_value=True), \
                mock.patch.object(prepare.getpass, "getpass", side_effect=[OWNER, APP, APP]):
            original = os.open

            def fail_second(path, *args, **kwargs):
                if str(path).endswith("migration.env"):
                    raise OSError("synthetic disk failure")
                return original(path, *args, **kwargs)

            with mock.patch.object(prepare.os, "open", side_effect=fail_second), self.assertRaises(OSError):
                prepare.prepare(CONFIG, Path(directory))
            self.assertFalse(list(Path(directory).glob("*.env")))

    def test_owner_comparison_reports_only_match_and_never_changes_files(self):
        db = {"DBInstanceIdentifier": "cybersim-lightsail-test", "MasterUsername": "cybersim_owner",
              "DBName": "cybersim_lightsail_test", "PubliclyAccessible": False,
              "Endpoint": {"Address": CONFIG["database_host"]},
              "MasterUserSecret": {"SecretArn": "arn:aws:secretsmanager:us-east-1:592016371171:secret:rds!db-synthetic", "SecretStatus": "active"}}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "migration.env"
            content = f"DB_URL=postgresql://cybersim_owner:{quote(OWNER, safe='')}@{CONFIG['database_host']}:5432/cybersim_lightsail_test\n"
            path.write_text(content)
            path.chmod(0o600)
            for current in (OWNER, "SYNTHETIC different current secret"):
                def aws(service, operation, *args):
                    if service == "rds":
                        return {"DBInstances": [db]}
                    self.assertEqual(args, ("--secret-id", db["MasterUserSecret"]["SecretArn"], "--version-stage", "AWSCURRENT"))
                    return {"SecretString": json.dumps({"username": "cybersim_owner", "password": current})}

                with mock.patch.object(prepare.session, "verify_cloud"), \
                        mock.patch.object(prepare.session, "aws", side_effect=aws), \
                        mock.patch("sys.stdout", new=io.StringIO()) as output:
                    self.assertEqual(prepare.check_owner(CONFIG, Path(directory)), current == OWNER)
                    self.assertNotIn(OWNER, output.getvalue())
                    self.assertNotIn(current, output.getvalue())
                    self.assertEqual(path.read_text(), content)

            for key, value in (("DBInstanceIdentifier", "cybersim-prod-db"),
                               ("PubliclyAccessible", True),
                               ("MasterUserSecret", {"SecretArn": "arn:aws:secretsmanager:us-east-1:592016371171:secret:production", "SecretStatus": "active"})):
                with self.subTest(key=key), mock.patch.object(prepare.session, "verify_cloud"), \
                        mock.patch.object(prepare.session, "aws", return_value={"DBInstances": [{**db, key: value}]}) as api:
                    with self.assertRaises(ValueError):
                        prepare.check_owner(CONFIG, Path(directory))
                    self.assertEqual(api.call_count, 1)

    def test_refresh_replaces_only_migration_atomically_with_no_secret_output(self):
        with tempfile.TemporaryDirectory() as directory, \
                mock.patch.object(prepare, "current_owner", return_value=OWNER), \
                mock.patch("sys.stdout", new=io.StringIO()) as output:
            root = Path(directory)
            migration = root / "migration.env"
            original = f"DB_URL=postgresql://cybersim_owner:synthetic-old@{CONFIG['database_host']}:5432/cybersim_lightsail_test\n"
            migration.write_text(original)
            migration.chmod(0o600)
            runtime = root / "runtime.env"
            runtime.write_text("SYNTHETIC runtime untouched")
            before = runtime.read_bytes()
            prepare.refresh_owner(CONFIG, root)
            self.assertEqual(prepare.local_owner(CONFIG, root), OWNER)
            self.assertEqual(migration.stat().st_mode & 0o777, 0o600)
            self.assertEqual(runtime.read_bytes(), before)
            self.assertNotIn(OWNER, output.getvalue())
            self.assertFalse(list(root.glob(".migration-*")))

    def test_refresh_failure_preserves_existing_file_and_cleans_temporary(self):
        with tempfile.TemporaryDirectory() as directory, \
                mock.patch.object(prepare, "current_owner", return_value=OWNER):
            root = Path(directory)
            migration = root / "migration.env"
            original = f"DB_URL=postgresql://cybersim_owner:synthetic-old@{CONFIG['database_host']}:5432/cybersim_lightsail_test\n"
            migration.write_text(original)
            migration.chmod(0o600)
            with mock.patch.object(prepare.os, "replace", side_effect=OSError("synthetic disk failure")), self.assertRaises(OSError):
                prepare.refresh_owner(CONFIG, root)
            self.assertEqual(migration.read_text(), original)
            self.assertFalse(list(root.glob(".migration-*")))

    def test_refresh_is_dry_by_default_and_mutually_exclusive_with_check(self):
        args = ["prepare-secrets.py", "--config", "synthetic.json", "--output-dir", "synthetic-output", "--refresh-owner"]
        with mock.patch.object(sys, "argv", args), \
                mock.patch.object(prepare.session, "configuration", return_value=CONFIG), \
                mock.patch.object(prepare, "refresh_owner") as refresh, \
                mock.patch.object(prepare.session, "aws") as api, \
                mock.patch("sys.stdout", new=io.StringIO()):
            prepare.main()
            refresh.assert_not_called()
            api.assert_not_called()
        with mock.patch.object(sys, "argv", [*args, "--check-owner"]), \
                mock.patch("sys.stderr", new=io.StringIO()), self.assertRaises(SystemExit):
            prepare.main()

    def test_app_password_update_preserves_import_secret_migration_and_other_settings(self):
        with tempfile.TemporaryDirectory() as directory, \
                mock.patch.object(prepare.sys.stdin, "isatty", return_value=True), \
                mock.patch.object(prepare.getpass, "getpass", side_effect=[APP, APP]), \
                mock.patch.object(prepare.session, "aws") as api, \
                mock.patch("sys.stdout", new=io.StringIO()) as output:
            root = Path(directory)
            runtime = root / "runtime.env"
            suffix = "IMPORT_PASSWORD=SYNTHETIC-preserve-import\nLOG_LEVEL=info\n"
            runtime.write_text(f"DB_URL=postgres://cybersim_app:synthetic-old@{CONFIG['database_host']}:5432/cybersim_lightsail_test\n" + suffix)
            runtime.chmod(0o600)
            migration = root / "migration.env"
            migration.write_text("SYNTHETIC migration unchanged")
            prepare.update_app_password(CONFIG, root)
            content = runtime.read_text()
            self.assertEqual(unquote(urlsplit(content.splitlines()[0].split("=", 1)[1]).password), APP)
            self.assertTrue(content.endswith(suffix))
            self.assertEqual(migration.read_text(), "SYNTHETIC migration unchanged")
            self.assertEqual(runtime.stat().st_mode & 0o777, 0o600)
            self.assertNotIn(APP, output.getvalue())
            self.assertNotIn("SYNTHETIC-preserve-import", output.getvalue())
            api.assert_not_called()

    def test_app_update_invalid_confirmation_leaves_file_unchanged(self):
        with tempfile.TemporaryDirectory() as directory, \
                mock.patch.object(prepare.sys.stdin, "isatty", return_value=True), \
                mock.patch.object(prepare.getpass, "getpass", side_effect=[APP, "different"]):
            path = Path(directory) / "runtime.env"
            original = f"DB_URL=postgres://cybersim_app:synthetic-old@{CONFIG['database_host']}:5432/cybersim_lightsail_test\nIMPORT_PASSWORD=SYNTHETIC-preserve\n"
            path.write_text(original)
            path.chmod(0o600)
            with self.assertRaises(ValueError):
                prepare.update_app_password(CONFIG, Path(directory))
            self.assertEqual(path.read_text(), original)

    def test_clipboard_copy_uses_decoded_saved_password_without_output_or_file_changes(self):
        with tempfile.TemporaryDirectory() as directory, \
                mock.patch.object(prepare.sys, "platform", "darwin"), \
                mock.patch.object(prepare.subprocess, "run") as copy, \
                mock.patch.object(prepare.session, "aws") as api, \
                mock.patch("sys.stdout", new=io.StringIO()) as output:
            root = Path(directory)
            path = root / "runtime.env"
            content = f"DB_URL=postgres://cybersim_app:{quote(APP, safe='')}@{CONFIG['database_host']}:5432/cybersim_lightsail_test\nIMPORT_PASSWORD=SYNTHETIC-preserve\n"
            path.write_text(content)
            path.chmod(0o600)
            prepare.copy_app_password(CONFIG, root)
            copy.assert_called_once_with(["pbcopy"], input=APP, text=True, capture_output=True, check=True)
            self.assertEqual(path.read_text(), content)
            self.assertNotIn(APP, output.getvalue())
            api.assert_not_called()

    def test_clipboard_copy_is_dry_by_default(self):
        with mock.patch.object(sys, "argv", ["prepare-secrets.py", "--config", "synthetic.json", "--output-dir", "synthetic-output", "--copy-app-password"]), \
                mock.patch.object(prepare.session, "configuration", return_value=CONFIG), \
                mock.patch.object(prepare, "copy_app_password") as copy, \
                mock.patch("sys.stdout", new=io.StringIO()):
            prepare.main()
            copy.assert_not_called()

    def test_app_update_is_dry_by_default(self):
        with mock.patch.object(sys, "argv", ["prepare-secrets.py", "--config", "synthetic.json", "--output-dir", "synthetic-output", "--update-app-password"]), \
                mock.patch.object(prepare.session, "configuration", return_value=CONFIG), \
                mock.patch.object(prepare, "update_app_password") as update, \
                mock.patch("sys.stdout", new=io.StringIO()):
            prepare.main()
            update.assert_not_called()


if __name__ == "__main__":
    unittest.main()
