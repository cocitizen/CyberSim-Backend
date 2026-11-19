# Plan: refresh Backend dependencies

**Status:** Local refresh completed. Its candidate was subsequently deployed in
the separately approved isolated Lightsail trial; production EB is unchanged.
Authorized 2026-11-05; verification update 2026-11-06.
**Scope:** Backend runtime and development packages, current stable releases,
and a current Node LTS baseline. UI React/build-tool modernization is separate
backlog work at the owner's request. This plan covers local preparation, not
authorization for live changes; the Lightsail plan owns those separate gates.
**Branch:** `codex/lightsail-deployment`; companion system documentation is on
the same local branch in CyberSim-UI.

## Direction and constraints

- Prefer maintained stable releases; most npm packages have no LTS policy.
  Node 26 is the current LTS line according to the official release schedule.
- Preserve API/Socket.IO behavior, scenario isolation, validation, CORS,
  secret-safe logging, verified DB TLS, and explicit Lightsail migrations.
- Remove redundant `body-parser` in favor of Express's JSON middleware and
  replace the deprecated Express Pino wrapper with `pino-http`.
- Update Express, Pino, Helmet, Airtable, Yup, dotenv, Jest, Supertest, lint and
  formatting tools. Resolve breaking changes through tests, not weaker controls.
- The old Airbnb/import lint packages do not support current ESLint. Migrate
  the effective enabled rules to flat configuration and a maintained import
  plugin; keep a record of retained/replaced rules rather than dropping checks.
- Keep JavaScript source as JavaScript. Upgrade TypeScript tooling if required
  by the selected tooling; do not introduce a language migration incidentally.
- Preserve the working Beanstalk system and all ignored private files/state.

## Steps and verification

- [x] Inspect package inventory, current versions, support/peer constraints, and
  both repositories' clean working state; record UI work separately.
- [x] Prepare current package set and Node LTS; inspect dependency-tree changes.
- [x] Adapt middleware, log serialization, validation, test and lint tooling.
- [x] Run lint/format checks, full Backend tests against an owned disposable
  PostgreSQL instance, driver TLS checks, real Socket.IO/UI reconnect checks,
  and synthetic old-Knex-to-new-schema compatibility/scenario round-trip checks.
- [x] Build a clean pinned image, check private-file canaries/non-root identity,
  and run actual Compose/Caddy checks for REST, both Socket.IO transports,
  restricted DB role, header/CORS boundaries, redaction and restart readiness.
- [x] Check full and production npm audits, outdated direct dependencies, and
  source/control-plane boundaries; record exceptions and live checks pending.
- [x] Commit locally and update authoritative plan/backlog/operator evidence.

## Sources and outstanding decisions

