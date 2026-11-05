const assert = require('assert');
const db = require('../../src/models/db');

async function main() {
  const url = new URL(process.env.DB_URL);
  assert.strictEqual(process.env.CYBERSIM_OWNED_LOCAL_TEST, '1');
  assert.strictEqual(url.hostname, 'localhost');
  assert.strictEqual(url.pathname, '/cybersim_test_lightsail');
  await db.migrate.latest();
  await require('../seedTestData')(db); // eslint-disable-line global-require
  await db.raw(
    "CREATE ROLE cybersim_app LOGIN PASSWORD 'synthetic-runtime-only'",
  );
  await db.raw('REVOKE CREATE ON SCHEMA public FROM PUBLIC');
  await db.raw(
    'GRANT CONNECT ON DATABASE cybersim_test_lightsail TO cybersim_app',
  );
  await db.raw('GRANT USAGE ON SCHEMA public TO cybersim_app');
  const tables = await db('pg_tables')
    .select('tablename')
    .where({ schemaname: 'public' });
  // The serving user deliberately cannot update migration metadata. Startup
  // would fail if the supposedly disabled migration path were still executed.
  await Promise.all(
    tables
      .filter((t) => !t.tablename.startsWith('knex_'))
      .map((t) =>
        db.raw(
          'GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE ?? TO cybersim_app',
          [t.tablename],
        ),
      ),
  );
  await db.raw(
    'GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO cybersim_app',
  );
  console.log(
    'Restricted synthetic runtime role prepared without migration-table privileges.',
  );
}

main()
  .catch(() => {
    console.error('Local runtime-role preparation failed.');
    process.exitCode = 1;
  })
  .finally(() => db.destroy());
