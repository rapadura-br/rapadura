// Package protocol reader (AD-15, AD-30), the TypeScript mirror of `read_latest` in rapadura_contracts.package.
// Layout under the storage root: `<producer>/<dataset>/v<major>/<run_id>/{<rows>.parquet, _manifest.json}` and
// `<producer>/<dataset>/v<major>/_LATEST`. The writer is in writer.ts.
import { createHash } from 'node:crypto';
import { fromJsonString } from '@bufbuild/protobuf';
import { type Manifest, ManifestSchema } from '../../gen/ts/rapadura/package/v1/manifest_pb.ts';
import { type Storage, StorageKeyNotFoundError } from './storage.ts';

export const MANIFEST_FILE = '_manifest.json';
export const LATEST_FILE = '_LATEST';

const NAME = /^[a-z][a-z0-9_]*$/;

/** What Python `str.strip()` removes from an ASCII string: tab to carriage return, 0x1c to 0x1f and space. */
function isPythonAsciiSpace(byte: number): boolean {
  return (byte >= 0x09 && byte <= 0x0d) || (byte >= 0x1c && byte <= 0x20);
}

/** Python `bytes.decode('ascii').strip()`; JS `trim()` would keep 0x1c to 0x1f. */
function stripAscii(data: Uint8Array): string {
  let start = 0;
  let end = data.length;
  while (start < end && isPythonAsciiSpace(data[start] ?? 0)) start += 1;
  while (end > start && isPythonAsciiSpace(data[end - 1] ?? 0)) end -= 1;
  return new TextDecoder().decode(data.subarray(start, end));
}

/** The dataset has no `_LATEST` yet. */
export class PackageNotFoundError extends Error {
  override name = 'PackageNotFoundError';
}

/** The run in `_LATEST` has no valid manifest, or a listed file is absent or has another SHA-256 (REQ-13). */
export class PackageIntegrityError extends Error {
  override name = 'PackageIntegrityError';
}

/** One `File` entry of a manifest. */
export interface PackageFile {
  readonly path: string;
  readonly message: string;
  readonly rowCount: bigint;
  readonly sizeBytes: bigint;
  readonly sha256: string;
}

export function datasetPrefix(producer: string, dataset: string, schemaVersion = 1): string {
  for (const name of [producer, dataset]) {
    if (!NAME.test(name)) {
      throw new RangeError(`invalid producer or dataset name: ${JSON.stringify(name)}`);
    }
  }
  return `${producer}/${dataset}/v${schemaVersion}`;
}

/** Parquet file of a row message: snake_case plural, e.g. `SourceFile` -> `source_files.parquet`. */
export function fileNameFor(message: string): string {
  const short = message.slice(message.lastIndexOf('.') + 1);
  return `${short.replace(/(?<!^)(?=[A-Z])/g, '_').toLowerCase()}s.parquet`;
}

export function sha256Hex(data: Uint8Array): string {
  return createHash('sha256').update(data).digest('hex');
}

/**
 * Python `repr` of a manifest value, so both libraries refuse with the same message. Exact for plain values;
 * Python switches quotes and escapes when the value holds a quote, a backslash or a control character.
 */
function repr(value: string | number): string {
  return typeof value === 'string' ? `'${value}'` : String(value);
}

/** A committed run, resolved through `_LATEST`. */
export class Package {
  readonly storage: Storage;
  readonly prefix: string;
  readonly runId: string;
  readonly manifest: Manifest;
  /** SHA-256 of `_manifest.json` as stored, never of a re-serialization (AD-30). */
  readonly manifestSha256: string;
  readonly files: readonly PackageFile[];

  constructor(storage: Storage, prefix: string, manifest: Manifest, manifestSha256: string) {
    this.storage = storage;
    this.prefix = prefix;
    this.runId = manifest.runId;
    this.manifest = manifest;
    this.manifestSha256 = manifestSha256;
    this.files = manifest.files.map(({ path, message, rowCount, sizeBytes, sha256 }) => ({
      path,
      message,
      rowCount,
      sizeBytes,
      sha256,
    }));
  }

  /** Bytes of the Parquet file of a row message listed in the manifest, checked against its hash. */
  async read(message: string): Promise<Uint8Array> {
    const entry = this.files.find((file) => file.message === message);
    if (entry === undefined) {
      throw new RangeError(`${message} is not in run ${this.runId}`);
    }
    return this.verifiedBytes(entry);
  }

