import { sql } from 'drizzle-orm';
import {
  bigint,
  boolean,
  check,
  date,
  foreignKey,
  index,
  integer,
  pgTable,
  primaryKey,
  text,
  timestamp,
} from 'drizzle-orm/pg-core';
import { user } from './auth-schema.ts';

export * from './auth-schema.ts';

const instant = (name: string) => timestamp(name, { withTimezone: true });

// --- Publication: replaced on every load (AD-33) ---

export const publicationRuns = pgTable('publication_runs', {
  runId: text('run_id').primaryKey(),
  manifestSha256: text('manifest_sha256').notNull(),
  loadedAt: instant('loaded_at').notNull(),
});

/** A single row: the run every page reads. */
export const currentPublicationRun = pgTable(
  'current_publication_run',
  {
    singleton: boolean('singleton').primaryKey().default(true),
    runId: text('run_id')
      .notNull()
      .references(() => publicationRuns.runId),
  },
  (table) => [check('current_publication_run_singleton', sql`${table.singleton}`)],
);

export const politicians = pgTable(
  'politicians',
  {
    runId: text('run_id')
      .notNull()
      .references(() => publicationRuns.runId, { onDelete: 'cascade' }),
    politicianId: text('politician_id').notNull(),
    // As reported by the Câmara for the deputy, never at the date of an expense (AD-32).
    deputyName: text('deputy_name'),
    party: text('party'),
    state: text('state'),
  },
  (table) => [primaryKey({ columns: [table.runId, table.politicianId] })],
);

export const indicios = pgTable(
  'indicios',
  {
    runId: text('run_id').notNull(),
    id: text('id').notNull(),
    politicianId: text('politician_id').notNull(),
    ruleId: text('rule_id').notNull(),
    ruleVersion: integer('rule_version').notNull(),
    severity: text('severity').notNull(),
    matchBasis: text('match_basis').notNull(),
    // Kept as published. The review state never reads it (AD-35).
    needsRereview: boolean('needs_rereview').notNull(),
  },
  (table) => [
    primaryKey({ columns: [table.runId, table.id] }),
    foreignKey({
      columns: [table.runId, table.politicianId],
      foreignColumns: [politicians.runId, politicians.politicianId],
    }).onDelete('cascade'),
    index('indicios_politician').on(table.runId, table.politicianId),
    check('indicios_rule_version', sql`${table.ruleVersion} >= 1`),
    // INV-4: a surname-only match never reaches this database.
    check('indicios_direct_match', sql`${table.matchBasis} = 'DIRECT_ID'`),
  ],
);

export const evidence = pgTable(
  'evidence',
  {
    runId: text('run_id').notNull(),
    indicioId: text('indicio_id').notNull(),
    position: integer('position').notNull(),
    dataset: text('dataset').notNull(),
    rawKey: text('raw_key').notNull(),
    recordKey: text('record_key').notNull(),
    issueDate: date('issue_date', { mode: 'string' }),
    documentValueCents: bigint('document_value_cents', { mode: 'bigint' }),
    documentUrl: text('document_url'),
    supplierIsIndividual: boolean('supplier_is_individual'),
    supplierName: text('supplier_name'),
  },
  (table) => [
    primaryKey({ columns: [table.runId, table.indicioId, table.position] }),
    foreignKey({
      columns: [table.runId, table.indicioId],
      foreignColumns: [indicios.runId, indicios.id],
    }).onDelete('cascade'),
    // The last barrier behind the producer and the loader (INV-6, AD-41).
    check('evidence_official_link', sql`starts_with(${table.documentUrl}, 'https://www.camara.leg.br/')`),
    check('evidence_company_name', sql`${table.supplierName} is null or ${table.supplierIsIndividual} is false`),
  ],
);

// --- Review: append-only (AD-34). No foreign key to the publication, which comes and goes. ---

export const reviewDecisions = pgTable(
  'review_decisions',
  {
    seq: bigint('seq', { mode: 'number' }).primaryKey().generatedAlwaysAsIdentity(),
    indicioId: text('indicio_id').notNull(),
    ruleVersion: integer('rule_version').notNull(),
    decision: text('decision', { enum: ['confirmed', 'discarded'] }).notNull(),
    decidedAt: instant('decided_at').notNull(),
    reason: text('reason').notNull(),
    reviewerId: text('reviewer_id')
      .notNull()
      .references(() => user.id, { onDelete: 'restrict' }),
    politicianId: text('politician_id').notNull(),
    ruleId: text('rule_id').notNull(),
    publicationRunId: text('publication_run_id').notNull(),
  },
  (table) => [
    index('review_decisions_latest').on(table.indicioId, table.seq.desc()),
    check('review_decisions_reason', sql`${table.reason} ~ '[^[:space:]]'`),
    check('review_decisions_rule_version', sql`${table.ruleVersion} >= 1`),
    check('review_decisions_decision', sql`${table.decision} in ('confirmed', 'discarded')`),
  ],
);

/** One row per snapshot sent to the intelligence service (AD-38). */
export const reviewExports = pgTable('review_exports', {
  runId: text('run_id').primaryKey(),
  // Highest decision the snapshot includes.
  lastSeq: bigint('last_seq', { mode: 'number' }).notNull(),
  exportedAt: instant('exported_at').notNull(),
});
