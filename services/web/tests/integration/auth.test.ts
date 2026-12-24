import { describe, expect, it, vi } from 'vitest';
import { resetReviewer } from '../../app/server/auth/enrollment.ts';
import { findReviewer } from '../../app/server/auth/reviewer.ts';
import { totpFromBase32 } from '../../app/server/auth/totp.ts';
import { query } from '../support/database.ts';
import { reviewerFactory } from '../support/factories/reviewer.ts';
import { cookiesOf, freshIp, setupHarness } from '../support/services.ts';
import { resetToken } from '../support/smtp.ts';

const harness = setupHarness('auth', { RAPADURA_LOGIN_RATE_LIMIT_MAX: '3' });

const reviewerOf = (cookie: string) =>
  findReviewer(harness.services.auth, harness.services.db, new Headers({ cookie }));

const sessionsOf = async (email: string) =>
  query<{ token: string; expires_at: Date; created_at: Date }>(
    harness.database.ownerUrl,
    'select s.* from session s join "user" u on u.id = s.user_id where u.email = $1',
    [email],
  );

describe('paths of the login library (E03-REQ-01)', () => {
  it.each([
    ['POST', '/sign-up/email'],
    ['POST', '/two-factor/enable'],
    ['POST', '/two-factor/disable'],
    ['POST', '/two-factor/generate-backup-codes'],
    ['POST', '/change-email'],
    ['POST', '/change-password'],
    ['POST', '/update-user'],
    ['GET', '/list-sessions'],
    ['GET', '/reset-password/token'],
    ['GET', '/sign-in/email'],
    ['POST', '/sign-in/email/'],
    ['POST', '//sign-up/email'],
    ['GET', '/constructor'],
  ])('answers 404 to %s %s', async (method, path) => {
    const response = await harness.send(path, { method, ...(method === 'POST' && { body: reviewerFactory() }) });
    expect(response.status).toBe(404);
  });

  it('creates no account through HTTP', async () => {
    const reviewer = reviewerFactory();
    await harness.send('/sign-up/email', { body: reviewer });
    const accounts = await query(harness.database.ownerUrl, 'select id from "user" where email = $1', [reviewer.email]);
    expect(accounts).toEqual([]);
  });
});

describe('login (E03-REQ-02)', () => {
  it('gives access only after the password and the TOTP code', async () => {
    const { email, password, totpSecret } = await harness.reviewer();
    const ip = freshIp();
    const first = await harness.send('/sign-in/email', { body: { email, password }, ip });
    expect(await first.json()).toMatchObject({ twoFactorRedirect: true });
    const pending = cookiesOf(first);
    expect(await reviewerOf(pending)).toBeNull();
    expect(await sessionsOf(email)).toEqual([]);

    const second = await harness.send('/two-factor/verify-totp', {
      body: { code: totpFromBase32(totpSecret) },
      cookie: pending,
      ip,
    });
    expect(second.status).toBe(200);
    expect(await reviewerOf(cookiesOf(second))).toMatchObject({ id: expect.any(String), name: expect.any(String) });
  });

  it('refuses a wrong password and a wrong code', async () => {
    const { email, password, totpSecret } = await harness.reviewer();
    const ip = freshIp();
    const wrongPassword = await harness.send('/sign-in/email', { body: { email, password: `${password}x` }, ip });
    expect(wrongPassword.status).toBe(401);
    const first = await harness.send('/sign-in/email', { body: { email, password }, ip });
    const wrong = totpFromBase32(totpSecret) === '000000' ? '111111' : '000000';
    const second = await harness.send('/two-factor/verify-totp', {
      body: { code: wrong },
      cookie: cookiesOf(first),
      ip,
    });
    expect(second.status).toBe(401);
    expect(await sessionsOf(email)).toEqual([]);
  });

  it('refuses an account with a pending enrollment even with the right password', async () => {
    const { name, email, password } = reviewerFactory();
    await harness.enrollment.api.signUpEmail({ body: { name, email, password } });
    await query(harness.database.ownerUrl, 'delete from session');
    const response = await harness.send('/sign-in/email', { body: { email, password } });
    expect(response.status).toBe(401);
    expect(await sessionsOf(email)).toEqual([]);
  });

  it('refuses a session whose second factor was turned off', async () => {
    const credentials = await harness.reviewer();
    const cookie = await harness.signIn(credentials);
    await query(harness.database.ownerUrl, 'update "user" set two_factor_enabled = false where email = $1', [
      credentials.email,
    ]);
    expect(await reviewerOf(cookie)).toBeNull();
  });

  it('accepts each TOTP code once', async () => {
    const { email, password, totpSecret } = await harness.reviewer();
    const code = totpFromBase32(totpSecret);
    const attempt = async () => {
      const ip = freshIp();
      const first = await harness.send('/sign-in/email', { body: { email, password }, ip });
      return harness.send('/two-factor/verify-totp', { body: { code }, cookie: cookiesOf(first), ip });
    };
    expect((await attempt()).status).toBe(200);
    expect((await attempt()).status).toBe(401);
    expect(await sessionsOf(email)).toHaveLength(1);
  });

  it('refuses to trust a device or to change the session length', async () => {
    const { email, password, totpSecret } = await harness.reviewer();
    const ip = freshIp();
    const remember = await harness.send('/sign-in/email', { body: { email, password, rememberMe: false }, ip });
    expect(remember.status).toBe(400);
    const first = await harness.send('/sign-in/email', { body: { email, password }, ip });
    const trust = await harness.send('/two-factor/verify-totp', {
      body: { code: totpFromBase32(totpSecret), trustDevice: true },
      cookie: cookiesOf(first),
      ip,
    });
    expect(trust.status).toBe(400);
    expect(trust.headers.getSetCookie()).toEqual([]);
  });

  it('keeps a session for 12 hours, without renewal, and refuses it when expired', async () => {
    const credentials = await harness.reviewer();
    const cookie = await harness.signIn(credentials);
    const [before] = await sessionsOf(credentials.email);
    expect((before?.expires_at.getTime() ?? 0) - (before?.created_at.getTime() ?? 0)).toBeCloseTo(12 * 3_600_000, -4);
    await query(
      harness.database.ownerUrl,
      `update session set updated_at = now() - interval '11 hours' where token = $1`,
      [before?.token],
    );
    expect(await reviewerOf(cookie)).not.toBeNull();
    const [after] = await sessionsOf(credentials.email);
    expect(after?.expires_at).toEqual(before?.expires_at);

    await query(
      harness.database.ownerUrl,
      `update session set expires_at = now() - interval '1 second' where token = $1`,
      [before?.token],
    );
    expect(await reviewerOf(cookie)).toBeNull();
  });

  it('ends the session at sign-out', async () => {
    const credentials = await harness.reviewer();
    const cookie = await harness.signIn(credentials);
    expect((await harness.send('/sign-out', { body: {}, cookie })).status).toBe(200);
    expect(await reviewerOf(cookie)).toBeNull();
  });

  it('refuses a request from another origin', async () => {
    const { email, password } = await harness.reviewer();
    for (const origin of ['https://attacker.example', null]) {
      const response = await harness.send('/sign-in/email', { body: { email, password }, origin });
      expect(response.status).toBe(403);
    }
  });

  it('refuses a body that is not JSON', async () => {
    const response = await harness.services.gateway.handle(
      new Request('http://rapadura.test/api/auth/sign-in/email', { method: 'POST', body: '{' }),
    );
    expect(response.status).toBe(400);
  });
});

