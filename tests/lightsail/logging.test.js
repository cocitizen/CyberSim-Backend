const { spawnSync } = require('child_process');

test('production request/error serialization omits credentials, query strings, and stacks', () => {
  const marker = 'synthetic-credential-canary';
  const result = spawnSync(
    process.execPath,
    [
      '-e',
      `
    const logger = require('./src/logger');
    logger.error({
      req: { method: 'POST', url: '/example?password=${marker}', headers: { authorization: '${marker}' } },
      err: new Error('${marker}')
    }, 'Synthetic logging check');
  `,
    ],
    {
      cwd: process.cwd(),
      env: { PATH: process.env.PATH, NODE_ENV: 'production' },
      encoding: 'utf8',
    },
  );
  expect(result.status).toBe(0);
  expect(result.stdout).not.toContain(marker);
  const output = JSON.parse(result.stdout);
  expect(output.req.url).toBe('/example');
  expect(output.err).toEqual({ code: 'UNCLASSIFIED' });
});
