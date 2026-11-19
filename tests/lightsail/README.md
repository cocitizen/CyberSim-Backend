# Local Lightsail verification

These helpers use disposable local databases and synthetic data. They are
excluded from the application image. Operator build/inventory/release commands
remain in `scripts/lightsail/`; host configuration is in
`infra/aws-lightsail/runtime/`.

From the Backend root, with existing dependencies and Docker available:

```bash
python3 tests/lightsail/verify-local.py
python3 tests/lightsail/verify-local.py --reconnect
python3 tests/lightsail/verify-local.py --image /PRIVATE/backend-release
python3 tests/lightsail/verify-local.py --knex-baseline /PRIVATE/verified-knex-0.21.21-release
python3 -B -m unittest discover -s tests/lightsail -p 'test_*.py'
```

The runner creates its own certificates and local PostgreSQL containers, supplies
explicit synthetic connection settings, and removes its containers/volumes on
completion. It does not use existing local env files or AWS. `--full` also runs
the normal Backend test suite against that owned disposable database.
`--reconnect` needs the companion UI checkout and its existing dependencies;
`--image` needs a verified local image artifact and the companion UI proxy check.

`--knex-baseline` uses a previously verified clean amd64 image containing Knex
0.21.21 to initialize the owned local schema and synthetic `lightsail` revision.
It then checks Knex 3.3.0 against the same database: migration history/data are
retained with no pending migrations, and real scenario export/import works.
The old image must already be available locally; this option never pulls,
deploys, or connects to an existing database. The baseline fixture is loaded
inside the old image, and round-trip export files use a temporary directory.

`--prepare-trial-scenario` invokes `prepare-test-scenario.js` to regenerate the
tracked synthetic `lightsail@2026-11-04.1` revision. Use it intentionally and
review the resulting fixture/manifest diff; ordinary verification does not
regenerate that fixture. Keep the JavaScript helper behind this runner so it
receives the explicit owned-local-database guards.

See the [operator guide](../../docs/aws-lightsail-deployment.md) for private
storage, release instructions, recorded evidence, and the live checks that local
verification cannot establish.

`test_network_policy.py` captures the versioned bootstrap's UFW command arguments
without executing a firewall. It checks console-only enrollment and default-closed public SSH,
denial of private/peered SSH and IPv6, and absence of operator CIDRs
from host launch inputs. Live host/network verification remains required.

`test_session.py` checks account/environment and managed-node identity guards,
private credential files, default dry runs, strict SSM tunnel targets, installer
signature/failure handling, authenticated host-key collection and activation
cleanup. These tests are synthetic; they do not enroll a node or prove a live
session/file transfer.

`test_image_staging.py` runs the actual staging shell against synthetic image
archives and a fake Docker CLI, covering legacy config and containerd manifest
IDs, digest/platform rejection, temporary-copy cleanup and fixed-path migration
credential removal that preserves runtime credentials/certificates/releases. It does not start Docker.
`test_prepare_secrets.py` uses synthetic passwords/mocked AWS and clipboard calls
for private creation, comparison, atomic owner refresh and app-password alignment.
`test_runtime_probe.py` runs Node with fake drivers to prove recreated test-RDS
endpoints pass the metadata guard, mismatched/non-trial endpoints never connect,
and authentication failures do not expose a synthetic secret canary. It makes no
network/database connection. The offline suite requires Python 3, Node and Bash.

Optional grants-only SQL integration check, when a **full PostgreSQL server**
installation is already available locally (client-only libpq is insufficient):

```bash
python3 -B tests/lightsail/check-role-grants.py
```

It creates a private disposable cluster with a Unix socket and no TCP listener,
checks password preservation, serving privileges, repeatability, wrong-database
and missing-role rejection, then stops/removes that cluster. It never reads env
files or selects an existing DB. This is separate from the offline unit suite.
The current Mac has client tools only, so this integration check could not run;
no server/dependency was installed for it.
