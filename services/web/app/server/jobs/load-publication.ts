import { readLatest, type Storage } from '@rapadura/contracts';
import type { Database } from '../db/client.ts';
import { activateRun, findRun, releaseLoadLock, tryLoadLock } from '../db/publication-load.ts';
import { INDICIO, InvalidPublicationError, POLITICIAN, readPublication } from './publication-package.ts';

export type LoadResult =
  | { status: 'loaded'; runId: string; politicians: number; indicios: number; withheld: number }
  | { status: 'reactivated' | 'unchanged'; runId: string }
  | { status: 'already_running' };

export type LoadOptions = {
  /** Must be a single connection, never a pool: the lock belongs to the session. */
  db: Database;
  storage: Storage;
  clock?: () => Date;
};

/**
 * Make the latest publication the one the site shows (AD-33). `_LATEST` is read once, so the run is fixed. Every file is
 * checked on every call, before the first write. Any failure leaves the site on the run it had.
 */
export async function loadPublication({ db, storage, clock = () => new Date() }: LoadOptions): Promise<LoadResult> {
  if (!(await tryLoadLock(db))) return { status: 'already_running' };
  try {
    const source = await readLatest(storage, 'intelligence', 'publication', {
      requiredMessages: [POLITICIAN, INDICIO],
    });
    const { runId, manifestSha256 } = source;
    if (!/^[0-9]{8}T[0-9]{6}Z-[0-9a-f]{4}$/.test(runId)) throw new InvalidPublicationError('invalid run id');
    const run = { runId, manifestSha256, loadedAt: clock() };

    const stored = await findRun(db, runId);
    if (stored && stored.manifestSha256 !== manifestSha256) {
      throw new InvalidPublicationError('manifest changed for a loaded run');
    }
    if (stored?.current) return { status: 'unchanged', runId };
    if (stored) {
      await activateRun(db, run, null);
      return { status: 'reactivated', runId };
    }
    const { withheld, ...rows } = await readPublication(source);
    await activateRun(db, run, rows);
    return {
      status: 'loaded',
      runId,
      politicians: rows.politicians.length,
      indicios: rows.indicios.length,
      withheld,
    };
  } finally {
    await releaseLoadLock(db);
  }
}
