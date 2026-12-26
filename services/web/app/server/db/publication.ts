import { and, asc, desc, eq, inArray } from 'drizzle-orm';
import { type Citation, publicCitation } from './citation.ts';
import type { Database } from './client.ts';
import { type ReviewState, reviewState } from './review-state.ts';
import { currentPublicationRun, evidence, indicios, politicians, reviewDecisions } from './schema.ts';

/** Read once per request; every query of the page uses the same run (AD-33). */
export async function currentRunId(db: Pick<Database, 'select'>): Promise<string | null> {
  const [row] = await db.select({ runId: currentPublicationRun.runId }).from(currentPublicationRun);
  return row?.runId ?? null;
}

/**
 * What any visitor may read about an Indício. This module serves the public pages, so it names every column and never
 * touches the reason, the reviewer or the login tables (AD-41).
 */
export type PublishedIndicio = {
  id: string;
  ruleId: string;
  ruleVersion: number;
  severity: string;
  state: ReviewState;
  evidence: Citation[];
};

/** As reported by the Câmara for the deputy, never at the date of an expense (AD-32). Null when not published. */
export type Politician = {
  politicianId: string;
  deputyName: string | null;
  party: string | null;
  state: string | null;
};

const POLITICIAN = {
  politicianId: politicians.politicianId,
  deputyName: politicians.deputyName,
  party: politicians.party,
  state: politicians.state,
};

export type Profile = Politician & { indicios: PublishedIndicio[] };

async function latestDecisions(db: Database, indicioIds: string[]) {
  if (indicioIds.length === 0) return new Map<string, { decision: 'confirmed' | 'discarded'; ruleVersion: number }>();
  const rows = await db
    .selectDistinctOn([reviewDecisions.indicioId], {
      indicioId: reviewDecisions.indicioId,
      decision: reviewDecisions.decision,
      ruleVersion: reviewDecisions.ruleVersion,
    })
    .from(reviewDecisions)
    .where(inArray(reviewDecisions.indicioId, indicioIds))
    .orderBy(reviewDecisions.indicioId, desc(reviewDecisions.seq));
  return new Map(rows.map(({ indicioId, ...decision }) => [indicioId, decision]));
}

export async function getProfile(db: Database, politicianId: string): Promise<Profile | null> {
  // Postgres refuses NUL in text, and the id comes from the address.
  if (politicianId.includes('\0')) return null;
  const runId = await currentRunId(db);
  if (runId === null) return null;
  const [politician] = await db
    .select(POLITICIAN)
    .from(politicians)
    .where(and(eq(politicians.runId, runId), eq(politicians.politicianId, politicianId)));
  if (!politician) return null;

  const found = await db
    .select({
      id: indicios.id,
      ruleId: indicios.ruleId,
      ruleVersion: indicios.ruleVersion,
      severity: indicios.severity,
    })
    .from(indicios)
    .where(and(eq(indicios.runId, runId), eq(indicios.politicianId, politicianId)))
    .orderBy(asc(indicios.ruleId), asc(indicios.id));
  const ids = found.map(({ id }) => id);
  const citations =
    ids.length === 0
      ? []
      : await db
          .select({
            indicioId: evidence.indicioId,
            dataset: evidence.dataset,
            rawKey: evidence.rawKey,
            recordKey: evidence.recordKey,
            issueDate: evidence.issueDate,
            documentValueCents: evidence.documentValueCents,
            documentUrl: evidence.documentUrl,
            supplierIsIndividual: evidence.supplierIsIndividual,
            supplierName: evidence.supplierName,
          })
          .from(evidence)
          .where(and(eq(evidence.runId, runId), inArray(evidence.indicioId, ids)))
          .orderBy(asc(evidence.indicioId), asc(evidence.position));
  const byIndicio = Map.groupBy(citations, ({ indicioId }) => indicioId);
  const decisions = await latestDecisions(db, ids);
  return {
    ...politician,
    indicios: found.map((indicio) => ({
      ...indicio,
      state: reviewState(decisions.get(indicio.id), indicio.ruleVersion),
      evidence: (byIndicio.get(indicio.id) ?? []).map(publicCitation),
    })),
  };
}

export type PoliticianSummary = Politician & Record<ReviewState, number>;

/** Every deputy of the publication, with or without an Indício, by name. */
export async function listPoliticians(db: Database): Promise<PoliticianSummary[]> {
  const runId = await currentRunId(db);
  if (runId === null) return [];
  const latest = db
    .selectDistinctOn([reviewDecisions.indicioId], {
      indicioId: reviewDecisions.indicioId,
      decision: reviewDecisions.decision,
      ruleVersion: reviewDecisions.ruleVersion,
    })
    .from(reviewDecisions)
    .orderBy(reviewDecisions.indicioId, desc(reviewDecisions.seq))
    .as('latest');
  const rows = await db
    .select({
      politician: POLITICIAN,
      publishedRuleVersion: indicios.ruleVersion,
      decision: latest.decision,
      decidedRuleVersion: latest.ruleVersion,
    })
    .from(politicians)
    .leftJoin(indicios, and(eq(indicios.runId, politicians.runId), eq(indicios.politicianId, politicians.politicianId)))
    .leftJoin(latest, eq(latest.indicioId, indicios.id))
    .where(eq(politicians.runId, runId));

  const summaries = new Map<string, PoliticianSummary>();
  for (const { politician, publishedRuleVersion, decision, decidedRuleVersion } of rows) {
    const { politicianId } = politician;
    const summary = summaries.get(politicianId) ?? { ...politician, unverified: 0, confirmed: 0, discarded: 0 };
    summaries.set(politicianId, summary);
    if (publishedRuleVersion === null) continue;
    const local = decision && decidedRuleVersion !== null ? { decision, ruleVersion: decidedRuleVersion } : null;
    summary[reviewState(local, publishedRuleVersion)] += 1;
  }
  // Homonyms stay in a fixed order.
  const sortKey = ({ deputyName, politicianId }: Politician) => `${deputyName ?? politicianId} ${politicianId}`;
  return [...summaries.values()].sort((a, b) => sortKey(a).localeCompare(sortKey(b), 'pt-BR'));
}
