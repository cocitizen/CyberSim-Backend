# Backend infrastructure

Each deployment approach has an independent Terraform root and state. Do not
copy or reuse state, variables, saved plans, or credentials between them.

| Directory | Status and scope |
| --- | --- |
| [`aws-elasticbeanstalk/`](aws-elasticbeanstalk/README.md) | Retired parallel Beanstalk experiment; preserved definitions and private local state. Does not manage working production. |
| [`aws-lightsail/`](aws-lightsail/README.md) | Running isolated trial: SSM enrolled, public SSH closed, Backend/Caddy, private test RDS and separate Amplify frontend deployed. Full game/recovery acceptance and production adoption pending. |

The draft [Lightsail migration plan](../docs/plans/lightsail-migration.md)
defines the phased evaluation, production cutover, rollback, and retirement
criteria. Live changes require explicit approval at each relevant point.
The [trial operator guide](../docs/aws-lightsail-deployment.md) documents actual
commands, validation limits, and the separate shared-peering step.

The Beanstalk root previously lived at `infra/terraform/`. Its directory was
renamed in full, preserving ignored local files. No infrastructure was applied.

Working production remains the separately managed Beanstalk environment.
Amplify, production DNS, RDS, and shared network resources must not be changed
as a side effect of preparing the Lightsail evaluation.

System decisions and backlog are maintained in CyberSim-UI. Companion work in
both repositories uses the local branch `codex/lightsail-deployment`; no pull
requests have been created and nothing has been pushed.
