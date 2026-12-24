// Snapshots written by the web exporter and read by the Python library in contracts/python/tests, so each CI job
// checks its own side. Regenerate from services/web: node tests/support/decision-samples.ts
import { rm } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { FileStorage, PackageWriter } from '@rapadura/contracts';
import type { SnapshotRow } from '../../app/server/db/exports.ts';
import { REVIEW_DECISION, snapshotParquet } from '../../app/server/jobs/snapshot.ts';

export const decisionSamplesDir = fileURLToPath(
  new URL('../../../../contracts/testdata/web_review_decisions/', import.meta.url),
);

const row = (id: string, decision: SnapshotRow['decision'], decidedAt: string, ruleVersion: number): SnapshotRow => ({
  indicioId: id.repeat(64),
  ruleId: 'ceap_invalid_supplier_document',
  ruleVersion,
  decision,
  decidedAt: new Date(decidedAt),
});

export const DECISION_SAMPLES: Record<string, SnapshotRow[]> = {
  empty: [],
  two: [row('a', 'confirmed', '2026-12-24T12:00:00.123Z', 1), row('b', 'discarded', '2026-12-24T12:30:00.000Z', 2)],
};

export async function writeDecisionSamples(root: string): Promise<void> {
  const startedAt = new Date('2026-12-24T13:00:00Z');
  for (const [name, rows] of Object.entries(DECISION_SAMPLES)) {
    const writer = new PackageWriter(new FileStorage(`${root}/${name}`), {
      producer: 'web',
      producerVersion: '0.0.0',
      dataset: 'review_decisions',
      runId: '20261224T130000Z-0000',
      startedAt,
    });
    await writer.writeFile(REVIEW_DECISION, await snapshotParquet(rows), rows.length);
    await writer.commit(startedAt);
  }
}

if (import.meta.main) {
  await rm(decisionSamplesDir, { recursive: true, force: true });
  await writeDecisionSamples(decisionSamplesDir);
}
