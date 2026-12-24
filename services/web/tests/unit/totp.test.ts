import { describe, expect, it } from 'vitest';
import { base32Decode, totp, totpFromBase32 } from '../../app/server/auth/totp.ts';

// RFC 6238 Appendix B, SHA-1 seed "12345678901234567890".
const RFC_KEY = Buffer.from('12345678901234567890', 'ascii');

describe('TOTP helper (B-3)', () => {
  it.each([
    [59, '94287082'],
    [1111111109, '07081804'],
    [1111111111, '14050471'],
    [1234567890, '89005924'],
    [2000000000, '69279037'],
    [20000000000, '65353130'],
  ])('matches the RFC 6238 vector at T=%i', (seconds, expected) => {
    expect(totp(RFC_KEY, { at: seconds * 1000, digits: 8 })).toBe(expected);
  });

  it('decodes base32 secrets the way authenticator apps do', () => {
    expect(base32Decode('GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ').toString('ascii')).toBe('12345678901234567890');
    expect(totpFromBase32('GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ', { at: 59_000 })).toBe('287082');
  });

  it('rejects characters outside the base32 alphabet', () => {
    expect(() => base32Decode('NOT-BASE32!')).toThrow(/invalid base32/u);
  });
});
