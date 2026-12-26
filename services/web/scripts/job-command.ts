// What the package jobs share: configuration, one connection as rapadura_jobs, one result line, and exit code 1 on failure.
import { storageFromUri, type WritableStorage } from '@rapadura/contracts';
import { connectOnce, type Database } from '../app/server/db/client.ts';
import { createLogger, errorFields } from '../app/server/log.ts';

export async function runJob(
  name: string,
  job: (resources: { db: Database; storage: WritableStorage }) => Promise<object>,
): Promise<void> {
  const logger = createLogger();
  try {
    const { RAPADURA_DATABASE_JOBS_URL: databaseUrl, RAPADURA_STORAGE_URI: storageUri } = process.env;
    if (!databaseUrl || !storageUri) {
      throw Object.assign(new Error('missing configuration'), {
        code: 'RAPADURA_DATABASE_JOBS_URL and RAPADURA_STORAGE_URI are required',
      });
    }
    const storage = storageFromUri(storageUri);
    const { db, close } = await connectOnce(databaseUrl);
    try {
      logger.info({ event: `${name}_finished`, ...(await job({ db, storage })) });
    } finally {
      await close();
    }
  } catch (error) {
    logger.error({ event: `${name}_failed`, ...errorFields(error) });
    process.exitCode = 1;
  }
}
