require('dotenv').config({ path: process.env.DOTENV_CONFIG_PATH || '.env' });

const { createDatabaseConfig } = require('./src/databaseConfig');

module.exports = createDatabaseConfig();
