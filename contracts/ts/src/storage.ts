// Read-only I/O seam for packages (AD-15, B-2). Keys are `/`-separated and relative to the storage root. The
// web service only reads packages; an S3 implementation arrives with the first production reader (E03).
import { readFile } from 'node:fs/promises';
import { join } from 'node:path';

/** Byte store addressed by relative keys. */
export interface Storage {
  /** Return the bytes at `key`; reject with `StorageKeyNotFoundError` when absent. */
  read(key: string): Promise<Uint8Array>;
}

/** No value is stored at the key. */
export class StorageKeyNotFoundError extends Error {
  override name = 'StorageKeyNotFoundError';
  readonly key: string;

  constructor(key: string, options?: ErrorOptions) {
    super(`no value at storage key ${JSON.stringify(key)}`, options);
    this.key = key;
  }
}

/** Same rule as the Python `_check_key`: relative, no `..` segment, no trailing `/`. */
export function checkStorageKey(key: string): string {
  if (key === '' || key.startsWith('/') || key.endsWith('/') || key.split('/').includes('..')) {
    throw new RangeError(`invalid storage key: ${JSON.stringify(key)}`);
  }
  return key;
}

function isNotFound(error: unknown): boolean {
  return error instanceof Error && 'code' in error && error.code === 'ENOENT';
}

/** Local directory root (dev and tests). */
export class FileStorage implements Storage {
  readonly root: string;

  constructor(root: string) {
    this.root = root;
  }

  async read(key: string): Promise<Uint8Array> {
    const path = join(this.root, checkStorageKey(key));
    try {
      return new Uint8Array(await readFile(path));
    } catch (error) {
      if (isNotFound(error)) {
        throw new StorageKeyNotFoundError(key, { cause: error });
      }
      throw error;
    }
  }
}
