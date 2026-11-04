# CyberSim Terraform experiment — retired

The parallel Elastic Beanstalk experiment was torn down on **2026-10-27**.
Production remains on the separate `Cybersim-backend-env` environment.

This directory retains the experiment's configuration as historical reference.
**Running `terraform apply` would recreate the retired Beanstalk experiment.**
It does not implement an ECS/Fargate migration or manage production.

## Original scope

The experiment began on 2026-06-03 as an attempt to reproduce the existing
Beanstalk environment in Terraform. It created a separate EB application and
environment, load-balancer and backend security groups, and related network
rules. It reused the existing VPC, subnets, RDS database, certificate, and IAM
roles. The reused database meant it was not an isolated staging environment.

Cloudflare DNS, Amplify, RDS creation, Airtable, and deployment bundles were
outside this Terraform configuration's scope.

## Completed teardown — 2026-10-27

A refreshed destroy plan was reviewed and applied with explicit owner approval.
Terraform reported **0 added, 0 changed, 10 destroyed**:

- The `cybersim-tf-test-backend` application and
  `cybersim-tf-test-backend-env` environment.
- Two Terraform-managed experiment security groups.
- Six security-group rules, including only the experiment-specific ingress
  rule on the shared database security group.

Beanstalk also removed its experiment-owned stack resources. Follow-up AWS
checks confirmed the stack is `DELETE_COMPLETE`, the application and ALB are
absent, the instance is terminated, the scaling group is absent, and both
Terraform-managed security groups plus the EB-created experiment security
group are absent. The local Terraform state contains no resources.

AWS may still list the environment's historical record with status `Terminated`.
The older, separate `cybersim-backend-clean` environment was outside this
teardown's scope.

## Production and shared-resource verification

Read-only AWS and DNS checks before and after teardown established:

| Resource | Verified after teardown |
| --- | --- |
| Production EB | `Cybersim-backend-env` remains Ready / Green, running unchanged version `cybersim-2026-06-17v1` |
| Public API DNS | `api.cybersim.app` still points to `cybersim-backend-env.eba-ipwmqezu.us-east-1.elasticbeanstalk.com` |
| Production ALB | Same ALB and security groups; active, with a healthy production instance target |
| Shared VPC and subnets | Same VPC and all six subnets preserved |
| Shared RDS | `cybersim-prod-db` remains Available with the same resource identity |
| Shared TLS certificate | Same certificate remains Issued and attached to production's HTTPS listener |
| Database access | Production's independent PostgreSQL ingress rule retained; experiment rule removed |

The deleted RDS ingress rule was `sgr-094dbc49384055cd5`, sourced from experiment
group `sg-048f49e604f1cbdd1`. Production rule `sgr-0322ed0d2396f3db1`, sourced
from its instance group `sg-0da84f7944e46db1b`, was retained.

The preflight also confirmed separate production and experiment compute,
scaling, load-balancer, listener, target-group, security-group, application
version, and deployment-bundle resources. The experiment stack contained no
RDS, VPC, subnet, certificate, nested-stack, or custom-resource entries.

No application deployment, database migration, scenario import, live game, or
application smoke test was run. Verification used Terraform's reviewed plan
and apply result, local state, AWS control-plane queries, ALB target health,
and public DNS.

RDS has seven-day automated backup retention; deletion protection was disabled
at preflight and was not changed. The system backlog records that separate
hardening question.

## Next direction

The owner wants to move away from Beanstalk and does not currently require
horizontal scaling. On 2026-11-04 the owner authorized preparation of a parallel
Lightsail deployment: a single Linux instance running Caddy and the backend
with Docker Compose, retaining Amplify and private RDS. See
[`../aws-lightsail/README.md`](../aws-lightsail/README.md) for scope and the system
backlog in `CyberSim-UI/docs/cybersim-backlog.md` for next actions. This is an
evaluation, not approval to deploy or replace production.

## Directory and state preservation

This root moved from `infra/terraform/` to `infra/aws-elasticbeanstalk/` on
2026-11-04. The complete local directory, including ignored state, backup,
variables, and provider cache, moved with it. The current local state has zero
resource entries; its backup retains ten historical resource entries. No
Terraform state migration, refresh, plan, apply, or destroy was performed for
the rename. Existing configuration and provider lockfile were preserved.

Saved plans and private control-plane exports are local artifacts, not reusable
infrastructure definitions. They are excluded from version control. Keep any
existing local copies private; never reuse an old plan to deploy new work.

Keep `terraform.tfvars`, state files, state backups, and saved plans private;
they can contain secrets. Do not commit new generated plans or state artifacts.
