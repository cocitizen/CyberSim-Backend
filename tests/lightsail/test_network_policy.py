"""Check effective SSH access across the public and host firewalls, offline."""
import ipaddress
from pathlib import Path
import shlex
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[2]


class SshPolicy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        template = (ROOT / "infra/aws-lightsail/runtime/bootstrap.sh.tftpl").read_text()
        commands = [line for line in template.splitlines() if line.startswith("ufw ")]
        # Capture the real shell command arguments without invoking a firewall.
        result = subprocess.run(
            ["bash", "-c", "ufw() { printf '%s\\n' \"$*\"; }\n" + "\n".join(commands)],
            capture_output=True, text=True, check=True,
        )
        if "default deny incoming" not in result.stdout.splitlines():
            raise AssertionError("Host must deny unmatched inbound traffic")
        cls.rules = []
        for line in result.stdout.splitlines():
            parts = shlex.split(line)
            if len(parts) == 9 and parts[0] in ("allow", "deny"):
                if parts[1] == "from" and parts[3:] == ["to", "any", "port", "22", "proto", "tcp"]:
                    cls.rules.append((parts[0], ipaddress.ip_network(parts[2])))
        if not cls.rules:
            raise AssertionError("No host SSH rules captured")

    def host_allows(self, address):
        ip = ipaddress.ip_address(address)
        for action, network in self.rules:
            if ip.version == network.version and ip in network:
                return action == "allow"
        return False  # ufw default deny incoming

    def test_ssm_enrollment_has_no_direct_public_ssh_sources(self):
        main = (ROOT / "infra/aws-lightsail/test/main.tf").read_text()
        port = main.split('dynamic "port_info"', 1)[1].split("resource ", 1)[0]
        self.assertIn("var.ssm_console_enrollment ? [true] : []", port)
        self.assertRegex(port, r"(?m)^\s+cidrs\s*=\s*\[\]")
        self.assertRegex(port, r'cidr_list_aliases\s*=\s*\["lightsail-connect"\]')
        variables = (ROOT / "infra/aws-lightsail/test/variables.tf").read_text()
        flag = variables.split('variable "ssm_console_enrollment"', 1)[1].split("variable ", 1)[0]
        self.assertRegex(flag, r"default\s*=\s*false")

    def test_private_peered_ssh_is_denied_without_public_firewall(self):
        for address in ("10.0.0.1", "172.16.0.1", "172.26.0.55", "172.31.0.1", "192.168.1.1"):
            with self.subTest(address=address):
                self.assertFalse(self.host_allows(address))

    def test_ipv6_ssh_has_no_host_allow_rule(self):
        self.assertFalse(self.host_allows("2001:db8::1"))

    def test_changing_operator_ip_does_not_enter_bootstrap(self):
        template = (ROOT / "infra/aws-lightsail/runtime/bootstrap.sh.tftpl").read_text()
        main = (ROOT / "infra/aws-lightsail/test/main.tf").read_text()
        user_data = main.split("user_data =", 1)[1].split("lifecycle", 1)[0]
        self.assertNotIn("ssh_source_cidrs", user_data)
        self.assertNotIn("ssh_cidrs", template)


if __name__ == "__main__":
    unittest.main()
