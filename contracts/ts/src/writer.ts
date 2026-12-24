// Package protocol writer (AD-15, AD-30), the TypeScript mirror of `PackageWriter` in rapadura_contracts.package. A run
// writes every Parquet file, then `_manifest.json`, then `_LATEST`; only `commit` writes the last two.
import { randomBytes } from 'node:crypto';
import { create, toJsonString } from '@bufbuild/protobuf';
import { FileSchema, type Manifest, ManifestSchema } from '../../gen/ts/rapadura/package/v1/manifest_pb.ts';
import { datasetPrefix, LATEST_FILE, MANIFEST_FILE, type PackageFile, sha256Hex } from './package.ts';
import type { WritableStorage } from './storage.ts';

/** The run id already names stored files; a producer never replaces them (REQ-15). */
export class RunExistsError extends Error {
  override name = 'RunExistsError';
}

/** UTC ISO 8601 with `Z`, second precision: `2026-12-18T03:00:00Z`. */
export const utcTimestamp = (moment: Date): string => `${moment.toISOString().slice(0, 19)}Z`;

/** UTC start time plus 4 random hex characters, e.g. `20261218T030000Z-a1b2`. */
export const newRunId = (startedAt: Date, suffix = randomBytes(2).toString('hex')): string =>
  `${utcTimestamp(startedAt).replace(/[-:]/g, '')}-${suffix}`;

/** Parquet file of a row message: snake_case plural, e.g. `SourceFile` -> `source_files.parquet`. */
export function fileNameFor(message: string): string {
  const short = message.slice(message.lastIndexOf('.') + 1);
  return `${short.replace(/(?<!^)(?=[A-Z])/g, '_').toLowerCase()}s.parquet`;
}

/** Writes one run without inputs: `writeFile` for each row message, then `commit`. */
export class PackageWriter {
  readonly prefix: string;
  readonly runId: string;
  private readonly storage: WritableStorage;
  private readonly run: { producer: string; producerVersion: string; dataset: string; schemaVersion: number };
  private readonly startedAt: Date;
  private readonly files: PackageFile[] = [];

  constructor(
    storage: WritableStorage,
    run: { producer: string; producerVersion: string; dataset: string; runId: string; startedAt: Date },
  ) {
    const { runId, startedAt, ...identity } = run;
    this.storage = storage;
    this.run = { ...identity, schemaVersion: 1 };
    this.runId = runId;
    this.startedAt = startedAt;
    this.prefix = datasetPrefix(run.producer, run.dataset, this.run.schemaVersion);
  }

  /** Store the Parquet bytes of a row message. The caller guarantees that the schema is the one of the message. */
  async writeFile(message: string, data: Uint8Array, rowCount: number): Promise<void> {
    const path = fileNameFor(message);
    await this.create(path, data);
    this.files.push({
      path,
      message,
      rowCount: BigInt(rowCount),
      sizeBytes: BigInt(data.length),
      sha256: sha256Hex(data),
    });
  }

  private async create(name: string, data: Uint8Array): Promise<void> {
    if (!(await this.storage.putIfAbsent(`${this.prefix}/${this.runId}/${name}`, data))) {
      throw new RunExistsError(`run ${this.runId} already has ${name}`);
    }
  }

  /** Write `_manifest.json`, then `_LATEST`. Nothing is visible to readers before this call. */
  async commit(finishedAt: Date): Promise<void> {
    if (this.files.length === 0) throw new Error('a run needs at least one Parquet file');
    const manifest: Manifest = create(ManifestSchema, {
      ...this.run,
      runId: this.runId,
      startedAt: utcTimestamp(this.startedAt),
      finishedAt: utcTimestamp(finishedAt),
      files: this.files.map((file) => create(FileSchema, file)),
    });
    const encode = (text: string) => new TextEncoder().encode(text);
    await this.create(MANIFEST_FILE, encode(`${toJsonString(ManifestSchema, manifest, { prettySpaces: 2 })}\n`));
    await this.storage.write(`${this.prefix}/${LATEST_FILE}`, encode(this.runId));
  }
}
