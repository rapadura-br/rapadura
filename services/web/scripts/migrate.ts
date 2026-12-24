// Apply the pending migrations, as the owner of the database (AD-39). Exits 0 when there is nothing to do.
import { fileURLToPath } from 'node:url';
import { migrate } from 'drizzle-orm/node-postgres/migrator';
import { connect } from '../app/server/db/client.ts';
import { createLogger, errorFields } from '../app/server/log.ts';

const logger = createLogger();
const databaseUrl = process.env.RAPADURA_DATABASE_OWNER_URL;
if (!databaseUrl) {
  logger.error({ event: 'migrate_failed', error: 'RAPADURA_DATABASE_OWNER_URL is not set' });
  process.exit(1);
}
const { db, close } = connect(databaseUrl);
try {
  await migrate(db, { migrationsFolder: fileURLToPath(new URL('../drizzle', import.meta.url)) });
  logger.info({ event: 'migrate_finished' });
} catch (error) {
  logger.error({ event: 'migrate_failed', ...errorFields(error) });
  process.exitCode = 1;
} finally {
  await close();
}
