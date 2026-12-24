import { totpFromBase32 } from '../../app/server/auth/totp.ts';
import { query } from '../support/database.ts';
import { reviewerFactory } from '../support/factories/reviewer.ts';
import { expect, log, apiTest as test } from '../support/merged-fixtures.ts';
import { forwardedFor, signIn } from '../support/site-fixture.ts';

test.describe('Reviewer authentication (AD-22, AD-37)', () => {
  test('[P0] exposes no sign-up route', async ({ request, site }) => {
    const reviewer = reviewerFactory();
    await log.step('Try the Better Auth sign-up endpoint');
    const response = await request.post('/api/auth/sign-up/email', { headers: { origin: site.url }, data: reviewer });
    expect(response.status()).toBe(404);
    expect(await query(site.database.ownerUrl, 'select 1 from "user" where email = $1', [reviewer.email])).toEqual([]);
  });

  test('[P0] keeps the review area closed until the second factor', async ({ request, site, reviewer }) => {
    const headers = { origin: site.url, ...forwardedFor() };
    const { email, password, totpSecret } = reviewer;
    expect((await request.get('/review')).status()).toBe(401);
    const first = await request.post('/api/auth/sign-in/email', { headers, data: { email, password } });
    expect(first.status()).toBe(200);
    expect((await request.get('/review')).status()).toBe(401);
    expect((await request.get('/review/politicos/camara:1')).status()).toBe(401);
    // The data requests of the router go through the same guard.
    expect((await request.get('/review.data')).status()).toBe(401);

    const second = await request.post('/api/auth/two-factor/verify-totp', {
      headers,
      data: { code: totpFromBase32(totpSecret) },
    });
    expect(second.status()).toBe(200);
    expect(second.headers()['set-cookie']).toMatch(/session_token=[^;]+;.*HttpOnly;.*SameSite=Lax/i);
    expect((await request.get('/review')).status()).toBe(200);
  });

  test('[P0] ends the session at sign-out', async ({ request, site, reviewer }) => {
    await signIn(request, site.url, reviewer);
    expect((await request.get('/review')).status()).toBe(200);
    const signOut = await request.post('/sair', { headers: { origin: site.url }, maxRedirects: 0 });
    expect(signOut.status()).toBe(303);
    expect((await request.get('/review')).status()).toBe(401);
  });

  test('[P1] limits login by the address the proxy saw, not by what the client claims', async ({ request, site }) => {
    const data = { email: 'nobody@example.test', password: 'wrong-password' };
    const attempt = async (headers: Record<string, string>) =>
      (await request.post('/api/auth/sign-in/email', { headers: { origin: site.url, ...headers }, data })).status();
    const [limited] = Object.values(forwardedFor());
    const statuses = [];
    for (let index = 0; index < 6; index += 1) {
      statuses.push(
        await attempt({
          'x-forwarded-for': `192.0.2.${index + 1}, ${limited}`,
          'x-rapadura-client-ip': `192.0.2.${index + 1}`,
        }),
      );
    }
    expect(statuses).toEqual([401, 401, 401, 401, 401, 429]);
    expect(await attempt(forwardedFor())).toBe(401);
  });
});