describe('login limit (E03-REQ-03)', () => {
  it('limits one address and not another, and opens again after the window', async () => {
    const body = { email: 'nobody@example.test', password: 'wrong-password' };
    const [limited, other] = [freshIp(), freshIp()];
    const statuses = [];
    for (let attempt = 0; attempt < 4; attempt += 1) {
      statuses.push((await harness.send('/sign-in/email', { body, ip: limited })).status);
    }
    expect(statuses).toEqual([401, 401, 401, 429]);
    expect((await harness.send('/sign-in/email', { body, ip: other })).status).toBe(401);

    // The counts live in Postgres, so they survive a restart and the test can move time.
    await query(
      harness.database.ownerUrl,
      'update rate_limit set last_request = last_request - 61000 where key like $1',
      [`%${limited}%`],
    );
    expect((await harness.send('/sign-in/email', { body, ip: limited })).status).toBe(401);
  });

  it('limits guesses of the second factor', async () => {
    const { email, password } = await harness.reviewer();
    const ip = freshIp();
    const cookie = cookiesOf(await harness.send('/sign-in/email', { body: { email, password }, ip }));
    const statuses = [];
    for (let attempt = 0; attempt < 4; attempt += 1) {
      const guess = await harness.send('/two-factor/verify-backup-code', { body: { code: 'AAAAA-AAAAA' }, cookie, ip });
      statuses.push(guess.status);
    }
    expect(statuses).toEqual([401, 401, 401, 429]);
  });
});

