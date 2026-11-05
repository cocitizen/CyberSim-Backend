// These checks use only synthetic configuration or explicitly supplied local
// TLS databases. They must never invoke the normal database-reset global setup.
module.exports = {
  testEnvironment: 'node',
  testMatch: ['<rootDir>/tests/lightsail/*.test.js'],
  testTimeout: 15000,
};
