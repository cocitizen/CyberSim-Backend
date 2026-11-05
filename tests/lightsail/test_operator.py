"""Safety checks for operator-delivered trial configuration; synthetic values only."""
import importlib.util
from pathlib import Path
from types import SimpleNamespace
import unittest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("trial_secrets", ROOT / "infra/aws-lightsail/runtime/check-secrets.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class SecretFile:
    def __init__(self, text, uid=0, mode=0o600):
        self.text, self.uid, self.mode = text, uid, mode

    def stat(self):
        return SimpleNamespace(st_uid=self.uid, st_mode=self.mode)

    def read_text(self):
        return self.text


class TrialTargets(unittest.TestCase):
    def setUp(self):
        self.host = "synthetic-test.rds.amazonaws.com"
        self.url = f"postgres://cybersim_app:synthetic-only@{self.host}/cybersim_lightsail_test"
        self.text = f"DB_URL={self.url}\nIMPORT_PASSWORD=synthetic-admin-only\n"

    def test_valid_test_target(self):
        module.check(SecretFile(self.text), "runtime", self.host)

    def test_wrong_host_never_passes_as_trial(self):
        with self.assertRaises(ValueError):
            module.check(SecretFile(self.text), "runtime", "a-different-database.rds.amazonaws.com")

    def test_wrong_database_or_owner_role_rejected(self):
        for before, after in (("/cybersim_lightsail_test", "/production"), ("cybersim_app:", "cybersim_owner:")):
            with self.assertRaises(ValueError):
                module.check(SecretFile(self.text.replace(before, after)), "runtime", self.host)

    def test_url_ssl_override_rejected(self):
        with self.assertRaises(ValueError):
            module.check(SecretFile(self.text.replace(self.url, self.url + "?sslmode=disable")), "runtime", self.host)

    def test_permissions_and_owner_required(self):
        for file in (SecretFile(self.text, uid=1000), SecretFile(self.text, mode=0o644)):
            with self.assertRaises(ValueError):
                module.check(file, "runtime", self.host)

    def test_duplicate_and_unexpected_settings_rejected(self):
        for text in (self.text + "DB_URL=duplicate\n", self.text + "MIGRATE_ON_START=true\n"):
            with self.assertRaises(ValueError):
                module.check(SecretFile(text), "runtime", self.host)


if __name__ == "__main__":
    unittest.main()
