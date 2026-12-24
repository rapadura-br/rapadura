import { Writable } from 'node:stream';
import { DrizzleQueryError } from 'drizzle-orm/errors';
import { describe, expect, it } from 'vitest';
import { loadConfig } from '../../app/server/config.ts';
import { reviewState } from '../../app/server/db/review-state.ts';
import { parseDecision } from '../../app/server/http/decision-request.ts';
import { newNonce, securityHeaders } from '../../app/server/http/security.ts';
import { createLogger, errorFields } from '../../app/server/log.ts';

const env = {
  RAPADURA_PUBLIC_URL: 'https://rapadura.example/',
  RAPADURA_DATABASE_URL: 'postgres://db/web',
  RAPADURA_AUTH_SECRET: 's'.repeat(32),
};

describe('configuration', () => {
  it('uses safe defaults', () => {
    expect(loadConfig(env)).toMatchObject({
      origin: 'https://rapadura.example',
      secure: true,
      trustedProxy: '',
      loginRateLimit: { max: 5, window: 60 },
      smtp: null,
    });
  });

  it.each([
    ['RAPADURA_AUTH_SECRET', { RAPADURA_AUTH_SECRET: 'short-value' }],
    ['RAPADURA_PUBLIC_URL', { RAPADURA_ENV: 'production', RAPADURA_PUBLIC_URL: 'http://rapadura.example' }],
    ['RAPADURA_SMTP_FROM', { RAPADURA_SMTP_URL: 'smtp://user:hunter2@mail' }],
  ])('refuses a bad %s without printing any value', (name, override) => {
    const load = () => loadConfig({ ...env, ...override });
    expect(load).toThrow(name);
    expect(load).not.toThrow(/short-value|hunter2/);
  });
});

describe('review state (AD-35)', () => {
  it.each([
    [null, 1, 'unverified'],
    [{ decision: 'confirmed', ruleVersion: 1 }, 1, 'confirmed'],
    [{ decision: 'discarded', ruleVersion: 1 }, 1, 'discarded'],
    [{ decision: 'confirmed', ruleVersion: 1 }, 2, 'unverified'],
    [{ decision: 'discarded', ruleVersion: 3 }, 2, 'unverified'],
  ] as const)('%j against version %i is %s', (decision, version, expected) => {
    expect(reviewState(decision, version)).toBe(expected);
  });
});

describe('decision request (E03-REQ-06)', () => {
  const valid = { indicioId: 'a'.repeat(64), ruleVersion: 1, decision: 'confirm', reason: ' confere ' };
  const json = (body: unknown) =>
    new Request('http://x/', {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      body: typeof body === 'string' ? body : JSON.stringify(body),
    });

  it('reads JSON and forms the same way', async () => {
    const expected = { indicioId: valid.indicioId, ruleVersion: 1, decision: 'confirmed', reason: 'confere' };
    expect(await parseDecision(json(valid))).toEqual(expected);
    const form = new URLSearchParams({ ...valid, ruleVersion: '1' });
    expect(await parseDecision(new Request('http://x/', { method: 'POST', body: form }))).toEqual(expected);
  });

  it.each([
    ['blank reason', { ...valid, reason: ' \n ' }],
    ['no reason', { ...valid, reason: undefined }],
    ['long reason', { ...valid, reason: 'x'.repeat(2_001) }],
    ['NUL in the reason', { ...valid, reason: 'a\0b' }],
    ['malformed id', { ...valid, indicioId: 'A'.repeat(64) }],
    ['version zero', { ...valid, ruleVersion: 0 }],
    ['fractional version', { ...valid, ruleVersion: 1.5 }],
    ['unknown decision', { ...valid, decision: 'confirmed' }],
    ['extra field', { ...valid, reviewerId: 'someone' }],
    ['broken JSON', '{'],
  ])('refuses %s', async (_name, body) => {
    expect(await parseDecision(json(body))).toBeNull();
  });
});

describe('response headers (E03-REQ-11)', () => {
  it('allows scripts only from the site and with the nonce of the response', () => {
    const nonce = newNonce();
    expect(newNonce()).not.toBe(nonce);
    const policy = securityHeaders(nonce, { secure: false })['Content-Security-Policy'];
    expect(policy).toContain(`script-src 'self' 'nonce-${nonce}';`);
    expect(policy).toContain("default-src 'none'");
    expect(policy).toContain("frame-ancestors 'none'");
    expect(policy).not.toMatch(/unsafe|https?:|\*/);
  });

  it('asks for HTTPS only when the site has it', () => {
    expect(securityHeaders('n', { secure: true })).toHaveProperty('Strict-Transport-Security');
    expect(securityHeaders('n', { secure: false })).not.toHaveProperty('Strict-Transport-Security');
  });
});

describe('logs (E03-REQ-12)', () => {
  it('writes the shared fields', () => {
    const lines: string[] = [];
    const sink = new Writable({
      write(chunk, _encoding, done) {
        lines.push(String(chunk));
        done();
      },
    });
    createLogger(sink).warn({ event: 'something' });
    expect(JSON.parse(lines.join(''))).toEqual({
      ts: expect.stringMatching(/^\d{4}-\d{2}-\d{2}T.*Z$/),
      level: 'warn',
      service: 'web',
      event: 'something',
    });
  });

  it('never carries the message of an error, where query parameters appear', () => {
    const cause = Object.assign(new Error('duplicate key (secret-value)'), { code: '23505' });
    const error = new DrizzleQueryError('insert into x values ($1)', ['secret-value'], cause);
    expect(error.message).toContain('secret-value');
    expect(JSON.stringify(errorFields(error))).not.toContain('secret-value');
    expect(errorFields(error)).toMatchObject({ code: '23505' });
    expect(errorFields('text')).toEqual({ error: 'string' });
  });
});
