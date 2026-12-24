import { desc, eq, max, sql } from 'drizzle-orm';
import type { Database } from './client.ts';
import type { Decision } from './review-state.ts';
import { currentPublicationRun, indicios, reviewDecisions, reviewExports } from './schema.ts';

/** One export at a time. Held by the session, so a command that dies releases it. */
const EXPORT_LOCK = 7_203_002;

export async function tryExportLock(db: Database): Promise<boolean> {
  const { rows } = await db.execute<{ locked: boolean }>(sql`select pg_try_advisory_lock(${EXPORT_LOCK}) as locked`);
  return rows[0]?.locked === true;
}

export async function releaseExportLock(db: Database): Promise<void> {
  await db.execute(sql`select pg_advisory_unlock(${EXPORT_LOCK})`);
}

export type SnapshotRow = {
  indicioId: string;
  ruleId: string;
  ruleVersion: number;
  decision: Decision;
  decidedAt: Date;
};

export type ExportState = {
  /** Highest saved decision, or null before the first one. */
  lastSeq: number | null;
  previous: { lastSeq: number; exportedAt: Date } | null;
  /** The current decision of every Indício ever reviewed, by id. */
  rows: SnapshotRow[];
  /** Highest version of each rule in the current publication. */
  publishedVersions: Map<string, number>;
};

/**
 * Everything an export needs, from one instant. Saves commit in the order of `seq` (AD-34), so this instant never
 * shows a decision without the earlier ones.
 */
export async function readExportState(db: Database): Promise<ExportState> {
  return db.transaction(
    async (tx) => {
      const [saved] = await tx.select({ lastSeq: max(reviewDecisions.seq) }).from(reviewDecisions);
      const [previous] = await tx
        .select({ lastSeq: reviewExports.lastSeq, exportedAt: reviewExports.exportedAt })
        .from(reviewExports)
        .orderBy(desc(reviewExports.lastSeq), desc(reviewExports.exportedAt))
        .limit(1);
      const rows = await tx
        .selectDistinctOn([reviewDecisions.indicioId], {
          indicioId: reviewDecisions.indicioId,
          ruleId: reviewDecisions.ruleId,
          ruleVersion: reviewDecisions.ruleVersion,
          decision: reviewDecisions.decision,
          decidedAt: reviewDecisions.decidedAt,
        })
        .from(reviewDecisions)
        .orderBy(reviewDecisions.indicioId, desc(reviewDecisions.seq));
      const versions = await tx
        .select({ ruleId: indicios.ruleId, version: max(indicios.ruleVersion) })
        .from(indicios)
        .innerJoin(currentPublicationRun, eq(currentPublicationRun.runId, indicios.runId))
        .groupBy(indicios.ruleId);
      return {
        lastSeq: saved?.lastSeq ?? null,
        previous: previous ?? null,
        rows,
        publishedVersions: new Map(versions.map(({ ruleId, version }) => [ruleId, version ?? 0])),
      };
    },
    { isolationLevel: 'repeatable read', accessMode: 'read only' },
  );
}

export async function recordExport(
  db: Database,
  record: { runId: string; lastSeq: number; exportedAt: Date },
): Promise<void> {
  await db.insert(reviewExports).values(record);
}
