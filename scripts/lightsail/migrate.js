/* eslint-disable global-require */
const { databaseUrl } = require('../../src/databaseConfig');

// This entry point is deliberately trial-only. It never runs resets or seeds.
async function main() {
  const url = databaseUrl(process.env.DB_URL);
  if (
    process.env.DEPLOYMENT_ENVIRONMENT !== 'test' ||
    process.env.NODE_ENV !== 'production' ||
    url.pathname !== '/cybersim_lightsail_test' ||
    process.argv[2] !== '--confirm-test-database'
  ) {
    throw new Error(
      'Refusing migration: explicitly confirmed trial database required.',
    );
  }
  const db = require('../../src/models/db');
  try {
    await db.migrate.latest();
    console.log('Trial database migrations completed.');
  } finally {
    await db.destroy();
  }
}

if (require.main === module) {
  main().catch(() => {
    console.error(
      'Trial migration failed. No reset or automatic rollback was attempted.',
    );
    process.exitCode = 1;
  });
}

module.exports = main;
