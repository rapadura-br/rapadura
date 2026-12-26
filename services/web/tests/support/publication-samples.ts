// Publications written by the Python library (contracts/python/rapadura_testing/sample_publications.py).
import { cp, readFile, writeFile } from 'node:fs/promises';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

const samplesDir = fileURLToPath(new URL('../../../../contracts/testdata/publications/', import.meta.url));
export const PUBLICATION = 'intelligence/publication/v1';

/** Add a sample run to the storage root and point `_LATEST` to it. Returns its run id. */
export async function publishSample(root: string, name: string): Promise<string> {
  await cp(join(samplesDir, name), root, { recursive: true });
  return (await readFile(join(root, PUBLICATION, '_LATEST'), 'utf8')).trim();
}

export const pointTo = (root: string, runId: string): Promise<void> =>
  writeFile(join(root, PUBLICATION, '_LATEST'), runId);
