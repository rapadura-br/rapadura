import { execFile } from 'node:child_process';
import { randomBytes } from 'node:crypto';
import { mkdtemp, readdir, readFile, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { CreateBucketCommand, S3Client } from '@aws-sdk/client-s3';
import { DuckDBInstance } from '@duckdb/node-api';
import { FileStorage, readLatest, storageFromUri, type WritableStorage } from '@rapadura/contracts';
import { afterEach, beforeEach, describe, expect, it } from 'vitest';
import { type Connection, connectOnce } from '../../app/server/db/client.ts';
import type { SnapshotRow } from '../../app/server/db/exports.ts';
import { saveDecision } from '../../app/server/db/reviews.ts';
import { exportDecisions } from '../../app/server/jobs/export-decisions.ts';
import { checkSnapshot, REVIEW_DECISION } from '../../app/server/jobs/snapshot.ts';
import { cloneDatabase, dropDatabase, query, type TestDatabase } from '../support/database.ts';
import { DECISION_SAMPLES, decisionSamplesDir, writeDecisionSamples } from '../support/decision-samples.ts';
import { indicioFactory, publish } from '../support/factories/publication.ts';
import { VITEST_TEMPLATE } from '../support/vitest-global-setup.ts';

const NOON = new Date('2026-12-24T12:00:00Z');
const minutes = (count: number) => new Date(NOON.getTime() + count * 60_000);

let directory: string;
let database: TestDatabase;
let site: Connection;
let jobs: Connection;
let storage: FileStorage;

beforeEach(async () => {
  directory = await mkdtemp(join(tmpdir(), 'rapadura-export-'));
  storage = new FileStorage(join(directory, 'storage'));
  database = await cloneDatabase(VITEST_TEMPLATE, 'web_vitest_export');
  await query(
    database.ownerUrl,
    `insert into "user" (id, name, email) values ('r1', 'Marcador Revisor', 'r@example.test')`,
  );
  site = await connectOnce(database.webUrl);
  jobs = await connectOnce(database.jobsUrl);
});

afterEach(async () => {
  await site.close();
  await jobs.close();
  await dropDatabase(database.name);
  await rm(directory, { recursive: true, force: true });
});

const decide = async (indicioId: string, decision: 'confirmed' | 'discarded', at = NOON) => {
  const saved = await saveDecision(
    site.db,
    { indicioId, ruleVersion: 1, decision, reason: 'marcador-do-motivo', reviewerId: 'r1' },
    at,
  );
  expect(saved).toMatchObject({ ok: true });
};

const published = async (count: number) => {
  const indicios = Array.from({ length: count }, () => indicioFactory());
  await publish(database.jobsUrl, { indicios });
  return indicios.map(({ id }) => id);
};

const run = (at: Date, options: { now?: boolean; storage?: WritableStorage } = {}) =>
  exportDecisions({ db: jobs.db, storage, producerVersion: '1.0.0', clock: () => at, ...options });

/** Every stored file with its bytes, to prove that nothing was written. */
async function stored(): Promise<Record<string, string>> {
  const files = await readdir(storage.root, { recursive: true, withFileTypes: true }).catch(() => []);
  const entries = files
    .filter((entry) => entry.isFile())
    .map(async (entry) => {
      const path = join(entry.parentPath, entry.name);
      return [path.slice(storage.root.length + 1), (await readFile(path)).toString('base64')] as const;
    });
  return Object.fromEntries((await Promise.all(entries)).sort(([a], [b]) => a.localeCompare(b)));
}

async function parquet(data: Uint8Array): Promise<{ rows: unknown[]; schema: unknown[] }> {
  const path = join(directory, `${randomBytes(4).toString('hex')}.parquet`);
  await writeFile(path, data);
  const instance = await DuckDBInstance.create(':memory:');
  const connection = await instance.connect();
  try {
    const read = async (sql: string) => (await connection.runAndReadAll(sql)).getRowObjectsJson();
    return {
      rows: await read(`select * from read_parquet('${path}') order by indicio_id`),
      schema: await read(
        `select name, type, repetition_type, converted_type from parquet_schema('${path}') where type is not null`,
      ),
    };
  } finally {
    connection.closeSync();
    instance.closeSync();
  }
}

const latest = async (from: WritableStorage = storage) => {
  const found = await readLatest(from, 'web', 'review_decisions');
  return { package: found, ...(await parquet(await found.read(REVIEW_DECISION))) };
};

/** Fails like a storage outage when `matches` says so, before the write happens. */
function failing(matches: (key: string) => boolean): WritableStorage {
  const guard = (key: string) => {
    if (matches(key)) throw new Error('storage outage');
  };
  return {
    read: (key) => storage.read(key),
    write: async (key, data) => {
      guard(key);
      return storage.write(key, data);
    },
    putIfAbsent: async (key, data) => {
      guard(key);
      return storage.putIfAbsent(key, data);
    },
  };
}

describe('snapshot (E03-REQ-13, E03-REQ-14)', () => {
  it('holds the last decision of every Indício, with nothing private', async () => {
    const [a = '', b = ''] = (await published(3)).sort();
    await decide(a, 'confirmed');
    await decide(b, 'confirmed');
    expect(await run(minutes(1))).toMatchObject({ status: 'exported', rows: 2 });
    await decide(a, 'discarded', minutes(20));
    expect(await run(minutes(30))).toMatchObject({ status: 'exported', rows: 2 });

    const { rows, package: found } = await latest();
    expect(rows).toEqual([
      { indicio_id: a, rule_version: 1, decision: 'REVIEW_DECISION_DISCARDED', decided_at: '2026-12-24T12:20:00.000Z' },
      { indicio_id: b, rule_version: 1, decision: 'REVIEW_DECISION_CONFIRMED', decided_at: '2026-12-24T12:00:00.000Z' },
    ]);
    expect(found.manifest.inputs).toEqual([]);
    for (const content of Object.values(await stored())) {
      expect(Buffer.from(content, 'base64').toString('latin1')).not.toMatch(/marcador|Marcador|r@example/);
    }
  });

  it('keeps a decision whose Indício left the publication', async () => {
    const [id = ''] = await published(1);
    await decide(id, 'confirmed');
    await publish(database.jobsUrl, { runId: '20261225T030000Z-0001', politicians: ['camara:1'] });
    expect(await run(NOON)).toMatchObject({ status: 'exported', rows: 1 });
  });

  it('writes nothing before the first decision', async () => {
    await published(1);
    expect(await run(NOON)).toEqual({ status: 'unchanged' });
    expect(await stored()).toEqual({});
  });
});

describe('repetition (E03-REQ-18)', () => {
  it('writes nothing when no decision changed, even with --now', async () => {
    const [id = ''] = await published(1);
    await decide(id, 'confirmed');
    await run(NOON);
    const before = await stored();
    expect(await run(minutes(60))).toEqual({ status: 'unchanged' });
    expect(await run(minutes(60), { now: true })).toEqual({ status: 'unchanged' });
    expect(await stored()).toEqual(before);
  });

  it('writes at most one automatic run in 15 minutes', async () => {
    const [id = ''] = await published(1);
    await decide(id, 'confirmed');
    await run(NOON);
    await decide(id, 'discarded');
    const before = await stored();
    expect(await run(new Date(minutes(15).getTime() - 1))).toEqual({ status: 'too_soon' });
    expect(await stored()).toEqual(before);
    expect(await run(minutes(1), { now: true })).toMatchObject({ status: 'exported' });
    await decide(id, 'confirmed');
    expect(await run(minutes(16))).toMatchObject({ status: 'exported' });
  });

  it('lets only one export run at a time', async () => {
    const [id = ''] = await published(1);
    await decide(id, 'confirmed');
    const other = await connectOnce(database.jobsUrl);
    let second: unknown;
    const during: WritableStorage = {
      ...failing(() => false),
      write: async (key, data) => {
        second = await exportDecisions({ db: other.db, storage, producerVersion: '1.0.0' });
        await storage.write(key, data);
      },
    };
    expect(await run(NOON, { storage: during })).toMatchObject({ status: 'exported' });
    expect(second).toEqual({ status: 'already_running' });
    // The lock is free again.
    expect(await exportDecisions({ db: other.db, storage, producerVersion: '1.0.0' })).toEqual({ status: 'unchanged' });
    await other.close();
  });
});

describe('failure (E03-REQ-16, E03-REQ-17)', () => {
  it.each([
    ['the manifest', (key: string) => key.endsWith('_manifest.json')],
    ['the pointer', (key: string) => key.endsWith('_LATEST')],
  ])('shows no partial run when it stops before %s, and recovers', async (_step, matches) => {
    const [a = '', b = ''] = await published(2);
    await decide(a, 'confirmed');
    await expect(run(NOON, { storage: failing(matches) })).rejects.toThrow('storage outage');
    await expect(latest()).rejects.toThrow('has no _LATEST');

    const first = await run(NOON);
    await decide(b, 'confirmed');
    await expect(run(minutes(20), { storage: failing(matches) })).rejects.toThrow('storage outage');
    expect((await latest()).package.runId).toBe(first.status === 'exported' ? first.runId : '');

    await run(minutes(21));
    expect((await latest()).rows).toHaveLength(2);
  });

  it('repeats the snapshot when the run was not recorded', async () => {
    const [id = ''] = await published(1);
    await decide(id, 'confirmed');
    await query(database.ownerUrl, 'revoke insert on review_exports from rapadura_jobs');
    await expect(run(NOON)).rejects.toThrow();
    const { rows } = await latest();
    await query(database.ownerUrl, 'grant insert on review_exports to rapadura_jobs');
    expect(await run(minutes(1))).toMatchObject({ status: 'exported' });
    expect((await latest()).rows).toEqual(rows);
  });

  it('leaves a decision saved during the export for the next one', async () => {
    const [a = '', b = ''] = await published(2);
    await decide(a, 'confirmed');
    const during: WritableStorage = {
      ...failing(() => false),
      putIfAbsent: async (key, data) => {
        if (key.endsWith('.parquet')) await decide(b, 'discarded');
        return storage.putIfAbsent(key, data);
      },
    };
    expect(await run(NOON, { storage: during })).toMatchObject({ rows: 1 });
    expect(await run(minutes(15))).toMatchObject({ rows: 2 });
  });

  it('writes the Parquet, then the manifest, then the pointer', async () => {
    const [id = ''] = await published(1);
    await decide(id, 'confirmed');
    const order: string[] = [];
    await run(NOON, {
      storage: failing((key) => {
        order.push(key.slice(key.lastIndexOf('/') + 1));
        return false;
      }),
    });
    expect(order).toEqual(['review_decisions.parquet', '_manifest.json', '_LATEST']);
  });
});

describe('refusal (E03-REQ-15)', () => {
  const valid: SnapshotRow = {
    indicioId: 'a'.repeat(64),
    ruleId: 'rule',
    ruleVersion: 1,
    decision: 'confirmed',
    decidedAt: NOON,
  };
  const versions = new Map([['rule', 2]]);

  it('accepts a good snapshot, and a rule that left the publication', () => {
    expect(() => checkSnapshot([valid, { ...valid, indicioId: 'b'.repeat(64) }], versions)).not.toThrow();
    expect(() => checkSnapshot([{ ...valid, ruleId: 'retired', ruleVersion: 9 }], versions)).not.toThrow();
  });

  it.each([
    ['duplicate', [valid, { ...valid, decision: 'discarded' }]],
    ['version zero', [{ ...valid, ruleVersion: 0 }]],
    ['later version', [{ ...valid, ruleVersion: 3 }]],
    ['missing version', [{ ...valid, ruleVersion: null }]],
    ['unknown decision', [{ ...valid, decision: 'maybe' }]],
    ['inherited name as decision', [{ ...valid, decision: 'toString' }]],
    ['invalid time', [{ ...valid, decidedAt: new Date('invalid') }]],
    ['malformed id', [{ ...valid, indicioId: 'A'.repeat(64) }]],
  ])('refuses a %s', (_name, rows) => {
    expect(() => checkSnapshot(rows as SnapshotRow[], versions)).toThrow(
      expect.objectContaining({ name: 'InvalidSnapshotError' }),
    );
  });

  it('writes nothing when one decision is ahead of the publication', async () => {
    const [id = ''] = await published(1);
    await decide(id, 'confirmed');
    await query(
      database.ownerUrl,
      `insert into review_decisions (indicio_id, rule_version, decision, decided_at, reason, reviewer_id, politician_id,
         rule_id, publication_run_id) select $1, 9, decision, decided_at, reason, reviewer_id, politician_id, rule_id,
         publication_run_id from review_decisions`,
      ['f'.repeat(64)],
    );
    await expect(run(NOON)).rejects.toThrow('later than the published one');
    expect(await stored()).toEqual({});
  });
});

describe('contract with the Python reader (P0-003)', () => {
  it('still writes the samples that contracts/python reads', async () => {
    await writeDecisionSamples(join(directory, 'samples'));
    for (const name of Object.keys(DECISION_SAMPLES)) {
      const now = await latest(new FileStorage(join(directory, 'samples', name)));
      const sample = await latest(new FileStorage(join(decisionSamplesDir, name)));
      expect(now.schema).toEqual(sample.schema);
      expect(now.rows).toEqual(sample.rows);
      expect(now.rows).toHaveLength(DECISION_SAMPLES[name]?.length ?? -1);
    }
  });
});

describe('command', () => {
  const command = (env: NodeJS.ProcessEnv, ...args: string[]) =>
    new Promise<{ code: number; output: string }>((resolve) => {
      execFile(
        process.execPath,
        ['scripts/export-decisions.ts', ...args],
        { env: { PATH: process.env.PATH, ...env } },
        (error, stdout, stderr) => resolve({ code: error ? Number(error.code) : 0, output: stdout + stderr }),
      );
    });

  it('exports to S3, repeats without writing, and exits with 1 on failure', async () => {
    const [id = ''] = await published(1);
    await decide(id, 'confirmed');
    const s3 = {
      AWS_ENDPOINT_URL_S3: process.env.RAPADURA_TEST_S3_ENDPOINT ?? 'http://localhost:7070',
      AWS_ACCESS_KEY_ID: process.env.RAPADURA_TEST_S3_ACCESS_KEY ?? 'rapadura-test',
      AWS_SECRET_ACCESS_KEY: process.env.RAPADURA_TEST_S3_SECRET_KEY ?? 'rapadura-test-only',
      AWS_DEFAULT_REGION: 'us-east-1',
    };
    const bucket = `web-export-${randomBytes(4).toString('hex')}`;
    const client = new S3Client({
      endpoint: s3.AWS_ENDPOINT_URL_S3,
      region: 'us-east-1',
      forcePathStyle: true,
      credentials: { accessKeyId: s3.AWS_ACCESS_KEY_ID, secretAccessKey: s3.AWS_SECRET_ACCESS_KEY },
    });
    await client.send(new CreateBucketCommand({ Bucket: bucket }));
    const env = { ...s3, RAPADURA_DATABASE_JOBS_URL: database.jobsUrl, RAPADURA_STORAGE_URI: `s3://${bucket}` };

    const missing = await command({ ...env, RAPADURA_STORAGE_URI: 's3://bucket-that-does-not-exist' });
    expect(missing).toMatchObject({ code: 1, output: expect.stringContaining('"event":"export_decisions_failed"') });
    const first = await command(env);
    expect(first).toMatchObject({ code: 0, output: expect.stringContaining('"status":"exported"') });
    const second = await command(env, '--now');
    expect(second).toMatchObject({ code: 0, output: expect.stringContaining('"status":"unchanged"') });
    const unset = await command({});
    expect(unset).toMatchObject({ code: 1, output: expect.stringContaining('RAPADURA_STORAGE_URI are required') });
    for (const { output } of [missing, first, second]) {
      expect(output).not.toMatch(/marcador|rapadura-test-only/);
    }

    Object.assign(process.env, s3);
    const { rows } = await latest(storageFromUri(`s3://${bucket}`));
    for (const name of Object.keys(s3)) delete process.env[name];
    expect(rows).toMatchObject([{ indicio_id: id }]);
  });
});

describe('least privilege (AD-38, AD-39)', () => {
  it('keeps the export log out of reach of the site, and append-only for the jobs', async () => {
    await expect(query(database.webUrl, 'select * from review_exports')).rejects.toThrow('permission denied');
    await expect(query(database.jobsUrl, 'delete from review_exports')).rejects.toThrow('permission denied');
    await expect(query(database.jobsUrl, 'update review_exports set last_seq = 0')).rejects.toThrow(
      'permission denied',
    );
  });
});
