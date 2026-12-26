import { execFile } from 'node:child_process';
import { createHash, randomBytes } from 'node:crypto';
import { mkdtemp, readdir, readFile, rm, unlink, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { CreateBucketCommand, PutObjectCommand, S3Client } from '@aws-sdk/client-s3';
import { FileStorage, type Storage } from '@rapadura/contracts';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { type Connection, connectOnce } from '../../app/server/db/client.ts';
import { getProfile, listPoliticians } from '../../app/server/db/publication.ts';
import { REVIEW_LOCK, saveDecision } from '../../app/server/db/reviews.ts';
import { loadPublication } from '../../app/server/jobs/load-publication.ts';
import { cloneDatabase, dropDatabase, query, type TestDatabase } from '../support/database.ts';
import { PUBLICATION, pointTo, publishSample } from '../support/publication-samples.ts';
import { VITEST_TEMPLATE } from '../support/vitest-global-setup.ts';

let root: string;
let database: TestDatabase;
let site: Connection;
let jobs: Connection;

beforeEach(async () => {
  root = await mkdtemp(join(tmpdir(), 'rapadura-load-'));
  database = await cloneDatabase(VITEST_TEMPLATE, 'web_vitest_load');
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
  await rm(root, { recursive: true, force: true });
});

const load = (storage: Storage = new FileStorage(root)) => loadPublication({ db: jobs.db, storage });

/** Every row the load may touch, to prove that nothing changed. `xmin` moves when a row is written again. */
async function publication(): Promise<unknown> {
  const tables = ['publication_runs', 'current_publication_run', 'politicians', 'indicios', 'evidence'];
  const read = async (table: string) => [
    table,
    await query(database.ownerUrl, `select xmin, * from ${table} order by ${table}::text`),
  ];
  return Object.fromEntries(await Promise.all(tables.map(read)));
}

const storedRuns = async () =>
  (await query<{ run_id: string }>(database.ownerUrl, 'select run_id from publication_runs order by run_id')).map(
    ({ run_id }) => run_id,
  );

const decide = async (indicio: string, ruleVersion = 1) =>
  saveDecision(site.db, {
    indicioId: indicio.repeat(64),
    ruleVersion,
    decision: 'confirmed',
    reason: 'marcador-do-motivo',
    reviewerId: 'r1',
  });

type Manifest = { files: Record<string, string>[] } & Record<string, unknown>;

/** Rewrite the manifest of a run as a faulty producer or a damaged disk would leave it. */
async function editManifest(runId: string, edit: (manifest: Manifest) => void): Promise<void> {
  const path = join(root, PUBLICATION, runId, '_manifest.json');
  const manifest = JSON.parse(await readFile(path, 'utf8')) as Manifest;
  edit(manifest);
  await writeFile(path, JSON.stringify(manifest));
}

describe('content (E03-REQ-24 to E03-REQ-26)', () => {
  it('shows each deputy with only their own findings and citations', async () => {
    const runId = await publishSample(root, 'first');
    expect(await load()).toEqual({ status: 'loaded', runId, politicians: 3, indicios: 2, withheld: 0 });

    // Same name, another registration.
    const [ana, homonym] = [await getProfile(site.db, 'camara:101'), await getProfile(site.db, 'camara:102')];
    expect(ana).toMatchObject({ deputyName: 'Ana Exemplo', party: 'AAA', state: 'SP' });
    expect(ana?.indicios).toMatchObject([
      {
        id: 'a'.repeat(64),
        state: 'unverified',
        evidence: [
          {
            recordKey: `ceap:${'a'.repeat(64)}:1`,
            issueDate: '2026-02-03',
            documentValueCents: -123456789n,
            documentUrl: 'https://www.camara.leg.br/cota-parlamentar/documentos/publ/1/2026/1.pdf',
            supplierIsIndividual: false,
            supplierName: 'Papelaria Exemplo',
          },
        ],
      },
    ]);
    expect(homonym).toMatchObject({ deputyName: 'Ana Exemplo', party: null, state: 'RJ' });
    expect(homonym?.indicios).toMatchObject([
      {
        id: 'b'.repeat(64),
        evidence: [{ documentValueCents: 0n, documentUrl: null, supplierIsIndividual: true, supplierName: null }],
      },
    ]);
    expect(await getProfile(site.db, 'camara:103')).toMatchObject({ deputyName: 'Bruno Exemplo', indicios: [] });
    expect((await listPoliticians(site.db)).map(({ politicianId }) => politicianId)).toEqual([
      'camara:101',
      'camara:102',
      'camara:103',
    ]);
  });

  it('keeps every digit of a large value', async () => {
    await publishSample(root, 'second');
    await load();
    const profile = await getProfile(site.db, 'camara:104');
    expect(profile?.indicios[0]?.evidence[0]?.documentValueCents).toBe(9007199254740993n);
  });

  it('accepts a package older than the optional fields, and one newer than this version', async () => {
    await publishSample(root, 'minimal');
    expect(await load()).toMatchObject({ status: 'loaded', politicians: 3, indicios: 2 });
    const old = await getProfile(site.db, 'camara:101');
    expect(old).toMatchObject({ deputyName: null, party: null, state: null });
    expect(old?.indicios[0]?.evidence).toEqual([
      {
        dataset: 'collections_ceap',
        rawKey: `rapadura-raw/ceap/${'f'.repeat(64)}.csv`,
        recordKey: `ceap:${'a'.repeat(64)}:1`,
        issueDate: null,
        documentValueCents: null,
        documentUrl: null,
        supplierIsIndividual: null,
        supplierName: null,
      },
    ]);

    await publishSample(root, 'later-fields');
    expect(await load()).toMatchObject({ status: 'loaded' });
    expect(await getProfile(site.db, 'camara:101')).toMatchObject({ deputyName: 'Ana Exemplo' });
  });

  it('withholds what cannot be traced, and stores nothing private', async () => {
    await publishSample(root, 'unsafe');
    expect(await load()).toMatchObject({ status: 'loaded', indicios: 1, withheld: 3 });
    const profile = await getProfile(site.db, 'camara:101');
    expect(profile?.indicios).toHaveLength(1);
    // Seven citations, one of them repeated.
    expect(profile?.indicios[0]?.evidence).toHaveLength(6);
    for (const citation of profile?.indicios[0]?.evidence ?? []) {
      expect(citation).toMatchObject({ issueDate: null, documentUrl: null, supplierName: null });
    }
    expect(JSON.stringify(await publication())).not.toMatch(/sentinel|000\.000\.001/);
  });

  it('has a second barrier in the database for a person and for a link', async () => {
    await publishSample(root, 'first');
    await load();
    for (const change of [
      `supplier_name = 'x' where supplier_is_individual`,
      `supplier_name = 'x', supplier_is_individual = null`,
      `document_url = 'https://evil.test/'`,
    ]) {
      await expect(query(database.jobsUrl, `update evidence set ${change}`)).rejects.toThrow('check constraint');
    }
  });

  it('filters again when answering, whatever the database holds', async () => {
    await publishSample(root, 'first');
    await load();
    await query(
      database.ownerUrl,
      `update evidence set supplier_name = 'Maria 000.000.001-90' where supplier_is_individual is false`,
    );
    const profile = await getProfile(site.db, 'camara:101');
    expect(profile?.indicios[0]?.evidence[0]?.supplierName).toBeNull();
  });
});

describe('one run at a time (E03-REQ-19, E03-REQ-21, E03-REQ-23)', () => {
  it('finishes the run it started, even when the pointer moves', async () => {
    const second = await publishSample(root, 'second');
    const first = await publishSample(root, 'first');
    const files = new FileStorage(root);
    const reads: string[] = [];
    const moving: Storage = {
      read: async (key) => {
        const data = await files.read(key);
        reads.push(key);
        if (key.endsWith('_LATEST')) await pointTo(root, second);
        return data;
      },
    };
    expect(await load(moving)).toMatchObject({ status: 'loaded', runId: first });
    expect(reads.filter((key) => key.endsWith('_LATEST'))).toHaveLength(1);
    expect(reads.filter((key) => key.includes(second))).toEqual([]);
    expect(await load()).toMatchObject({ status: 'loaded', runId: second });
  });

  it('writes nothing when the run is already on the site', async () => {
    const runId = await publishSample(root, 'first');
    await load();
    await decide('a');
    const before = await publication();
    expect(await load()).toEqual({ status: 'unchanged', runId });
    expect(await publication()).toEqual(before);
    expect((await getProfile(site.db, 'camara:101'))?.indicios[0]?.state).toBe('confirmed');
  });

  it('keeps the current run and the one before, and goes back without loading again', async () => {
    const first = await publishSample(root, 'first');
    await load();
    const second = await publishSample(root, 'second');
    await load();
    expect(await storedRuns()).toEqual([first, second]);
    await pointTo(root, first);
    expect(await load()).toEqual({ status: 'reactivated', runId: first });
    expect(await getProfile(site.db, 'camara:104')).toBeNull();
    expect(await storedRuns()).toEqual([first, second]);

    // The replaced run is now `second`, so `first` stays and `second` leaves with the next load.
    const third = await publishSample(root, 'minimal');
    await load();
    expect(await storedRuns()).toEqual([first, third]);
  });

  it('removes the findings with an empty publication, and keeps the decisions', async () => {
    await publishSample(root, 'first');
    await load();
    expect(await decide('a')).toMatchObject({ ok: true });
    await publishSample(root, 'empty');
    expect(await load()).toMatchObject({ status: 'loaded', politicians: 0, indicios: 0 });
    expect(await listPoliticians(site.db)).toEqual([]);

    await publishSample(root, 'minimal');
    await load();
    expect((await getProfile(site.db, 'camara:101'))?.indicios[0]?.state).toBe('confirmed');
    // A new version of the rule asks for a new review, whatever the package says about the old one.
    await publishSample(root, 'second');
    await load();
    expect((await getProfile(site.db, 'camara:101'))?.indicios[0]?.state).toBe('unverified');
    expect(await query(database.ownerUrl, 'select reason from review_decisions')).toHaveLength(1);
  });

  it('lets only one load run at a time', async () => {
    await publishSample(root, 'first');
    const other = await connectOnce(database.jobsUrl);
    const files = new FileStorage(root);
    let concurrent: unknown;
    const during: Storage = {
      read: async (key) => {
        concurrent ??= await loadPublication({ db: other.db, storage: files });
        return files.read(key);
      },
    };
    expect(await load(during)).toMatchObject({ status: 'loaded' });
    expect(concurrent).toEqual({ status: 'already_running' });
    // The lock is free again.
    expect(await loadPublication({ db: other.db, storage: files })).toMatchObject({ status: 'unchanged' });
    await other.close();
  });

  it('waits for a decision being saved before it switches runs (AD-34)', async () => {
    await publishSample(root, 'first');
    await load();
    const second = await publishSample(root, 'second');
    const reviewer = await connectOnce(database.webUrl);
    await reviewer.db.execute(`select pg_advisory_lock(${REVIEW_LOCK})`);
    const loading = load();
    await vi.waitFor(async () => {
      const waiting = await query(
        database.ownerUrl,
        `select 1 from pg_locks l join pg_database d on d.oid = l.database
         where l.locktype = 'advisory' and not l.granted and d.datname = current_database()`,
      );
      expect(waiting).toHaveLength(1);
    });
    expect(await getProfile(site.db, 'camara:102')).not.toBeNull();
    await reviewer.close();
    expect(await loading).toMatchObject({ status: 'loaded', runId: second });
    expect(await getProfile(site.db, 'camara:102')).toBeNull();
  });
});

describe('failure keeps the previous publication (E03-REQ-20, E03-REQ-22)', () => {
  it.each(['politicians', 'indicios', 'evidence', 'current_publication_run'])(
    'undoes everything when writing %s fails',
    async (table) => {
      await publishSample(root, 'first');
      await load();
      const before = await publication();
      const second = await publishSample(root, 'second');
      await query(
        database.ownerUrl,
        `create function fail() returns trigger language plpgsql as $$ begin raise exception 'outage'; end $$;
         create trigger fail before insert or update on ${table} for each row execute function fail()`,
      );
      await expect(load()).rejects.toThrow();
      expect(await publication()).toEqual(before);

      await query(database.ownerUrl, `drop trigger fail on ${table}`);
      expect(await load()).toMatchObject({ status: 'loaded', runId: second });
    },
  );

  const damages: [string, (runId: string) => Promise<void>][] = [
    ['politicians.parquet is missing', (runId) => unlink(join(root, PUBLICATION, runId, 'politicians.parquet'))],
    ['indicios.parquet is missing', (runId) => unlink(join(root, PUBLICATION, runId, 'indicios.parquet'))],
    [
      'a file has another hash',
      async (runId) => {
        const path = join(root, PUBLICATION, runId, 'indicios.parquet');
        const data = await readFile(path);
        data[100] = (data[100] ?? 0) ^ 1;
        await writeFile(path, data);
      },
    ],
    [
      'a file is not Parquet',
      async (runId) => {
        const data = Buffer.from('not parquet');
        await writeFile(join(root, PUBLICATION, runId, 'indicios.parquet'), data);
        await editManifest(runId, ({ files }) => {
          const sha256 = createHash('sha256').update(data).digest('hex');
          Object.assign(files[1] ?? {}, { sha256, sizeBytes: String(data.length) });
        });
      },
    ],
    ['the manifest is missing', (runId) => unlink(join(root, PUBLICATION, runId, '_manifest.json'))],
    ['a message is not listed', (runId) => editManifest(runId, ({ files }) => files.pop())],
    [
      'the producer differs',
      (runId) => editManifest(runId, (manifest) => Object.assign(manifest, { producer: 'web' })),
    ],
    [
      'the dataset differs',
      (runId) => editManifest(runId, (manifest) => Object.assign(manifest, { dataset: 'other' })),
    ],
    ['the run differs', (runId) => editManifest(runId, (manifest) => Object.assign(manifest, { runId: 'other' }))],
    ['the major differs', (runId) => editManifest(runId, (manifest) => Object.assign(manifest, { schemaVersion: 2 }))],
    [
      'the row count differs',
      (runId) => editManifest(runId, ({ files }) => Object.assign(files[1] ?? {}, { rowCount: '9' })),
    ],
  ];

  it.each(damages)('refuses a package when %s', async (_name, damage) => {
    await publishSample(root, 'first');
    await load();
    const before = await publication();
    await damage(await publishSample(root, 'second'));
    await expect(load()).rejects.toThrow();
    expect(await publication()).toEqual(before);
  });

  it.each(damages)('refuses the run that is already on the site when %s', async (_name, damage) => {
    const runId = await publishSample(root, 'first');
    await load();
    const before = await publication();
    await damage(runId);
    await expect(load()).rejects.toThrow();
    expect(await publication()).toEqual(before);
  });

  it.each([
    'flawed-duplicate-deputy',
    'flawed-duplicate-indicio',
    'flawed-indicio-id',
    'flawed-rule-version',
    'flawed-unknown-deputy',
    'schema-missing-column',
    'schema-nullable-citation',
    'schema-wrong-type',
  ])('refuses the package %s', async (sample) => {
    await publishSample(root, 'first');
    await load();
    const before = await publication();
    await publishSample(root, sample);
    await expect(load()).rejects.toThrow(
      expect.objectContaining({
        name: sample.startsWith('schema') ? 'PackageIntegrityError' : 'InvalidPublicationError',
      }),
    );
    expect(await publication()).toEqual(before);
  });

  it('refuses a stored run whose manifest changed', async () => {
    const first = await publishSample(root, 'first');
    await load();
    await publishSample(root, 'second');
    await load();
    const before = await publication();
    await pointTo(root, first);
    await editManifest(first, (manifest) => Object.assign(manifest, { producerVersion: '9.9.9' }));
    await expect(load()).rejects.toThrow('manifest changed for a loaded run');
    expect(await publication()).toEqual(before);
  });

  it('refuses a pointer that is not a run id', async () => {
    const runId = await publishSample(root, 'first');
    for (const pointer of ['../other', `${runId}/../${runId}`, '']) {
      await pointTo(root, pointer);
      await expect(load()).rejects.toThrow();
    }
    expect(await storedRuns()).toEqual([]);
  });
});

describe('command', () => {
  const command = (env: NodeJS.ProcessEnv) =>
    new Promise<{ code: number; output: string }>((resolve) => {
      execFile(
        process.execPath,
        ['scripts/load-publication.ts'],
        { env: { PATH: process.env.PATH, ...env } },
        (error, stdout, stderr) => resolve({ code: error ? Number(error.code) : 0, output: stdout + stderr }),
      );
    });

  it('loads from S3, repeats without writing, and exits with 1 on failure', async () => {
    const s3 = {
      AWS_ENDPOINT_URL_S3: process.env.RAPADURA_TEST_S3_ENDPOINT ?? 'http://localhost:7070',
      AWS_ACCESS_KEY_ID: process.env.RAPADURA_TEST_S3_ACCESS_KEY ?? 'rapadura-test',
      AWS_SECRET_ACCESS_KEY: process.env.RAPADURA_TEST_S3_SECRET_KEY ?? 'rapadura-test-only',
      AWS_DEFAULT_REGION: 'us-east-1',
    };
    const bucket = `web-load-${randomBytes(4).toString('hex')}`;
    const client = new S3Client({
      endpoint: s3.AWS_ENDPOINT_URL_S3,
      region: 'us-east-1',
      forcePathStyle: true,
      credentials: { accessKeyId: s3.AWS_ACCESS_KEY_ID, secretAccessKey: s3.AWS_SECRET_ACCESS_KEY },
    });
    await client.send(new CreateBucketCommand({ Bucket: bucket }));
    await publishSample(root, 'unsafe');
    for (const entry of await readdir(root, { recursive: true, withFileTypes: true })) {
      if (!entry.isFile()) continue;
      const path = join(entry.parentPath, entry.name);
      const Key = path.slice(root.length + 1);
      await client.send(new PutObjectCommand({ Bucket: bucket, Key, Body: await readFile(path) }));
    }
    const env = { ...s3, RAPADURA_DATABASE_JOBS_URL: database.jobsUrl, RAPADURA_STORAGE_URI: `s3://${bucket}` };

    const first = await command(env);
    expect(first).toMatchObject({ code: 0, output: expect.stringContaining('"status":"loaded"') });
    const second = await command(env);
    expect(second).toMatchObject({ code: 0, output: expect.stringContaining('"status":"unchanged"') });
    await client.send(
      new PutObjectCommand({ Bucket: bucket, Key: `${PUBLICATION}/_LATEST`, Body: '20261226T030000Z-ffff' }),
    );
    const failed = await command(env);
    expect(failed).toMatchObject({ code: 1, output: expect.stringContaining('"event":"load_publication_failed"') });
    for (const { output } of [first, second, failed]) {
      expect(output).not.toMatch(/sentinel|script|rapadura-test-only/);
    }
    expect(await getProfile(site.db, 'camara:101')).not.toBeNull();
  });
});
