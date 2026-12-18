import { existsSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { samplePackagesDir } from '../support/testdata.ts';

describe('shared sample packages', () => {
  it('resolves the directory the Python library reads too', () => {
    expect(samplePackagesDir.endsWith('contracts/testdata/packages/')).toBe(true);
    expect(existsSync(samplePackagesDir)).toBe(true);
  });
});
