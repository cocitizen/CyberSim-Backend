#!/usr/bin/env python3
"""Guarded Session Manager operations for the isolated trial; default is dry-run."""
import argparse
import base64
from datetime import datetime, timedelta, timezone
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import time

ACCOUNT = "592016371171"
REGION = "us-east-1"
ROLE = "cybersim-lightsail-test-ssm"


def aws_env():
    return {**os.environ, "AWS_PAGER": "", "AWS_EC2_METADATA_DISABLED": "true"}


def aws(service, operation, *args, missing=False):
    result = subprocess.run(
        ["aws", service, operation, "--region", REGION, "--output", "json",
         "--no-cli-pager", *args], capture_output=True, text=True, env=aws_env(),
    )
    if result.returncode:
        if missing and "InvocationDoesNotExist" in result.stderr:
            return None
        raise ValueError(f"AWS operation failed: {service} {operation}; raw output withheld")
    return json.loads(result.stdout) if result.stdout.strip() else {}


def configuration(path):
    value = json.loads(path.read_text())
    if (value.get("environment") != "test" or value.get("account_id") != ACCOUNT
            or value.get("region") != REGION
            or value.get("database_name") != "cybersim_lightsail_test"
            or value.get("api_hostname") != "api-lightsail.cybersim.app"
            or value.get("management_transport") != "ssm" or value.get("ssm_role_name") != ROLE
            or not isinstance(value.get("ssm_console_enrollment"), bool)
            or not re.fullmatch(r"cybersim-lightsail-test-[0-9]{2,4}", value.get("instance", ""))):
        raise ValueError("Configuration must identify the isolated SSM trial")
    if ipaddress.ip_address(value["host"]).version != 4:
        raise ValueError("Static IPv4 metadata required")
    ipaddress.ip_address(value["private_ip"])
    return value


def tags(config):
    return {"Project": "CyberSim", "Environment": "lightsail-test", "LightsailInstance": config["instance"]}


def verify_cloud(config):
    if aws("sts", "get-caller-identity")["Account"] != ACCOUNT:
        raise ValueError("Wrong AWS account")
    instance = aws("lightsail", "get-instance", "--instance-name", config["instance"])["instance"]
    if (instance["state"]["name"] != "running" or instance["privateIpAddress"] != config["private_ip"]
            or instance["publicIpAddress"] != config["host"]):
        raise ValueError("Lightsail metadata changed; refresh the operator configuration")
    db = aws("rds", "describe-db-instances", "--db-instance-identifier", "cybersim-lightsail-test")["DBInstances"][0]
    if (db["DBName"] != config["database_name"] or db["Endpoint"]["Address"] != config["database_host"]
            or db["PubliclyAccessible"]):
        raise ValueError("Private trial RDS metadata does not match")


def verify_node(config, node=None, activation=None):
    node = node or config.get("managed_node_id", "")
    if not re.fullmatch(r"mi-[a-f0-9]{17}", node):
        raise ValueError("Discover the registered trial managed-node ID first")
    info = aws("ssm", "describe-instance-information", "--filters", f"Key=InstanceIds,Values={node}")["InstanceInformationList"]
    if len(info) != 1:
        raise ValueError("Exactly one managed node required")
    value = info[0]
    actual = {x["Key"]: x["Value"] for x in aws("ssm", "list-tags-for-resource", "--resource-type", "ManagedInstance", "--resource-id", node)["TagList"]}
    if (value["PingStatus"] != "Online" or value["PlatformType"] != "Linux"
            or value["IPAddress"] != config["private_ip"]
            or value.get("IamRole", "").split("/")[-1] != ROLE
            or any(actual.get(k) != v for k, v in tags(config).items())
            or (activation and value.get("ActivationId") != activation)):
        raise ValueError("Managed-node identity, tags, role, IP or status do not match")
    return node


def private_file(path):
    if path.is_symlink() or (path.exists() and (not path.is_file() or path.stat().st_mode & 0o077)):
        raise ValueError("Private regular file permissions required")
    if any((parent / ".git").exists() for parent in path.resolve().parents):
        raise ValueError("Operator files must stay outside source checkouts")
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    if path.parent.stat().st_mode & 0o077:
        raise ValueError("Operator directory must be private (0700)")


def save_new(path, value):
    private_file(path)
    with path.open("x") as handle:
        os.chmod(path, 0o600)
        handle.write(json.dumps(value, indent=2) + "\n")


def ssh_options(known_hosts):
    return [
        "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=yes",
        "-o", f"UserKnownHostsFile={known_hosts.resolve()}",
        "-o", "ConnectTimeout=30",
        "-o", "ProxyCommand=aws ssm start-session --region us-east-1 --target %h "
              "--document-name AWS-StartSSHSession --parameters portNumber=%p",
    ]


