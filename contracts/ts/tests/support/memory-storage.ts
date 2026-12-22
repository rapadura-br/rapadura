import { readdir, readFile } from 'node:fs/promises';
import { join, relative, sep } from 'node:path';
import { checkStorageKey, type Storage, StorageKeyNotFoundError } from '../../src/storage.ts';
import { samplePackagesDir } from './testdata.ts';

/** In-memory `Storage`, loaded from one sample case, so refusal tests change a copy and never the samples. */
export class MemoryStorage implements Storage {
  readonly values = new Map<string, Uint8Array>();
  /** Keys whose read rejects with the given error, as a storage outage would. */
  readonly failures = new Map<string, Error>();

  static async fromSample(name: string): Promise<MemoryStorage> {
    const storage = new MemoryStorage();
    const root = join(samplePackagesDir, name);
    for (const entry of await readdir(root, { recursive: true, withFileTypes: true })) {
      if (entry.isFile()) {
        const path = join(entry.parentPath, entry.name);
        storage.write(relative(root, path).split(sep).join('/'), new Uint8Array(await readFile(path)));
      }
    }
    return storage;
  }

  write(key: string, data: Uint8Array | string): void {
    this.values.set(checkStorageKey(key), typeof data === 'string' ? new TextEncoder().encode(data) : data);
  }

  delete(key: string): void {
    this.values.delete(checkStorageKey(key));
  }

  async read(key: string): Promise<Uint8Array> {
    const failure = this.failures.get(checkStorageKey(key));
    if (failure !== undefined) {
      throw failure;
    }
    const data = this.values.get(key);
    if (data === undefined) {
      throw new StorageKeyNotFoundError(key);
    }
    return data;
  }
}
