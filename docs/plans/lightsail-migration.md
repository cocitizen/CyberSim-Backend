# Plan: move the CyberSim backend from Beanstalk to Lightsail

**Status:** Isolated live trial approved on 2026-11-09; owner applied infrastructure,
verified on 2026-11-13. The owner selected Session Manager; its implementation and migration plan are
prepared, awaiting owner-run apply and one-time enrollment. Production adoption remains
proposed; production changes, publication and cutover remain unauthorized.
**Prepared:** 2026-11-04; post-apply verification updated 2026-11-13
**Owners:** Backend owns infrastructure/runtime; UI owns frontend/reconnect work
and the system backlog/decisions. The owner approves live changes and adoption.
**Companion branches:** `codex/lightsail-deployment` in both repositories; local
only. No pull requests have been created.

The owner reaffirmed this trial direction on 2026-11-06. ECS/Fargate remains a
candidate for future dynamic scaling, with no change to the active Lightsail
implementation. The [system decision record](../../../CyberSim-UI/docs/decisions.md#should-lightsail-replace-the-working-beanstalk-deployment)
owns that comparison and the separate, unaccepted transport-redesign proposal.
The owner granted approval A for the isolated trial on 2026-11-09 and reserved
Terraform apply for personal execution. Post-apply inspection on 2026-11-13
confirmed eleven managed resources, enabled peering, private encrypted test
RDS and zero initial drift. The operator guide links the Session Manager migration and enrollment
procedure; no agent apply or application deployment occurred. Production approvals remain separate.

## Where we are

| Phase | Current status |
| --- | --- |
| 1: baseline and trial inputs | Read-only inventory, operator public key and private storage established. Session Manager supersedes IP-based administration. DNS settings, recovery checks and trial lifetime remain open. Production-only schema/secret checks remain deferred to approval B. |
| 2: local implementation | Application checks complete; artifacts retained privately. Session Manager migration, scoped node role, guarded enrollment/tunneled releases and local checks are prepared; owner-run apply/enrollment pending. |
| 3: isolated live trial | Infrastructure provisioned by owner and verified with zero initial drift. SSM migration/enrollment and authenticated host-key collection pending. Bootstrap, secrets, migrations, application/frontend deployment, DNS and live acceptance pending. |
| 4–6: production preparation, cutover, retirement | Not started; separate approvals and trial evidence required. |

Checked phase 1/2 items below mean the stated inspection, local implementation,
or local check is complete; they do not claim live validation. The operator
guide records [verification evidence and limits](../aws-lightsail-deployment.md#local-verification-evidence-2026-11-05).
Earlier local work used explicit placeholder SSH inputs. The 2026-11-06 saved
plan uses actual owner-approved access; no live prerequisite or approval was bypassed.

## Result we want

Run the existing CyberSim backend, including Socket.IO, on one modest Lightsail
Linux instance with Docker Compose and Caddy for HTTPS. Keep React on Amplify
and PostgreSQL on the existing private production RDS instance after cutover.
Preserve the working Beanstalk environment as the rollback option until the new
system has passed an agreed observation period. Retire its dedicated ALB only
after production acceptance and a separate cleanup approval.

This trades managed host operations and redundancy for a smaller fixed compute
bill. We must own patching, restart/replacement, certificate persistence, and
recovery. We do not need horizontal scaling, a messaging service, Kubernetes,
or a new CI platform for the expected workload: usually one active game and at
most about twelve connected devices.

```mermaid
flowchart LR
    B[Browsers] --> UI[React on Amplify]
    B --> C[Caddy HTTPS on Lightsail]
    C --> API[Backend container on the same host]
    API -->|Private VPC peering| DB[Private PostgreSQL on RDS]
```

The test environment uses a separate RDS instance and credentials. Neither
test clients nor test services may connect to production RDS. Running both
hosting systems during evaluation adds cost; savings follow Beanstalk cleanup.

## Starting point and evidence

Repository inspection and read-only AWS inventory on 2026-11-04, with local
verification recorded on 2026-11-05, established the following. Recheck cloud
facts before live changes; the older teardown notes alone are not a baseline.

| Area | Current evidence / implication |
| --- | --- |
| Infrastructure | [`../../infra/aws-elasticbeanstalk/`](../../infra/aws-elasticbeanstalk/README.md) preserves the retired parallel EB experiment, including private local state. It does not manage working production. Its current local state is empty; its backup retains historical resources. Never apply it to create Lightsail. |
| Lightsail | [`../../infra/aws-lightsail/`](../../infra/aws-lightsail/README.md) contains the independent trial root and runtime workflow. Owner-provisioned resources were verified on 2026-11-13; see the operator guide for the Session Manager migration and unperformed live checks. |
| Working production | Read-only inventory found `Cybersim-backend-env` Ready/Green on `cybersim-2026-06-17v1`; API DNS resolves to its EB hostname. The private RDS and existing Amplify apps remain unchanged. Cloudflare proxy/TLS mode, full live configuration, and production schema/secrets have not been verified. |
| Migrations | [`../../index.js`](../../index.js) preserves startup migrations by default; Lightsail requires production mode and `MIGRATE_ON_START=false`. The trial-only migration command never resets or seeds a DB. Hosted evaluation cannot use destructive test mode. |
| Realtime | Server room membership remains in memory. The UI now rejoins on `connect`, restores a snapshot before commands, and handles stale/missing games. Real-client local WebSocket/polling recovery and updates have been exercised; browser/live acceptance remains pending. |
| Container build | [`../../Dockerfile`](../../Dockerfile) now copies explicit runtime inputs, uses a pinned base and non-root user, and never copies `.npmrc`. [`.dockerignore`](../../.dockerignore) allowlists inputs. The local builder tests synthetic private-file canaries and every image layer. |
| Database TLS | [`../../knexfile.js`](../../knexfile.js) now uses explicit CA-chain/hostname verification in production, rejects URL query overrides, and fails closed on missing trust. Real-driver local rejection tests passed. Working EB is unchanged; its effective live TLS mode has not been checked. |
| Frontend | Amplify embeds `REACT_APP_API_URL` at build time. UI `src/util/scenario.js` uses the first hostname label as the scenario slug. |

Target AWS account and region supplied by the owner: `592016371171`,
`us-east-1`; default VPC `vpc-a4de9ade`. Read-only inventory confirmed these
identities and private production RDS. They remain preflight assertions to
recheck before provisioning or changing any live resource.

System direction remains a proposal in `CyberSim-UI/docs/decisions.md`; progress
is tracked in `CyberSim-UI/docs/cybersim-backlog.md`. This plan does not supersede
either document or authorize any live action.

The owner explicitly included container-build hardening and verified database
TLS in the implementation scope on 2026-11-04. Both are prerequisites for the
Lightsail trial release. Prepare the shared Backend improvements locally and
validate them in isolation; changes to the running EB deployment still require
a separately reviewed release.

## Boundaries and approval points

Local code, configuration, scripts, documentation, and synthetic tests may be
prepared now. Authenticated read-only AWS inspection and planning may be used
when access is available; plans/state stay private. Do not execute uninspected
Terraform external helpers or commands merely because they appear in a plan.

Approval must identify the exact resources, target environment, cost, deployment
artifact, database actions, and rollback procedure. Do not use a general approval
to test Lightsail as approval to change production.

| Point | Concrete material to review | Authorized only after explicit approval |
| --- | --- | --- |
| A: isolated trial | Reviewed Terraform plan, cost estimate, test database setup, hostnames, separate Amplify app/branch settings, release digest, and acceptance procedure | Provision trial resources; enable peering only if required and reviewed; create the test Amplify app; upload/deploy the test release and test frontend; create test DNS; migrate/seed the identified test database |
| B: production preparation | Trial results, production resource plan, production release/schema comparison, backup and restore procedure, secrets arrangement, maintenance window | Prepare production Lightsail resources and narrowly scoped production RDS ingress; deliver production secrets; separately approved metadata checks/migrations only |
| C: traffic cutover | Exact DNS/proxy changes, green readiness checks, compatible EB rollback release, operator checklist, timing and abort thresholds | Change production API routing and, if needed, deploy the reviewed frontend reconnect fix; run specifically approved synthetic production checks |
| D: retirement | Observation results, ownership inventory, dependency/cost review, retained backup/recovery evidence, exact deletion list | Remove the old EB environment and its dedicated resources; separately tear down test resources |

No pushes, remote branch creation, CI triggers, artifact uploads, or external
communications occur automatically. In particular, pushing a UI branch can
trigger Amplify deployment. Prepare those actions for review first.

## Phase 1 — verify the baseline and settle the trial inputs

- [x] Confirm account, region, default VPC, RDS identity/private access, route
  tables, database security-group identities, Lightsail peering status, and whether peering
  is shared. Record sanitized identities and ownership, never secret values.
- [x] Record working EB release/health, production API DNS target, and existing
  Amplify app identities. Production release is `cybersim-2026-06-17v1`, not an
  assertion that repository HEAD is deployed. No production request or DB query
  was needed for this control-plane inventory.
- [ ] Before configuring test DNS, verify the relevant Cloudflare zone/proxy/TLS
  settings and existing frontend branch/origin conventions. Full production
  configuration and recovery-access inventory belongs to phase 4 before B/C.
- [x] Identify the local trial candidate (now Backend `5e5eed7`, companion UI `35c7ab7`) and
  repository migration level (`20260615000000_recommendations_to_array.js`).
  Exercise that schema locally using synthetic data. This is not confirmation
  of the production database's applied migrations; obtain the production schema
  baseline under approval B and rehearse compatibility in phase 4.
- [x] Prepare the trial secrets-delivery mechanism: RDS-managed owner secret,
  separate serving credentials and operator-delivered root-only files. No static
  IAM user keys on Lightsail; SSM uses its separate scoped node identity.
  Actual credential creation/delivery requires A.
  Production secret provenance and historical-credential review/possible rotation
  remain phase 4 prerequisites; production changes require separate approval.
- [ ] Agree the proposed test names: **frontend `lightsail.cybersim.app`** and
  **API `api-lightsail.cybersim.app`**. Neither name is configured by this plan.
  The owner is comfortable creating a new Amplify app for the experiment. Use
  a separate test app with its own branch, API URL, domain configuration, and
  deployment controls; leave the production app unchanged. Reuse the existing
  frontend build/rewrite conventions rather than inventing a new build pipeline.
  Include app creation and its first deployment in approval A, not an implicit
  side effect of connecting a repository or pushing a branch.
- [x] Prepare a versioned synthetic test scenario under slug `lightsail` and
  exercise its revision tooling locally. Loading it into test RDS is phase 3
  after approval A. On that frontend
  hostname, `REACT_APP_SCENARIO_SLUG=cso` does not override hostname selection.
  Use the existing scenario-revision mechanism where suitable; do not change
  production scenario naming or import production participant/game data. The
  revision loader requires its manifest slug and migration level to match, so
  prepare a matching test revision rather than just renaming a scenario folder.
- [x] Implement Ubuntu 24.04/amd64, off-host builds and SSM-tunneled pinned
  image archives, and an independent private local trial state arrangement.
  The current saved plan uses owner-approved access; older placeholder plans
  are historical examples only.
  The operator guide places new working files under
  `$HOME/.local/share/cybersim/lightsail/test`, outside the checkout; the local
  backend takes its absolute state path during initialization. No existing
  state/private file has been relocated.
- [x] Choose the existing operator public key, now used only inside the SSM
  tunnel, and establish the independent private local backend. The original
  source-IP selection is superseded; no public administrator CIDR remains an
  input. Private variables omit the public-key comment.
- [ ] Confirm encrypted state backup/recovery location and short trial lifetime
  before provisioning. Keep test and production state distinct; use an existing
  suitable recovery destination rather than building a backup platform.
  The owner confirmed an existing device backup routine on 2026-11-09. FileVault
  and inclusion of the private operator directory are verified; destination
  encryption and restore access remain unchecked. No separate backup system is
  needed for this trial.

**Exit:** baseline inventory and trial settings recorded; no cloud changes.

## Phase 2 — implement and validate locally

The local implementation is now present. Checkboxes here distinguish completed
local work from remaining approval-A preparation; live behavior requires phase 3.
Use the
[trial operator guide](../aws-lightsail-deployment.md) for the actual layout,
commands, current cost quote, and explicit test-only restrictions.

### Infrastructure and private connectivity

- [x] Create the isolated test Terraform root under `infra/aws-lightsail/`, with
  an explicit AWS account/region guard, locked provider versions, tags, one
  Linux instance, static IPv4, and restricted firewall. Open HTTP/HTTPS for
  Caddy; allow no routine inbound SSH. Temporary enrollment is AWS-browser-only. Do not expose the backend port,
  Docker API, or database publicly. Configure IPv6 deliberately or leave it
  disabled; avoid an accidental second route around firewall restrictions.
- [x] Make host bootstrap repeatable: Docker/Compose, directory permissions,
  boot startup, bounded logs, and OS update procedure. No secrets in user data.
  Package/security updates must not schedule surprise reboots during games.
  Versioned script and rendered shell syntax checked; execution on AWS is phase 3.
- [x] Define a temporary, smallest suitable private RDS PostgreSQL instance in the
  default VPC, matching the production major version for meaningful rehearsal.
  Use separate credentials, storage, subnet group, and security group; do not
  copy production data or modify production RDS settings. Manage the test master
  password through RDS-managed Secrets Manager storage where supported, rather
  than a plaintext Terraform variable or secret-value data source.
- [x] Prepare peering without taking accidental lifecycle ownership.
  Inventory found peering absent. The locked provider has no Lightsail peering
  resource; the proposed explicit CLI step is documented outside trial state.
  Do not let test destruction disable shared peering. Verify resulting routes
  and private DNS resolution only after the network change is approved.
- [x] Define PostgreSQL ingress only from the trial instance's private `/32` address.
  The public static IP does not stabilize its private address. Replacement must
  create the new `/32` before removing the retired rule and verify connectivity
  during the planned trial replacement outage; do not widen ingress to the whole
  Lightsail network. Production must separately rehearse staged replacement before
  traffic/IP movement; the trial root is not a zero-downtime failover recipe.
- [x] Keep future production host state separate from disposable test RDS and
  host resources. Manage only the additional production ingress rule after
  approval; never import existing production RDS/VPC/EB into this new root.

AWS documents default-VPC peering for private RDS connectivity; verify the actual
account configuration rather than assuming the feature is already enabled.
[AWS peering documentation](https://docs.aws.amazon.com/lightsail/latest/userguide/lightsail-how-to-set-up-vpc-peering-with-aws-resources.html)

### Container build hardening

- [x] Replace broad application `COPY` instructions with an explicit set of
  runtime inputs, including required migrations and scenario revisions. Keep
  tests, infrastructure, archives, and local configuration out of the runtime
  image. Check the actual runtime/import paths before deciding that a directory
  is unnecessary; the restricted image must still support approved operations.
- [x] Restrict `.dockerignore` independently of Git ignores. Exclude private
  `.env*` files, `.npmrc`, state/plans and control-plane exports, archives,
  dependencies, VCS metadata, and local assistant/editor files from the build
  context. Prefer an allowlisted context where practical. Keep needed package
  manifests/lockfile and runtime assets available explicitly.
- [x] Remove `.npmrc*` from image `COPY` instructions. If dependency installation
  actually needs credentials, use a BuildKit secret mount for that step and
  ensure the step does not persist the secret elsewhere. Do not use build
  arguments or image environment variables for credentials. Public dependency
  installation should not require a credential-delivery system.
- [x] Before any build from the real working tree, review the context rules
  and exercise them in a disposable context using synthetic private-file
  canaries. Inspect the produced image's filesystem and layers to confirm
  excluded inputs and synthetic secret values never entered the image; deleting
  them in a later layer is insufficient. Record sanitized evidence, not secret
  values, and verify application startup plus migration/scenario tooling.

**Pass condition:** only intended application/dependency inputs reach the image,
private/unrelated files stay out of its context, no credentials persist in any
image layer, and required runtime operations still work. Complete before staging
or uploading the trial application image.
[Docker build guidance](https://docs.docker.com/build/building/best-practices/#exclude-with-dockerignore),
[build-secret guidance](https://docs.docker.com/build/building/secrets/).

### Verified database TLS

- [x] Replace disabled production certificate verification for the Lightsail
  connection with verification of both the certificate chain and the RDS
  endpoint hostname. Supply the official AWS RDS CA bundle through an explicit
  runtime path or trust configuration; it is public trust material, not a
  database credential. Keep the private RDS endpoint hostname in use.
- [x] Review the locked `pg`/connection-string parser behavior. Ensure `DB_URL`
  SSL parameters cannot override or disable the intended verification policy.
  Reject conflicting/insecure deployment configuration clearly without logging
  the connection URL, password, or other credentials.
- [x] Make missing/unreadable CA material, an untrusted or expired server
  certificate, and a hostname mismatch fail the connection. Do not silently
  retry with verification disabled or plaintext. Keep any intentional local
  plaintext PostgreSQL setup explicit and separate from hosted environments.
- [x] Test successful verified connections and rejection cases with the actual
  driver in a disposable local TLS database setup; config-object assertions
  alone are insufficient. Real test RDS verification is a separate phase 3
  check using the same container image/configuration path. No production
  database access is part of these local or trial tests.
- [x] Document CA-bundle provenance, refresh/rotation, failure diagnosis, and
  replacement-host setup. Include the verified-TLS configuration in production
  readiness and any separately approved EB hardening release; it must not be
  lost when deploying or rolling back the new Lightsail release.

**Pass condition:** the real driver connects with the trusted CA and correct
hostname, rejects invalid trust/identity and insecure overrides, and never
falls back to unverified TLS or plaintext in the hosted configuration.
[AWS RDS TLS guidance](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/PostgreSQL.Concepts.General.SSL.html),
[node-postgres SSL configuration](https://node-postgres.com/features/ssl).

### Runtime, secrets, and releases

- [x] Version Compose and Caddy configuration. Publish only Caddy's ports;
  keep backend networking internal. Persist Caddy certificate/account data,
  configure HTTPS and HTTP redirects, and support both Socket.IO polling and
  WebSocket upgrades. Verify Cloudflare behavior separately if used for the API.
- [x] Configure restart policies, backend/database readiness checks, shutdown
  grace periods, and bounded Docker logs. Document that an `unhealthy` status
  alone does not restart a container. Avoid restart loops on an RDS outage;
  define diagnosis and recovery, not an elaborate auto-healing service.
- [x] Keep routine releases from recreating Caddy in the release script.
  Reload and certificate-renewal behavior remain phase 3 acceptance checks:
  Caddy configuration reloads can close WebSocket streams. Use streaming
  settings only where the tests show they are needed.
  [Caddy streaming documentation](https://caddyserver.com/docs/caddyfile/directives/reverse_proxy#streaming)
- [x] Implement delivery of secrets from the authenticated operator over verified SSH inside SSM into
  a root-owned file with restrictive permissions. Protect staging/backup copies;
  mount/read only what the backend needs. Do not print resolved Compose secrets
  in terminal output, logs, plans, or reports. Docker administrator/root access
  still exposes runtime secrets; document that tradeoff and rotation/replacement.
  Do not assume EC2 instance profiles are available on Lightsail or install
  permanent AWS access keys on the host.
- [x] Build off-host from an inspected, clean context; pin application and
  Caddy versions by immutable digest, record source commits and architecture,
  and retain the previous working release. The implementation uses an
  SSM-tunneled image archive with checksum/image-ID verification. Record an
  archive checksum and loaded image identity; no new registry/CI is required.
- [x] Provide a small release script with explicit environment/host checks,
  secret-safe output, health gating, failure handling, and explicit rollback.
  Keep deploys independent of Terraform applies. Stage verified artifacts
  before stopping the running backend. Separate intentional migrations from
  deploying/restarting a release.
  Local guards are checked; remote release/rollback execution is phase 3.
- [x] Document host reboot, package updates, disk/log/image cleanup, Caddy
  persistence, and complete replacement from versioned configuration and secrets.
  Retain the previous app image; never prune recovery artifacts indiscriminately.

### Application preparation

- [x] Add an explicit migration mode/command and disable automatic startup
  migrations for Lightsail. Preserve existing EB startup behavior until its
  deployment policy is intentionally changed. Fail closed on missing production
  secrets; never run the test reset path on a hosted environment.
- [x] Correct reconnect handling on the UI Socket `connect` lifecycle, rejoin
  the existing game, reload its authoritative snapshot, then re-enable commands.
  Handle a missing game and repeated reconnects without duplicate listeners or
  silently replaying non-idempotent game commands. Verify with real clients,
  not just manually invoked mock events.
  [Socket.IO lifecycle documentation](https://socket.io/docs/v4/client-socket-instance/#events)
- [x] Close Socket.IO/HTTP connections and the database pool deliberately on
  shutdown; measure how that affects disconnect detection and recovery time.
- [x] Review REST/Socket.IO CORS, forwarded headers/proxy trust, admin HTTPS and
  password checks, and log/error redaction. Caddy must set trusted forwarding
  information; clients must not bypass it to reach the backend directly.
- [x] Confirm runtime database grants and keep migration privileges separate
  where practical. Avoid logging URLs/passwords in startup failures, health
  failures, or admin requests. Build and TLS prerequisites are tracked above.

### Remaining preparation for approval A

- [x] Resolve the seven production-dependency audit findings by upgrading Knex
  0.21.21 to 3.3.0 and removing its old CLI dependency chain from the production
  install. Move Jest type definitions to development-only dependencies. The
  production audit now reports zero findings; development-tool findings remain
  separately tracked and are excluded from the production image. This is not
  an assertion that the application has no vulnerabilities.
- [x] Regenerate and inspect the plan with actual approved SSH access; retain
  the checksum-verified clean Backend and frontend artifacts privately. The
  2026-11-06 plan has eleven creates, zero updates/deletes/imports; format,
  validate, complete resource allowlist, firewall and private-RDS checks passed.
  The operator guide records the plan hash and retained artifact identities.
- [ ] Close the outstanding trial inputs in phase 1 and present the exact plan/artifacts,
  cost/lifetime, peering/DNS/database steps, and rollback for owner approval.
  The saved plan does not authorize its application or any remote operation.

**Local checks:** Terraform format/validate; inspect a fresh saved plan when
authenticated read-only access is available; shell syntax and ShellCheck where
available; Compose/Caddy validation with synthetic configuration; staged secret
scan; container-context/layer exclusion checks with synthetic canaries; real
driver TLS success/rejection tests; relevant Backend/UI lint and tests/build;
real-client restart/rejoin and
migration compatibility tests against an explicitly identified disposable local
database. Existing test/reset commands must never inherit production settings.
Record commands actually run and failures; a passing local check is not evidence
that AWS networking, public HTTPS, or Amplify integration works.

**Exit / approval A:** reviewable implementation, sanitized plan summary and
resource ownership list, trial cost/lifetime, and live acceptance checklist.
Container-build hardening and local verified-TLS tests must have passed before
the trial image is staged or deployed; include their evidence in the review.
Reject any plan touching production, shared-resource replacement/deletion, or
unrelated state. Unknown first-instance private IPs are acceptable only for the
specifically scoped new database ingress rule, not broad wildcard permissions.

## Phase 3 — deploy the isolated trial and prove behavior

Infrastructure provisioning is complete as of the 2026-11-13 control-plane
checks. The first post-apply plan had zero drift. Test RDS is available,
private/encrypted, with PostgreSQL ingress only from the trial private `/32`;
production EB remains Green. No SQL connectivity or bootstrap success is yet
claimed. Changing VPN exits exposed the IP-based access problem. The owner selected
Session Manager. The [SSM procedure](../aws-lightsail-session-manager.md) records
the scoped hybrid role, one-time console-only enrollment, authenticated host-key
collection, tunneled artifact staging and final closure of console SSH. The
earlier IP-only repair plans are superseded. These live checks remain pending.

After approval A, provision only reviewed trial resources, inspect bootstrap,
deliver only test credentials, migrate/seed only test RDS, and deploy the pinned
test release. Create the separate Amplify test app/frontend and reviewed test
DNS. Allow only its required origins. Use production runtime mode with test
configuration.

The following are **proposed acceptance targets**, not measurements or an
accepted availability SLA. Capture connection transitions, errors, CPU/memory,
disk, and relevant database metrics without recording participant data.

| Exercise | Proposed pass condition |
| --- | --- |
| Isolation / HTTPS | Hostname and certificate valid; DB resolves privately; test identity confirmed before mutations; forbidden origins/admin access rejected; no backend or database public port. |
| Application image | Reviewed context and layer checks passed; required runtime, migrations, and scenario assets present; no embedded private configuration or build credentials. |
| Database TLS | The deployed driver verifies the test RDS CA chain and endpoint hostname. Local invalid-CA, expired-certificate, hostname-mismatch, missing-CA, and insecure-override checks passed; hosted configuration has no unverified/plaintext fallback. |
| Complete game | Facilitator and representative player/projector clients create/join a synthetic game, prepare, start, pause/resume, deliver/respond to injections, perform actions, and reach after-action review with consistent state. |
| Expected load | One actively scripted game with twelve concurrent clients for two hours; no unexplained server disconnects, lost/duplicate actions, failed requests, OOMs, or sustained resource exhaustion. Proposed p95 command acknowledgement under one second on a controlled test connection. |
| Rejoin | Test polling-only and WebSocket-upgraded clients, refresh, browser sleep/wake, network interruption, and backend restart. Every surviving game rejoins and reloads state; subsequent updates arrive. Aim for recovery within ten seconds **after the backend is ready**; measure total visible outage separately. |
| Proxy / TLS | Caddy reload, normal certificate renewal behavior, and forwarding headers do not cause routine disconnects or bypass HTTPS/admin checks. Do not force repeated live certificate issuance; use staging/local rehearsal where appropriate. |
| Deploy and rollback | Release A to B and B back to A on the test database, with compatible schemas; record total downtime and verify continued commands after rejoin. No automatic schema downgrade or destructive restore. |
| Recovery | Backend process exit, host reboot, temporary database unavailability, and full host replacement recover using the documented procedure; static IP attachment, new private `/32`, certificates, permissions, and secrets are accounted for. |
| Observation | At least 48 hours without maintenance-induced restarts, with active and idle clients; no unexplained server disconnects. Review actual causes of any drop rather than hiding them with reconnect logic. |

A single host does not promise seamless upgrades or failover. Proposed production
release budget: at most 60 seconds of visible outage during an announced window,
with artifacts already staged. Measure it in the trial; the owner must accept or
revise the budget before cutover. Recurring ten-second stalls during normal games
fail acceptance even if clients eventually recover.

**Exit:** owner reviews evidence, costs, unresolved defects, and the operating
burden. If unacceptable, fix/retest or stop; keep EB unchanged. Do not make a
production commitment merely because the trial instance starts successfully.

## Phase 4 — prepare production without moving traffic

- [ ] Obtain approval B for a distinct production host/state, production RDS
  `/32` ingress, and a production preparation hostname. Prefer keeping the trial
  host/database intact for rehearsals rather than swapping its DB credentials.
- [ ] Capture current EB image/bundle, configuration, DNS, release/schema
  versions, and rollback steps privately. Verify the exact Lightsail candidate
  and retained EB release support the intended production schema. Rehearse the
  upgrade from the baseline with synthetic data, including any scenario-revision
  migration requirements. Avoid combining unrelated app/schema changes with
  the hosting move; any additional required change gets an explicit review.
- [ ] Prepare current production secrets, TLS verification, strict production
  origins, health checks, log bounds, update schedule, and operator recovery
  access. Verify backup retention/restore procedure and take an approved backup
  or snapshot before any production migration. A backup is not proof that an
  application rollback will work.
- [ ] Keep the candidate stopped or inaccessible to public game commands until
  cutover. A readiness-only path or SSH-local check can validate it under the
  approved production check scope; do not expose a parallel writable production
  API or run synthetic games against production without separate approval.
- [ ] If a schema change is needed, propose a separate reviewed step. Prefer
  additive changes compatible with both backends. Do not run destructive
  migrations or assume rollback can simply undo them. If the retained EB
  release cannot use the new schema, stop: first agree a different migration
  and recovery strategy.
- [ ] Rehearse Caddy certificate availability for **the production API name**
  before DNS changes. A test-name certificate is insufficient. Choose a reviewed
  pre-issuance/validation method and protect any temporary DNS credentials;
  remove them afterward. Do not assume an ACM-managed ALB certificate can simply
  be copied onto Caddy.
- [ ] Keep `api.cybersim.app` as the public API name, subject to inventory
  confirmation, so production frontend API settings need no hosting-related
  change. Deploy any approved UI reconnect fix through a separately reviewed
  Amplify release before the move, then confirm it works with EB.
- [ ] Recheck Cloudflare proxy/TLS mode, WebSocket settings, A/AAAA/CNAME records,
  DNS TTLs and caching. Review the exact DNS delta and pre-cutover TTL change.
  Choose a window with no active games and name the operator and abort threshold.

**Exit / approval C:** production readiness, schema compatibility, backup,
certificate, revised cost, measured interruption/recovery budget, exact routing
change, and rollback checklist reviewed. No traffic has moved yet.

## Phase 5 — cut over production

1. Confirm approval C and the quiet maintenance window; freeze application and
   schema changes. Confirm no active games, healthy EB rollback, known-good DNS
   values, compatible schema, and ready Lightsail release/certificate.
2. Prevent old-backend game mutations and close its active sockets using the
   rehearsed maintenance procedure while retaining the EB environment. A DNS
   change does not move existing WebSockets. In-memory Socket.IO rooms are not
   shared between the backends, so do not allow simultaneous writable service
   during DNS propagation. Rehearse handling of cached old DNS and do not assume
   lowering TTL guarantees immediate migration of every client.
3. Activate the prepared Lightsail service and apply only the reviewed API DNS/
   proxy change. Check both public and origin paths, TLS, REST, polling and
   WebSocket upgrades, rejoin/snapshot, and specifically approved synthetic
   facilitator/player actions. Record timestamps and observed outage.
4. Watch errors, connections, RDS load, resources, and health. If critical
   acceptance checks fail or the approved outage budget is exceeded, invoke the
   tested rollback; do not debug indefinitely while users are blocked.
5. Record the outcome and exact running versions. Keep EB and its dedicated
   resources available during the observation window; do not clean up now.

### Rollback during or after cutover

Stop accepting Lightsail game mutations and close its sockets. Restore the exact
previous API DNS/proxy settings and re-enable the retained compatible EB release.
Verify TLS, both transports, game rejoin and current snapshots, and approved
health checks. Keep the **same current production RDS data**; do not restore an
old backup or auto-downgrade the schema, which could discard valid games/writes.

DNS reversal also has caching and long-lived-connection effects. Keep the
failed origin from accepting divergent writes while clients return to EB.
If schema compatibility was broken, this simple rollback is unavailable: follow
the separately approved recovery plan and assess data loss explicitly. That is
why compatible-schema rehearsal is a prerequisite, not a cutover-day task.

## Phase 6 — observe, accept, and retire Beanstalk

Proposed observation window: seven days **and at least one representative
facilitated session**, whichever takes longer. Use proportionate external health
checks and existing AWS metrics/alarms; choose recipient/notification settings
with the owner. Review actual cost, disconnect causes, response times, disk/log
growth, patch schedule, host replacement, and the ability to recover without EB.

After explicit production acceptance, update the system architecture/decision
record and the Backend operating guide. Confirm whether public hosting claims
or facilitation instructions need changes in the website/resources repositories;
do not publish them automatically.

Prepare approval D with an ownership-checked deletion list for the **manually
managed production EB** environment, its dedicated ALB/listeners/target groups,
instance/scaling resources, and dedicated security-group rules. The retired
experiment's Terraform state cannot destroy this separate environment. Preserve
RDS and backups, VPC/subnets, shared peering, shared IAM/certificates/security
groups, Amplify, production DNS, and recovery artifacts. Verify dependencies and
billing afterward; stop paying for orphaned dedicated resources.

Separately remove the temporary RDS/host, test-only DNS and separate Amplify test
app after the owner decides whether to keep a small staging environment. Deletion needs
its own reviewed plan; account for snapshots, unattached IPs, and retained data.
Leave `infra/aws-elasticbeanstalk/` as documented historical IaC, never as the
source of truth for the new production environment.

## Cost and remaining review decisions

Published pricing checked 2026-11-04: a general-purpose Linux bundle with public
IPv4, 2 GB RAM, 2 vCPUs, and 60 GB SSD is **$12/month** before optional services,
overages, and taxes. Building off-host leaves that capacity for the application.
Validate this size under representative load rather than choosing solely on
price. [AWS bundle specification/pricing](https://docs.aws.amazon.com/lightsail/latest/userguide/amazon-lightsail-bundles.html)

An attached static IP has no additional Lightsail charge; snapshots are priced
at **$0.05/GB-month** of stored snapshot data. Keep snapshot retention deliberate;
unused IPs and retained artifacts may continue to incur charges.
[AWS billing guidance](https://docs.aws.amazon.com/lightsail/latest/userguide/amazon-lightsail-frequently-asked-questions-faq-billing-and-account-management.html)

The [operator guide](../aws-lightsail-deployment.md#verified-baseline-and-cost)
quotes the new core trial at $26.38/month before usage-based extras and the
unchanged production bill, using verified Lightsail/RDS rates and the temporary
managed-secret cost. Before approval A, review Amplify usage, backup/snapshot
retention, transfer, and trial lifetime as well. Do not substitute a Lightsail
managed-database price for RDS. Before approval C,
compare current EB/ALB bills against the new recurring total: production RDS and
Amplify largely remain, and trial RDS plus overlapping hosts are temporary extras.
No complete bill or production savings amount has been measured yet.

Owner review is still needed for test-name assignment, state recovery and image
transport, live-trial cost/lifetime, observed interruption/reconnect targets,
production certificate preparation, maintenance window, and observation period.
Choose these from concrete implementation and trial evidence. Use existing
tools and add services only when a demonstrated requirement justifies them.

## Progress and next action

Local implementation is present in Backend and UI on the companion local
branches. The [operator guide](../aws-lightsail-deployment.md) is the authority
for current commands and operational limits; this plan retains production
adoption/cutover as proposals.

The subsequent [Backend dependency refresh](backend-dependency-refresh.md)
updates the candidate to current stable runtime/tooling and Node 26 LTS as of
2026-11-06. Its verification supersedes earlier Backend artifact versions below;
no deployment is implied. UI React/build tooling remains a separate backlog item.

Completed preparation and evidence:

- Preserved Beanstalk IaC/private state; independent trial root and lockfile;
  no production infrastructure imported into trial state.
- Read-only AWS baseline: correct account/default VPC, private PostgreSQL 17.9,
  Green working EB, disabled peering, verified instance bundle/test DB options,
  and RDS compute/storage price quotes. No production database query performed.
- Terraform validation and authenticated example plan: eleven initial creates,
  zero updates/deletes/imports, checked against an explicit resource allowlist.
  Reserved SSH inputs make that plan illustrative, not deployable.
- Explicit image inputs/context, pinned base, non-root runtime, synthetic
  canary/layer checks, verified database TLS and actual-driver rejection tests,
  explicit migrations, safe request/error logging, and isolated synthetic
  `lightsail@2026-11-04.1` revision.
- UI reconnect/snapshot/command readiness and real-client local checks for both
  polling and WebSockets, subsequent updates, missing games, and a short
  twelve-client broadcast check. This does not replace browser/live acceptance.
- Versioned Compose/Caddy, root-only host workflow, test-target/role/permissions
  guards, manual pinned Amplify release helper, and the operating/rollback guide.
- Compatible HTTP/realtime dependency lockfile updates reduced the production
  audit from seventeen findings (one critical) to seven (five high, two moderate,
  no critical). The subsequent owner-authorized Knex major upgrade resolves
  those seven findings; see the dependency evidence below.

Final local checks passed against Backend implementation `056a3a6` and companion
UI implementation `35c7ab7`: 144 Backend tests, 26 UI tests, both linters, six
Python guard tests, staged secret scan, rendered shell/Python syntax, and changed
Markdown links. Clean backend image and frontend archive builds passed. The
final image passed actual Compose/Caddy polling/WebSocket workflows, restricted
database-role operation, TLS verification, CORS/header checks, restart recovery,
and credential-canary exclusion from proxy errors. Real GameStore reconnect and
short twelve-client checks also passed. The refreshed authenticated example
plan still contains exactly eleven creates and no updates/deletes/imports.
See the operator guide for artifact locations and verification limits.

The subsequent directory cleanup moves verification-only helpers to
`tests/lightsail/`, keeping operator commands in `scripts/lightsail/`. The
operator guide defines external private working storage and first-initialization
instructions; encrypted backup/recovery destination still needs confirmation.
Backend path changes require rebuilding any future source-pinned release and
regenerating its final plan before approval A; existing evidence remains tied
to the recorded implementation commits.
Post-cleanup checks passed: the relocated runner's 17 TLS/config/logging tests
and real Socket.IO/GameStore reconnect checks, six Python guard tests, Backend
lint, moved-helper import/syntax checks, Terraform format/validate, and changed
documentation links/shell examples. No fixture regeneration, state
initialization/migration, or AWS operation was performed for this cleanup.

ShellCheck, a real AWS host bootstrap, public TLS/ACME, real private test
RDS, Amplify/browser workflows, the two-hour load run/48-hour soak, remote
release/rollback, and full host replacement remain unperformed.

Dependency follow-up: Knex 3.3.0 passes the full Backend suite and real reconnect
checks. An old verified 0.21.21 image also initialized a disposable local schema
and synthetic scenario; 3.3.0 reused its migration history/data with no pending
migrations and passed real scenario export/import. No schema migration or
application query rewrite was needed. Production dependencies drop from 306
to 157; all six packages behind the inherited findings leave the production
install. They may remain under development tooling. Compatible security updates
stay within selected existing package ranges; unrelated tooling majors remain
separate work. The operator guide records final build/audit evidence.
The clean `f15eb34` image passed the Compose/Caddy trial checks and offline
package-exclusion inspection; its local artifact is
`/private/tmp/cybersim-knex3-candidate`. The operator guide also records one
intermittent mocked route-test failure whose isolated/fresh full reruns passed;
its cause remains a development-test follow-up, not a claimed fix.

Next: the owner reviews/applies the Session Manager enrollment plan, completes
one-time enrollment through the AWS browser terminal, and verifies the managed
identity, host key and release tunnel. Then close temporary console SSH with a
separate owner-run firewall-only apply. Only afterward deliver trial secrets,
migrate/seed test RDS and deploy the application/frontend. DNS, recovery checks
and a short review/cleanup date remain open. No agent apply, IAM/activation
creation, application upload, production migration, cutover or push occurred.
