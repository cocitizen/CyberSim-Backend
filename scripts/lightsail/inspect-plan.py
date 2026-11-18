#!/usr/bin/env python3
"""Inspect private `terraform show -json` output for the initial trial plan."""
import json
from pathlib import Path
import sys

ALLOWED = {
    "aws_lightsail_key_pair.operator", "aws_lightsail_instance.backend",
    "aws_lightsail_instance_public_ports.backend", "aws_lightsail_static_ip.backend",
    "aws_lightsail_static_ip_attachment.backend", "aws_db_subnet_group.trial",
    "aws_security_group.database", "aws_vpc_security_group_ingress_rule.postgres",
    "aws_db_instance.trial", "aws_amplify_app.trial", "aws_amplify_branch.trial",
    "aws_iam_role.ssm_hybrid", "aws_iam_role_policy_attachment.ssm_core",
    "aws_iam_role_policy.ssm_no_parameters",
}

plan = json.load(sys.stdin) if sys.argv[1] == "-" else json.loads(Path(sys.argv[1]).read_text())
if plan.get("deferred_changes"):
    raise SystemExit("Plan has deferred changes; inspect it manually.")
managed = [r for r in plan.get("resource_changes", []) if r["mode"] == "managed"]
if not managed:
    raise SystemExit("No initial trial creates found; inspect the plan manually.")
if {resource["address"] for resource in managed} != ALLOWED:
    raise SystemExit("Plan does not contain the complete expected initial trial resource set.")
for resource in managed:
    if (resource["address"] not in ALLOWED or resource["change"]["actions"] != ["create"]
            or resource.get("importing") or resource["change"].get("importing")):
        raise SystemExit("Plan contains a change outside the initial create-only trial scope.")
print(f"Initial trial scope verified: {len(managed)} managed creates, zero updates/deletes/imports.")
for resource in managed:
    print(resource["address"])
