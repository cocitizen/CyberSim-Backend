FROM node:26.13.0-alpine@sha256:8996bb5821d62a8fd9bb27c1cb07462f3fdce6e47d640c6a881ead0b064ce216

WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci --omit=dev --ignore-scripts && npm cache clean --force

COPY --chown=node:node index.js knexfile.js ./
COPY --chown=node:node src/ ./src/
COPY --chown=node:node migrations/ ./migrations/
COPY --chown=node:node seeds/02_scenario_seed.js ./seeds/02_scenario_seed.js
COPY --chown=node:node seeds/scenarios/ ./seeds/scenarios/
COPY --chown=node:node scripts/load-scenario-revision.js scripts/save-scenario-revision.js scripts/import-from-airtable.js ./scripts/
COPY --chown=node:node scripts/lightsail/migrate.js ./scripts/lightsail/migrate.js

ENV NODE_ENV=production
USER node
EXPOSE 8080

CMD ["node", "index.js"]
