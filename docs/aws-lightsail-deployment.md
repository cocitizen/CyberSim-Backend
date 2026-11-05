# Lightsail trial operator guide

**Status, 2026-11-05:** local implementation and verification; no AWS resources
provisioned, peering enabled, uploads performed, or deployments made. Commands
that change AWS, DNS, a remote host, or a database require the live-trial approval
in the [migration plan](plans/lightsail-migration.md). This guide is trial-only;
the scripts intentionally reject production targets.

## Layout and boundaries

| Path | Purpose |
| --- | --- |
| [`../infra/aws-lightsail/test/`](../infra/aws-lightsail/test/main.tf) | Independent local Terraform state for eleven new trial resources: Lightsail key/host/firewall/static IP/attachment, private test RDS/subnet group/security group/ingress, Amplify app/branch. |
| [`../infra/aws-lightsail/peering/`](../infra/aws-lightsail/peering/README.md) | Separately approved regional peering procedure, outside disposable Terraform state; provider 5.100.0 does not model this Lightsail operation. |
| [`../infra/aws-lightsail/runtime/`](../infra/aws-lightsail/runtime/compose.yaml) | Versioned bootstrap, Compose/Caddy, guarded host release tool, secret-file validation, and trial database role SQL. |
| [`../scripts/lightsail/`](../scripts/lightsail/release.py) | Read-only inventory, local build/layer checks, plan inspection, and SSH release client. |
| `CyberSim-UI/scripts/lightsail-frontend.py` | Build a pinned static trial frontend, then explicitly upload only to the separate trial Amplify app after approval. |
| [`../infra/aws-elasticbeanstalk/`](../infra/aws-elasticbeanstalk/README.md) | Preserved retired EB experiment. Never reuse its private state, variables, or saved plans here. Working production EB is separate. |

The production API, frontend configuration, RDS, and existing shared network
resources remain outside the new Terraform state. There is no production root
or production-capable release command yet; production preparation follows trial
acceptance and approval B. Cross-repository work uses local branch
`codex/lightsail-deployment` in Backend and UI; no pushes or PRs have been made.

## Verified baseline and cost

Read-only AWS control-plane inspection on 2026-11-04 confirmed the expected
account/region and default VPC, private PostgreSQL 17.9 RDS on `db.t4g.micro`,
and Ready/Green working production EB on release `cybersim-2026-06-17v1`.
The older `cybersim-backend-clean` environment also exists and is outside this
work. No production database connection or migration inspection was performed.
Lightsail peering is disabled; no VPC peering connections were returned.

An authenticated initial plan reported **11 creates, 0 changes, 0 destroys**.
`inspect-plan.py` checked the complete expected resource set and create-only
scope. That plan used an ephemeral public key and `203.0.113.10/32`, a reserved
documentation address. It is a review example, **not deployable access**. Supply
the real operator public key/CIDRs and regenerate the plan for approval A.
Source changes after planning also require a new plan.

| New trial item | Estimated monthly base, USD |
| --- | ---: |
| Lightsail `small_3_0`: 2 GB RAM, 2 vCPUs, 60 GB, IPv4 | 12.00 |
| Temporary RDS `db.t4g.micro`, Single-AZ: $0.016/hour × 730 hours | 11.68 |
| 20 GB RDS gp3 storage: $0.115/GB-month | 2.30 |
| One RDS-managed master secret | 0.40 |
| **Core trial estimate** | **26.38** |