  /**
   * Reject with `PackageIntegrityError` unless the manifest lists each required message once, under its own file name,
   * and every listed file matches its hash and size. Rows and columns need a Parquet reader: the consumer checks them
   * with `schemaFits` and `rowCount`.
   */
  async verify(requiredMessages: readonly string[] = []): Promise<void> {
    const messages = new Set(this.files.map(({ message }) => message));
    const missing = requiredMessages.filter((message) => !messages.has(message));
    if (missing.length > 0) {
      throw new PackageIntegrityError(`run ${this.runId} lacks required messages: ${missing.sort().join(', ')}`);
    }
    if (messages.size !== this.files.length || new Set(this.files.map(({ path }) => path)).size !== this.files.length) {
      throw new PackageIntegrityError(`run ${this.runId} repeats a file path or message`);
    }
    for (const entry of this.files) {
      if (entry.path !== fileNameFor(entry.message)) {
        throw new PackageIntegrityError(`invalid file path for ${entry.message} in run ${this.runId}`);
      }
      const data = await this.verifiedBytes(entry);
      if (BigInt(data.length) !== entry.sizeBytes) {
        throw new PackageIntegrityError(`size of ${entry.path} in run ${this.runId} differs from the manifest`);
      }
    }
  }

  private async verifiedBytes(entry: PackageFile): Promise<Uint8Array> {
    let data: Uint8Array;
    try {
      data = await this.storage.read(`${this.prefix}/${this.runId}/${entry.path}`);
    } catch (error) {
      if (error instanceof StorageKeyNotFoundError) {
        throw new PackageIntegrityError(`${entry.path} of run ${this.runId} is missing`, { cause: error });
      }
      throw error;
    }
    if (sha256Hex(data) !== entry.sha256) {
      throw new PackageIntegrityError(`SHA-256 of ${entry.path} in run ${this.runId} differs from the manifest`);
    }
    return data;
  }
}

async function readRunId(storage: Storage, prefix: string): Promise<string> {
  let data: Uint8Array;
  try {
    data = await storage.read(`${prefix}/${LATEST_FILE}`);
  } catch (error) {
    if (error instanceof StorageKeyNotFoundError) {
      throw new PackageNotFoundError(`${prefix} has no ${LATEST_FILE}`, { cause: error });
    }
    throw error;
  }
  // Python decodes `_LATEST` as ASCII; a byte above 0x7f is refused here as damage.
  if (data.some((byte) => byte > 0x7f)) {
    throw new PackageIntegrityError(`${prefix}/${LATEST_FILE} is not ASCII`);
  }
  return stripAscii(data);
}

function parseManifest(data: Uint8Array, runId: string): Manifest {
  try {
    // fatal: invalid UTF-8 is refused, as Python's UnicodeDecodeError; ignoreBOM keeps a BOM, which JSON refuses.
    const text = new TextDecoder('utf-8', { fatal: true, ignoreBOM: true }).decode(data);
    return fromJsonString(ManifestSchema, text);
  } catch (error) {
    throw new PackageIntegrityError(`${MANIFEST_FILE} of run ${runId} is not a valid manifest`, { cause: error });
  }
}

/**
 * Resolve the run in `_LATEST` and check every file it lists (AD-15, REQ-11 to REQ-13).
 *
 * Other run folders, with or without a manifest, are never looked at. A damaged run rejects with
 * `PackageIntegrityError`; there is no fallback to an older run, which would hide lost data.
 */
export async function readLatest(
  storage: Storage,
  producer: string,
  dataset: string,
  { schemaVersion = 1, requiredMessages = [] }: { schemaVersion?: number; requiredMessages?: readonly string[] } = {},
): Promise<Package> {
  const prefix = datasetPrefix(producer, dataset, schemaVersion);
  const runId = await readRunId(storage, prefix);
  let data: Uint8Array;
  try {
    data = await storage.read(`${prefix}/${runId}/${MANIFEST_FILE}`);
  } catch (error) {
    if (error instanceof StorageKeyNotFoundError) {
      throw new PackageIntegrityError(`${LATEST_FILE} names run ${runId}, which has no ${MANIFEST_FILE}`, {
        cause: error,
      });
    }
    throw error;
  }
  const manifest = parseManifest(data, runId);
  if (manifest.runId !== runId) {
    throw new PackageIntegrityError(`${MANIFEST_FILE} of run ${runId} names another run: ${repr(manifest.runId)}`);
  }
  const identity: [string, string | number, string | number][] = [
    ['producer', manifest.producer, producer],
    ['dataset', manifest.dataset, dataset],
    ['schemaVersion', manifest.schemaVersion, schemaVersion],
  ];
  for (const [name, found, asked] of identity) {
    if (found !== asked) {
      throw new PackageIntegrityError(
        `${MANIFEST_FILE} of run ${runId} has ${name} ${repr(found)}, expected ${repr(asked)}`,
      );
    }
  }
  if (manifest.files.length === 0) {
    throw new PackageIntegrityError(`${MANIFEST_FILE} of run ${runId} lists no files`);
  }
  const resolved = new Package(storage, prefix, manifest, sha256Hex(data));
  await resolved.verify(requiredMessages);
  return resolved;
}
