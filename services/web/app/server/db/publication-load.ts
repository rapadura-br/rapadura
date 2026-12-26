import { eq, notInArray, sql } from 'drizzle-orm';
import type { PgTable } from 'drizzle-orm/pg-core';
import type { Citation } from './citation.ts';
import type { Database } from './client.ts';
import { currentRunId } from './publication.ts';
import { REVIEW_LOCK } from './reviews.ts';
import { currentPublicationRun, evidence, indicios, politicians, publicationRuns } from './schema.ts';

/** One load at a time. Held by the session, so a command that dies releases it. */
const LOAD_LOCK = 7_203_003;

export async function tryLoadLock(db: Database): Promise<boolean> {
  const { rows } = await db.execute<{ locked: boolean }>(sql`select pg_try_advisory_lock(${LOAD_LOCK}) as locked`);
  return rows[0]?.locked === true;
}

export async function releaseLoadLock(db: Database): Promise<void> {
  await db.execute(sql`select pg_advisory_unlock(${LOAD_LOCK})`);
}

export type PublicationRows = {
  politicians: { politicianId: string; deputyName: string | null; party: string | null; state: string | null }[];
  indicios: {
    id: string;
    politicianId: string;
    ruleId: string;
    ruleVersion: number;
    severity: string;
    matchBasis: string;
    needsRereview: boolean;
    evidence: Citation[];
  }[];
};

/** The stored run: whether pages read it now, and the manifest it came from. Null when the run is not stored. */
export async function findRun(
  db: Database,
  runId: string,
): Promise<{ current: boolean; manifestSha256: string } | null> {
  const [run] = await db
    .select({ manifestSha256: publicationRuns.manifestSha256 })
    .from(publicationRuns)
    .where(eq(publicationRuns.runId, runId));
  return run ? { ...run, current: (await currentRunId(db)) === runId } : null;
}

type Transaction = Parameters<Parameters<Database['transaction']>[0]>[0];

/** Postgres takes 65,535 parameters in one statement. */
const BATCH = 1_000;

async function insertAll<Table extends PgTable>(tx: Transaction, table: Table, rows: Table['$inferInsert'][]) {
  for (let start = 0; start < rows.length; start += BATCH) {
    await tx.insert(table).values(rows.slice(start, start + BATCH));
  }
}

/**
 * Make a run the one every page reads, in one transaction (AD-33). `rows` is null for a run that is already stored.
 * Only this run and the one it replaces stay: a page that already picked the replaced run still finds all of it.
 */
export async function activateRun(
  db: Database,
  run: { runId: string; manifestSha256: string; loadedAt: Date },
  rows: PublicationRows | null,
): Promise<void> {
  const { runId } = run;
  await db.transaction(async (tx) => {
    if (rows) {
      await tx.insert(publicationRuns).values(run);
      await insertAll(
        tx,
        politicians,
        rows.politicians.map((politician) => ({ runId, ...politician })),
      );
      await insertAll(
        tx,
        indicios,
        rows.indicios.map(({ evidence: _, ...indicio }) => ({ runId, ...indicio })),
      );
      await insertAll(
        tx,
        evidence,
        rows.indicios.flatMap((indicio) =>
          indicio.evidence.map((citation, position) => ({ runId, indicioId: indicio.id, position, ...citation })),
        ),
      );
    }
    // Only now, so a reviewer never waits for the inserts (AD-34).
    await tx.execute(sql`set local lock_timeout = '30s'`);
    await tx.execute(sql`select pg_advisory_xact_lock(${REVIEW_LOCK})`);
    const replaced = await currentRunId(tx);
    await tx
      .insert(currentPublicationRun)
      .values({ runId })
      .onConflictDoUpdate({ target: currentPublicationRun.singleton, set: { runId } });
    await tx.delete(publicationRuns).where(notInArray(publicationRuns.runId, [runId, replaced ?? runId]));
  });
}
