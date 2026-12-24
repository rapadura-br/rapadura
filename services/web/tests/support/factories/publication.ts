import { faker } from '@faker-js/faker/locale/pt_BR';
import pg from 'pg';

export type SyntheticIndicio = {
  id: string;
  politicianId: string;
  ruleId: string;
  ruleVersion: number;
  needsRereview: boolean;
  evidence: { dataset: string; rawKey: string; recordKey: string }[];
};

export const politicianId = (): string => `camara:${faker.string.numeric({ length: 9, allowLeadingZeros: false })}`;

export const indicioFactory = (overrides: Partial<SyntheticIndicio> = {}): SyntheticIndicio => ({
  id: faker.string.hexadecimal({ length: 64, casing: 'lower', prefix: '' }),
  politicianId: politicianId(),
  ruleId: 'ceap_invalid_supplier_document',
  ruleVersion: 1,
  needsRereview: false,
  evidence: [
    {
      dataset: 'collections_ceap',
      rawKey: `rapadura-raw/ceap/${faker.string.hexadecimal({ length: 64, casing: 'lower', prefix: '' })}.csv`,
      recordKey: `ceap:${faker.string.hexadecimal({ length: 64, casing: 'lower', prefix: '' })}:0`,
    },
  ],
  ...overrides,
});

/**
 * Add rows to a synthetic publication and make it current, with the role of the jobs. The real loader is E03 S3.
 * Tests of one worker share the run, so each test creates its own deputies.
 */
export async function publish(
  jobsUrl: string,
  content: { runId?: string; politicians?: string[]; indicios?: SyntheticIndicio[] },
): Promise<void> {
  const { runId = '20261224T030000Z-0000', politicians = [], indicios = [] } = content;
  const client = new pg.Client({ connectionString: jobsUrl });
  await client.connect();
  try {
    await client.query('begin');
    await client.query('insert into publication_runs values ($1, $2, now()) on conflict do nothing', [
      runId,
      '0'.repeat(64),
    ]);
    for (const id of new Set([...politicians, ...indicios.map((indicio) => indicio.politicianId)])) {
      await client.query('insert into politicians values ($1, $2) on conflict do nothing', [runId, id]);
    }
    for (const indicio of indicios) {
      await client.query(`insert into indicios values ($1, $2, $3, $4, $5, 'LOW', 'DIRECT_ID', $6)`, [
        runId,
        indicio.id,
        indicio.politicianId,
        indicio.ruleId,
        indicio.ruleVersion,
        indicio.needsRereview,
      ]);
      for (const [position, { dataset, rawKey, recordKey }] of indicio.evidence.entries()) {
        await client.query('insert into evidence values ($1, $2, $3, $4, $5, $6)', [
          runId,
          indicio.id,
          position,
          dataset,
          rawKey,
          recordKey,
        ]);
      }
    }
    await client.query(
      'insert into current_publication_run values (true, $1) on conflict (singleton) do update set run_id = $1',
      [runId],
    );
    await client.query('commit');
  } finally {
    await client.end();
  }
}
