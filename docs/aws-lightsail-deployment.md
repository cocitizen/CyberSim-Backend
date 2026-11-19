# Lightsail trial deployment runbook

**Current state (2026-11-19):** the isolated trial runs the Backend and Caddy on
Lightsail, private test PostgreSQL on RDS, and the UI on its separate manual-release
Amplify app. Public API health, frontend page/bundle delivery and HTTPS pass.
The owner reports the custom frontend working. Full game/reconnect/load/recovery
acceptance remains pending. This is an implemented **trial** runbook, not a claim
that production migration or fresh-host recovery is proven.

- Frontend: `https://lightsail.cybersim.app` (default Amplify URL also works).
- API: `https://api-lightsail.cybersim.app`.
- All Terraform applies, remote commands and file transfers are **owner-operated**.
  Agent work is local implementation, verification and reviewable plans.
- Production EB, production frontend/DNS/RDS and shared resources are unchanged.
  [Migration phases 4–6](plans/lightsail-migration.md#phase-4--prepare-production-without-moving-traffic)
  require separate approvals. Do not run test commands against production.

## Map and operating assumptions

| Location | Authority |
| --- | --- |
| [`../infra/aws-lightsail/test/`](../infra/aws-lightsail/test/main.tf) | Independent trial Terraform root; fourteen managed resources, including dedicated SSM role/policies. |
| [`../infra/aws-lightsail/peering/`](../infra/aws-lightsail/peering/README.md) | Separately reviewed regional peering; shared and outside disposable state. |
| [`../infra/aws-lightsail/runtime/`](../infra/aws-lightsail/runtime/compose.yaml) | Host bootstrap, Compose/Caddy, release/enrollment tools, secret validation and test-role SQL. |
| [`../scripts/lightsail/`](../scripts/lightsail/release.py) | Local operator tools; actions default to dry run unless `--execute` is supplied. |
| [`../tests/lightsail/`](../tests/lightsail/README.md) | Offline guards and disposable synthetic integration checks. |
| [SSM guide](aws-lightsail-session-manager.md) | Enrollment, identity/host-key verification, access closure and troubleshooting. |
| [UI deployment guide](../../CyberSim-UI/docs/aws-amplify-deployment.md#isolated-lightsail-trial) | Manual trial frontend deployment and custom-domain setup. |
| [Migration plan](plans/lightsail-migration.md) | Acceptance criteria, production proposals, approvals and remaining work. |

Target account is `592016371171`, region `us-east-1`, default VPC `vpc-a4de9ade`.
Use one Ubuntu 24.04 **amd64**, 2 GB Lightsail instance: expected load is usually
one active game and at most twelve devices. Caddy handles HTTPS and proxies HTTP
and Socket.IO to the single backend. Compose supplies restart policies, health
checks, read-only/non-root application runtime and bounded logs. PostgreSQL stays
private through Lightsail/default-VPC peering; test DB ingress is only the current
host's private `/32`, updated by Terraform on replacement.

Preserve [`../infra/aws-elasticbeanstalk/`](../infra/aws-elasticbeanstalk/README.md)
and its existing private state. That retired IaC experiment does not manage the
working production EB environment. Never reuse its backend, variables or plans.
There is no production Lightsail root or production-capable release command yet.
Companion local branches are `codex/lightsail-deployment` in Backend and UI; no
pushes/PRs have been made.

## Private storage and prerequisites

Use the operator's existing AWS CLI login, Session Manager plugin, SSH key/agent,
Terraform 1.6–1.x, Python 3, and repository-specific Node/dependency installations.
Backend uses its `.nvmrc`/Node 26; the UI retains its own baseline. Docker is needed
locally only to build/verify Backend artifacts, not to run the operator helpers.
The existing approved public key is a Terraform input; its private key stays in
the existing operator key setup.

On the **Mac**, from Backend:

```bash
cd /Users/cdoten/dev/CyberSim-Backend
umask 077
export CYBERSIM_PRIVATE_ROOT="$HOME/.local/share/cybersim/lightsail/test"
mkdir -p -m 0700 "$CYBERSIM_PRIVATE_ROOT/terraform" "$CYBERSIM_PRIVATE_ROOT/access" "$CYBERSIM_PRIVATE_ROOT/secrets" "$CYBERSIM_PRIVATE_ROOT/releases/backend" "$CYBERSIM_PRIVATE_ROOT/releases/frontend"
aws sts get-caller-identity --region us-east-1 --query Account --output text
```

Expect `592016371171`. `umask 077` restricts newly created files/directories; it
does not repair existing permissions. Keep directories 0700 and files 0600.
Set these shell variables again in each new Terminal; they are not stored by the
helpers. If login fails, use [local AWS login recovery](aws-lightsail-session-manager.md#troubleshooting-without-weakening-access)
before changing host/IAM/network settings.

```text
test/
  terraform/  terraform.tfstate, backups, trial.tfvars, reviewed saved plans
  access/     deployment.json, management.json, known_hosts
  secrets/    runtime.env, temporary migration.env; activation only during enrollment
  releases/   backend/<full-commit>/ and frontend/<full-commit>/ manifests/archives
```

State/plans, secrets, access metadata and deployment archives stay outside Git.
Do not shell-source env files or print their contents. Use existing encrypted
storage/backup: FileVault and inclusion of this directory in the owner's device
backup were checked; backup-destination encryption and restore access remain to
verify. Another folder on the same disk is not recovery. Keep recovery details
private. No new backup platform is required.

## Fresh install sequence

This sequence is for a **new, approved isolated trial**. For the existing trial,
use its existing state and start at the applicable maintenance step. Never create
a second state for resources that already exist. Historical saved plans (initial
provisioning, IP repairs, SSM migration and console closure) are completed or
superseded evidence; **do not reapply them**.

### 1. Review state, peering, variables and a new plan

Inspect the current account/resources and default-VPC routes. Regional Lightsail
peering was enabled and verified in this trial. Run `aws lightsail is-vpc-peered
--region us-east-1`; if already peered, preserve it. If absent, follow the
[separate peering review](../infra/aws-lightsail/peering/README.md). Never enable,
replace or remove shared networking as an incidental Terraform step.

Only for a truly empty first initialization, configure this root's independent
local state:

```bash
terraform -chdir=infra/aws-lightsail/test init -backend-config="path=$CYBERSIM_PRIVATE_ROOT/terraform/terraform.tfstate"
```

If state/backend metadata already exists, inspect its location first. Do not use
`-reconfigure`, migrate state, or change state paths merely to silence a prompt.
Copy `infra/aws-lightsail/test/terraform.tfvars.example` privately to
`terraform/trial.tfvars`, then edit it with the real **public** SSH key and:

```hcl
host_generation        = "01" # a new installation; increment for a replacement
ssm_console_enrollment = true # required for first browser-console enrollment
```

The source default is false; leaving it false on a fresh host prevents browser
SSH enrollment. There are no public administrator-IP inputs. The temporary port
22 rule allows only Lightsail's AWS-console source alias, not an arbitrary CIDR.

```bash
terraform -chdir=infra/aws-lightsail/test fmt -check
terraform -chdir=infra/aws-lightsail/test validate
terraform -chdir=infra/aws-lightsail/test plan -var-file="$CYBERSIM_PRIVATE_ROOT/terraform/trial.tfvars" -out="$CYBERSIM_PRIVATE_ROOT/terraform/create.plan"
terraform -chdir=infra/aws-lightsail/test show -json "$CYBERSIM_PRIVATE_ROOT/terraform/create.plan" | python3 -B scripts/lightsail/inspect-plan.py -
terraform -chdir=infra/aws-lightsail/test show "$CYBERSIM_PRIVATE_ROOT/terraform/create.plan"
```

A fresh initial plan now has **fourteen creates**, zero changes/deletes/imports;
the earlier eleven-resource plan predates SSM. The inspector verifies initial
resource addresses/create-only scope, not every setting. Also inspect public
ports, private/encrypted RDS, current-host-only ingress, tags, no secret values
in user data, dedicated SSM role, and standalone manual Amplify app. Unknown new
private IP/endpoint values are expected. Production/shared changes are not.
Review actual pricing, trial lifetime, data scope, artifacts and recovery before
[approval A: isolated trial](plans/lightsail-migration.md#boundaries-and-approval-points).
This approval covers only the named test resources and test data. Do not use this initial-plan inspector for maintenance/replacement.

### 2. Prepare pinned artifacts; owner provisions and exports metadata

Build from clean, committed, reviewed code. Building from uncommitted changes is
not a deployable release: both helpers reject a dirty worktree. Git's staging
area and the later `release.py stage` image-transfer action are separate steps.

Before a new trial UI build, integrate current `origin/main` into the trial
branch and resolve the documentation conflicts without losing completed items.
Run the affected UI tests, lint and production build. The deployed UI revision
`35c7ab7` predates the projector countdown/win/end-screen fixes and game-name/
starting-condition error fixes. Those are application-version differences;
do not count them as Lightsail defects during hosting acceptance. Rebuild and
have the owner deploy the reviewed merged UI before formal acceptance.
After reviewing/committing the intended source in both repositories, capture
those full revisions in the Mac shell:

```bash
export BACKEND_COMMIT="$(git rev-parse HEAD)"
export UI_COMMIT="$(git -C /Users/cdoten/dev/CyberSim-UI rev-parse HEAD)"
```

From the matching clean Backend checkout, use a fresh output directory:

```bash
python3 -B scripts/lightsail/build.py --output "$CYBERSIM_PRIVATE_ROOT/releases/backend/$BACKEND_COMMIT"
```

From the matching clean UI checkout, with existing UI dependencies:

```bash
python3 -B scripts/lightsail-frontend.py build --output "$CYBERSIM_PRIVATE_ROOT/releases/frontend/$UI_COMMIT"
```

The helpers build the checkout's HEAD; a directory name does not select a commit.
If reusing an existing retained release instead, set these variables to that
artifact's reviewed manifest commits, not current HEAD.
Verify each resulting manifest's commit/checksum matches the reviewed release.
Retained matching artifacts can be reused without rebuilding/overwriting them.
Backend builds use explicit runtime inputs, private-file canaries and layer
inspection, a pinned base, non-root checks and `linux/amd64`. Dirty verification
artifacts cannot be deployed. The UI build excludes local env files and embeds
only public configuration: trial API and `lightsail` scenario. Neither build
uploads anything.

After approval, the **owner** applies the inspected plan and exports metadata
from Backend:

```bash
terraform -chdir=infra/aws-lightsail/test apply "$CYBERSIM_PRIVATE_ROOT/terraform/create.plan"
terraform -chdir=infra/aws-lightsail/test output -json deployment > "$CYBERSIM_PRIVATE_ROOT/access/deployment.json"
export LIGHTSAIL_INSTANCE="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["instance"])' "$CYBERSIM_PRIVATE_ROOT/access/deployment.json")"
export TRIAL_DB_HOST="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["database_host"])' "$CYBERSIM_PRIVATE_ROOT/access/deployment.json")"
```

Those extracted names are public metadata, not secret values. Re-export them
from fresh metadata after replacement. Preserve state/backups after each apply;
review a fresh plan for unintended drift. DB endpoint/private IP/static IP/node
IDs are discovered, never copied blindly from the old trial.

### 3. Bootstrap, enroll SSM, verify the tunnel, close public SSH

Follow [SSM steps 1–4](aws-lightsail-session-manager.md#1-prepare-the-mac-and-the-new-host)
in order. The stop points are:

1. New host bootstrap succeeds in the browser console.
2. A fresh short-lived activation is consumed at hidden host prompts.
3. Discovery verifies Online node identity; authenticated SSM collects its public
   host key into private known-hosts; a native session opens.
4. The pinned Backend archive stages successfully through SSH/SCP over SSM.
5. Retire the activation; persist `ssm_console_enrollment=false`, inspect/apply a
   fresh firewall-only plan, then repeat native access with port 22 absent.
   Credential delivery in the next step verifies tunneled SSH/SCP after closure
   without another large image upload.

Use **`access/management.json`** for subsequent Backend actions. Raw Terraform
`deployment.json` is for enrollment/discovery and the frontend helper; it does
not contain the verified managed-node ID. No automatic SSH-key acceptance.

The current bootstrap creates `/run/sshd` before validating SSH and uses
`reload-or-restart`; enrollment retains Ubuntu's installed agent rather than
forcing a stable-channel downgrade. The [SSM troubleshooting table](aws-lightsail-session-manager.md#troubleshooting-without-weakening-access)
records the old-image repairs. Do not repeat those repairs on a healthy host.

### 4. Prepare and deliver test credentials

Two roles, two files, **one app password used twice**:

| Identity/file | Purpose |
| --- | --- |
| `cybersim_owner` / `secrets/migration.env` | Current RDS-managed owner password; migrations, role grants and fixture load only. |
| `cybersim_app` / `secrets/runtime.env` | Separate serving password plus generated `IMPORT_PASSWORD`; no schema creation or migration-history writes. |

Privately retrieve the current **test** RDS owner password from RDS →
`cybersim-lightsail-test` → Configuration → managed secret in Secrets Manager.
Never paste it into commands/chat or a URL on the command line. It can rotate.
Choose a new unique app password of at least 24 characters in the existing
password manager. Then run on the Mac:

```bash
python3 -B scripts/lightsail/prepare-secrets.py --config "$CYBERSIM_PRIVATE_ROOT/access/management.json" --output-dir "$CYBERSIM_PRIVATE_ROOT/secrets" --execute
python3 -B scripts/lightsail/prepare-secrets.py --config "$CYBERSIM_PRIVATE_ROOT/access/management.json" --output-dir "$CYBERSIM_PRIVATE_ROOT/secrets" --check-owner --execute
```

Hidden prompts ask for current owner password, new app password and app
confirmation. The helper URL-encodes passwords, generates the import/admin
secret and creates new 0600 files exclusively. It does **not** create PostgreSQL
roles or set their passwords. `--check-owner` verifies exact trial identity and
compares the file with the RDS secret at `AWSCURRENT`; expect `YES`. It displays
no values and makes no DB connection. If `NO`, stop and use the credential
recovery section, not another migration attempt. Do not shell-source env files,
add shell quotes, or hand-build a URL with an unescaped password.

Stage is already complete from the SSM tunnel check. Deliver both files:

```bash
python3 -B scripts/lightsail/release.py secrets --config "$CYBERSIM_PRIVATE_ROOT/access/management.json" --known-hosts "$CYBERSIM_PRIVATE_ROOT/access/known_hosts" --kind runtime --secret-file "$CYBERSIM_PRIVATE_ROOT/secrets/runtime.env" --execute
python3 -B scripts/lightsail/release.py secrets --config "$CYBERSIM_PRIVATE_ROOT/access/management.json" --known-hosts "$CYBERSIM_PRIVATE_ROOT/access/known_hosts" --kind migration --secret-file "$CYBERSIM_PRIVATE_ROOT/secrets/migration.env" --execute
```

The host validates file ownership/mode, exact DB endpoint/database/role and
allowed keys, then installs root-owned 0600 files. Delivery does not restart
services. No secret-value Terraform data source, user data or application AWS
credential is used. Docker/root administrators can still access runtime secrets;
filesystem delivery is not protection against a compromised host root.

### 5. Verify private TLS, migrate, and set the app-role password

On the Mac open `session.py connect` with management metadata. In that **host**
shell read the bootstrapped expected endpoint (the Mac's shell variables are
not forwarded), and compare it with fresh deployment metadata. It is not a credential:

```bash
export TRIAL_DB_HOST="$(sudo cat /opt/cybersim/expected-db-host)"
sudo psql -X -W "host=$TRIAL_DB_HOST dbname=cybersim_lightsail_test user=cybersim_owner connect_timeout=10 sslmode=verify-full sslrootcert=/opt/cybersim/shared/rds-ca.pem" -v ON_ERROR_STOP=1 -P pager=off -c "BEGIN READ ONLY; SELECT current_database() AS database, current_user AS db_user, inet_server_addr() AS server_ip, ssl, version AS tls_version FROM pg_stat_ssl WHERE pid = pg_backend_pid(); COMMIT;"
```

Enter the current test owner password at the hidden prompt. Expect the test DB,
`cybersim_owner`, private address, SSL true and TLS version. Keep `verify-full`:
it validates both CA chain and hostname. Never substitute the production endpoint
or weaken TLS to pass the check. Exit back to the **Mac**, then run:

```bash
python3 -B scripts/lightsail/release.py migrate --config "$CYBERSIM_PRIVATE_ROOT/access/management.json" --known-hosts "$CYBERSIM_PRIVATE_ROOT/access/known_hosts" --commit "$BACKEND_COMMIT" --execute
```

This explicitly targets the isolated DB; it never resets/seeds it. Startup has
`MIGRATE_ON_START=false`. Next reopen an SSM host shell and run the versioned role
script (read `TRIAL_DB_HOST` from `/opt/cybersim/expected-db-host` there again):

```bash
export TRIAL_DB_HOST="$(sudo cat /opt/cybersim/expected-db-host)"
sudo psql -X -W -1 -v ON_ERROR_STOP=1 "host=$TRIAL_DB_HOST dbname=cybersim_lightsail_test user=cybersim_owner connect_timeout=10 sslmode=verify-full sslrootcert=/opt/cybersim/shared/rds-ca.pem" -f /opt/cybersim/test-role.sql -c "SELECT name FROM knex_migrations ORDER BY id DESC LIMIT 1;"
```

The **first prompt** is the owner password. The later `cybersim_app` new-password
and confirmation prompts must receive the **same app password already stored in
runtime.env**. Do not generate another password at those prompts. Expected latest
migration for the retained trial artifact is
`20260615000000_recommendations_to_array.js`; recheck for future releases.

To avoid retyping/choosing the wrong value, leave the host waiting at its app
new-password prompt. In a **second Mac Terminal**, run:

```bash
python3 -B scripts/lightsail/prepare-secrets.py --config "$HOME/.local/share/cybersim/lightsail/test/access/management.json" --output-dir "$HOME/.local/share/cybersim/lightsail/test/secrets" --copy-app-password --execute
```

This copies only the decoded saved app password into the Mac clipboard, without
displaying it or changing files/AWS. Paste into both hidden psql prompts; do not
copy another command between the two pastes. Replace the clipboard afterward
with innocuous text through the operator's normal workflow. The role script
runs transactionally and grants only serving privileges. `psql`'s `\password`
avoids plaintext password commands in SQL/history.

Back on the **Mac**, prove credentials/TLS/privileges before starting the server:

```bash
python3 -B scripts/lightsail/release.py probe-db --config "$CYBERSIM_PRIVATE_ROOT/access/management.json" --known-hosts "$CYBERSIM_PRIVATE_ROOT/access/known_hosts" --commit "$BACKEND_COMMIT" --execute
```

The probe streams local JavaScript into a temporary, pinned backend container:
first direct `pg`, then the actual app Knex module. It uses read-only metadata
transactions, checks matching connection inputs without displaying values, and
asserts the exact current test endpoint/database/app role, verified TLS, no schema
CREATE and no migration-history UPDATE. It starts no server, publishes no ports
and runs no migrations. Do not deploy until both paths pass. The endpoint comes
from verified management metadata, so a newly created test RDS is supported.

### 6. Load the synthetic fixture, set API DNS, start Backend/Caddy

On the **Mac**:

```bash
python3 -B scripts/lightsail/release.py load-scenario --config "$CYBERSIM_PRIVATE_ROOT/access/management.json" --known-hosts "$CYBERSIM_PRIVATE_ROOT/access/known_hosts" --commit "$BACKEND_COMMIT" --execute
```

The helper deliberately loads only `lightsail@2026-11-04.1`; its manifest migration
must match. No Airtable credential or production data is needed. Loading content
is an explicit mutation, not a normal release step. Future migrations may need
new app-role grants; use the [grants-only procedure](#refresh-app-role-grants)
instead of repeating password setup.

**After adding a migration:** the old fixture manifest will deliberately fail its
migration-level check. Regenerate the synthetic fixture on an owned local test DB
with `python3 tests/lightsail/verify-local.py --prepare-trial-scenario`, review the
export/manifest and tests, then commit and build a new pinned image. The helper
currently regenerates the same synthetic revision/tag; update its revision and
the host loader tag together if introducing a new revision. Never edit only the
manifest's migration name to bypass compatibility checks. Do not reset the hosted
DB or reload a fixture into a scenario with active games. Broader scenario imports
need a separately prepared workflow.

Once migrations, role setup and fixture loading are finished, use
[migration-credential cleanup](#remove-host-migration-credentials).

Create/review only the test API DNS record in Cloudflare:

| Type | Name | Target | Mode |
| --- | --- | --- | --- |
| A | `api-lightsail` | Current static IP from `access/deployment.json` | DNS only; TTL 300 |

Verify public resolution before initial deployment; ports 80/443 must reach Caddy
for ACME/HTTPS. Old NXDOMAIN answers can remain cached independently of the new
record's TTL. Compare authoritative/public DNS and local resolution; do not edit
a correct record repeatedly to defeat a local negative cache.

```bash
python3 -B scripts/lightsail/release.py deploy --config "$CYBERSIM_PRIVATE_ROOT/access/management.json" --known-hosts "$CYBERSIM_PRIVATE_ROOT/access/known_hosts" --commit "$BACKEND_COMMIT" --execute
curl --fail --silent --show-error https://api-lightsail.cybersim.app/health
```

Deployment waits for database-backed backend readiness, then starts Caddy on the
initial release. Host readiness alone does not prove public TLS; expect
`{"status":"ok"}` from the verified HTTPS request. Do not use `curl -k`.
Caddy retains certificates in Docker volumes; keep `/data` and `/config`.

### 7. Deploy the frontend and its optional custom domain

From the **UI repository** on the Mac, with the same private-root/UI-commit
variables set:

```bash
python3 -B scripts/lightsail-frontend.py deploy --config "$CYBERSIM_PRIVATE_ROOT/access/deployment.json" --artifact "$CYBERSIM_PRIVATE_ROOT/releases/frontend/$UI_COMMIT" --execute
```

This checks trial account/app identity, branch/API/scenario and archive checksum,
uploads the pinned ZIP and starts a deployment job. Signed upload URLs are never
printed. Its success means **job started**, not completed; verify the job and
browser result. Use `amplify_url` in fresh deployment metadata, not an old app ID.

For `lightsail.cybersim.app`, follow the
[UI custom-domain procedure](../../CyberSim-UI/docs/aws-amplify-deployment.md#trial-custom-domain).
Register the hostname with the trial Amplify app first, map only `lightsail` to
the trial branch, then add its generated routing/certificate CNAMEs to Cloudflare
as DNS only. Never point the frontend at the Lightsail IP or alter production
apex/`www` mappings. The trial configuration already allows both custom/default
frontend origins. Public DNS/HTTPS can work while Amplify's verification status
lags; check the actual records/site before changing anything.

Both frontend names start with `lightsail`, so the existing hostname-driven
scenario selector uses the fixture. Another scenario slug needs its own hostname
mapped to this same branch and an explicit backend allowed origin; no separate
frontend build/app or backend instance is inherently required. The current helper
still loads only the pinned fixture; extending it is follow-up work.

### 8. Record acceptance, not just page reachability

Run the [phase 3 matrix](plans/lightsail-migration.md#phase-3--deploy-the-isolated-trial-and-prove-behavior):
complete synthetic facilitator/player/projector game, refresh/sleep/network
interruption and subsequent updates, both Socket.IO transports, twelve-client
load, observation, deploy/rollback and restart/host recovery. Capture timing,
resource metrics and errors without participant data. Recurring noticeable
reconnects in normal games fail the trial even if reconnect logic hides them.
Set a short review/cleanup date and inspect actual billing. Production remains
separately gated.

## Credential and readiness recovery

Stop on failure; a secret upload does not restart a container, an image rollback
does not restore passwords/schema, and repeating migrations does not fix auth.

| Failure | Smallest appropriate action |
| --- | --- |
| Owner auth rejected / `--check-owner` says `NO` | Refresh only local migration.env from the verified test RDS current secret, re-upload that file, then retry the original operation. Do not reset the RDS owner password. |
| App auth rejected (`28P01`) | Run `probe-db`. A direct-pg failure establishes credential rejection before Knex. Align the DB app password with the saved runtime value using the hidden psql/clipboard procedure above, then probe again. Do not generate a third password. |
| Correct app password already set in PostgreSQL but local runtime file differs | Use `--update-app-password` at hidden prompts, re-upload runtime.env and probe. It preserves the import/admin secret and migration file. |
| Existing container still has old settings | After file delivery/probe, run the reviewed pinned `deploy` to recreate the backend. Never dump `docker inspect` environment output to compare secrets. |
| First deploy failed before active.env exists | `release.py status` needs active.env and may fail. Use bounded container state/log diagnostics below; no previous release exists for automatic rollback. |

Owner-file recovery commands on the **Mac**:

```bash
python3 -B scripts/lightsail/prepare-secrets.py --config "$CYBERSIM_PRIVATE_ROOT/access/management.json" --output-dir "$CYBERSIM_PRIVATE_ROOT/secrets" --refresh-owner --execute
python3 -B scripts/lightsail/release.py secrets --config "$CYBERSIM_PRIVATE_ROOT/access/management.json" --known-hosts "$CYBERSIM_PRIVATE_ROOT/access/known_hosts" --kind migration --secret-file "$CYBERSIM_PRIVATE_ROOT/secrets/migration.env" --execute
```

These replace only the existing validated migration file at 0600, using the
verified test RDS `AWSCURRENT` secret. They do not change a DB password, runtime
file, schema or services. For the alternative runtime synchronization, replace
`--refresh-owner` with `--update-app-password` and deliver `--kind runtime` with
`runtime.env`; this local helper makes no AWS/DB call and asks for the app password
**already set** in PostgreSQL. No file update is a substitute for a successful probe.

On the **host**, inspect bounded state and logs locally; redact before sharing:

```bash
sudo docker inspect --format 'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}} restarts={{.RestartCount}} health={{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}' cybersim-backend-1
sudo docker logs --tail 30 cybersim-backend-1
```

Credential preparation/check/refresh never prints secret values. Runtime secrets
are root-only on the host and recoverable privately off-host. The migration file
is optional for serving. Remove the host copy using the procedure below and
deliver a current one again only when required. RDS owner rotation and
app-role password rotation are distinct; coordinate file delivery and recreation.

## Routine releases and maintenance

Build a reviewed application artifact from a clean commit. Transfer it with
`release.py stage`, check schema compatibility and run `probe-db`. The owner then
runs `deploy` during a quiet maintenance window. Application releases do not
require Terraform. Migrations and scenario loads are separate operations;
serving keeps `MIGRATE_ON_START=false`.

An ordinary application release replaces only the backend container. Caddy stays
running. The host waits about 60 seconds for backend readiness; if that fails,
it attempts the previous active image when one exists. Explicit `release.py
rollback` selects that previous compatible image. Neither operation downgrades
the schema, restores data or undoes a password change. Retain the current and
previous artifacts and rehearse rollback before production adoption.

### Remove host migration credentials

After the last database operation, remove the host's owner-password file. This
is an explicit owner action, not automatic cleanup after every migration (role
setup and fixture loading may still need it). On the **Mac**, from Backend:

```bash
python3 -B scripts/lightsail/release.py remove-migration-secret --config "$HOME/.local/share/cybersim/lightsail/test/access/management.json" --known-hosts "$HOME/.local/share/cybersim/lightsail/test/access/known_hosts" --execute
```

The new action removes only `/opt/cybersim/shared/migration.env` and its possible
`.next` copy. It leaves runtime.env, certificates, releases and containers alone,
and is safe to repeat. It requires the updated host `release.sh`; source edits
on the Mac do not install it on the existing server.

For an existing host with the older release tool, the owner can instead open a
verified SSM shell and run the exact fixed-path operation:

```bash
sudo rm -f -- /opt/cybersim/shared/migration.env /opt/cybersim/shared/migration.env.next
sudo test ! -e /opt/cybersim/shared/migration.env
sudo test ! -e /opt/cybersim/shared/migration.env.next
```

Do not delete the local recovery files or runtime.env. Deletion removes the live
file paths; it is not a promise of forensic erasure from SSDs or prior snapshots.
For future DB work, refresh the local owner file from AWSCURRENT, explicitly
re-deliver it, perform the reviewed operation and remove the host copy again.

### Refresh app-role grants

New tables created by migrations may need serving grants. Initial role setup
asks for a password; maintenance grants must not change it.

The updated `test-role.sql` supports **`-v set_app_password=false`**. It requires
an existing app role and skips the password prompt. In an owner **host** shell:

```bash
export TRIAL_DB_HOST="$(sudo cat /opt/cybersim/expected-db-host)"
sudo grep -Fq '\if :set_app_password' /opt/cybersim/test-role.sql &&
sudo psql -X -W -1 -v ON_ERROR_STOP=1 -v set_app_password=false "host=$TRIAL_DB_HOST dbname=cybersim_lightsail_test user=cybersim_owner connect_timeout=10 sslmode=verify-full sslrootcert=/opt/cybersim/shared/rds-ca.pem" -f /opt/cybersim/test-role.sql
```

Only the owner-login password should be requested. The preceding check stops an
old script, which would ignore the flag and still prompt for a new app password.
Existing hosts need an owner-installed reviewed SQL update first. Default mode
still performs initial password setup. After granting, run the pinned `probe-db`
from the Mac and remove host migration credentials if they were re-delivered.
The new grants-only branch has not yet been exercised against PostgreSQL. Its
optional local check is `python3 -B tests/lightsail/check-role-grants.py`; the
current Mac has client-only libpq, not a server installation. No server was
installed for this review. Rehearse it in an owned local test DB before hosted use.

### OS and Docker updates

Run updates between games. Package changes can restart Docker/SSM/SSH, so budget
an interruption even when no reboot is requested. Keep the known working release
and state/secret recovery copies before maintenance. In an owner **host** shell:

```bash
sudo apt-get update
apt list --upgradable
sudo apt-get -s upgrade
```

Review the proposed package changes, then apply them interactively:

```bash
sudo apt-get upgrade
```

This includes eligible Docker packages from the configured Docker repository.
For a targeted Docker update instead of a general OS upgrade, inspect available
versions first, then review the proposed install before accepting it:

```bash
apt-cache policy docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
sudo apt-get install --only-upgrade docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
```

Do not purge Docker, remove volumes or rerun bootstrap as an update procedure.
Record resulting package versions with
`dpkg-query -W docker-ce docker-compose-plugin`; this contains no application secrets.
[Ubuntu security updates](https://ubuntu.com/security/cves/about) and
[Docker's Ubuntu package instructions](https://docs.docker.com/engine/install/ubuntu/).

If a console warning names a particular CVE/USN, inspect it with Ubuntu's Pro
client before applying a targeted fix. Replace the value below with the actual
identifier from that warning; do not invent a CVE or attach/enable a subscription
just to make a generic login banner disappear:

```bash
ISSUE=REPLACE_WITH_CVE_OR_USN_FROM_WARNING
sudo pro fix --dry-run "$ISSUE"
```

After reviewing the proposed fix and any service/subscription requirement, the
owner may run `sudo pro fix "$ISSUE"`. A fix can still require reboot; a message
about an available Pro service is not itself evidence of an unpatched deployed
package. [Ubuntu's pro fix guide](https://ubuntu.com/pro-client/docs/en/docs/explanations/fix_scenarios/).

### Reboot and verify recovery

On the **host**, inspect the pending-reboot marker:

```bash
if test -e /var/run/reboot-required; then
  cat /var/run/reboot-required
  if test -e /var/run/reboot-required.pkgs; then cat /var/run/reboot-required.pkgs; fi
fi
```

When the maintenance window is ready, run `sudo reboot`. Its SSM session will
disconnect. Wait for the node to return Online. On the **Mac**, from Backend:

```bash
python3 -B scripts/lightsail/session.py status --config "$HOME/.local/share/cybersim/lightsail/test/access/management.json" --execute
python3 -B scripts/lightsail/release.py status --config "$HOME/.local/share/cybersim/lightsail/test/access/management.json" --known-hosts "$HOME/.local/share/cybersim/lightsail/test/access/known_hosts" --execute
curl --fail --silent --show-error https://api-lightsail.cybersim.app/health
```

Expect Online identity, healthy running containers and `{"status":"ok"}`. Then
verify browser rejoin and a subsequent game update. Docker restores existing
containers unless they were intentionally stopped. An unhealthy status by itself
does not restart a running process; inspect bounded logs and DB/TLS/network state
rather than repeatedly restarting the service.

### Caddy image updates

Caddy is a **digest-pinned container**, so APT does not update it. Review a new
Caddy version/digest and record it in version-controlled Compose and bootstrap
pre-pull configuration. Use the maintenance window; replacing Caddy interrupts
HTTP/realtime connections. On the **host**, preserve the old configuration using
a fresh backup name before editing only the Caddy image pin:

```bash
CADDY_BACKUP="/opt/cybersim/compose.yaml.$(date -u +%Y%m%dT%H%M%SZ).bak"
sudo cp -a /opt/cybersim/compose.yaml "$CADDY_BACKUP"
sudoedit /opt/cybersim/compose.yaml
sudo docker compose --project-directory /opt/cybersim -f /opt/cybersim/compose.yaml --env-file /opt/cybersim/deployment.env --env-file /opt/cybersim/active.env config --quiet
sudo docker compose --project-directory /opt/cybersim -f /opt/cybersim/compose.yaml --env-file /opt/cybersim/deployment.env --env-file /opt/cybersim/active.env pull caddy
sudo docker compose --project-directory /opt/cybersim -f /opt/cybersim/compose.yaml --env-file /opt/cybersim/deployment.env --env-file /opt/cybersim/active.env up -d --no-deps caddy
```

Stop if any command fails. Keep the backup path in the maintenance record; its
shell variable does not survive a new terminal. Check HTTPS and client reconnects
as above. If necessary, restore that exact backup to compose.yaml and repeat
`up -d --no-deps caddy`. Preserve the certificate/data volumes throughout; never
use `down -v`. Reconcile the host file with the reviewed versioned pin afterward.

### Logs, capacity and trust

Inspect CPU and burst capacity in Lightsail metrics. Check memory/disk usage on
the host and note any unexpected client disconnects. Docker logs are limited to
10 MB × 3 files per container; the host journal is also bounded. Keep recovery
images before pruning disk space. Refresh the RDS CA through its official HTTPS
source and reviewed checksum, then test it; do not disable verification.

### Host replacement

Launch-time `user_data` is ignored for an existing instance; **source edits do
not update a running host**. Increment `host_generation` intentionally to install
new bootstrap/runtime files on a distinct host. This lifecycle is implemented;
the completed firewall-only apply retained the repaired host. A targeted in-place
repair also needs explicit review, verified transfer, syntax/permissions checks
and an owner-run install. Terraform is not a configuration synchronization agent.

For an approved trial replacement:

1. Preserve current state/backups, recovery secrets, artifacts, metadata and any
   required Caddy volumes privately. Do not copy the old SSM credential store.
2. Increment host generation and set console enrollment true in private variables.
   Review a fresh plan: host/public-ports/static-IP attachment replacement and
   private `/32` ingress change are expected; RDS/data, Amplify, static-IP resource,
   operator key, dedicated role and shared peering must be retained.
3. Owner applies. Refresh deployment metadata and exported names. Preserve old
   management metadata privately, then use a fresh management output path for
   new activation/discovery/trust. Retain strict keys; the new node has a new ID/key.
4. Repeat bootstrap, enrollment, tunneled stage, activation retirement and
   firewall closure. Verify new `/32` ingress and removal of old `/32`.
5. Re-deliver existing app credentials; do not regenerate them or rerun role setup
   blindly against the retained DB. Refresh owner credentials only if DB operations
   are needed. Probe, deploy the reviewed image and verify HTTPS/game recovery.
   Do not reload fixtures into a DB containing an ongoing trial game.
6. Reuse recovered Caddy volumes under a reviewed restore or allow certificate
   reissuance/warmup within ACME rate limits. Review/deregister only the retired
   managed node after the new host is verified.

The trial apply moves the static IP before bootstrap/enrollment is complete; it
is **not** a zero-downtime replacement recipe. Full replacement has not been
rehearsed. Production phase 4 must design a staged replacement/recovery procedure
and acceptable outage budget before
[approval B: production preparation](plans/lightsail-migration.md#boundaries-and-approval-points).

## Evidence, limitations and cost

| Evidence | Result / limit |
| --- | --- |
| Local application preparation | Previously passed 144 Backend tests, 26 UI tests, lint/secret scan, clean image/frontend builds, real Compose/Caddy HTTP + polling/WebSocket flows, DB TLS rejection/role checks, real UI reconnect recovery and a short twelve-client check. These do not prove hosted load/soak behavior. |
| Dependency update | [Backend refresh plan](plans/backend-dependency-refresh.md) records Knex 0.21→3.3 compatibility and Node/tooling refresh, package/audit evidence and remaining development-tool findings. Counts are dated evidence, not a current vulnerability guarantee. |
| Operator/host tools | Offline Python guards exercise SSM identity/access, signature handling, private credential operations and the real staging shell with synthetic archives/fake Docker for both image-ID formats. No cloud resources are used. |
| Infrastructure | Terraform format/validate and reviewed initial/SSM/firewall plans passed; owner applied. Initial post-provisioning plan had zero drift. Current state/metadata must be refreshed before another change. |
| Live isolated trial | Owner verified bootstrap repair, SSM enrollment/trust/tunnel/closure, private RDS `verify-full` TLS 1.3, pinned migrations, restricted-role dual-path probe, synthetic load and backend/frontend deployment. Public health/page/bundle/custom-URL HTTPS checks passed. |
| Still pending | Fresh cold-start from final source; complete browser game/transport/rejoin acceptance; two-hour load/48-hour observation; remote deployment/rollback; reboot/DB-outage/full-host replacement; backup restore and trial cleanup date. |

Runbook consolidation/review checks (2026-11-19): 50 offline tests, Backend lint,
JavaScript/Bash/Python syntax, Terraform format/validate, relative Markdown links
and heading anchors, Bash-example parsing, and staged secret scans passed.
A representative rendered launch is 12,579 bytes, below 16 KiB. ShellCheck is
unavailable. No remote operation, application rebuild, cold-start exercise or
full application test rerun was performed for this consolidation.

The retained live trial artifacts are Backend `5e5eed7eafc8cbceead5391a6e2df7c4fc01df7c`
and UI `35c7ab73214432fe89a9cf14a11cd3d2d062657e`. Later operator/host fixes are
separate source changes; existing hosts received targeted owner repairs. New
releases must be built from the newly reviewed committed source. Artifact
manifests hold archive checksums; host release.env pins the actual validated image
ID. Local retention is not a backup.

Recorded base estimate (rates checked 2026-11-04; recheck before new provisioning):

| Trial resource | USD/month |
| --- | ---: |
| Lightsail `small_3_0`: 2 GB, 2 vCPU, 60 GB, IPv4 | 12.00 |
| Temporary private RDS `db.t4g.micro`, Single-AZ, 730 hours | 11.68 |
| 20 GB RDS gp3 | 2.30 |
| RDS-managed master secret | 0.40 |
| **Base total** | **26.38** |

SSM hybrid pricing was rechecked on 2026-11-19: $0.05/session plus $0.002/Run
Command invocation. The former advanced-node hourly tier was removed in June
2026; this account reports `standard`. There is no additional ~$5/node monthly
advanced-tier line under the current model. See the [SSM cost check](aws-lightsail-session-manager.md#permissions-cost-replacement-and-evidence)
for sources, dates and an example. These usage charges are outside the base total.

The base estimate also excludes Amplify storage/transfer, secret API calls,
backup/snapshot/network overages, tax and unchanged production costs.
An attached static IP adds no separate Lightsail charge. No ALB, NAT gateway,
registry or paid monitoring agent is created. Future production compute starts
at $12/month while retaining existing RDS/Amplify; savings require eventual
approved EB/ALB cleanup. Recheck actual billing during the trial.

## Teardown and production transition

Test RDS has Terraform `prevent_destroy`, AWS deletion protection and a required
final snapshot. Cleanup requires reviewed setting/code changes and a destroy
plan, a unique final snapshot ID, retention decisions and dependency inventory.
Clean up only trial resources and retired managed nodes; preserve shared peering,
working EB and production RDS. Check residual snapshot/secret/Amplify/static-IP
costs after cleanup.

Production preparation, compatible migrations, DNS/Socket.IO cutover, rollback
to EB, observation and eventual EB/ALB retirement remain governed by
[phases 4–6](plans/lightsail-migration.md#phase-4--prepare-production-without-moving-traffic).
Keep stable production API routing, plan DNS propagation/reconnects and retain
compatible RDS data on rollback. Update accepted architecture/public claims only
after the owner's production decision.

## Source recovery and acceptance release

Both trial branches currently exist only locally in Git. The owner's device
backup may contain them, but off-device Git recovery has not been established.
A reviewed local commit preserves the index in repository history; it does not
create an independent copy. Owner-approved branch pushes would provide that copy
without opening PRs or changing AWS. Do not include private state, credentials
or release archives in those commits. Publishing branches is a separate action;
this runbook review has not pushed or deployed anything.

The next acceptance frontend must include the latest reviewed UI mainline fixes.
Fetch `origin`, commit the reviewed branch work, merge/rebase current `origin/main`
and resolve docs without reverting completed backlog items. Then run affected UI
tests/lint/build and prepare a new pinned frontend artifact for owner deployment.
The present `35c7ab7` trial image of the UI predates those fixes. Record the exact
new manifest revision in acceptance evidence so an old application defect is not
misclassified as a hosting defect.
