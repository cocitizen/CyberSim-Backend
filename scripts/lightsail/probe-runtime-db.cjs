// Streamed over SSH by release.py probe-db; executed by node on stdin in /app.
const assert = require('node:assert/strict');
const { createRequire } = require('node:module');

const appRequire = createRequire(`${process.cwd()}/package.json`);
const { Client } = appRequire('pg');
const { createDatabaseConfig, databaseUrl } = appRequire(
  './src/databaseConfig',
);
const url = databaseUrl(process.env.DB_URL);
// The endpoint changes when test RDS is recreated. The operator client verifies
// AWS metadata before passing this public hostname; never hard-code one host.
const expectedHost = process.argv[2];
assert.match(
  expectedHost,
  /^cybersim-lightsail-test\.[a-z0-9]+\.us-east-1\.rds\.amazonaws\.com$/,
);
assert.equal(url.hostname, expectedHost);
assert.equal(url.pathname, '/cybersim_lightsail_test');
assert.equal(url.username, 'cybersim_app');
assert.equal(process.env.DB_TLS_MODE, 'verify-full');
const client = new Client(createDatabaseConfig().connection);
const sql =
  'SELECT current_database() AS database, current_user AS db_user, ssl, version AS tls_version, has_schema_privilege(current_user,$1,$2) AS can_create_schema_objects, has_table_privilege(current_user,$3,$4) AS can_write_migration_history FROM pg_stat_ssl WHERE pid=pg_backend_pid()';
const bindings = ['public', 'CREATE', 'public.knex_migrations', 'UPDATE'];

function verify(row) {
  console.log(JSON.stringify(row));
  assert.equal(row.db_user, 'cybersim_app');
  assert.equal(row.database, 'cybersim_lightsail_test');
  assert.equal(row.ssl, true);
  assert.equal(row.can_create_schema_objects, false);
  assert.equal(row.can_write_migration_history, false);
}

(async () => {
  let stage = 'direct pg connection';
  let db;
  try {
    await client.connect();
    await client.query('BEGIN READ ONLY');
    const {
      rows: [row],
    } = await client.query(sql, bindings);
    await client.query('ROLLBACK');
    verify(row);
    console.log('Direct pg connection verified.');

    stage = 'application Knex connection';
    db = appRequire('./src/models/db');
    // Keep Knex's fallback driver logging from printing raw exception details.
    db.client.logger.error = () =>
      console.error('Knex driver error; raw details withheld.');
    const actual = new Client(db.client.connectionSettings)
      .connectionParameters;
    const expected = client.connectionParameters;
    const same = ['host', 'port', 'user', 'database', 'password'].every(
      (key) => actual[key] === expected[key],
    );
    console.log('Application Knex connection inputs match direct pg:', same);
    assert(same, 'Application connection inputs differ');
    await db.transaction(async (trx) => {
      await trx.raw('SET TRANSACTION READ ONLY');
      const result = await trx.raw(sql.replace(/\$\d/g, '?'), bindings);
      verify(result.rows[0]);
    });
    console.log('Application Knex connection verified.');
    console.log(
      'App DB authentication, TLS and restricted privileges verified.',
    );
  } catch (error) {
    const allowed = [
      '28P01',
      '42501',
      '42P01',
      'ECONNREFUSED',
      'ETIMEDOUT',
      'ENOTFOUND',
      'ERR_TLS_CERT_ALTNAME_INVALID',
      'UNABLE_TO_VERIFY_LEAF_SIGNATURE',
      'CERT_HAS_EXPIRED',
    ];
    console.error(
      `App DB probe failed at ${stage}:`,
      allowed.includes(error.code)
        ? error.code
        : 'configuration or validation error',
    );
    process.exitCode = 1;
  } finally {
    if (db) await db.destroy();
    await client.end();
  }
})();
