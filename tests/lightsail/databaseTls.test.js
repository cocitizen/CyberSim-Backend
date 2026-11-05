const dns = require('dns');
const { Client } = require('pg');
const { createDatabaseConfig } = require('../../src/databaseConfig');

dns.setDefaultResultOrder('ipv4first');
const configured = Boolean(process.env.LIGHTSAIL_TLS_VALID_URL);
const integration = configured ? describe : describe.skip;

integration(
  'actual pg driver TLS negotiation against disposable PostgreSQL',
  () => {
    async function query(url, caFile) {
      const config = createDatabaseConfig({
        NODE_ENV: 'production',
        DB_URL: url,
        DB_SSL_CA_FILE: caFile || process.env.LIGHTSAIL_TLS_CA_FILE,
      });
      const client = new Client(config.connection);
      try {
        await client.connect();
        const result = await client.query(
          'SELECT ssl FROM pg_stat_ssl WHERE pid = pg_backend_pid()',
        );
        return result.rows[0].ssl;
      } finally {
        await client.end();
      }
    }
    test('valid CA and hostname connect over TLS', async () => {
      await expect(query(process.env.LIGHTSAIL_TLS_VALID_URL)).resolves.toBe(
        true,
      );
    });
    test('an unrelated CA is rejected', async () => {
      await expect(
        query(
          process.env.LIGHTSAIL_TLS_VALID_URL,
          process.env.LIGHTSAIL_TLS_OTHER_CA_FILE,
        ),
      ).rejects.toThrow(/certificate|issuer|self.signed/i);
    });
    test('a wrong hostname is rejected by the real driver', async () => {
      await expect(
        query(process.env.LIGHTSAIL_TLS_WRONG_NAME_URL),
      ).rejects.toThrow(/hostname|altnames/i);
    });
    test('an expired server certificate is rejected', async () => {
      await expect(
        query(process.env.LIGHTSAIL_TLS_EXPIRED_URL),
      ).rejects.toThrow(/expired/i);
    });
  },
);
