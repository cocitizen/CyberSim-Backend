const fs = require('fs');
const net = require('net');

// Keep parsing errors independent of their input: URL errors can include secrets.
function databaseUrl(value) {
  let parsed;
  try {
    parsed = new URL(value);
  } catch (_) {
    throw new Error('DB_URL must be a valid PostgreSQL URL.');
  }
  if (
    !['postgres:', 'postgresql:'].includes(parsed.protocol) ||
    !parsed.hostname ||
    parsed.search ||
    parsed.hash
  ) {
    throw new Error(
      'DB_URL must use PostgreSQL and contain no query parameters or fragment. Configure TLS separately.',
    );
  }
  return parsed;
}

function createDatabaseConfig(env = process.env) {
  const production = env.NODE_ENV === 'production';
  const mode = env.DB_TLS_MODE || (production ? 'verify-full' : 'disable');
  if (!['verify-full', 'disable'].includes(mode)) {
    throw new Error('DB_TLS_MODE must be verify-full or disable.');
  }
  if (production && mode !== 'verify-full') {
    throw new Error('Production requires DB_TLS_MODE=verify-full.');
  }
  // pg reparses connectionString, overriding an explicit ssl object. Accepting
  // no URL query parameters prevents ssl/host options from bypassing this policy.
  const parsed = databaseUrl(env.DB_URL);
  let ssl = false;
  if (mode === 'verify-full') {
    if (net.isIP(parsed.hostname) || parsed.hostname.startsWith('/')) {
      throw new Error('Verified database TLS requires a DNS hostname.');
    }
    if (!env.DB_SSL_CA_FILE) {
      throw new Error('Verified database TLS requires DB_SSL_CA_FILE.');
    }
    let ca;
    try {
      ca = fs.readFileSync(env.DB_SSL_CA_FILE, 'utf8');
    } catch (_) {
      throw new Error('The configured database CA bundle cannot be read.');
    }
    if (!ca.includes('-----BEGIN CERTIFICATE-----')) {
      throw new Error('The configured database CA bundle is not PEM encoded.');
    }
    ssl = { ca, rejectUnauthorized: true };
  }
  return {
    client: 'pg',
    connection: {
      connectionString: env.DB_URL,
      ssl,
      connectionTimeoutMillis: 5000,
    },
    pool: { min: 0, max: 10 },
    migrations: { directory: './migrations' },
    seeds: { directory: './seeds' },
  };
}

module.exports = { createDatabaseConfig, databaseUrl };
