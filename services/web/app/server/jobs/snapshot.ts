import { mkdtemp, readFile, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { DuckDBInstance } from '@duckdb/node-api';
import type { SnapshotRow } from '../db/exports.ts';

/** Row message of the snapshot, contracts/proto/rapadura/review_decisions/v1. */
export const REVIEW_DECISION = 'rapadura.review_decisions.v1.ReviewDecision';

/** The snapshot breaks a rule its consumer enforces. */
export class InvalidSnapshotError extends Error {
  override name = 'InvalidSnapshotError';
  /** The broken rule, never the data. Logs carry an error's code and leave its message out. */
  readonly code: string;

  constructor(rule: string) {
    super(rule);
    this.code = rule;
  }
}

const DECISION_NAME: Record<string, string> = {
  confirmed: 'REVIEW_DECISION_CONFIRMED',
  discarded: 'REVIEW_DECISION_DISCARDED',
};

const MAX_INT32 = 2_147_483_647;

/** Refuse the whole snapshot for one bad row: the intelligence service would fail on it (E03-REQ-15). */
export function checkSnapshot(rows: readonly SnapshotRow[], publishedVersions: ReadonlyMap<string, number>): void {
  const seen = new Set<string>();
  for (const { indicioId, ruleId, ruleVersion, decision, decidedAt } of rows) {
    if (!/^[0-9a-f]{64}$/.test(indicioId)) throw new InvalidSnapshotError('invalid Indício id');
    if (seen.has(indicioId)) throw new InvalidSnapshotError('two decisions for one Indício');
    seen.add(indicioId);
    if (!Number.isInteger(ruleVersion) || ruleVersion < 1 || ruleVersion > MAX_INT32) {
      throw new InvalidSnapshotError('invalid rule version');
    }
    // A rule that is not in the publication any more has nothing to compare with.
    if (ruleVersion > (publishedVersions.get(ruleId) ?? MAX_INT32)) {
      throw new InvalidSnapshotError('rule version is later than the published one');
    }
    if (!Object.hasOwn(DECISION_NAME, decision)) throw new InvalidSnapshotError('unknown decision');
    if (!(decidedAt instanceof Date) || Number.isNaN(decidedAt.getTime())) {
      throw new InvalidSnapshotError('invalid decision time');
    }
  }
}

/** Parquet bytes with the Arrow types of `ReviewDecision`: four required columns and nothing private. */
export async function snapshotParquet(rows: readonly SnapshotRow[]): Promise<Uint8Array> {
  const directory = await mkdtemp(join(tmpdir(), 'rapadura-'));
  try {
    const path = join(directory, 'review_decisions.parquet');
    const instance = await DuckDBInstance.create(':memory:');
    const connection = await instance.connect();
    try {
      await connection.run(
        `create table decisions (indicio_id varchar not null, rule_version integer not null,
           decision varchar not null, decided_at varchar not null)`,
      );
      const appender = await connection.createAppender('decisions');
      for (const row of rows) {
        appender.appendVarchar(row.indicioId);
        appender.appendInteger(row.ruleVersion);
        appender.appendVarchar(DECISION_NAME[row.decision] ?? '');
        appender.appendVarchar(row.decidedAt.toISOString());
        appender.endRow();
      }
      appender.closeSync();
      await connection.run(`copy decisions to '${path.replaceAll("'", "''")}' (format parquet, compression zstd)`);
    } finally {
      connection.closeSync();
      instance.closeSync();
    }
    return new Uint8Array(await readFile(path));
  } finally {
    await rm(directory, { recursive: true, force: true });
  }
}
