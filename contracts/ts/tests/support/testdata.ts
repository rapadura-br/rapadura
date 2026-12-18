import { fileURLToPath } from 'node:url';

/** contracts/testdata/packages: sample packages shared with the Python library (R-003, P0-001). */
export const samplePackagesDir = fileURLToPath(new URL('../../../testdata/packages/', import.meta.url));
