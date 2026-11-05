const config = {
  port: process.env.PORT,
  environment: process.env.NODE_ENV,
  migrationPassword:
    process.env.IMPORT_PASSWORD ??
    (process.env.NODE_ENV === 'production' ? undefined : 'nothanks'),
};

module.exports = config;
