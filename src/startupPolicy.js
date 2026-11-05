function startupPolicy(env = process.env) {
  if (!env.NODE_ENV || !env.DB_URL) {
    throw new Error('NODE_ENV and DB_URL must be set.');
  }
  if (!['true', 'false', undefined].includes(env.MIGRATE_ON_START)) {
    throw new Error('MIGRATE_ON_START must be true or false.');
  }
  if (env.NODE_ENV === 'production' && !env.IMPORT_PASSWORD) {
    throw new Error('Production requires an explicit IMPORT_PASSWORD.');
  }
  if (env.DEPLOYMENT_TARGET === 'lightsail') {
    if (env.NODE_ENV !== 'production' || env.MIGRATE_ON_START !== 'false') {
      throw new Error(
        'Lightsail requires production mode and MIGRATE_ON_START=false.',
      );
    }
    if (!env.UI_ORIGINS) {
      throw new Error('Lightsail requires explicit UI_ORIGINS.');
    }
    const origins = env.UI_ORIGINS.split(',').map((origin) => origin.trim());
    if (
      !origins.every((origin) => {
        try {
          const url = new URL(origin);
          return url.protocol === 'https:' && url.origin === origin;
        } catch (_) {
          return false;
        }
      })
    ) {
      throw new Error('Lightsail UI_ORIGINS must be exact HTTPS origins.');
    }
  }
  return { migrateOnStart: env.MIGRATE_ON_START !== 'false' };
}

module.exports = startupPolicy;
