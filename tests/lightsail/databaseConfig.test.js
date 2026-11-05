const { createDatabaseConfig } = require('../../src/databaseConfig');
const startupPolicy = require('../../src/startupPolicy');

const local = {
  NODE_ENV: 'development',
  DB_URL: 'postgres://synthetic@localhost/cybersim_test_lightsail',
};

describe('database transport policy', () => {
  test('local development explicitly supports plaintext', () => {
    expect(createDatabaseConfig(local).connection.ssl).toBe(false);
  });
  test('production refuses a plaintext downgrade', () => {
    expect(() =>
      createDatabaseConfig({
        ...local,
        NODE_ENV: 'production',
        DB_TLS_MODE: 'disable',
      }),
    ).toThrow('Production requires');
  });
  test('verification requires readable trust material', () => {
    expect(() =>
      createDatabaseConfig({ ...local, NODE_ENV: 'production' }),
    ).toThrow('DB_SSL_CA_FILE');
    expect(() =>
      createDatabaseConfig({
        ...local,
        NODE_ENV: 'production',
        DB_SSL_CA_FILE: '/nonexistent/synthetic-ca.pem',
      }),
    ).toThrow('cannot be read');
  });
  test.each([
    'sslmode=disable',
    'ssl=no-verify',
    'sslrootcert=/etc/passwd',
    'host=untrusted.invalid',
    'application_name=override',
  ])('URL options cannot override transport policy: %s', (query) => {
    expect(() =>
      createDatabaseConfig({ ...local, DB_URL: `${local.DB_URL}?${query}` }),
    ).toThrow('no query parameters');
  });
  test('URL parse errors never include their secret-bearing input', () => {
    const secret = 'synthetic-credential-marker';
    let message;
    try {
      createDatabaseConfig({ ...local, DB_URL: `${secret}:invalid` });
    } catch (err) {
      message = err.message;
    }
    expect(message).toBeDefined();
    expect(message).not.toContain(secret);
  });
});

describe('startup migration policy', () => {
  test('retains the existing default startup migration behavior', () => {
    expect(startupPolicy(local).migrateOnStart).toBe(true);
  });
  test('Lightsail serving cannot migrate or use destructive test mode', () => {
    const env = {
      ...local,
      DEPLOYMENT_TARGET: 'lightsail',
      IMPORT_PASSWORD: 'synthetic-test-only',
      UI_ORIGINS: 'https://lightsail.example.invalid',
    };
    expect(() => startupPolicy(env)).toThrow('Lightsail requires');
    expect(() => startupPolicy({ ...env, NODE_ENV: 'production' })).toThrow(
      'Lightsail requires',
    );
    expect(
      startupPolicy({
        ...env,
        NODE_ENV: 'production',
        MIGRATE_ON_START: 'false',
      }).migrateOnStart,
    ).toBe(false);
  });
  test('production has no implicit admin password', () => {
    expect(() => startupPolicy({ ...local, NODE_ENV: 'production' })).toThrow(
      'IMPORT_PASSWORD',
    );
  });
});
