/* eslint-disable global-require */
/* Run only through verify-local.py against its owned synthetic TLS database. */
const assert = require('assert');
const fs = require('fs');
const os = require('os');
const path = require('path');

let db;
let temporaryRoot;

async function main() {
  const mode = process.argv[2];
  const url = new URL(process.env.DB_URL);
  assert.strictEqual(process.env.CYBERSIM_OWNED_LOCAL_TEST, '1');
  assert(['localhost', 'db_valid'].includes(url.hostname));
  assert.strictEqual(url.pathname, '/cybersim_test_lightsail');
  assert(['baseline', 'upgraded'].includes(mode));
  const version = require('knex/package.json').version;
  assert.strictEqual(version, mode === 'baseline' ? '0.21.21' : '3.3.0');
  db = require('../../src/models/db');
  const {
    loadScenarioRevision,
  } = require('../../src/services/scenario/loadScenarioRevision');
  if (mode === 'baseline') {
    assert.strictEqual(await db.schema.hasTable('knex_migrations'), false);
    await db.migrate.latest();
    await loadScenarioRevision({
      scenarioSlug: 'lightsail',
      scenarioRevision: '2026-11-04.1',
    });
    console.log(
      'Old Knex initialized the owned local schema and synthetic trial content.',
    );
    return;
  }

  const before = await db('knex_migrations').select('id', 'name').orderBy('id');
  assert.strictEqual(
    before.at(-1).name,
    '20260615000000_recommendations_to_array.js',
  );
  const [, pending] = await db.migrate.latest();
  assert.deepStrictEqual(pending, []);
  assert.deepStrictEqual(
    await db('knex_migrations').select('id', 'name').orderBy('id'),
    before,
  );
  const scenario = await db('scenario').where({ slug: 'lightsail' }).first();
  const injections = await db('injection')
    .where({ scenario_id: scenario.id })
    .orderBy('id');
  assert.strictEqual(injections.length, 3);

  temporaryRoot = fs.mkdtempSync(
    path.join(os.tmpdir(), 'cybersim-knex-upgrade-'),
  );
  const {
    saveScenarioRevision,
  } = require('../../src/services/scenario/saveScenarioRevision');
  await saveScenarioRevision({
    scenarioSlug: 'lightsail',
    scenarioRevision: 'knex-upgrade-check',
    rootDir: temporaryRoot,
  });
  const restored = await loadScenarioRevision({
    scenarioSlug: 'lightsail',
    scenarioRevision: 'knex-upgrade-check',
    rootDir: path.join(temporaryRoot, 'seeds/scenarios'),
  });
  assert.strictEqual(restored.counts.injection, 3);
  assert.deepStrictEqual(
    await db('injection').where({ scenario_id: scenario.id }).orderBy('id'),
    injections,
  );
  console.log(
    'Knex 0.21.21 to 3.3.0: existing migration metadata/data preserved; real scenario export/import passed.',
  );
}

main()
  .catch(() => {
    console.error(
      'Owned-local Knex upgrade compatibility check failed. No production database used.',
    );
    process.exitCode = 1;
  })
  .finally(async () => {
    if (db) await db.destroy();
    if (temporaryRoot)
      fs.rmSync(temporaryRoot, { recursive: true, force: true });
  });
