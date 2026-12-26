// P0-001 (TypeScript reader), E01-REQ-17: readLatest resolves the same run as the Python read_latest from the
// shared sample packages, and refuses what it refuses.
import { createHash } from 'node:crypto';
import { readdir, readFile } from 'node:fs/promises';
import { join } from 'node:path';
import { describe, expect, it } from 'vitest';
import {
  datasetPrefix,
  FileStorage,
  PackageIntegrityError,
  PackageNotFoundError,
  readLatest,
  StorageKeyNotFoundError,
} from '../../src/index.ts';
import { MemoryStorage } from '../support/memory-storage.ts';
import { samplePackagesDir } from '../support/testdata.ts';

const PRODUCER = 'ingestion';
const DATASET = 'collections_ceap';
const MESSAGE = 'rapadura.collections_ceap.v1.SourceFile';
const PREFIX = 'ingestion/collections_ceap/v1';
const OLDER = '20261218T030000Z-a1b2';
const NEWER = '20261219T030000Z-c3d4';
const NEWER_MANIFEST = `${PREFIX}/${NEWER}/_manifest.json`;
const NEWER_PARQUET = `${PREFIX}/${NEWER}/source_files.parquet`;

type Expected = { runId: string; manifestSha256: string } | { error: 'integrity' };

const expected = JSON.parse(await readFile(join(samplePackagesDir, 'expected.json'), 'utf8')) as Record<
  string,
  Expected
>;

function sha256Hex(data: Uint8Array | string): string {
  return createHash('sha256').update(data).digest('hex');
}

function sampleStorage(name: string): FileStorage {
  return new FileStorage(join(samplePackagesDir, name));
}

async function storedManifest(storage: MemoryStorage): Promise<Record<string, unknown>> {
  return JSON.parse(new TextDecoder().decode(await storage.read(NEWER_MANIFEST))) as Record<string, unknown>;
}

describe('readLatest on the shared sample packages', () => {
  it('has an expected result for every sample case', async () => {
    const entries = await readdir(samplePackagesDir, { withFileTypes: true });
    const cases = entries.filter((entry) => entry.isDirectory()).map((entry) => entry.name);

    expect(Object.keys(expected).sort()).toEqual(cases.sort());
  });

  it.each(Object.entries(expected))('matches expected.json for %s', async (name, result) => {
    const reading = readLatest(sampleStorage(name), PRODUCER, DATASET);

    if ('error' in result) {
      await expect(reading).rejects.toThrow(PackageIntegrityError);
    } else {
      const resolved = await reading;
      expect({ runId: resolved.runId, manifestSha256: resolved.manifestSha256 }).toEqual(result);
    }
  });

  it.each([
    ['valid', NEWER, 3n],
    ['run-without-manifest', OLDER, 2n],
    ['failed-before-latest', OLDER, 2n],
  ])('resolves the run in _LATEST for %s and reads its checked bytes', async (name, runId, rows) => {
    const resolved = await readLatest(sampleStorage(name), PRODUCER, DATASET);

    const [entry] = resolved.files;
    expect(resolved.runId).toBe(runId);
    expect(resolved.prefix).toBe(PREFIX);
    expect(entry).toMatchObject({ path: 'source_files.parquet', message: MESSAGE, rowCount: rows });
    const data = await resolved.read(MESSAGE);
    expect(BigInt(data.byteLength)).toBe(entry?.sizeBytes);
    expect(sha256Hex(data)).toBe(entry?.sha256);
  });

  it.each([
    ['bad-hash', `SHA-256 of source_files.parquet in run ${NEWER} differs from the manifest`],
    ['latest-without-manifest', `_LATEST names run ${NEWER}, which has no _manifest.json`],
  ])('refuses the damaged run of %s without falling back to the older run', async (name, message) => {
    const storage = sampleStorage(name);
    await expect(storage.read(`${PREFIX}/${OLDER}/_manifest.json`)).resolves.toBeInstanceOf(Uint8Array);

    await expect(readLatest(storage, PRODUCER, DATASET)).rejects.toThrow(message);
  });
});