describe('access recovery (AD-37)', () => {
  it('accepts each backup code once', async () => {
    const { email, password, backupCodes } = await harness.reviewer();
    const attempt = async () => {
      const ip = freshIp();
      const first = await harness.send('/sign-in/email', { body: { email, password }, ip });
      return harness.send('/two-factor/verify-backup-code', {
        body: { code: backupCodes[0] },
        cookie: cookiesOf(first),
        ip,
      });
    };
    expect((await attempt()).status).toBe(200);
    expect((await attempt()).status).toBe(401);
  });

  it('changes the password by an emailed link without skipping the second factor', async () => {
    const credentials = await harness.reviewer();
    const { email, password } = credentials;
    const cookie = await harness.signIn(credentials);
    const asked = await harness.send('/request-password-reset', { body: { email } });
    const unknown = await harness.send('/request-password-reset', { body: { email: 'nobody@example.test' } });
    expect([asked.status, await asked.json()]).toEqual([unknown.status, await unknown.json()]);

    const token = resetToken(await harness.mailbox.next());
    const newPassword = `${password}-new`;
    const reset = await harness.send('/reset-password', { body: { token, newPassword } });
    expect(reset.status).toBe(200);
    expect(reset.headers.getSetCookie()).toEqual([]);
    expect(await reviewerOf(cookie)).toBeNull();

    const again = await harness.send('/reset-password', { body: { token, newPassword: `${password}-other` } });
    expect(again.status).toBe(400);
    expect((await harness.send('/sign-in/email', { body: { email, password } })).status).toBe(401);
    const signIn = await harness.send('/sign-in/email', { body: { email, password: newPassword } });
    expect(await signIn.json()).toMatchObject({ twoFactorRedirect: true });
    expect(await sessionsOf(email)).toEqual([]);
  });

  it('cancels other links and half-finished logins when the password changes', async () => {
    const { email, password, totpSecret } = await harness.reviewer();
    const ip = freshIp();
    const pending = cookiesOf(await harness.send('/sign-in/email', { body: { email, password }, ip }));
    await harness.send('/request-password-reset', { body: { email } });
    const first = resetToken(await harness.mailbox.next());
    await harness.send('/request-password-reset', { body: { email } });
    const second = resetToken(await harness.mailbox.next());
    const reset = await harness.send('/reset-password', { body: { token: second, newPassword: `${password}-new` } });
    expect(reset.status).toBe(200);

    const old = await harness.send('/reset-password', { body: { token: first, newPassword: `${password}-old` } });
    expect(old.status).toBe(400);
    const code = totpFromBase32(totpSecret);
    const late = await harness.send('/two-factor/verify-totp', { body: { code }, cookie: pending, ip });
    expect(late.status).toBe(401);
    expect(await sessionsOf(email)).toEqual([]);
  });

  it('refuses an expired link and stores no usable token', async () => {
    const { email, password } = await harness.reviewer();
    await harness.send('/request-password-reset', { body: { email } });
    const token = resetToken(await harness.mailbox.next());
    const stored = await query<{ identifier: string }>(
      harness.database.ownerUrl,
      'select identifier from verification',
    );
    expect(stored.filter(({ identifier }) => identifier.includes(token))).toEqual([]);
    await query(harness.database.ownerUrl, `update verification set expires_at = now() - interval '1 second'`);
    const late = await harness.send('/reset-password', { body: { token, newPassword: `${password}-new` } });
    expect(late.status).toBe(400);
  });

  it('replaces password and TOTP on the server and ends the sessions', async () => {
    const old = await harness.reviewer();
    const cookie = await harness.signIn(old);
    const renewed = await resetReviewer(harness.enrollment, harness.services.db, { email: old.email }, async (issued) =>
      totpFromBase32(issued.totpSecret),
    );
    expect(await reviewerOf(cookie)).toBeNull();
    expect(renewed.totpSecret).not.toBe(old.totpSecret);
    await expect(harness.signIn(old)).rejects.toThrow('login failed');
    expect(await reviewerOf(await harness.signIn(renewed))).not.toBeNull();
  });

  it('refuses to reset an unknown reviewer', async () => {
    const reset = resetReviewer(
      harness.enrollment,
      harness.services.db,
      { email: 'nobody@example.test' },
      async () => '',
    );
    await expect(reset).rejects.toThrow('no reviewer with this email');
  });
});

describe('secrets (E03-REQ-12)', () => {
  it('prints no email when a query fails inside the login library', async () => {
    const printed = vi.spyOn(console, 'error').mockImplementation(() => {});
    const { email, password } = reviewerFactory();
    await query(harness.database.ownerUrl, 'revoke select on "user" from rapadura_web');
    const failed = await harness
      .send('/sign-in/email', { body: { email, password } })
      .then(
        (response) => response.status,
        (error: Error) => error.message,
      )
      .finally(() => query(harness.database.ownerUrl, 'grant select on "user" to rapadura_web'));
    // The error reaches the server, which logs only its name and code. The library printed nothing.
    expect(failed).toContain('Failed query');
    expect(JSON.stringify(printed.mock.calls)).not.toContain(email);
    expect(harness.logs()).not.toContain(email);
    printed.mockRestore();
  });

  it('stores the TOTP secret encrypted and logs no credential', async () => {
    const credentials = await harness.reviewer();
    await harness.signIn(credentials);
    const [row] = await query<{ secret: string; backup_codes: string }>(
      harness.database.ownerUrl,
      'select t.* from two_factor t join "user" u on u.id = t.user_id where u.email = $1',
      [credentials.email],
    );
    expect(row?.secret).not.toContain(credentials.totpSecret);
    expect(row?.backup_codes).not.toContain(credentials.backupCodes[0]);
    for (const value of [credentials.email, credentials.password, credentials.totpSecret]) {
      expect(harness.logs()).not.toContain(value);
    }
  });
});
