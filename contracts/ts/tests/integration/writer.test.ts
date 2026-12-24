import { mkdtemp, readdir, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { CreateBucketCommand, S3Client } from '@aws-sdk/client-s3';
import { afterAll, beforeAll, describe, expect, it } from 'vitest';
import {
  fileNameFor,
  newRunId,
  PackageWriter,
  RunExistsError,
  readLatest,
  S3Storage,
  StorageKeyNotFoundError,
  storageFromUri,
  type WritableStorage,
} from '../../src/index.ts';

const STARTED = new Date('2026-12-24T12:00:00.900Z');
const MESSAGE = 'rapadura.review_decisions.v1.ReviewDecision';
const bytes = (text: string) => new TextEncoder().encode(text);

let directory: string;
let s3: S3Storage;

beforeAll(async () => {
  directory = await mkdtemp(join(tmpdir(), 'rapadura-writer-'));
  const client = new S3Client({
    endpoint: process.env.RAPADURA_TEST_S3_ENDPOINT ?? 'http://localhost:7070',
    region: 'us-east-1',
    forcePathStyle: true,
    credentials: {
      accessKeyId: process.env.RAPADURA_TEST_S3_ACCESS_KEY ?? 'rapadura-test',
      secretAccessKey: process.env.RAPADURA_TEST_S3_SECRET_KEY ?? 'rapadura-test-only',
    },
  });
  const bucket = `contracts-ts-${process.pid}`;
  await client.send(new CreateBucketCommand({ Bucket: bucket }));
  s3 = new S3Storage(client, bucket, '/some/prefix/');
});

afterAll(() => rm(directory, { recursive: true, force: true }));

const writerFor = (storage: WritableStorage, runId: string) =>
  new PackageWriter(storage, {
    producer: 'web',
    producerVersion: '1.2.3',
    dataset: 'review_decisions',
    runId,
    startedAt: STARTED,
  });

describe.each([
  ['file://', (name: string): WritableStorage => storageFromUri(`file://${directory}/${name}`)],
  ['s3://', (name: string): WritableStorage => new S3Storage(s3.client, s3.bucket, name)],
])('on %s', (_scheme, open) => {
  it('stores, replaces and creates only once', async () => {
    const storage = open('basic');
    await expect(storage.read('a/b')).rejects.toBeInstanceOf(StorageKeyNotFoundError);
    expect(await storage.putIfAbsent('a/b', bytes('first'))).toBe(true);
    expect(await storage.putIfAbsent('a/b', bytes('second'))).toBe(false);
    expect(await storage.read('a/b')).toEqual(bytes('first'));
    await storage.write('a/b', bytes('third'));
    expect(await storage.read('a/b')).toEqual(bytes('third'));
    await expect(storage.write('../outside', bytes('x'))).rejects.toBeInstanceOf(RangeError);
  });

  it('writes a run the reader accepts, visible only after the commit', async () => {
    const storage = open('run');
    const writer = writerFor(storage, '20261224T120000Z-0001');
    await writer.writeFile(MESSAGE, bytes('parquet'), 3);
    await expect(readLatest(storage, 'web', 'review_decisions')).rejects.toThrow('has no _LATEST');
    await writer.commit(new Date('2026-12-24T12:00:05Z'));

    const found = await readLatest(storage, 'web', 'review_decisions');
    expect(found.manifest).toMatchObject({
      runId: '20261224T120000Z-0001',
      producer: 'web',
      producerVersion: '1.2.3',
      schemaVersion: 1,
      startedAt: '2026-12-24T12:00:00Z',
      finishedAt: '2026-12-24T12:00:05Z',
      inputs: [],
    });
    expect(found.files).toMatchObject([{ path: 'review_decisions.parquet', rowCount: 3n, sizeBytes: 7n }]);
    expect(await found.read(MESSAGE)).toEqual(bytes('parquet'));
  });

  it('never replaces a run', async () => {
    const storage = open('repeat');
    await writerFor(storage, '20261224T120000Z-0002').writeFile(MESSAGE, bytes('first'), 1);
    const again = writerFor(storage, '20261224T120000Z-0002').writeFile(MESSAGE, bytes('other'), 1);
    await expect(again).rejects.toBeInstanceOf(RunExistsError);
    const stored = await storage.read('web/review_decisions/v1/20261224T120000Z-0002/review_decisions.parquet');
    expect(stored).toEqual(bytes('first'));
  });

  it('refuses to commit a run without files', async () => {
    await expect(writerFor(open('empty'), '20261224T120000Z-0003').commit(STARTED)).rejects.toThrow('at least one');
  });
});

describe('details', () => {
  it('leaves no temporary file behind', async () => {
    const storage = storageFromUri(`file://${directory}/clean`);
    await storage.write('a', bytes('1'));
    await storage.putIfAbsent('a', bytes('2'));
    expect(await readdir(join(directory, 'clean'))).toEqual(['a']);
  });

  it('builds run ids and file names like the Python library', () => {
    expect(newRunId(STARTED, 'a1b2')).toBe('20261224T120000Z-a1b2');
    expect(newRunId(STARTED)).toMatch(/^20261224T120000Z-[0-9a-f]{4}$/);
    expect(fileNameFor('rapadura.collections_ceap.v1.SourceFile')).toBe('source_files.parquet');
  });

  it('reads the storage URI', () => {
    expect(storageFromUri('file://./.data')).toHaveProperty('root', './.data');
    expect(storageFromUri('file://localhost/srv/a%20b')).toHaveProperty('root', '/srv/a b');
    expect(storageFromUri('s3://bucket/some/prefix/')).toMatchObject({ bucket: 'bucket', prefix: 'some/prefix' });
    for (const uri of ['', 's3://', 's3:///key', 'https://user:hunter2@host/x']) {
      expect(() => storageFromUri(uri)).toThrow('unsupported storage URI');
      expect(() => storageFromUri(uri)).not.toThrow('hunter2');
    }
  });
});
