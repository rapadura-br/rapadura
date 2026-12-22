import { createHash } from 'node:crypto';
import { readFile } from 'node:fs/promises';
import { join } from 'node:path';
import { describe, expect, it } from 'vitest';
import { checkStorageKey, FileStorage, StorageKeyNotFoundError } from '../../src/storage.ts';
import { samplePackagesDir } from '../support/testdata.ts';

const LATEST = 'ingestion/collections_ceap/v1/_LATEST';

describe('FileStorage', () => {
  it('reads the bytes stored at a key', async () => {
    const storage = new FileStorage(join(samplePackagesDir, 'valid'));

    const data = await storage.read(LATEST);

    expect(new TextDecoder().decode(data).trim()).toBe('20261219T030000Z-c3d4');
  });

  it('reads binary files byte for byte', async () => {
    const storage = new FileStorage(join(samplePackagesDir, 'valid'));

    const run = 'ingestion/collections_ceap/v1/20261219T030000Z-c3d4';
    const manifest = JSON.parse(await readFile(join(storage.root, run, '_manifest.json'), 'utf8')) as {
      files: { path: string; sha256: string }[];
    };
    const [entry] = manifest.files;

    const data = await storage.read(`${run}/${entry?.path}`);

    expect(createHash('sha256').update(data).digest('hex')).toBe(entry?.sha256);
  });

  it('rejects an absent key with StorageKeyNotFoundError', async () => {
    const storage = new FileStorage(join(samplePackagesDir, 'valid'));

    const error = await storage.read('ingestion/absent').catch((caught: unknown) => caught);

    expect(error).toBeInstanceOf(StorageKeyNotFoundError);
    expect(error).toHaveProperty('key', 'ingestion/absent');
  });

  it('passes on other read errors unchanged', async () => {
    const storage = new FileStorage(samplePackagesDir);

    const error = await storage.read('valid').catch((caught: unknown) => caught);

    expect(error).toBeInstanceOf(Error);
    expect(error).not.toBeInstanceOf(StorageKeyNotFoundError);
    expect(error).toHaveProperty('code', 'EISDIR');
  });

  it.each(['', '/etc/passwd', '..', 'valid/../../secret', 'ingestion/'])(
    'refuses the invalid key %j before touching the disk',
    async (key) => {
      const storage = new FileStorage(join(samplePackagesDir, 'valid'));

      await expect(storage.read(key)).rejects.toThrow(RangeError);
    },
  );
});

describe('checkStorageKey', () => {
  it.each(['_LATEST', 'ingestion/collections_ceap/v1/_LATEST', 'a/./b', 'a..b/c'])('accepts %j', (key) => {
    expect(checkStorageKey(key)).toBe(key);
  });

  it('names the refused key', () => {
    expect(() => checkStorageKey('a/../b')).toThrow('invalid storage key: "a/../b"');
  });
});
