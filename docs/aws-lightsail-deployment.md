# Lightsail trial operator guide

**Status, 2026-11-13:** the owner applied the isolated trial infrastructure.
All eleven resources are present; the post-apply plan matched AWS with zero
drift before the local repair below. Peering is enabled and private test RDS
is available. Bootstrap, SSH trust, application deployment and public HTTPS
remain unverified. A VPN/SSH repair is drafted for owner review and apply.
Production changes remain outside the approval
in the [migration plan](plans/lightsail-migration.md). This guide is trial-only;
the scripts intentionally reject production targets.

## Layout and boundaries

| Path | Purpose |
| --- | --- |
| [`../infra/aws-lightsail/test/`](../infra/aws-lightsail/test/main.tf) | Independent local Terraform state for eleven new trial resources: Lightsail key/host/firewall/static IP/attachment, private test RDS/subnet group/security group/ingress, Amplify app/branch. |
| [`../infra/aws-lightsail/peering/`](../infra/aws-lightsail/peering/README.md) | Separately approved regional peering procedure, outside disposable Terraform state; provider 5.100.0 does not model this Lightsail operation. |
| [`../infra/aws-lightsail/runtime/`](../infra/aws-lightsail/runtime/compose.yaml) | Versioned bootstrap, Compose/Caddy, guarded host release tool, secret-file validation, and trial database role SQL. |
| [`../scripts/lightsail/`](../scripts/lightsail/release.py) | Read-only inventory, local build/layer checks, plan inspection, and SSH release client. |
| [`../tests/lightsail/`](../tests/lightsail/verify-local.py) | Disposable local TLS/Compose checks, safety tests, and synthetic-fixture preparation; excluded from the application image. |
| `CyberSim-UI/scripts/lightsail-frontend.py` | Build a pinned static trial frontend, then explicitly upload only to the separate trial Amplify app after approval. |
| [`../infra/aws-elasticbeanstalk/`](../infra/aws-elasticbeanstalk/README.md) | Preserved retired EB experiment. Never reuse its private state, variables, or saved plans here. Working production EB is separate. |

The production API, frontend configuration, RDS, and existing shared network
resources remain outside the new Terraform state. There is no production root
or production-capable release command yet; production preparation follows trial
acceptance and approval B. Cross-repository work uses local branch
`codex/lightsail-deployment` in Backend and UI; no pushes or PRs have been made.

## Verified baseline and cost

Read-only AWS control-plane inspection refreshed on 2026-11-09 confirmed the expected
account/region and default VPC, private PostgreSQL 17.9 RDS on `db.t4g.micro`,
and Ready/Green working production EB on release `cybersim-2026-06-17v1`.
The older `cybersim-backend-clean` environment also exists and is outside this
work. No production database connection or migration inspection was performed.
That inventory found peering disabled. On 2026-11-13, post-apply inspection
confirmed peering enabled, test RDS available/private/encrypted, and ingress
limited to the trial host's private `/32`. Working production EB remains
Ready/Green on the same release. No production database connection was made.

The refreshed authenticated saved plan on 2026-11-09 reports **11 creates,
0 changes, 0 destroys**, using the owner's approved existing RSA-2048 public key
and current administrator IPv4 `/32`. `inspect-plan.py` checked the complete
expected resource set and create-only scope. Additional inspection confirmed
the public key matches, SSH is limited to that `/32`, no browser-SSH aliases or
IPv6 rules exist, and the separate RDS is private/encrypted with AWS-managed
owner credentials. Its ingress derives from the new host's private IP only.
Terraform format/validate passed. The owner subsequently applied this plan.

The completed initial plan is `terraform/tfplan-2026-11-09` under the private operator root below;
its SHA-256 is
`45ca8b53fd611a91848cee8ed47d68d163c05e4052e5dac2981c310a3cd57c6e`.
Access variables, plan output, and a sanitized summary are retained alongside
it. Earlier placeholder-access plans are historical examples only. Recheck
administrator IP and AWS state before execution; changed inputs/source or
material cloud drift require a fresh reviewed plan.
Do not reuse this initial-create plan after provisioning.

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

## Private operator storage