def trust_key(config, known_hosts):
    node = verify_node(config)
    command = (
        'test "$(cat /etc/cybersim-environment)" = test && '
        'test "$(cat /opt/cybersim/lightsail-instance)" = ' + shlex.quote(config["instance"]) +
        " && cat /etc/ssh/ssh_host_ed25519_key.pub"
    )
    identifier = aws("ssm", "send-command", "--instance-ids", node, "--document-name", "AWS-RunShellScript",
                     "--parameters", json.dumps({"commands": [command]}),
                     "--timeout-seconds", "60")["Command"]["CommandId"]
    result = None
    for _ in range(60):
        result = aws("ssm", "get-command-invocation", "--command-id", identifier, "--instance-id", node, missing=True)
        if result and result["Status"] not in ("Pending", "InProgress", "Delayed"):
            break
        time.sleep(1)
    if not result or result["Status"] != "Success":
        raise ValueError("Authenticated host-key collection failed")
    parts = result["StandardOutputContent"].strip().split()
    if len(parts) not in (2, 3) or parts[0] != "ssh-ed25519":
        raise ValueError("Unexpected SSH host public key")
    blob = base64.b64decode(parts[1], validate=True)
    if len(blob) != 51 or blob[:19] != b"\x00\x00\x00\x0bssh-ed25519\x00\x00\x00\x20":
        raise ValueError("Malformed Ed25519 public key")
    entry = node + " " + " ".join(parts[:2])
    private_file(known_hosts)
    existing = known_hosts.read_text().splitlines() if known_hosts.exists() else []
    found = [line for line in existing if line.split() and line.split()[0] == node]
    if found and any(line != entry for line in found):
        raise ValueError("Existing trusted key differs; explicit owner review required")
    if not found:
        with known_hosts.open("a") as handle:
            os.chmod(known_hosts, 0o600)
            handle.write(entry + "\n")
    print("Authenticated SSM host-key fingerprint: SHA256:" +
          base64.b64encode(hashlib.sha256(blob).digest()).decode().rstrip("="))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["enrollment", "discover", "connect", "trust", "status", "retire-enrollment"])
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--enrollment-file", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--known-hosts", type=Path)
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args()
    config = configuration(args.config)
    print(f"Trial SSM action: {args.action}; instance: {config['instance']}; execute={args.execute}")
    if not args.execute:
        print("No AWS calls or remote actions performed.")
        return
    os.umask(0o077)
    verify_cloud(config)
    if args.action == "enrollment":
        if not args.enrollment_file or not config.get("ssm_console_enrollment"):
            raise ValueError("Enrollment requires a private output file and reviewed console enrollment mode")
        private_file(args.enrollment_file)
        if args.enrollment_file.exists():
            raise ValueError("Refusing to overwrite an enrollment file")
        arn = aws("iam", "get-role", "--role-name", ROLE)["Role"]["Arn"]
        if arn != f"arn:aws:iam::{ACCOUNT}:role/{ROLE}":
            raise ValueError("Unexpected hybrid service role")
        ports = aws("lightsail", "get-instance-port-states", "--instance-name", config["instance"])["portStates"]
        ssh = [port for port in ports if port["fromPort"] == 22 and port["toPort"] == 22]
        if (len(ssh) != 1 or ssh[0].get("cidrs") or ssh[0].get("ipv6Cidrs")
                or ssh[0].get("cidrListAliases") != ["lightsail-connect"]):
            raise ValueError("Reviewed AWS-console-only enrollment access must be active")
        request = {
            "DefaultInstanceName": config["instance"], "IamRole": ROLE, "RegistrationLimit": 1,
            "Description": "Isolated CyberSim trial enrollment",
            "ExpirationDate": (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat(),
            "Tags": [{"Key": k, "Value": v} for k, v in tags(config).items()],
        }
        # Reserve the private file before creating a one-time credential.
        with args.enrollment_file.open("x") as handle:
            os.chmod(args.enrollment_file, 0o600)
            activation = aws("ssm", "create-activation", "--cli-input-json", json.dumps(request))
            handle.write(json.dumps({**activation, "instance": config["instance"],
                                     "account_id": ACCOUNT, "region": REGION,
                                     "expires_at": request["ExpirationDate"]}, indent=2) + "\n")
        print("One-node, one-hour activation saved privately:", args.enrollment_file)
    elif args.action == "discover":
        if not args.enrollment_file or not args.output:
            raise ValueError("Discovery needs the private enrollment file and a new output path")
        private_file(args.enrollment_file)
        activation = json.loads(args.enrollment_file.read_text())
        if (activation.get("instance") != config["instance"] or activation.get("account_id") != ACCOUNT
                or activation.get("region") != REGION
                or not re.fullmatch(r"[a-f0-9-]{36}", activation.get("ActivationId", ""))):
            raise ValueError("Enrollment metadata does not identify this trial host")
        nodes = aws("ssm", "describe-instance-information", "--filters",
                    "Key=ActivationIds,Values=" + activation["ActivationId"])["InstanceInformationList"]
        if len(nodes) != 1:
            raise ValueError("Exactly one node must have used this activation")
        node = verify_node(config, nodes[0]["InstanceId"], activation["ActivationId"])
        save_new(args.output, {**config, "managed_node_id": node,
                               "ssm_agent_version": nodes[0].get("AgentVersion")})
        print("Verified trial managed node:", node)
    elif args.action == "trust":
        if not args.known_hosts:
            raise ValueError("A private known-hosts output path is required")
        trust_key(config, args.known_hosts)
    elif args.action == "retire-enrollment":
        if not args.enrollment_file:
            raise ValueError("The original private enrollment file is required")
        private_file(args.enrollment_file)
        activation = json.loads(args.enrollment_file.read_text())
        if (activation.get("instance") != config["instance"] or activation.get("account_id") != ACCOUNT
                or activation.get("region") != REGION
                or not re.fullmatch(r"[a-f0-9-]{36}", activation.get("ActivationId", ""))):
            raise ValueError("Enrollment metadata does not identify this host")
        verify_node(config, activation=activation["ActivationId"])
        aws("ssm", "delete-activation", "--activation-id", activation["ActivationId"])
        args.enrollment_file.unlink()
        print("Enrollment activation retired; the registered node remains active.")
    else:
        node = verify_node(config)
        if args.action == "status":
            print("Verified trial node online:", node)
        else:
            subprocess.run(["aws", "ssm", "start-session", "--region", REGION, "--target", node],
                           check=True, env=aws_env())


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, subprocess.SubprocessError):
        raise SystemExit("Trial Session Manager operation failed; no raw command output or credentials displayed.")
