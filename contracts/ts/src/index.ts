// Package protocol for TypeScript (AD-15): resolves the same run as the Python library from
// contracts/testdata/packages (P0-001). Read-only: packages are written through the Python library.
export type {
  File as ManifestFile,
  Input as ManifestInput,
  Manifest,
} from '../../gen/ts/rapadura/package/v1/manifest_pb.ts';
export {
  datasetPrefix,
  LATEST_FILE,
  MANIFEST_FILE,
  Package,
  type PackageFile,
  PackageIntegrityError,
  PackageNotFoundError,
  readLatest,
} from './package.ts';
export { checkStorageKey, FileStorage, type Storage, StorageKeyNotFoundError } from './storage.ts';