Use `$HOME/.local/share/cybersim/lightsail/test` for new trial operator files,
outside all source checkouts. Set `CYBERSIM_PRIVATE_ROOT` to that absolute path
in each operator shell. This is the working-file convention; it does not create
the directory, move existing files, or configure a backup automatically.
The trial directories and approved `terraform/trial.tfvars` were created on
2026-11-06 with restrictive permissions. After verifying no trial state or
backend metadata existed, the root was initialized to the absolute private
state path; no state migration or EB file changes were needed. Planning does
not mean any resources have been provisioned.

```text
test/
  terraform/    terraform.tfstate and backups, trial.tfvars, saved plans
  access/       verified known_hosts and deployment.json
  secrets/      runtime.env and temporary migration.env
  releases/     backend/<commit>/ and frontend/<commit>/ archives/manifests
```

Create private directories with mode 0700 and files with mode 0600, using
`umask 077`. Keep the private SSH key in the operator's existing key/agent setup.
No permanent AWS credentials belong in this tree or on the host. Temporary local
test artifacts may use `/private/tmp`; retain actual rollback releases in this
private tree. Choose fresh release output directories for each build.

Checksum-verified clean artifacts were retained here on 2026-11-06:
Backend `releases/backend/5e5eed7eafc8cbceead5391a6e2df7c4fc01df7c/`
(image `sha256:9fd8bee17b8b185b93be5f9c12d09692c2331984b7ef1e60375dcd0616e7664b`)
and UI `releases/frontend/35c7ab73214432fe89a9cf14a11cd3d2d062657e/`.
Their manifests record archive checksums. Later source commits changed
documentation only; these are the previously validated code artifacts, not new
builds or deployments. This local retention is not an off-host backup.

Before provisioning, confirm this location is on encrypted local storage and
choose an existing encrypted, recoverable backup destination. Preserve state
and its backup after each approved Terraform change, plus access metadata,
necessary recovery secrets, and retained release artifacts. Verify recovery
access; another directory on the same disk is not a recovery backup. Plans and
state may contain sensitive metadata even without explicit secret values.
Record backup location/recovery instructions privately, never in Git. No new
backup service or automatic upload is configured by this workflow.

On 2026-11-09 the owner confirmed an existing device backup routine. FileVault
is enabled and `tmutil isexcluded` reports the private directory is included.
Backup-destination encryption and restore access have not been independently
verified; retain that recovery check. No additional backup service is proposed.

The preserved EB state/private files remain in their existing location. Do not
move them or migrate any state as part of this trial's first initialization.