The bundle and RDS rates were checked through AWS metadata/Pricing API on
2026-11-04; the secret rate is from [AWS Secrets Manager pricing](https://aws.amazon.com/secrets-manager/pricing/).
This excludes Amplify hosting/storage/transfer, secret API calls, backup/snapshot
overages, any cross-AZ/network charges, taxes, and the unchanged production bill.
Trial RDS is a temporary extra. An attached static IP adds no separate Lightsail
charge; this root creates no host snapshots, ALB, NAT gateway, registry, or paid
monitoring agent. Verify billing after a short live trial rather than assuming
free-tier eligibility. Future production compute starts at $12/month while
existing production RDS/Amplify remain; savings require eventual EB/ALB cleanup.

## Local preparation and plan review

1. Resolve the production-dependency audit follow-up and review all source changes.
   Choose the real SSH public key and narrow IPv4 administrator CIDRs. Private
   keys stay with the operator/SSH agent and never enter Terraform.
2. Initialize `infra/aws-lightsail/test/` with its committed provider lockfile.
   Default state is local and private. Keep state/variables/plans backed up in
   secure operator-controlled storage; do not commit or mix them with EB state.
   If an established remote backend is adopted, migrate only this root's state
   in an explicitly reviewed operation.
3. Copy `terraform.tfvars.example` privately and replace both access placeholders.
   Plan the new root, then inspect its private JSON output. For example, from
   Backend:

   ```bash
   terraform -chdir=infra/aws-lightsail/test init
   terraform -chdir=infra/aws-lightsail/test fmt -check
   terraform -chdir=infra/aws-lightsail/test validate
   terraform -chdir=infra/aws-lightsail/test plan -out=tfplan
   terraform -chdir=infra/aws-lightsail/test show -json tfplan | python3 scripts/lightsail/inspect-plan.py -
   ```

   Set a private shell umask before writing state/plans. The inspector is for the
   initial create-only plan; later maintenance/replacement plans require their
   own human review. Unknown new host/private IP and RDS endpoint values are
   expected. Production/shared resource updates, deletes, or imports are not.
4. Prepare clean Backend and UI artifacts locally after committing reviewed code:

   ```bash
   python3 scripts/lightsail/build.py --output /private/tmp/cybersim-backend-release
   ```

   From UI, with existing dependencies installed:

   ```bash
   python3 scripts/lightsail-frontend.py build --output /private/tmp/cybersim-frontend-release
   ```

   Use fresh output directories. Backend builds use an allowlisted temporary
   context, the actual `.dockerignore`, synthetic private-file canaries, layer
   inspection, a pinned base digest, and a non-root check. Archives include an
   image ID, checksum, architecture, and source revision. Dirty verification
   artifacts made with `--allow-dirty-for-check` cannot be staged. The UI helper
   builds a clean Git export without local `.env` files, reuses installed CRA,
   and sets only the test API/scenario values. Neither helper uploads anything.
5. Present the exact plan, artifacts, peering procedure, DNS changes, operator
   access, cost/lifetime, audit disposition, and acceptance checks for approval A.

The isolated Amplify app uses manual static deployments rather than a Git
connection. That avoids putting a Git token in Terraform or triggering a build
on push. Its branch is `lightsail`, so the default Amplify URL and the proposed
`lightsail.cybersim.app` both select the `lightsail` test scenario. This is a
reversible trial choice; production Amplify remains unchanged.
[AWS manual-deployment guidance](https://docs.aws.amazon.com/amplify/latest/userguide/manual-deploys.html)

## Local verification evidence (2026-11-05)

Backend implementation `056a3a6` and companion UI `35c7ab7` passed lint, the
staged secret scan, 144 Backend tests, 26 UI tests, six Python guard tests,
rendered bootstrap/release shell syntax, Python syntax, and changed Markdown
links. Terraform validation and the refreshed authenticated example plan passed;
the inspector confirmed exactly eleven creates and zero updates/deletes/imports.

Clean-source artifacts are local only, in
`/private/tmp/cybersim-lightsail-candidate` (backend archive/manifest) and
`/private/tmp/cybersim-lightsail-frontend-candidate` (frontend archive/manifest).
The backend image passed private-file canary checks across all image layers and
a non-root check. The final image ran through the actual Compose/Caddy config
against disposable synthetic TLS PostgreSQL: polling/WebSocket create, start,
pause, and finish; restricted serving role; CORS and forwarded-header boundaries;
disabled startup migrations; restart readiness; and credential-canary exclusion
from proxy error logs all passed. Actual UI GameStore checks passed reconnect,
room rejoin, snapshot refresh, subsequent updates, missing-game recovery, and a
short twelve-client broadcast test. Owned disposable containers/volumes were
removed. Existing local environment files and production data were not used.

These are local integration checks, not live acceptance. ShellCheck was not
available. AWS bootstrap, private peering/RDS access, public ACME, remote release
and rollback, host replacement, Amplify browser workflows, sustained load, and
the proposed observation period still require an approved deployment. Seven
production dependency audit findings remain for separate applicability and
remediation review before the public trial. Temporary artifact paths are not
durable backups; rebuild from the recorded implementation commits if needed.

## Approved first provisioning and database setup

Only after approval A:

1. Recheck identity/peering and perform only the separately reviewed
   [regional peering step](../infra/aws-lightsail/peering/README.md). Confirm its
   resulting routes. Never tie shared peering removal to trial destruction.
2. Apply only the newly approved trial plan. Wait for RDS and host bootstrap;
   a Terraform-created instance is not proof cloud-init finished. Inspect
   cloud-init status and `/opt/cybersim/bootstrap-packages.txt` through verified
   SSH. Confirm the host is amd64 and its firewall admits only HTTP/HTTPS and
   the approved SSH sources. The backend port is not published; IPv6 is disabled.
3. Save the public deployment metadata privately, for example:

   ```bash
   terraform -chdir=infra/aws-lightsail/test output -json deployment > infra/aws-lightsail/test/deployment.json
   ```

   Verify the SSH host key through a trusted AWS/console channel and place it
   in a private known-hosts file. The release client uses strict checking and
   batch authentication through the existing SSH agent; it never accepts an
   unknown host key automatically.
4. Prepare two local mode-0600, single-line env files outside the checkout.
   Do not shell-source them, shell-quote values, or paste real values into chat,
   command history, documentation, or reports. Percent-encode URL passwords.

   Runtime file (dedicated app role):

   ```dotenv
   DB_URL=postgres://cybersim_app:URL_ENCODED_PASSWORD@TEST_RDS_ENDPOINT:5432/cybersim_lightsail_test
   IMPORT_PASSWORD=REPLACE_WITH_RANDOM_TRIAL_ADMIN_SECRET
   ```

   Temporary migration file (RDS owner):

   ```dotenv
   DB_URL=postgres://cybersim_owner:URL_ENCODED_CURRENT_OWNER_PASSWORD@TEST_RDS_ENDPOINT:5432/cybersim_lightsail_test
   ```

   Retrieve the RDS-managed master secret only through the authenticated
   operator's approved private process. No secret-value Terraform data source
   or permanent host AWS credential is used. Master credentials may rotate;
   retrieve the current value for later operations. Runtime role rotation and
   secure off-host recovery copies are operator responsibilities.
5. Stage the reviewed Backend artifact and deliver both secret files with
   `release.py`. Every command defaults to a local summary; append `--execute`
   only for the exact action covered by approval A. Common arguments are:

   ```bash
   python3 scripts/lightsail/release.py stage --config infra/aws-lightsail/test/deployment.json --known-hosts /PRIVATE/known_hosts --artifact /private/tmp/cybersim-backend-release
   python3 scripts/lightsail/release.py secrets --config infra/aws-lightsail/test/deployment.json --known-hosts /PRIVATE/known_hosts --kind runtime --secret-file /PRIVATE/runtime.env
   python3 scripts/lightsail/release.py secrets --config infra/aws-lightsail/test/deployment.json --known-hosts /PRIVATE/known_hosts --kind migration --secret-file /PRIVATE/migration.env
   ```

   Remote files are installed root-owned/0600. The host validates exact test DB
   hostname, database, role, allowed keys, and permissions; it never executes
   env-file content as shell code. Docker admin/root access still exposes runtime
   secrets: this protects delivery and filesystem access, not against host-root
   compromise. The migration file is optional for serving and may be removed
   securely after database operations; deliver it again only when needed.
6. Run `migrate` with the staged full source commit. It requires the known trial
   database name and explicit test confirmation and never resets/seeds a DB.
   Then create/grant the app role using `/opt/cybersim/test-role.sql` through
   `sudo psql -X -W` on the host, supplying only host/database/username and
   `sslmode=verify-full sslrootcert=/opt/cybersim/shared/rds-ca.pem` in connection
   arguments. Passwords are entered at hidden prompts, including `\password`
   for the app role. Use the same chosen app password in the runtime env file.
7. Run `load-scenario` with that commit. It loads only the versioned synthetic
   `lightsail@2026-11-04.1` fixture, whose manifest matches the migration level.
   Reapply reviewed app-role grants if future migrations add tables. The serving
   role has no migration-table writes or schema-creation privilege.
8. Prepare the approved test API A record to the static IPv4 and Caddy's HTTPS
   validation path. Prefer DNS-only for initial testing; review any Cloudflare
   proxy/TLS changes separately. Production records are untouched. Deploy the
   backend using `deploy --commit FULL_COMMIT` after prerequisites are ready.
9. Upload the pinned frontend using UI's helper after approval:

   ```bash
   python3 scripts/lightsail-frontend.py deploy --config ../CyberSim-Backend/infra/aws-lightsail/test/deployment.json --artifact /private/tmp/cybersim-frontend-release
   ```

   Append `--execute` only when approved. The helper verifies account, trial
   app name/branch, API URL, and archive checksum; signed upload URLs never go
   to stdout or a report. Check Amplify job status and use the default branch
   URL initially. Any friendly-domain association should be scoped to the test
   subdomain with its exact generated DNS-validation records reviewed; do not
   alter the production app's apex/other subdomain mappings.
10. Run and record the migration plan's live acceptance matrix. Public HTTPS,
    real private RDS, Amplify/browser integration, load/soak, remote release
    rollback, and complete host replacement remain unverified until this phase.

## Releases, rollback, and recovery

Build new artifacts from clean reviewed commits, stage/check them first, then
run the explicitly approved `deploy` action in a quiet maintenance window.
Serving uses `MIGRATE_ON_START=false`; schema changes are separately reviewed
operations with the owner role. `load-scenario` is also an explicit mutation,
not a routine release step. Keep both current and previous compatible image
archives/manifests; release commands do not run Terraform.

The host tool changes only the backend container during routine releases and
waits for readiness. Existing Caddy is left running. A failed new readiness
check attempts the previously active image if available. `rollback` switches to
the previous compatible release; neither path downgrades the database or
restores old data. Secret rotation has a separate coordinated recovery procedure:
an image rollback does not undo a changed database password or env file. Diagnose
using exit codes, health, and bounded logs; do not dump container environments.

Docker restarts existing containers on reboot unless intentionally stopped.
An unhealthy status alone does not restart a running process. During a DB
outage, inspect network/peering/credentials/TLS before intentionally restarting
the backend; avoid automatic restart storms. The client rejoin path must restore
membership/snapshot before commands are enabled. Review the proposed outage and
rejoin budgets in the migration plan; a short local check is not an SLA.

Bootstrap is repeatable for a new trial host; changes to bootstrap/runtime
templates require reviewing a host-replacement plan, not a routine app release.
Increment `host_generation` to get a distinct instance name. The trial replacement
moves the static IP and may cause a longer maintenance outage while bootstrap,
secrets, and releases are restored. It is not a zero-downtime replacement recipe.
Verify the new private `/32`, app/CA configuration, synthetic DB access, and HTTPS;
confirm the old `/32` is removed. The trial RDS is preserved.

For production, phase 4 must establish a staged replacement procedure that
brings the new host up before moving the retained production IP/routing; do not
reuse the disposable trial recipe as an unreviewed production failover plan.
Recover Caddy's `/data` and `/config` volumes privately, or plan valid certificate
re-issuance and its warmup/rate limits. Never casually delete these volumes.
Keep secrets recoverable outside the host; application/game state lives in RDS.

Schedule OS/Docker/Caddy updates and any reboot outside games. Bootstrap disables
automatic reboots, bounds Docker logs (10 MB × 3 per container) and host journal,
and records installed package versions. Monitor Lightsail CPU/burst metrics,
`docker stats`, disk, health, and connection behavior. Retain recovery artifacts
before pruning old images. Refresh the public RDS CA bundle via the official
HTTPS source and reviewed checksum; verification fails closed on missing/bad
trust or hostname mismatch. Test CA refresh/replacement before production use.

## Teardown and production transition

The test DB has Terraform `prevent_destroy`, AWS deletion protection, and a
required final snapshot. Trial deletion needs its own reviewed code/setting
changes and destroy plan; choose a unique final snapshot ID, decide retention,
and inventory other consumers before touching anything shared. Stop costs from
unattached IPs, snapshots, retained secrets, and test Amplify resources after
cleanup. Do not disable regional peering or remove production/shared resources.

Production preparation, migration compatibility, DNS/WebSocket cutover,
rollback to EB, observation, and eventual EB/ALB cleanup are governed by
[phases 4–6 of the migration plan](plans/lightsail-migration.md#phase-4--prepare-production-without-moving-traffic).
They are not authorized by trial approval. Keep the public API name stable,
avoid simultaneous writable backends during propagation, and retain current RDS
data on rollback. Update system architecture/decisions only after the owner's
production adoption decision.
