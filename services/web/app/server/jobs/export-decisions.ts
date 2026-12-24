import { newRunId, PackageWriter, type WritableStorage } from '@rapadura/contracts';
import type { Database } from '../db/client.ts';
import { readExportState, recordExport, releaseExportLock, tryExportLock } from '../db/exports.ts';
import { checkSnapshot, REVIEW_DECISION, snapshotParquet } from './snapshot.ts';

/** The intelligence service runs hourly; more snapshots would only pile up runs (E03 D2). */
export const EXPORT_WINDOW_MS = 15 * 60 * 1000;

export type ExportResult =
  { status: 'exported'; runId: string; rows: number } | { status: 'unchanged' | 'too_soon' | 'already_running' };

export type ExportOptions = {
  /** Must be a single connection, never a pool: the lock belongs to the session. */
  db: Database;
  storage: WritableStorage;
  producerVersion: string;
  /** Ignore the 15-minute window. */
  now?: boolean;
  clock?: () => Date;
};

/**
 * Write the full snapshot of current decisions as a package (AD-38). The snapshot always comes from the history, so a
 * failed run loses nothing: the next one takes every decision.
 */
export async function exportDecisions(options: ExportOptions): Promise<ExportResult> {
  const { db, storage, producerVersion, now = false, clock = () => new Date() } = options;
  if (!(await tryExportLock(db))) return { status: 'already_running' };
  try {
    const startedAt = clock();
    const { lastSeq, previous, rows, publishedVersions } = await readExportState(db);
    if (lastSeq === null || lastSeq === previous?.lastSeq) return { status: 'unchanged' };
    if (!now && previous && startedAt.getTime() - previous.exportedAt.getTime() < EXPORT_WINDOW_MS) {
      return { status: 'too_soon' };
    }
    checkSnapshot(rows, publishedVersions);
    const runId = newRunId(startedAt);
    const writer = new PackageWriter(storage, {
      producer: 'web',
      producerVersion,
      dataset: 'review_decisions',
      runId,
      startedAt,
    });
    await writer.writeFile(REVIEW_DECISION, await snapshotParquet(rows), rows.length);
    await writer.commit(clock());
    // After `_LATEST`: if this fails, the next run repeats the snapshot, which is harmless.
    await recordExport(db, { runId, lastSeq, exportedAt: startedAt });
    return { status: 'exported', runId, rows: rows.length };
  } finally {
    await releaseExportLock(db);
  }
}
