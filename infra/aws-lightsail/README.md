# Lightsail isolated trial

This directory contains an independent Terraform root and versioned runtime for
the running CyberSim trial alongside unchanged production Beanstalk. SSM access
is enrolled and public SSH is closed; Backend/Caddy, private test RDS and the
separate manual Amplify frontend are running. Full game/load/recovery acceptance
remains pending; production adoption/cutover are unapproved.

Start with the [deployment runbook](../../docs/aws-lightsail-deployment.md#fresh-install-sequence)
for a fresh host, and its [SSM companion](../../docs/aws-lightsail-session-manager.md)
for enrollment/trust/tunneling/closure. The
[migration plan](../../docs/plans/lightsail-migration.md) owns acceptance and
production approval gates; the UI repository owns system decisions/backlog.

- `test/`: fourteen managed resources; account/region/test-target guards,
  separate private local state, one 2 GB Ubuntu host/static IP/firewall, temporary
  private RDS, isolated Amplify app/branch and dedicated SSM role/policies.
- `runtime/`: bootstrap, Compose/Caddy, root-only release/enrollment tools,
  secret validation and restricted app-role SQL. Increment `host_generation`
  intentionally for new launch content; source edits do not update live files.
- `peering/`: separately reviewed shared regional prerequisite, outside the
  disposable state. Inspect existing peering; never undo it as trial cleanup.
- `../../scripts/lightsail/`: operator tools; `../../tests/lightsail/`: local
  synthetic verification, excluded from application images.

A fresh host needs `ssm_console_enrollment=true` temporarily for AWS-browser-only
registration. Verify native sessions, SSM-collected SSH host key and tunneled
staging, retire the activation, then inspect/apply firewall closure and persist
false. Routine SSH/SCP runs inside SSM with strict keys, not through a changing
VPN/public source-IP rule. No EC2 instance profile or static IAM user keys.

Keep state, plans, variables, secrets, access metadata and release archives in
the external private operator tree. Never initialize with the preserved EB
root's files or create a second state for existing resources. The retired EB
IaC/private state remain in `../aws-elasticbeanstalk/`; working production EB is
separate. App releases do not require Terraform applies.

The owner personally runs all applies and remote commands/transfers. No push,
publication, production mutation or cleanup is authorized by this documentation.
