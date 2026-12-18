import { describe, expect, it } from 'vitest';
import { reviewerFactory } from '../support/factories/reviewer.ts';

describe('reviewerFactory', () => {
  it('builds a complete reviewer on a reserved test domain', () => {
    const reviewer = reviewerFactory();
    expect(reviewer.email).toMatch(/@example\.test$/u);
    expect(reviewer.password.length).toBeGreaterThanOrEqual(24);
    expect(reviewer.name).not.toBe('');
  });

  it('lets a test override only what it is about', () => {
    const reviewer = reviewerFactory({ email: 'ana@example.test' });
    expect(reviewer.email).toBe('ana@example.test');
    expect(reviewer.password.length).toBeGreaterThanOrEqual(24);
  });
});
