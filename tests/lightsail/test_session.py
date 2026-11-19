"""Synthetic Session Manager identity, secret-handling and tunnel safety checks."""
import base64
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, ROOT / path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


session = load("trial_session", "scripts/lightsail/session.py")
enroll = load("trial_enroll", "infra/aws-lightsail/runtime/enroll-ssm.py")
with mock.patch.dict(sys.modules, {"session": session}):
    release = load("trial_release", "scripts/lightsail/release.py")
NODE = "mi-0123456789abcdef0"
CONFIG = {
    "account_id": "592016371171", "region": "us-east-1", "environment": "test",
    "management_transport": "ssm", "ssm_role_name": session.ROLE,
    "ssm_console_enrollment": False, "managed_node_id": NODE,
    "instance": "cybersim-lightsail-test-02", "host": "203.0.113.10",
    "private_ip": "172.26.0.55", "database_name": "cybersim_lightsail_test",
    "database_host": "synthetic.rds.amazonaws.com", "api_hostname": "api-lightsail.cybersim.app",
}


class SessionSafety(unittest.TestCase):
    def test_aws_errors_report_safe_code_without_raw_secret_output(self):
        canary = "SYNTHETIC-NOT-A-REAL-CREDENTIAL"
        for detail, expected in (
            ("An error occurred (ExpiredToken) " + canary, "ExpiredToken"),
            ("An error occurred (AccessDeniedException) " + canary, "AccessDeniedException"),
            ("Unable to locate credentials " + canary, "credentials unavailable"),
            ("Could not connect to the endpoint URL: " + canary, "endpoint or proxy connection failed"),
            ("An error occurred (" + canary + ")", "AWS CLI request failed"),
        ):
            with self.subTest(expected=expected), mock.patch.object(session.subprocess, "run", return_value=SimpleNamespace(
                returncode=1, stdout=canary, stderr=detail,
            )):
                with self.assertRaises(session.SafeError) as error:
                    session.aws("sts", "get-caller-identity")
                self.assertIn(expected, str(error.exception))
                self.assertNotIn(canary, str(error.exception))

    def test_node_guard_reports_specific_failure_without_untrusted_metadata(self):
        info = {"InstanceId": NODE, "PingStatus": "ConnectionLost", "PlatformType": "Linux",
                "IPAddress": CONFIG["private_ip"], "IamRole": session.ROLE}
        with mock.patch.object(session, "aws", side_effect=self.fake_aws(info)):
            with self.assertRaisesRegex(session.SafeError, "node is not Online"):
                session.verify_node(CONFIG)

    def test_production_or_direct_ssh_configuration_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.json"
            for key, value in (("environment", "production"), ("account_id", "000000000000"),
                               ("management_transport", "ssh"), ("instance", "production"),
                               ("ssm_role_name", "Administrator"), ("ssm_console_enrollment", "true")):
                with self.subTest(key=key):
                    path.write_text(json.dumps({**CONFIG, key: value}))
                    with self.assertRaises(ValueError):
                        session.configuration(path)

    def fake_aws(self, info=None, tags=None):
        info = info or {"InstanceId": NODE, "PingStatus": "Online", "PlatformType": "Linux",
                        "IPAddress": CONFIG["private_ip"], "IamRole": session.ROLE}
        tag_values = tags if tags is not None else session.tags(CONFIG)

        def call(service, operation, *args, **kwargs):
            if operation == "describe-instance-information":
                return {"InstanceInformationList": [info]}
            if operation == "list-tags-for-resource":
                return {"TagList": [{"Key": k, "Value": v} for k, v in tag_values.items()]}
            raise AssertionError("Unexpected AWS operation")
        return call

    def test_wrong_node_identity_never_passes(self):
        normal = {"InstanceId": NODE, "PingStatus": "Online", "PlatformType": "Linux",
                  "IPAddress": CONFIG["private_ip"], "IamRole": session.ROLE}
        for key, value in (("IPAddress", "172.31.0.1"), ("IamRole", "ProductionRole"),
                           ("PingStatus", "ConnectionLost"), ("PlatformType", "Windows")):
            with self.subTest(key=key), mock.patch.object(session, "aws", side_effect=self.fake_aws({**normal, key: value})):
                with self.assertRaises(ValueError):
                    session.verify_node(CONFIG)
        with mock.patch.object(session, "aws", side_effect=self.fake_aws(tags={"Environment": "production"})):
            with self.assertRaises(ValueError):
                session.verify_node(CONFIG)

    def test_matching_node_and_tags_pass(self):
        with mock.patch.object(session, "aws", side_effect=self.fake_aws()):
            self.assertEqual(session.verify_node(CONFIG), NODE)
        with self.assertRaises(ValueError):
            session.verify_node({**CONFIG, "managed_node_id": "mi-invalid;sh"})

    def test_operator_files_are_private_and_outside_git(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            output = root / "activation.json"
            session.save_new(output, {"synthetic": True})
            self.assertEqual(output.stat().st_mode & 0o777, 0o600)
            with self.assertRaises(FileExistsError):
                session.save_new(output, {})
            (root / ".git").mkdir()
            with self.assertRaises(ValueError):
                session.save_new(root / "never-in-repo.json", {})

    def test_proxy_keeps_strict_host_checks_and_ssm_transport(self):
        options = session.ssh_options(Path("/private/synthetic_known_hosts"))
        self.assertIn("StrictHostKeyChecking=yes", options)
        self.assertIn("BatchMode=yes", options)
        proxy = next(value for value in options if value.startswith("ProxyCommand="))
        self.assertIn("aws ssm start-session", proxy)
        self.assertIn("AWS-StartSSHSession", proxy)
        self.assertNotIn("StrictHostKeyChecking=no", options)

    def test_dry_run_never_contacts_aws(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.json"
            path.write_text(json.dumps(CONFIG))
            with mock.patch.object(sys, "argv", ["session.py", "enrollment", "--config", str(path)]), \
                    mock.patch.object(session, "aws") as aws, mock.patch("sys.stdout", new=io.StringIO()):
                session.main()
                aws.assert_not_called()

    def test_release_targets_managed_node_not_public_ip(self):
        for action in ("status", "remove-migration-secret"):
            with self.subTest(action=action), tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "config.json"
                known = Path(directory) / "known_hosts"
                path.write_text(json.dumps(CONFIG))
                known.write_text("synthetic")
                with mock.patch.object(sys, "argv", [
                    "release.py", action, "--config", str(path), "--known-hosts", str(known), "--execute",
                ]), mock.patch.object(session, "verify_cloud") as cloud, \
                        mock.patch.object(session, "verify_node", return_value=NODE) as node, \
                        mock.patch.object(release.subprocess, "run") as run, \
                        mock.patch("sys.stdout", new=io.StringIO()):
                    release.main()
                    cloud.assert_called_once()
                    node.assert_called_once()
                    run.assert_called_once()
                    command = run.call_args.args[0]
                    self.assertIn("ubuntu@" + NODE, command)
                    self.assertNotIn("ubuntu@" + CONFIG["host"], command)
                    self.assertTrue(command[-1].endswith("release.sh " + action))

    def test_runtime_probe_uses_verified_ssm_and_streams_read_only_code_without_secret_upload(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.json"
            known = Path(directory) / "known_hosts"
            path.write_text(json.dumps(CONFIG))
            known.write_text("synthetic")
            with mock.patch.object(sys, "argv", ["release.py", "probe-db", "--config", str(path),
                    "--known-hosts", str(known), "--commit", "1" * 40, "--execute"]), \
                    mock.patch.object(session, "verify_cloud") as cloud, \
                    mock.patch.object(session, "verify_node", return_value=NODE) as node, \
                    mock.patch.object(release.subprocess, "run") as run, \
                    mock.patch("sys.stdout", new=io.StringIO()):
                release.main()
                cloud.assert_called_once()
                node.assert_called_once()
                run.assert_called_once()
                command = run.call_args.args[0]
                self.assertIn("ubuntu@" + NODE, command)
                self.assertIn("run --rm --no-deps -T backend node -", command[-1])
                self.assertTrue(command[-1].endswith("node - " + CONFIG["database_host"]))
                self.assertNotIn("migrate", command[-1])
                self.assertNotIn("--service-ports", command[-1])
                self.assertIn("BEGIN READ ONLY", run.call_args.kwargs["input"])
                self.assertIn("cybersim_app", run.call_args.kwargs["input"])

    def test_enrollment_keeps_installed_agent_and_signature_checks(self):
        with tempfile.TemporaryDirectory() as directory, \
                mock.patch.object(enroll, "verified_installer", return_value=Path(directory) / "installer") as verify, \
                mock.patch.object(enroll.subprocess, "run", return_value=SimpleNamespace(returncode=0)) as run:
            enroll.register("SYNTHETIC-ONLY", "00000000-0000-0000-0000-000000000000", Path(directory))
            verify.assert_called_once_with(Path(directory))
            command = run.call_args.args[0]
            self.assertIn("-register", command)
            self.assertNotIn("-version", command)
            self.assertNotIn("-downgrade", command)
            self.assertNotIn("-skip-signature-validation", command)
            self.assertTrue(run.call_args.kwargs["capture_output"])

    def test_installer_failure_does_not_echo_activation(self):
        canary = "SYNTHETIC-ACTIVATION-ONLY"
        with tempfile.TemporaryDirectory() as directory, \
                mock.patch.object(enroll, "verified_installer", return_value=Path(directory) / "installer"), \
                mock.patch.object(enroll.subprocess, "run",
                                  return_value=SimpleNamespace(returncode=1, stdout=canary, stderr=canary)):
            with self.assertRaises(ValueError) as error:
                enroll.register(canary, "00000000-0000-0000-0000-000000000000", Path(directory))
            self.assertNotIn(canary, str(error.exception))

    def test_invalid_installer_signature_never_executes(self):
        calls = []

        def run(command, **kwargs):
            calls.append(command)
            if "--verify" in command:
                raise subprocess.CalledProcessError(1, command)
            return SimpleNamespace(returncode=0)

        with tempfile.TemporaryDirectory() as directory, \
                mock.patch.object(enroll, "download"), mock.patch.object(enroll.subprocess, "run", side_effect=run):
            with self.assertRaises(subprocess.CalledProcessError):
                enroll.register("SYNTHETIC-ONLY", "00000000-0000-0000-0000-000000000000", Path(directory))
            self.assertTrue(all(command[0] == "gpg" for command in calls))

    def test_host_key_is_obtained_through_authenticated_ssm(self):
        blob = b"\x00\x00\x00\x0bssh-ed25519\x00\x00\x00\x20" + bytes(range(32))
        public = "ssh-ed25519 " + base64.b64encode(blob).decode()

        def aws(service, operation, *args, **kwargs):
            if operation == "send-command":
                self.assertIn("AWS-RunShellScript", args)
                self.assertIn(NODE, args)
                return {"Command": {"CommandId": "synthetic-command"}}
            if operation == "get-command-invocation":
                return {"Status": "Success", "StandardOutputContent": public + "\n"}
            raise AssertionError("Unexpected AWS call")

        with tempfile.TemporaryDirectory() as directory, \
                mock.patch.object(session, "verify_node", return_value=NODE), \
                mock.patch.object(session, "aws", side_effect=aws), mock.patch("sys.stdout", new=io.StringIO()):
            known = Path(directory) / "known_hosts"
            session.trust_key(CONFIG, known)
            self.assertEqual(known.read_text().strip(), NODE + " " + public)
            session.trust_key(CONFIG, known)
            self.assertEqual(len(known.read_text().splitlines()), 1)
            known.write_text(NODE + " ssh-ed25519 DIFFERENT\n")
            with self.assertRaises(ValueError):
                session.trust_key(CONFIG, known)

    def test_empty_aws_response_is_valid_for_activation_cleanup(self):
        with mock.patch.object(session.subprocess, "run",
                               return_value=SimpleNamespace(returncode=0, stdout="", stderr="")):
            self.assertEqual(session.aws("ssm", "delete-activation"), {})

    def test_activation_cleanup_checks_node_before_deletion(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config = root / "config.json"
            activation = root / "activation.json"
            config.write_text(json.dumps(CONFIG))
            session.save_new(activation, {
                "ActivationId": "00000000-0000-0000-0000-000000000000",
                "ActivationCode": "SYNTHETIC-ONLY", "instance": CONFIG["instance"],
                "account_id": session.ACCOUNT, "region": session.REGION,
            })
            argv = ["session.py", "retire-enrollment", "--execute", "--config", str(config),
                    "--enrollment-file", str(activation)]
            with mock.patch.object(sys, "argv", argv), mock.patch.object(session, "verify_cloud"), \
                    mock.patch.object(session, "verify_node", side_effect=ValueError("mismatch")), \
                    mock.patch.object(session, "aws") as aws, mock.patch("sys.stdout", new=io.StringIO()):
                with self.assertRaises(ValueError):
                    session.main()
                aws.assert_not_called()
                self.assertTrue(activation.exists())


if __name__ == "__main__":
    unittest.main()
