# Lightsail evaluation — local implementation

This directory contains the isolated test Terraform root and versioned runtime
for a Lightsail evaluation alongside working production Beanstalk. The owner
provisioned the eleven trial resources, verified on 2026-11-13. Application
deployment awaits the prepared Session Manager migration/enrollment described in the operator guide.
Never initialize it using the Beanstalk root's private files.

The draft [migration plan](../../docs/plans/lightsail-migration.md) covers the
path from this preparation through isolated testing, production readiness,
cutover/rollback, and eventual Beanstalk cleanup. It records proposed acceptance
targets and the separate approvals required for live changes.

Use the [trial operator guide](../../docs/aws-lightsail-deployment.md) for actual
layout, local validation, state/secrets handling, artifact preparation, guarded
release commands, host maintenance/replacement, and the current cost estimate.
`test/` defines fourteen trial resources; three SSM IAM resources are proposed additions to the eleven already managed. Regional peering is a separately
approved [CLI prerequisite](peering/README.md), outside disposable state.

## Owner-reviewed scope — 2026-11-04

- One modest Linux instance, Docker Compose, Caddy HTTPS, and the existing
  backend with Socket.IO. Retain React hosting on Amplify and PostgreSQL on RDS.
- A separate, temporary private RDS test instance with independent credentials
  and synthetic data. Do not connect tests to production or change production
  database configuration.
- An isolated Amplify test frontend; the owner is comfortable creating a
  separate Amplify app for the experiment, so that is the proposed setup.
  App creation and deployment remain part of explicit live-trial approval.
  The requested test hostname is
  `lightsail.cybersim.app`; assign frontend and API hostnames explicitly before
  preparing DNS changes. Production frontend settings remain unchanged.
- Expected load is usually one active game with at most about twelve concurrent
  devices. Brief deliberate maintenance interruptions may be acceptable;
  recurring drops or noticeable reconnect delays during normal use are defects.
- Include application preparation for explicit migrations and correct game
  recovery after reconnect, with real restart/rejoin tests.
- Preserve the retired Beanstalk IaC in `../aws-elasticbeanstalk/`, including
  private state and variables. Lightsail must use independent private state.

## Proposed implementation

Start with a 2 GB Linux instance and build application images off-host. Keep
application releases separate from Terraform applies. Use restricted SSH and
operator delivery of secrets into a root-owned host file; do not give the host
static IAM user access keys or put secrets in Terraform user data or images.
SSM's scoped, root-owned managed-node identity is separate from application secrets.
These implementation details remain proposals pending validation and review.

Before preparing a plan, verify AWS identity, default-VPC peering and ownership,
RDS connectivity requirements, state arrangement, current bundle pricing,
operator SSH access, and separate test hostnames. Scope database ingress to the
instance's private address and account for replacement. Preserve shared peering
and all existing production resources.

The owner approved the isolated live trial and reserves Terraform applies for
personal execution. An initial post-apply plan matched AWS with zero drift;
the owner subsequently selected Session Manager. The prepared migration adds a
dedicated node role and replaces one trial host for secure enrollment. Routine
SSH is tunneled through SSM; temporary console-only access is closed after
verification. See [the SSM procedure](../../docs/aws-lightsail-session-manager.md)
for exact scope and owner-run commands. Earlier IP-based plans are superseded.
Track cross-repository status in
`CyberSim-UI/docs/cybersim-backlog.md`; live acceptance remains pending.

Local-only verification helpers live in `tests/lightsail/`; operator commands
remain in `scripts/lightsail/`. New trial state, access metadata, secrets, and
retained releases use the external private working directory documented in the
operator guide. Pass its state path to the local backend during initialization;
do not move the preserved EB files or silently switch an existing trial state.

The agent must not execute Terraform apply. Production migration, cutover,
cleanup, publication and external communications remain unauthorized. Isolated
trial operations follow approval A and its target/security checks.
