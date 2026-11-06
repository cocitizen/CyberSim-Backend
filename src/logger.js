const pino = require('pino');
const config = require('./config');

const isTest = config.environment === 'test';
const isProd = config.environment === 'production';

const logger = pino({
  enabled: !isTest,
  level: process.env.LOG_LEVEL ?? (isProd ? 'error' : 'info'),
  // pino-http inherits these minimal serializers. Keep headers, query strings,
  // driver messages, and bound values out of request/error logs.
  serializers: {
    req: (req) => ({ method: req.method, url: req.url?.split('?')[0] }),
    res: (res) => ({ statusCode: res.statusCode }),
    // Driver exceptions can contain connection strings or bound values.
    err: (err) => ({
      code: /^[A-Z0-9_]+$/.test(err?.code || '') ? err.code : 'UNCLASSIFIED',
    }),
  },
  transport:
    !isProd && !isTest
      ? {
          target: 'pino-pretty',
          options: {
            colorize: true,
            translateTime: 'SYS:standard',
            ignore: 'pid,hostname',
          },
        }
      : undefined,
});

module.exports = logger;
