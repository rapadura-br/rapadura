import { and, desc, eq, inArray, sql } from 'drizzle-orm';
import type { Database } from './client.ts';
import { currentRunId } from './publication.ts';
import type { Decision } from './review-state.ts';
import { indicios, reviewDecisions, user } from './schema.ts';

/**
 * One lock for every save and for the switch of the publication (AD-34). It makes the order of `seq` the order of
 * commit, so the export never skips a decision that was still being saved.
 */
export const REVIEW_LOCK = 7_203_001;

export type NewDecision = {
  indicioId: string;
  ruleVersion: number;
  decision: Decision;
  reason: string;
  reviewerId: string;
};

export type SaveResult = { ok: true; politicianId: string } | { ok: false; error: 'not_found' | 'stale' };

export async function saveDecision(db: Database, input: NewDecision, now: Date = new Date()): Promise<SaveResult> {
  return db.transaction(async (tx) => {
    // Waiting saves hold connections that the public pages need.
    await tx.execute(sql`set local lock_timeout = '3s'`);
    await tx.execute(sql`select pg_advisory_xact_lock(${REVIEW_LOCK})`);
    const runId = await currentRunId(tx);
    if (runId === null) return { ok: false, error: 'not_found' };
    const [published] = await tx
      .select({ politicianId: indicios.politicianId, ruleId: indicios.ruleId, ruleVersion: indicios.ruleVersion })
      .from(indicios)
      .where(and(eq(indicios.runId, runId), eq(indicios.id, input.indicioId)));
    if (!published) return { ok: false, error: 'not_found' };
    if (published.ruleVersion !== input.ruleVersion) return { ok: false, error: 'stale' };
    await tx.insert(reviewDecisions).values({
      ...input,
      decidedAt: now,
      politicianId: published.politicianId,
      ruleId: published.ruleId,
      publicationRunId: runId,
    });
    return { ok: true, politicianId: published.politicianId };
  });
}

export type HistoryEntry = {
  seq: number;
  indicioId: string;
  ruleVersion: number;
  decision: Decision;
  decidedAt: Date;
  reason: string;
  reviewer: string;
};

/** Private: reasons and reviewer names, newest first. Only review routes may call it. */
export async function decisionHistory(db: Database, indicioIds: string[]): Promise<HistoryEntry[]> {
  if (indicioIds.length === 0) return [];
  return db
    .select({
      seq: reviewDecisions.seq,
      indicioId: reviewDecisions.indicioId,
      ruleVersion: reviewDecisions.ruleVersion,
      decision: reviewDecisions.decision,
      decidedAt: reviewDecisions.decidedAt,
      reason: reviewDecisions.reason,
      reviewer: user.name,
    })
    .from(reviewDecisions)
    .innerJoin(user, eq(user.id, reviewDecisions.reviewerId))
    .where(inArray(reviewDecisions.indicioId, indicioIds))
    .orderBy(desc(reviewDecisions.seq));
}
