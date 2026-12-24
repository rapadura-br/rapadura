// I/O seam for packages on `file://` and `s3://` (AD-15, B-2), the TypeScript mirror of rapadura_contracts.storage.
// Keys are `/`-separated and relative to the storage root given by `RAPADURA_STORAGE_URI`.
import { randomBytes } from 'node:crypto';
import { link, mkdir, open, readFile, rename, unlink } from 'node:fs/promises';
import { basename, dirname, join } from 'node:path';
import { GetObjectCommand, NoSuchKey, PutObjectCommand, S3Client, S3ServiceException } from '@aws-sdk/client-s3';

/** Byte store addressed by relative keys. */
export interface Storage {
  /** Return the bytes at `key`; reject with `StorageKeyNotFoundError` when absent. */
  read(key: string): Promise<Uint8Array>;
}

/** Storage a producer may write to. */
export interface WritableStorage extends Storage {
  /** Write `data` at `key`, replacing any earlier value. */
  write(key: string, data: Uint8Array): Promise<void>;
  /** Create `key` only when it does not exist. Resolve to false when it already existed. */
  putIfAbsent(key: string, data: Uint8Array): Promise<boolean>;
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

function hasCode(error: unknown, code: string): boolean {
  return error instanceof Error && 'code' in error && error.code === code;
}

/** Local directory root (dev and tests). */
export class FileStorage implements WritableStorage {
  readonly root: string;

  constructor(root: string) {
    this.root = root;
  }

  async read(key: string): Promise<Uint8Array> {
    const path = join(this.root, checkStorageKey(key));
    try {
      return new Uint8Array(await readFile(path));
    } catch (error) {
      if (hasCode(error, 'ENOENT')) {
        throw new StorageKeyNotFoundError(key, { cause: error });
      }
      throw error;
    }
  }
  async write(key: string, data: Uint8Array): Promise<void> {
    const path = join(this.root, checkStorageKey(key));
    await rename(await writeTemporary(path, data), path);
  }

  async putIfAbsent(key: string, data: Uint8Array): Promise<boolean> {
    const path = join(this.root, checkStorageKey(key));
    const temporary = await writeTemporary(path, data);
    try {
      // A hard link fails when the target exists, and never leaves a half-written file at the key.
      await link(temporary, path);
      return true;
    } catch (error) {
      if (hasCode(error, 'EEXIST')) return false;
      throw error;
    } finally {
      await unlink(temporary);
    }
  }
}

async function writeTemporary(path: string, data: Uint8Array): Promise<string> {
  await mkdir(dirname(path), { recursive: true });
  const temporary = join(dirname(path), `.${basename(path)}.${randomBytes(6).toString('hex')}.tmp`);
  const file = await open(temporary, 'wx', 0o644);
  try {
    await file.writeFile(data);
  } finally {
    await file.close();
  }
  return temporary;
}

/** S3-compatible bucket root, with an optional key prefix (prod and the local emulator). */
export class S3Storage implements WritableStorage {
  readonly client: S3Client;
  readonly bucket: string;
  readonly prefix: string;

  constructor(client: S3Client, bucket: string, prefix = '') {
    this.client = client;
    this.bucket = bucket;
    this.prefix = prefix.replace(/^\/+|\/+$/g, '');
  }

  private location(key: string): { Bucket: string; Key: string } {
    checkStorageKey(key);
    return { Bucket: this.bucket, Key: this.prefix === '' ? key : `${this.prefix}/${key}` };
  }

  async read(key: string): Promise<Uint8Array> {
    try {
      const { Body } = await this.client.send(new GetObjectCommand(this.location(key)));
      if (Body === undefined) throw new Error('the storage answered without a body');
      return await Body.transformToByteArray();
    } catch (error) {
      if (error instanceof NoSuchKey) throw new StorageKeyNotFoundError(key, { cause: error });
      throw error;
    }
  }

  async write(key: string, data: Uint8Array): Promise<void> {
    await this.client.send(new PutObjectCommand({ ...this.location(key), Body: data }));
  }

  async putIfAbsent(key: string, data: Uint8Array): Promise<boolean> {
    try {
      await this.client.send(new PutObjectCommand({ ...this.location(key), Body: data, IfNoneMatch: '*' }));
      return true;
    } catch (error) {
      if (error instanceof S3ServiceException && error.name === 'PreconditionFailed') return false;
      throw error;
    }
  }
}

/**
 * Storage for `RAPADURA_STORAGE_URI`: `file://<path>` or `s3://<bucket>[/<prefix>]`. S3 credentials and endpoint come
 * only from the standard AWS_* variables (INV-7).
 */
export function storageFromUri(uri: string): WritableStorage {
  // Not `new URL`: it would turn the relative `file://./.data` of .env.example into `/.data`.
  const [, scheme, rest] = /^(file|s3):\/\/(.+)$/.exec(uri) ?? [];
  if (scheme === 'file' && rest !== undefined) {
    return new FileStorage(decodeURIComponent(rest.replace(/^localhost(?=\/)/, '')));
  }
  if (scheme === 's3' && rest !== undefined && !rest.startsWith('/')) {
    const [bucket = '', ...prefix] = rest.split('/');
    // The Python services read AWS_DEFAULT_REGION; this SDK alone would read only AWS_REGION.
    const region = process.env.AWS_REGION ?? process.env.AWS_DEFAULT_REGION ?? 'us-east-1';
    return new S3Storage(new S3Client({ forcePathStyle: true, region }), bucket, prefix.join('/'));
  }
  // The value is left out: a misplaced credential could be in it.
  throw new RangeError('unsupported storage URI: expected file://<path> or s3://<bucket>[/<prefix>]');
}