- [Node releases](https://nodejs.org/en/about/previous-releases)
- [Express 5 migration](https://expressjs.com/en/guide/migrating-5/)
- [ESLint support](https://eslint.org/version-support/)
- [Jest 30 upgrade](https://jestjs.io/docs/upgrading-to-jest30)

Production release approval is separate. A passing local suite is not a check
of live Beanstalk configuration, RDS schema, public HTTPS, or AWS networking.
Record actual results and remaining work here before pausing or finishing.

## Implementation and local evidence

- Node baseline: 22 to current LTS 26.13.0, with `.nvmrc`, package engines, and
  immutable Docker base aligned. The official macOS archive checksum was checked
  before using an isolated temporary runtime; system/default Node was not changed.
- Runtime: Express JSON middleware replaces the direct body-parser dependency;
  pino-http replaces the deprecated Express Pino wrapper. Parent minimal log
  serializers remain, and test logging has no worker-based pretty transport.
- Tooling: current ESLint flat configuration ports all 159 enabled baseline
  rules to maintained import tooling. No active rules were lost. Unsupported
  cycle-analysis optimization metadata was removed; prior caught-error variable
  behavior is explicit. Thirteen obsolete no-console suppression comments were
  removed because that rule was already off.
- The old Jest lint plugin enabled zero rules, so it and the unnecessary
  TypeScript compiler/peer chain were removed. Source remains JavaScript and
  Jest type definitions remain development-only for editor/test authoring.
- Jest matcher aliases and dual callback/promise cleanup were adapted without
  removing assertions. Logger mocks now provide the current Pino level metadata.
- Full Backend tests (24 suites/144 tests), dedicated TLS/config/logging checks,
  real UI/Socket.IO gameplay/reconnect/short twelve-client checks, and the
  old-Knex/schema-history/scenario round-trip rehearsal pass under Node 26.
  Six Python guards, lint, all-rule retention, and npm dependency-tree checks pass.
- Direct package `npm outdated --json` is empty. Production audit: zero;
  full audit: 23 affected development packages (20 moderate, three low,
  zero high/critical). This is down from 31 before the broad refresh. The
  remaining graph traces through minimatch, glob, and deepmerge in current
  lint/test/watch tooling. Suggested audit fixes include downgrading maintained
  tools to old/EOL majors; no such downgrade or forced transitive override is
  introduced. Findings remain tracked for upstream/applicability review; no risk
  acceptance or vulnerability-free claim is implied. Production has 148
  dependencies, down from 157 after the preceding Knex-only cleanup.
- UI runtime/build packages are unchanged. Its React/CRA modernization is in
  the system backlog at the owner's explicit request.

### Direct package versions

| Package | Previous installed | Current installed |
| --- | --- | --- |
| `airtable` | 0.11.6 | 0.12.2 |
| `cors` | 2.8.6 | 2.8.6 |
| `dotenv` | 8.2.0 | 18.0.9 |
| `express` | 4.22.3 | 5.3.0 |
| `helmet` | 4.0.0 | 8.3.0 |
| `knex` | 3.3.0 | 3.3.0 |
| `pg` | 8.23.1 | 8.23.1 |
| `pino` | 6.5.0 | 10.4.0 |
| `pino-http` | 5.8.0 | 11.0.0 |
| `socket.io` | 4.8.4 | 4.8.4 |
| `yup` | 0.32.11 | 1.7.1 |
| `@types/jest` | 26.0.24 | 30.0.0 |
| `cross-env` | 10.1.0 | 10.1.0 |
| `eslint` | 7.32.0 | 10.14.0 |
| `eslint-config-prettier` | 6.15.0 | 10.1.8 |
| `eslint-plugin-import-x` | new direct dependency | 4.17.1 |
| `eslint-plugin-prettier` | 3.4.1 | 5.5.7 |
| `globals` | 13.24.0 | 17.14.0 |
| `husky` | 9.1.7 | 9.1.7 |
| `jest` | 26.2.2 | 30.5.2 |
| `nodemon` | 2.0.4 | 3.1.14 |
| `pino-pretty` | 4.8.0 | 13.2.0 |
| `prettier` | 2.8.8 | 3.9.10 |
| `supertest` | 4.0.2 | 7.3.1 |

Removed direct packages: `body-parser`, `express-pino-logger`,
`eslint-config-airbnb-base`, `eslint-plugin-import`, and `eslint-plugin-jest`.
Body-parser remains a supported internal Express dependency; removal here means
removing our redundant direct dependency, not deleting Express internals.

## Final image and completion evidence (2026-11-06)

Implementation commit: `5e5eed7eafc8` (full revision in the artifact manifest).
Companion UI backlog commit: `fc7719c`; UI runtime/package files are unchanged.
The clean amd64 artifact is `/private/tmp/cybersim-backend-current-candidate`.
Its manifest records the archive checksum and immutable image ID:
`sha256:9fd8bee17b8b185b93be5f9c12d09692c2331984b7ef1e60375dcd0616e7664b`.
The temporary directory is local evidence, not a durable recovery backup.

The build installed 148 production dependencies and reported zero audit findings.
Private-file canary checks across image layers and the non-root check passed.
Offline inspection confirmed Node 26.13.0, Express 5.3.0 and Pino 10.4.0, and
absence of the deprecated Express Pino wrapper, TypeScript compiler, ESLint and
Jest type definitions. Actual Compose/Caddy checks passed polling/WebSocket
create/start/pause/finish, private verified database TLS, restricted serving
role, disabled startup migrations, CORS and forwarded-header boundaries,
credential-canary exclusion from both backend/proxy error logs, and restart
readiness. All owned disposable containers/volumes were removed.

At completion of this local refresh, source/lockfiles were committed locally and
no image had been pushed or uploaded. Live host/bootstrap, real AWS networking/RDS, public ACME, remote
release/rollback, real Airtable import, browser acceptance, sustained load and
host replacement remain outside these local checks. The Lightsail migration
plan retains its separate live-trial and production approvals. Preserve the
working EB system and its private state/artifacts; this local refresh changed no
live resources. Subsequent trial deployment evidence belongs to the
[Lightsail runbook](../aws-lightsail-deployment.md#evidence-limitations-and-cost),
not this historical local-check snapshot.