describe('manifest bytes (AD-30)', () => {
  it('hashes the stored bytes, not a re-serialization', async () => {
    const storage = await MemoryStorage.fromSample('valid');
    const compact = JSON.stringify(await storedManifest(storage));
    storage.write(NEWER_MANIFEST, compact);

    const resolved = await readLatest(storage, PRODUCER, DATASET);

    expect(resolved.manifestSha256).toBe(sha256Hex(compact));
    expect(resolved.manifestSha256).not.toBe((expected.valid as { manifestSha256: string }).manifestSha256);
    expect(resolved.runId).toBe(NEWER);
  });

  it('reads proto field names as well as JSON names, like json_format.Parse', async () => {
    const storage = await MemoryStorage.fromSample('valid');
    const manifest = await storedManifest(storage);
    const { runId, schemaVersion, ...rest } = manifest;
    storage.write(NEWER_MANIFEST, JSON.stringify({ ...rest, run_id: runId, schema_version: schemaVersion }));

    const resolved = await readLatest(storage, PRODUCER, DATASET);

    expect(resolved.runId).toBe(NEWER);
    expect(resolved.manifest.schemaVersion).toBe(1);
  });
});

describe('refusals', () => {
  it('accepts the messages the consumer requires, and refuses a run without one', async () => {
    const storage = sampleStorage('valid');
    const expense = 'rapadura.collections_ceap.v1.Expense';
    await expect(readLatest(storage, PRODUCER, DATASET, { requiredMessages: [MESSAGE] })).resolves.toBeDefined();
    await expect(readLatest(storage, PRODUCER, DATASET, { requiredMessages: [MESSAGE, expense] })).rejects.toThrow(
      `lacks required messages: ${expense}`,
    );
  });

  it.each(['duplicate', 'renamed', 'sizeBytes'])(
    'refuses a manifest with matching hashes and a flaw: %s',
    async (flaw) => {
      const storage = await MemoryStorage.fromSample('valid');
      const manifest = await storedManifest(storage);
      const files = manifest.files as Record<string, string>[];
      const [entry = {}] = files;
      if (flaw === 'duplicate') files.push({ ...entry });
      if (flaw === 'renamed') {
        storage.write(`${PREFIX}/${NEWER}/renamed.parquet`, await storage.read(`${PREFIX}/${NEWER}/${entry.path}`));
        entry.path = 'renamed.parquet';
      }
      if (flaw === 'sizeBytes') entry.sizeBytes = String(Number(entry.sizeBytes) + 1);
      storage.write(NEWER_MANIFEST, JSON.stringify(manifest));

      await expect(readLatest(storage, PRODUCER, DATASET)).rejects.toThrow(PackageIntegrityError);
    },
  );

  it('rejects with PackageNotFoundError when the dataset has no _LATEST', async () => {
    await expect(readLatest(new MemoryStorage(), PRODUCER, DATASET)).rejects.toThrow(PackageNotFoundError);
    await expect(readLatest(new MemoryStorage(), PRODUCER, DATASET)).rejects.toThrow(`${PREFIX} has no _LATEST`);
  });

  it('refuses a _LATEST that is not ASCII', async () => {
    const storage = await MemoryStorage.fromSample('valid');
    storage.write(`${PREFIX}/_LATEST`, new Uint8Array([0xff]));

    await expect(readLatest(storage, PRODUCER, DATASET)).rejects.toThrow(PackageIntegrityError);
  });

  it.each([
    ['truncated JSON', '{"runId": "2026', 'not a valid manifest'],
    ['a byte that is not UTF-8', new Uint8Array([0xff]), 'not a valid manifest'],
    ['a UTF-8 BOM', `\u{feff}{"runId": "${NEWER}"}`, 'not a valid manifest'],
    ['an unknown field', `{"runId": "${NEWER}", "extra": 1}`, 'not a valid manifest'],
    ['no run id', '{}', "names another run: ''"],
    ['another run id', `{"runId": "${OLDER}"}`, `names another run: '${OLDER}'`],
    ['no producer', `{"runId": "${NEWER}"}`, "has producer '', expected 'ingestion'"],
    [
      'no files',
      JSON.stringify({ runId: NEWER, producer: PRODUCER, dataset: DATASET, schemaVersion: 1 }),
      'lists no files',
    ],
  ])('refuses a manifest with %s', async (_name, manifest, message) => {
    const storage = await MemoryStorage.fromSample('valid');
    storage.write(NEWER_MANIFEST, manifest);

    const error = await readLatest(storage, PRODUCER, DATASET).catch((caught: unknown) => caught);

    expect(error).toBeInstanceOf(PackageIntegrityError);
    expect(error).toHaveProperty('message', expect.stringContaining(message));
  });

  it.each([
    ['producer', 'intelligence', "has producer 'intelligence', expected 'ingestion'"],
    ['dataset', 'collections_other', "has dataset 'collections_other', expected 'collections_ceap'"],
    ['schemaVersion', 2, 'has schemaVersion 2, expected 1'],
  ])('refuses a manifest of another package by its %s', async (field, value, message) => {
    // Files and hashes stay good: only the identity tells that this is another package (AD-15, INV-11)
    const storage = await MemoryStorage.fromSample('valid');
    storage.write(NEWER_MANIFEST, JSON.stringify({ ...(await storedManifest(storage)), [field]: value }));

    await expect(readLatest(storage, PRODUCER, DATASET)).rejects.toThrow(message);
  });

  it('refuses a listed file that is absent', async () => {
    const storage = await MemoryStorage.fromSample('valid');
    storage.delete(NEWER_PARQUET);

    const error = await readLatest(storage, PRODUCER, DATASET).catch((caught: unknown) => caught);

    expect(error).toBeInstanceOf(PackageIntegrityError);
    expect(error).toHaveProperty('message', `source_files.parquet of run ${NEWER} is missing`);
    expect(error).toHaveProperty('cause', expect.any(StorageKeyNotFoundError));
  });

  it('refuses a file changed after the run was resolved', async () => {
    const storage = await MemoryStorage.fromSample('valid');
    const resolved = await readLatest(storage, PRODUCER, DATASET);
    storage.write(NEWER_PARQUET, 'other');

    await expect(resolved.read(MESSAGE)).rejects.toThrow('differs from the manifest');
    await expect(resolved.verify()).rejects.toThrow(PackageIntegrityError);
  });

  it('refuses a row message the run does not list', async () => {
    const resolved = await readLatest(sampleStorage('valid'), PRODUCER, DATASET);

    await expect(resolved.read('rapadura.collections_ceap.v1.Expense')).rejects.toThrow(
      `rapadura.collections_ceap.v1.Expense is not in run ${NEWER}`,
    );
  });

  it('refuses a _LATEST whose run id is not a valid storage key, like Python', async () => {
    const storage = await MemoryStorage.fromSample('valid');
    storage.write(`${PREFIX}/_LATEST`, '../escape');

    await expect(readLatest(storage, PRODUCER, DATASET)).rejects.toThrow('invalid storage key');
  });

  it('strips the same ASCII whitespace from _LATEST as Python str.strip', async () => {
    const storage = await MemoryStorage.fromSample('valid');
    storage.write(`${PREFIX}/_LATEST`, `\x1c ${NEWER}\x1f\n`);

    await expect(readLatest(storage, PRODUCER, DATASET)).resolves.toHaveProperty('runId', NEWER);
  });

  it.each([
    ['_LATEST', `${PREFIX}/_LATEST`],
    ['the manifest', NEWER_MANIFEST],
    ['a listed file', NEWER_PARQUET],
  ])('passes on a storage failure reading %s unchanged', async (_name, key) => {
    const failure = new Error('connection reset');
    const storage = await MemoryStorage.fromSample('valid');
    storage.failures.set(key, failure);

    const error = await readLatest(storage, PRODUCER, DATASET).catch((caught: unknown) => caught);

    expect(error).toBe(failure);
  });
});

describe('datasetPrefix', () => {
  it('builds <producer>/<dataset>/v<major>', () => {
    expect(datasetPrefix(PRODUCER, DATASET)).toBe(PREFIX);
    expect(datasetPrefix('intelligence', 'findings', 2)).toBe('intelligence/findings/v2');
  });

  it.each([
    ['Ingestion', DATASET],
    [PRODUCER, '../raw'],
    ['', DATASET],
  ])('refuses the names %j and %j', async (producer, dataset) => {
    expect(() => datasetPrefix(producer, dataset)).toThrow(RangeError);
    await expect(readLatest(new MemoryStorage(), producer, dataset)).rejects.toThrow('invalid producer or dataset');
  });
});
