import { createHmac } from 'node:crypto';

const BASE32 = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ234567';

export function base32Decode(secret: string): Buffer {
  const clean = secret.replace(/=+$/u, '').replace(/\s/gu, '').toUpperCase();
  let bits = '';
  for (const char of clean) {
    const value = BASE32.indexOf(char);
    if (value < 0) throw new Error(`invalid base32 character: ${char}`);
    bits += value.toString(2).padStart(5, '0');
  }
  const bytes: number[] = [];
  for (let i = 0; i + 8 <= bits.length; i += 8) bytes.push(Number.parseInt(bits.slice(i, i + 8), 2));
  return Buffer.from(bytes);
}

/**
 * RFC 6238 TOTP (HMAC-SHA1), used only for the test reviewer (B-3): `--json` and the tests read the secret and
 * compute the current code, so login never needs a human or a sleep.
 */
export function totp(key: Buffer, { at = Date.now(), stepSeconds = 30, digits = 6 } = {}): string {
  const counter = BigInt(Math.floor(at / 1000 / stepSeconds));
  const message = Buffer.alloc(8);
  message.writeBigUInt64BE(counter);
  const hmac = createHmac('sha1', key).update(message).digest();
  const offset = (hmac.at(-1) ?? 0) & 0x0f;
  const binary = hmac.readUInt32BE(offset) & 0x7fffffff;
  return (binary % 10 ** digits).toString().padStart(digits, '0');
}

export const totpFromBase32 = (secret: string, options?: Parameters<typeof totp>[1]): string =>
  totp(base32Decode(secret), options);
