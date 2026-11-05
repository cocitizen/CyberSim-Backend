/* eslint-disable global-require */

const { createServer } = require('http');
const logger = require('./src/logger');

const startupPolicy = require('./src/startupPolicy');

const formatDbConnectionError = (err) => {
  const message = err?.message || String(err);

  if (message.includes('ENOTFOUND')) {
    return 'Database host could not be resolved. Check the RDS endpoint in DB_URL.';
  }

  if (
    message.includes('ECONNREFUSED') ||
    message.includes('ETIMEDOUT') ||
    message.includes('Timeout acquiring a connection') ||
    message.toLowerCase().includes('timeout')
  ) {
    return 'Database connection timed out or was refused. Check that the backend can reach RDS on port 5432, and verify VPC and security group rules.';
  }

  if (message.includes('password authentication failed')) {
    return 'Database authentication failed. Check the username and password in DB_URL.';
  }

  if (message.includes('does not exist')) {
    return 'Database does not exist. Check the database name in DB_URL.';
  }

  if (message.toLowerCase().includes('ssl')) {
    return 'Database SSL connection failed. Check PostgreSQL SSL settings and DB_URL configuration.';
  }

  return 'Database connection failed. Check network, TLS, credentials, and database configuration.';
};

const checkDatabaseConnection = async (db) => {
  try {
    await db.raw('select 1');
    logger.info('Database connection successful');
  } catch (err) {
    throw new Error(formatDbConnectionError(err));
  }
};

const runDatabaseSetup = async (db, migrateOnStart) => {
  try {
    if (process.env.NODE_ENV === 'test') {
      await db.migrate.rollback({}, true);
      await db.migrate.latest();
      await db.seed.run();
      logger.info('Database successfully reset');
    } else if (migrateOnStart) {
      await db.migrate.latest();
      logger.info('Database migrations completed');
    }
  } catch (err) {
    throw new Error(
      'Database migration failed; inspect migration status using the runbook.',
    );
  }
};

(async () => {
  try {
    // Validate env first (before importing modules that may open handles)
    const { migrateOnStart } = startupPolicy();

    const db = require('./src/models/db');
    const app = require('./src/app');
    const createSocket = require('./src/socketio');

    // First confirm we can reach the database at all
    await checkDatabaseConnection(db);

    // Then run migrations / test reset
    await runDatabaseSetup(db, migrateOnStart);

    const port = process.env.PORT || 8080;
    const http = createServer(app);
    const io = createSocket(http);

    http.listen(port, '0.0.0.0', () => {
      logger.info(`Server is running at port: ${port}`);
    });

    let shuttingDown = false;
    const gracefulShutdown = async () => {
      logger.info('Got kill signal, starting graceful shutdown');
      if (shuttingDown) return;
      shuttingDown = true;

      const forceTimer = setTimeout(() => {
        logger.error('Graceful shutdown timed out; forcing exit');
        process.exit(1);
      }, 10000);

      try {
        // io.close also closes HTTP and the in-memory rooms. Clients must rejoin.
        await new Promise((resolve) => io.close(resolve));
        await db.destroy();
        clearTimeout(forceTimer);
        logger.info('Graceful shutdown finished.');
        process.exit(0);
      } catch (_) {
        logger.error('Graceful shutdown failed.');
        process.exit(1);
      }
    };

    process.on('SIGTERM', gracefulShutdown);
    process.on('SIGINT', gracefulShutdown);
  } catch (err) {
    // Driver/configuration errors may contain a connection URL or password.
    const code = /^[A-Z0-9_]+$/.test(err?.code || '')
      ? err.code
      : 'STARTUP_FAILED';
    logger.error(
      { code },
      'Startup failed. Check configuration, database TLS/connectivity, and migration status using the runbook.',
    );

    process.exit(1);
  }
})();
