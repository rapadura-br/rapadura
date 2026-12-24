import { query } from '../support/database.ts';
import { indicioFactory, publish } from '../support/factories/publication.ts';
import { expect, apiTest as test } from '../support/merged-fixtures.ts';
import { decisionsOf } from '../support/site-fixture.ts';

const anonymousLabel = (html: string): string | undefined =>
  /data-testid="indicio-review-label">([^<]+)</.exec(html)?.[1];

test.describe('Review decisions (AD-34, AD-35)', () => {
  test('[P0] rejects a review decision without a reviewer session', async ({ request, site }) => {
    const indicio = indicioFactory();
    await publish(site.database.jobsUrl, { indicios: [indicio] });
    const data = { indicioId: indicio.id, ruleVersion: 1, decision: 'confirm', reason: 'sem sessão' };
    const withoutOrigin = await request.post('/review/decisions', { data });
    const withOrigin = await request.post('/review/decisions', { data, headers: { origin: site.url } });
    expect([withoutOrigin.status(), withOrigin.status()]).toEqual([401, 401]);
    expect(await decisionsOf(site, indicio.id)).toEqual([]);
  });

  test('[P0] shows each decision to everyone at once and keeps both', async ({ request, reviewerRequest, site }) => {
    const indicio = indicioFactory();
    await publish(site.database.jobsUrl, { indicios: [indicio] });
    const profile = async () => (await request.get(`/politicos/${indicio.politicianId}`)).text();
    expect(anonymousLabel(await profile())).toBe('não verificado');

    const base = { indicioId: indicio.id, ruleVersion: 1 };
    const confirmed = await reviewerRequest.post('/review/decisions', {
      data: { ...base, decision: 'confirm', reason: 'confere com a nota' },
    });
    expect(confirmed.status()).toBe(201);
    expect(anonymousLabel(await profile())).toBe('confirmado');
    await reviewerRequest.post('/review/decisions', {
      data: { ...base, decision: 'discard', reason: 'fornecedor corrigido' },
    });
    expect(anonymousLabel(await profile())).toBe('descartado');
    expect(await decisionsOf(site, indicio.id)).toMatchObject([
      { decision: 'confirmed', reason: 'confere com a nota', rule_version: 1 },
      { decision: 'discarded', reason: 'fornecedor corrigido', rule_version: 1 },
    ]);
  });

  test('[P0] refuses invalid decisions and writes nothing', async ({ reviewerRequest, site }) => {
    const indicio = indicioFactory({ ruleVersion: 2 });
    await publish(site.database.jobsUrl, { indicios: [indicio] });
    const valid = { indicioId: indicio.id, ruleVersion: 2, decision: 'confirm', reason: 'confere' };
    const send = async (data: object, headers: Record<string, string> = {}) =>
      (await reviewerRequest.post('/review/decisions', { data, headers })).status();

    expect(await send({ ...valid, reason: '  ' })).toBe(400);
    expect(await send({ ...valid, decision: 'maybe' })).toBe(400);
    expect(await send({ ...valid, reviewerId: 'someone-else' })).toBe(400);
    expect(await send({ ...valid, indicioId: 'f'.repeat(64) })).toBe(404);
    expect(await send({ ...valid, ruleVersion: 1 })).toBe(409);
    expect(await send(valid, { origin: 'https://attacker.example' })).toBe(403);
    expect(await send(valid, { origin: 'null' })).toBe(403);
    expect(await decisionsOf(site, indicio.id)).toEqual([]);
  });

  test('[P1] answers a refused form in plain words', async ({ reviewerRequest, site }) => {
    const indicio = indicioFactory({ ruleVersion: 2 });
    await publish(site.database.jobsUrl, { indicios: [indicio] });
    const response = await reviewerRequest.post('/review/decisions', {
      form: { indicioId: indicio.id, ruleVersion: 1, decision: 'confirm', reason: 'confere' },
    });
    expect(response.status()).toBe(409);
    expect(response.headers()['content-type']).toBe('text/plain; charset=utf-8');
    expect(await response.text()).toContain('A Regra mudou');
  });

  test('[P0] keeps the reason and the reviewer out of public pages and logs', async ({ request, site, playwright }) => {
    const { signIn } = await import('../support/site-fixture.ts');
    const reviewer = await site.createReviewer('Marcador Do Revisor');
    const context = await playwright.request.newContext({ baseURL: site.url, extraHTTPHeaders: { origin: site.url } });
    await signIn(context, site.url, reviewer);
    const indicio = indicioFactory();
    await publish(site.database.jobsUrl, { indicios: [indicio] });
    const reason = 'marcador-do-motivo';
    await context.post('/review/decisions', {
      data: { indicioId: indicio.id, ruleVersion: 1, decision: 'confirm', reason },
    });
    // The reviewer sees both, so the markers would appear if a public page read them.
    const review = await (await context.get(`/review/politicos/${indicio.politicianId}`)).text();
    expect(review).toContain(reason);
    expect(review).toContain(reviewer.name);
    await context.dispose();

    const [saved] = await decisionsOf(site, indicio.id);
    const html = await (await request.get(`/politicos/${indicio.politicianId}`)).text();
    const hydration = await (await request.get(`/politicos/${indicio.politicianId}.data`)).text();
    expect(hydration).toContain(indicio.id);
    for (const secret of [reason, reviewer.name, reviewer.email, saved?.reviewer_id ?? 'missing', reviewer.password]) {
      expect(html).not.toContain(secret);
      expect(hydration).not.toContain(secret);
      expect(site.logs()).not.toContain(secret);
    }
  });

  test('[P1] escapes text that came from a source', async ({ request, site }) => {
    const payload = '</script><script>alert(1)</script><img src=x onerror=alert(1)>';
    const indicio = indicioFactory({
      evidence: [{ dataset: 'collections_ceap', rawKey: payload, recordKey: payload }],
    });
    await publish(site.database.jobsUrl, { indicios: [indicio] });
    const html = await (await request.get(`/politicos/${indicio.politicianId}`)).text();
    expect(html).toContain('&lt;img src=x onerror=alert(1)&gt;');
    expect(html).not.toContain('<script>alert(1)');
    expect(html).not.toContain('<img src=x');
  });

  test('[P1] logs no reason when the database fails', async ({ reviewerRequest, site }) => {
    const indicio = indicioFactory();
    await publish(site.database.jobsUrl, { indicios: [indicio] });
    const reason = 'motivo-de-uma-falha';
    await query(site.database.ownerUrl, 'revoke insert on review_decisions from rapadura_web');
    const response = await reviewerRequest
      .post('/review/decisions', { data: { indicioId: indicio.id, ruleVersion: 1, decision: 'confirm', reason } })
      .finally(() => query(site.database.ownerUrl, 'grant insert on review_decisions to rapadura_web'));
    expect(response.status()).toBe(500);
    expect(await response.text()).not.toContain(reason);
    expect(site.logs()).toContain('"event":"request_failed"');
    expect(site.logs()).toContain('42501');
    expect(site.logs()).not.toContain(reason);
  });
});