The local backend and initialization override use Terraform's
[documented local-backend configuration](https://developer.hashicorp.com/terraform/language/backend/local).

## Local preparation and plan review

1. Refresh the production-dependency audit and review all source changes.
   Choose the real SSH public key and narrow IPv4 administrator CIDRs. Private
   keys stay with the operator/SSH agent and never enter Terraform.
2. Initialize `infra/aws-lightsail/test/` with its committed provider lockfile
   and local backend path in the private tree above. State is not kept inside
   the checkout. Confirm that no trial state exists before first initialization;
   if state already exists, stop and review its location and migration rather
   than silently switching paths, using `-reconfigure`, or making a second state.
   Do not commit or mix state/variables/plans with EB state.
   If an established remote backend is adopted, migrate only this root's state
   in an explicitly reviewed operation.
3. Copy `terraform.tfvars.example` to the private `terraform/trial.tfvars` and
   replace both access placeholders.
   Plan the new root, then inspect its private JSON output. For example, from
   Backend:

   ```bash
   umask 077
   export CYBERSIM_PRIVATE_ROOT="$HOME/.local/share/cybersim/lightsail/test"
   mkdir -p -m 0700 "$CYBERSIM_PRIVATE_ROOT/terraform" "$CYBERSIM_PRIVATE_ROOT/access" "$CYBERSIM_PRIVATE_ROOT/secrets" "$CYBERSIM_PRIVATE_ROOT/releases/backend" "$CYBERSIM_PRIVATE_ROOT/releases/frontend"
   terraform -chdir=infra/aws-lightsail/test init -backend-config="path=$CYBERSIM_PRIVATE_ROOT/terraform/terraform.tfstate"
   terraform -chdir=infra/aws-lightsail/test fmt -check
   terraform -chdir=infra/aws-lightsail/test validate
   terraform -chdir=infra/aws-lightsail/test plan -var-file="$CYBERSIM_PRIVATE_ROOT/terraform/trial.tfvars" -out="$CYBERSIM_PRIVATE_ROOT/terraform/tfplan"
   terraform -chdir=infra/aws-lightsail/test show -json "$CYBERSIM_PRIVATE_ROOT/terraform/tfplan" | python3 scripts/lightsail/inspect-plan.py -
   ```

   Set a private shell umask before writing state/plans. The inspector is for the
   initial create-only plan; later maintenance/replacement plans require their
   own human review. Unknown new host/private IP and RDS endpoint values are
   expected. Production/shared resource updates, deletes, or imports are not.
4. Prepare clean Backend and UI artifacts locally after committing reviewed code:

   ```bash
   python3 scripts/lightsail/build.py --output "$CYBERSIM_PRIVATE_ROOT/releases/backend/FULL_BACKEND_COMMIT"
   ```

   From UI, with existing dependencies installed:

   ```bash
   python3 scripts/lightsail-frontend.py build --output "$CYBERSIM_PRIVATE_ROOT/releases/frontend/FULL_UI_COMMIT"
   ```

   Replace the commit placeholders with the reviewed full source revisions and
   use fresh output directories. Set `CYBERSIM_PRIVATE_ROOT` in the UI shell too.
   Backend builds use an allowlisted temporary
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
the proposed observation period still require an approved deployment. The
original seven production findings have since been resolved by the Knex
upgrade described below. Temporary artifact paths are not
durable backups; rebuild from the recorded implementation commits if needed.

## Dependency upgrade evidence (2026-11-05)

The owner authorized testing Knex 0.21.21 to 3.3.0 and compatible dependency
updates locally. Knex removes the obsolete CLI chain from production; Jest type
definitions move to development-only dependencies. The production audit reports
zero findings, with 157 production packages versus 306 before the change.
Development-tool findings are separate and do not enter the production image;
zero audit findings do not prove the absence of vulnerabilities.
Selected compatible updates also move `pg` from 8.19.0 to 8.23.1 and patch the
affected development dependency paths. The full audit falls from 40 to 31
affected packages (four high, 21 moderate, six low, no critical); the remaining
Jest/nodemon tooling work is tracked in the system backlog. No transitive major
overrides or unrelated TypeScript/tooling majors are introduced.

The full Backend suite (144 tests) and real Socket.IO/GameStore workflows passed
on 3.3.0. The optional `--knex-baseline` rehearsal in
[`tests/lightsail/verify-local.py`](../tests/lightsail/verify-local.py) also passed:
the previously verified `056a3a6` image initialized the owned synthetic database
with 0.21.21, then 3.3.0 preserved its migration history/content, found no pending
migrations, and completed real scenario export/import. No application query or
schema migration edits were required. This is not a production schema check or
approval to release the change to EB.

Final narrowed-lockfile validation passed 144 Backend tests, the 17 dedicated
TLS/config/logging checks, real gameplay/reconnect/short twelve-client checks,
the old-to-new database rehearsal, six Python guards, lint, and documentation
checks. One earlier full run returned 404 instead of the expected 500 in a
mocked import-error route test; the isolated 18-test route suite and a fresh
full run passed without application changes. Its cause is unconfirmed and is
tracked for development-test follow-up; no production request was involved.

Clean-source candidate `f15eb349d4f5ff94d63f6553a106085b9e0d4ee2` is in
`/private/tmp/cybersim-knex3-candidate` (archive and checksum/image-ID manifest).
The non-root build and private-file canary/layer checks passed; the actual
production install contains 157 dependencies and reports zero audit findings.
An offline image inspection confirmed Knex 3.3.0/pg 8.23.1 and absence of all six
legacy CLI-chain packages, Jest type definitions, and TypeScript. The clean
candidate also passed real Compose/Caddy polling and WebSocket game operations,
verified DB TLS, serving-role restrictions, CORS/forwarded-header checks,
proxy-error credential redaction, and backend restart readiness. Disposable
containers/volumes were removed. This artifact supersedes the earlier local
backend candidate for trial preparation; no upload or deployment occurred.

## Backend runtime/tooling refresh (2026-11-06)

The [Backend refresh plan](plans/backend-dependency-refresh.md) records the
owner-authorized current stable runtime/dev package update. New Backend commands
and images use Node 26 LTS (`.nvmrc`, package engines, pinned 26.13.0 Docker base).
Select the matching runtime in the Backend shell; the unchanged UI checkout
retains its own Node baseline. No system/default runtime was changed by testing.

Express 5's JSON middleware replaces our direct body-parser dependency, and
pino-http 11 replaces the deprecated Express Pino wrapper with the same minimal
parent serializers. Tests now use current Jest/Supertest APIs. ESLint 10 flat
configuration retains all 159 enabled baseline rules using maintained import
tooling. The unused Jest lint plugin and its TypeScript compiler chain are
removed; this JavaScript application does not need a compiler migration.

The full 144-test Backend suite, real Socket.IO/UI reconnect checks, synthetic
old-Knex database compatibility, TLS/config/logging checks, Python guards, lint,
rule-retention and dependency-tree checks passed under Node 26. `npm outdated`
reports no outdated direct dependencies. Production dependencies fall to 148
with zero production audit findings. The full audit retains 23 affected dev
packages (20 moderate, three low; zero high/critical) in current lint/test/watch
tooling; the refresh plan records the disposition limits and follow-up.
Do not replace maintained tools with EOL versions suggested by automatic audit
fixes or infer vulnerability-free status from a zero production count.

Clean implementation `5e5eed7` is verified in
`/private/tmp/cybersim-backend-current-candidate`. The image/layer checks and
actual Compose/Caddy REST, both Socket.IO transports, DB TLS/role restrictions,
header/CORS boundaries, backend/proxy log canaries, and restart recovery passed;
offline inspection confirmed the runtime versions and development-package
exclusions. The [refresh plan](plans/backend-dependency-refresh.md#final-image-and-completion-evidence-2026-11-06)
records its immutable identity and verification limits. The
previous `f15eb34` image remains historical evidence; rebuild the current source
for any newly approved trial release. No release has been uploaded or deployed.

## Post-apply SSH repair proposal — 2026-11-13

The owner confirmed a VPN with changing exit IPs. The instance's public SSH
rule still permits the earlier operator `/32`; the current exit differs, and
SSH banner collection timed out. AWS returned an empty `hostKeys` list. No
unknown host key was accepted, secrets retrieved, or database mutations run.
The authenticated control-plane checks and a zero-drift post-apply plan passed;
these establish resource state, not successful cloud-init or private SQL access.

The current Terraform implementation embeds administrator CIDRs in user data.
An IP-only change therefore proposes host replacement. The local repair removes
those CIDRs from bootstrap and keeps the public source restriction solely in
`aws_lightsail_instance_public_ports.backend`. UFW explicitly denies SSH from
RFC1918/private networks before permitting public IPv4 SSH. Password/root login
remain disabled, IPv6 remains disabled, and no browser-SSH alias is introduced.
This preserves the effective public `/32` restriction and private-network SSH
denial. The private denial matters because [Lightsail firewall rules apply only
to the public interface](https://docs.aws.amazon.com/lightsail/latest/userguide/understanding-firewall-and-port-mappings-in-amazon-lightsail.html).
This policy is a proposal requiring owner review; the existing host is unchanged.

The current private `terraform/access-repair-2026-11-13-r2` plan proposes **3 adds, 1 change,
3 destroys**: replace the trial host with generation `02`, its public firewall
resource and static-IP attachment, then update the test DB's private-IP ingress.
The RDS instance/data, Amplify app/branch, static IP, operator key and DB security
group are unchanged. A distinct generation avoids a duplicate-name failure
with create-before-destroy. Its SHA-256 is
`4e8daee617538a932cc879006e2c341c7b52eba3f55817afe33f3c4475c73a90`.
Private `trial.tfvars` now records generation `02` and the current `/32`; prior
inputs are retained as `trial-before-access-repair-2026-11-13.tfvars`. These are
unapplied inputs. A local state copy was retained after the owner's first apply;
it is not an off-host backup.

Revision `r2` supersedes the earlier unapplied repair plan because the VPN exit
changed again. Its only configuration difference is the public SSH `/32`;
host inputs and the exact replacement/update scope are unchanged. Fresh reads
still found generation `01`, no generation `02`, no Amplify deployment jobs,
and neither custom test hostname resolving. Initial host-key enrollment is
still absent. The default Amplify URL returning HTTP 200 is not proof the
application has been uploaded. All retained resources remain no-op in the
revision-2 plan; the only refreshed RDS metadata is its computed backup time.

Checks passed: Terraform format/validate; exact repair resource/action allowlist;
ten offline operator/network tests; bootstrap shell syntax. Actual comparison
plans confirmed changing only administrator CIDRs leaves host inputs identical.
These local checks do not prove the replacement's live firewall or bootstrap.

After reviewing this policy and replacement scope, the owner can inspect/apply:

```bash
cd /Users/cdoten/dev/CyberSim-Backend
umask 077
export CYBERSIM_PRIVATE_ROOT="$HOME/.local/share/cybersim/lightsail/test"
terraform -chdir=infra/aws-lightsail/test show "$CYBERSIM_PRIVATE_ROOT/terraform/access-repair-2026-11-13-r2"
terraform -chdir=infra/aws-lightsail/test apply "$CYBERSIM_PRIVATE_ROOT/terraform/access-repair-2026-11-13-r2"
```

Recheck the VPN exit before applying; a new exit requires a fresh plan with the
new `/32`. After this repair, changing that input should affect only the public
firewall resource, without replacing the host. Maintain restrictive sources.
Initial SSH host-key enrollment still needs an owner-approved trusted channel;
the agent must not turn off host-key checking or silently use trust-on-first-use.
Refresh private deployment metadata after replacement before using release tools.

## First provisioning history and subsequent database setup

Approval A was granted on 2026-11-09 for the isolated trial. The owner reserves
Terraform apply for personal execution; the agent must not apply on their behalf.
The owner completed initial provisioning before the 2026-11-13 checks above.
The following initial commands are retained as history; do not reapply that
completed saved plan. Use the separate reviewed repair plan for any replacement.

From Backend, first verify the account is `592016371171` and inspect peering:

```bash
aws sts get-caller-identity --query Account --output text
aws lightsail is-vpc-peered --region us-east-1
```

The pre-provisioning read found peering disabled. If setting up a new region
where it is still disabled, the approved
shared prerequisite is `aws lightsail peer-vpc --region us-east-1`; then verify
`is-vpc-peered` is true. Retain the relationship during trial cleanup.
Run the inspected saved plan using the private backend already initialized:

```bash
cd /Users/cdoten/dev/CyberSim-Backend
umask 077
export CYBERSIM_PRIVATE_ROOT="$HOME/.local/share/cybersim/lightsail/test"
terraform -chdir=infra/aws-lightsail/test show -json "$CYBERSIM_PRIVATE_ROOT/terraform/tfplan-2026-11-09" | python3 scripts/lightsail/inspect-plan.py -
terraform -chdir=infra/aws-lightsail/test apply "$CYBERSIM_PRIVATE_ROOT/terraform/tfplan-2026-11-09"
```

Do not use an old example plan or the EB root. If an apply fails, preserve its
state and inspect what completed before generating another plan; do not rerun
the initial-create inspector blindly against a partial deployment. After the
operator finishes, verify the resulting state and continue the trial workflow:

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
   terraform -chdir=infra/aws-lightsail/test output -json deployment > "$CYBERSIM_PRIVATE_ROOT/access/deployment.json"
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
   python3 scripts/lightsail/release.py stage --config "$CYBERSIM_PRIVATE_ROOT/access/deployment.json" --known-hosts "$CYBERSIM_PRIVATE_ROOT/access/known_hosts" --artifact "$CYBERSIM_PRIVATE_ROOT/releases/backend/FULL_BACKEND_COMMIT"
   python3 scripts/lightsail/release.py secrets --config "$CYBERSIM_PRIVATE_ROOT/access/deployment.json" --known-hosts "$CYBERSIM_PRIVATE_ROOT/access/known_hosts" --kind runtime --secret-file "$CYBERSIM_PRIVATE_ROOT/secrets/runtime.env"
   python3 scripts/lightsail/release.py secrets --config "$CYBERSIM_PRIVATE_ROOT/access/deployment.json" --known-hosts "$CYBERSIM_PRIVATE_ROOT/access/known_hosts" --kind migration --secret-file "$CYBERSIM_PRIVATE_ROOT/secrets/migration.env"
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
   python3 scripts/lightsail-frontend.py deploy --config "$CYBERSIM_PRIVATE_ROOT/access/deployment.json" --artifact "$CYBERSIM_PRIVATE_ROOT/releases/frontend/FULL_UI_COMMIT"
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
