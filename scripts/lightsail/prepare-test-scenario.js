/* Regenerate the versioned, synthetic trial fixture from the existing local
 * test data. This helper is excluded from production images. */
const assert = require('assert');
const db = require('../../src/models/db');
const seed = require('../../tests/seedTestData');
const {
  saveScenarioRevision,
} = require('../../src/services/scenario/saveScenarioRevision');

async function main() {
  const url = new URL(process.env.DB_URL);
  assert.strictEqual(process.env.CYBERSIM_OWNED_LOCAL_TEST, '1');
  assert.strictEqual(url.hostname, 'localhost');
  assert.strictEqual(url.pathname, '/cybersim_test_lightsail');
  await db.migrate.latest();
  await seed(db);
  await db('scenario')
    .where({ slug: 'cso' })
    .update({ slug: 'lightsail', name: 'Lightsail synthetic trial' });
  await saveScenarioRevision({
    scenarioSlug: 'lightsail',
    scenarioRevision: '2026-11-04.1',
  });
  console.log(
    'Synthetic lightsail@2026-11-04.1 revision prepared. No production or Airtable data used.',
  );
}

main()
  .catch(() => {
    console.error('Synthetic revision preparation failed.');
    process.exitCode = 1;
  })
  .finally(() => db.destroy());
