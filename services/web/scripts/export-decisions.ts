// just web::export-decisions [--now]
import { readFileSync } from 'node:fs';
import { parseArgs } from 'node:util';
import { storageFromUri } from '@rapadura/contracts';
import { connectOnce } from '../app/server/db/client.ts';
import { exportDecisions } from '../app/server/jobs/export-decisions.ts';
import { createLogger, errorFields } from '../app/server/log.ts';

const logger = createLogger();
try {
  const { values } = parseArgs({ options: { now: { type: 'boolean', default: false } } });
  const { RAPADURA_DATABASE_JOBS_URL: databaseUrl, RAPADURA_STORAGE_URI: storageUri } = process.env;
  if (!databaseUrl || !storageUri) {
    throw Object.assign(new Error('missing configuration'), {
      code: 'RAPADURA_DATABASE_JOBS_URL and RAPADURA_STORAGE_URI are required',
    });
  }
  const storage = storageFromUri(storageUri);
  const { version } = JSON.parse(readFileSync(new URL('../package.json', import.meta.url), 'utf8')) as {
    version: string;
  };
  const { db, close } = await connectOnce(databaseUrl);
  try {
    const result = await exportDecisions({ db, storage, producerVersion: version, now: values.now });
    logger.info({ event: 'export_decisions_finished', ...result });
  } finally {
    await close();
  }
} catch (error) {
  logger.error({ event: 'export_decisions_failed', ...errorFields(error) });
  process.exitCode = 1;
}
