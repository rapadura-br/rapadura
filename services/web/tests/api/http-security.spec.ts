import { politicianId, publish } from '../support/factories/publication.ts';
import { expect, apiTest as test } from '../support/merged-fixtures.ts';

const nonceOf = (headers: Record<string, string>): string | undefined =>
  /script-src 'self' 'nonce-([^']+)'/.exec(headers['content-security-policy'] ?? '')?.[1];

test.describe('Every response (AD-41)', () => {
  test('[P1] carries the security headers, with a new nonce each time', async ({ request, site }) => {
    const politician = politicianId();
    await publish(site.database.jobsUrl, { politicians: [politician] });
    const page = await request.get(`/politicos/${politician}`);
    const html = await page.text();
    const asset = /\/assets\/[^"]+\.css/.exec(html)?.[0];
    if (!asset) throw new Error('the page links no stylesheet');
    const responses = {
      200: page,
      asset: await request.get(asset),
      missingAsset: await request.get('/assets/missing.js'),
      404: await request.get('/politicos/unknown'),
      nul: await request.get('/politicos/%00'),
      malformed: await request.get('/politicos/%E0%A4%A'),
      401: await request.get('/review'),
      303: await request.post('/sair', { headers: { origin: site.url }, maxRedirects: 0 }),
      api: await request.get('/api/auth/list-sessions'),
      notAForm: await request.post('/entrar', { headers: { origin: site.url }, data: { email: 'x' } }),
      413: await request.post('/review/decisions', { data: 'x'.repeat(70_000) }),
    };
    const statuses = Object.fromEntries(Object.entries(responses).map(([name, response]) => [name, response.status()]));
    expect(statuses).toEqual({
      200: 200,
      asset: 200,
      missingAsset: 404,
      404: 404,
      nul: 404,
      malformed: 404,
      401: 401,
      303: 303,
      api: 404,
      notAForm: 400,
      413: 413,
    });

    expect(responses.asset.headers()['cache-control']).toContain('immutable');
    expect(page.headers()['cache-control']).toBe('no-store');

    const nonces = Object.values(responses).map((response) => {
      const headers = response.headers();
      expect(headers).toMatchObject({
        'x-content-type-options': 'nosniff',
        'x-frame-options': 'DENY',
        'referrer-policy': 'same-origin',
      });
      expect(headers['content-security-policy']).toContain("frame-ancestors 'none'");
      expect(headers).not.toHaveProperty('x-powered-by');
      return nonceOf(headers);
    });
    expect(new Set(nonces).size).toBe(nonces.length);
    expect(nonces).not.toContain(undefined);

    // Every inline script of the page carries the nonce of its own response.
    const scripts = html.match(/<script\b[^>]*>/g) ?? [];
    expect(scripts.length).toBeGreaterThan(0);
    expect(scripts.filter((tag) => !tag.includes(`nonce="${nonceOf(page.headers())}"`))).toEqual([]);
  });

  test('[P1] never lets a review page be stored', async ({ reviewerRequest }) => {
    const response = await reviewerRequest.get('/review');
    expect(response.status()).toBe(200);
    expect(response.headers()['cache-control']).toBe('no-store');
  });
});
