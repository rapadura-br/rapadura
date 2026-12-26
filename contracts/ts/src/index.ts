// Package protocol for TypeScript (AD-15): resolves the same run as the Python library from
// contracts/testdata/packages (P0-001), and writes runs in the same order.
export type {
  File as ManifestFile,
  Input as ManifestInput,
  Manifest,
} from '../../gen/ts/rapadura/package/v1/manifest_pb.ts';
export {
  datasetPrefix,
  fileNameFor,
  LATEST_FILE,
  MANIFEST_FILE,
  Package,
  type PackageFile,
  PackageIntegrityError,
  PackageNotFoundError,
  readLatest,
} from './package.ts';
export { messageDescriptor, type ParquetElement, schemaFits } from './schema.ts';
export {
  checkStorageKey,
  FileStorage,
  S3Storage,
  type Storage,
  StorageKeyNotFoundError,
  storageFromUri,
  type WritableStorage,
} from './storage.ts';
export { newRunId, PackageWriter, RunExistsError, utcTimestamp } from './writer.ts';
