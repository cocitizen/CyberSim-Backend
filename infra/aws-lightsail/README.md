# Lightsail evaluation — preparation only

This directory reserves a separate infrastructure root for a Terraform-managed
Lightsail evaluation alongside the working, manually managed Beanstalk system.
No Lightsail Terraform configuration or deployment workflow has been implemented
yet. Do not initialize this directory using the Beanstalk root's private files.

The draft [migration plan](../../docs/aws-lightsail-migration-plan.md) covers the
path from this preparation through isolated testing, production readiness,
cutover/rollback, and eventual Beanstalk cleanup. It records proposed acceptance
targets and the separate approvals required for live changes.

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
persistent AWS credentials or put secrets in Terraform user data or images.
These implementation details remain proposals pending validation and review.

Before preparing a plan, verify AWS identity, default-VPC peering and ownership,
RDS connectivity requirements, state arrangement, current bundle pricing,
operator SSH access, and separate test hostnames. Scope database ingress to the
instance's private address and account for replacement. Preserve shared peering
and all existing production resources.

Next: complete the plan's phase 1 baseline/input inventory, then implement
isolated Terraform, repeatable bootstrap and release scripts, Compose/Caddy,
migrations/reconnect preparation, local validation, and the detailed operating
runbook. Keep implementation evidence here and track cross-repository status in
`CyberSim-UI/docs/cybersim-backlog.md`.

No AWS applies, deployment, uploads, DNS changes, production migrations, traffic
cutover, publication, or external communications are authorized. Prepare concrete
plans and changes for explicit owner approval before those actions.
