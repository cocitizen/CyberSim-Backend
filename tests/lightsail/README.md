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
python3 -B -m unittest discover -s tests/lightsail -p 'test_*.py'
```

The runner creates its own certificates and local PostgreSQL containers, supplies
explicit synthetic connection settings, and removes its containers/volumes on
completion. It does not use existing local env files or AWS. `--full` also runs
the normal Backend test suite against that owned disposable database.
`--reconnect` needs the companion UI checkout and its existing dependencies;
`--image` needs a verified local image artifact and the companion UI proxy check.

`--prepare-trial-scenario` invokes `prepare-test-scenario.js` to regenerate the
tracked synthetic `lightsail@2026-11-04.1` revision. Use it intentionally and
review the resulting fixture/manifest diff; ordinary verification does not
regenerate that fixture. Keep the JavaScript helper behind this runner so it
receives the explicit owned-local-database guards.

See the [operator guide](../../docs/aws-lightsail-deployment.md) for private
storage, release instructions, recorded evidence, and the live checks that local
verification cannot establish.
