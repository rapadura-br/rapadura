import type { Page } from '@playwright/test';
import { totpFromBase32 } from '../../app/server/auth/totp.ts';
import { indicioFactory, politicianId, publish } from '../support/factories/publication.ts';
import { expect, test } from '../support/merged-fixtures.ts';
import { decisionsOf, forwardedFor } from '../support/site-fixture.ts';
import { resetToken } from '../support/smtp.ts';

const signInWithForms = async (page: Page, reviewer: { email: string; password: string; totpSecret: string }) => {
  await page.goto('/entrar');
  await page.getByLabel('E-mail').fill(reviewer.email);
  await page.getByLabel('Senha').fill(reviewer.password);
  await page.getByRole('button', { name: 'Continuar' }).click();
  await page.getByTestId('totp-code').fill(totpFromBase32(reviewer.totpSecret));
  await page.getByRole('button', { name: 'Entrar', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Revisão', level: 1 })).toBeVisible();
};

test.describe('Review in the browser', () => {
  test('[P0] signs in, decides and the public profile changes', async ({ page, browser, site, reviewer }) => {
    const indicio = indicioFactory();
    const clean = politicianId();
    await publish(site.database.jobsUrl, { politicians: [clean], indicios: [indicio] });
    const violations: string[] = [];
    page.on('console', (message) => {
      if (message.type() === 'error') violations.push(message.text());
    });
    await page.setExtraHTTPHeaders(forwardedFor());
    await signInWithForms(page, reviewer);
    await expect(page.getByRole('link', { name: clean })).toBeVisible();
    await page.getByRole('link', { name: indicio.politicianId }).click();

    const card = page.getByTestId('indicio-card');
    await expect(card.getByTestId('indicio-review-label')).toHaveText('não verificado');
    await card.getByLabel('Motivo').fill('confere com a nota fiscal');
    await card.getByTestId('review-confirm').click();
    await expect(card.getByTestId('indicio-review-label')).toHaveText('confirmado');
    await expect(card.getByTestId('review-history')).toContainText('confere com a nota fiscal');
    expect(await decisionsOf(site, indicio.id)).toMatchObject([{ decision: 'confirmed' }]);

    const visitor = await browser.newContext({ baseURL: site.url });
    const profile = await visitor.newPage();
    await profile.goto(`/politicos/${indicio.politicianId}`);
    await expect(profile.getByTestId('indicio-review-label')).toHaveText('confirmado');
    await expect(profile.getByTestId('review-confirm')).toHaveCount(0);
    await visitor.close();

    await page.getByRole('button', { name: 'Sair' }).click();
    await expect(page.getByRole('heading', { name: 'Entrar na revisão' })).toBeVisible();
    // The content security policy blocks nothing of ours.
    expect(violations).toEqual([]);
  });

  test('[P1] recovers a password and still asks for the second factor', async ({ page, site }) => {
    const reviewer = await site.createReviewer();
    await page.setExtraHTTPHeaders(forwardedFor());
    await page.goto('/entrar/recuperar');
    await page.getByLabel('E-mail').fill(reviewer.email);
    await page.getByRole('button', { name: 'Enviar link' }).click();
    await expect(page.getByRole('status')).toContainText('Se o e-mail for de um revisor');

    const token = resetToken(await site.mailbox.next());
    await page.goto(`/entrar/nova-senha?token=${token}`);
    const password = `${reviewer.password}-nova`;
    await page.getByLabel('Senha nova').fill(password);
    await page.getByRole('button', { name: 'Trocar senha' }).click();
    await expect(page.getByRole('heading', { name: 'Entrar na revisão' })).toBeVisible();
    await signInWithForms(page, { ...reviewer, password });
  });
});

test.describe('Without JavaScript (E03-REQ-10)', () => {
  test.use({ javaScriptEnabled: false });

  test('[P1] shows the review state and the evidence', async ({ page, site }) => {
    const indicio = indicioFactory();
    await publish(site.database.jobsUrl, { indicios: [indicio] });
    await page.goto(`/politicos/${indicio.politicianId}`);
    await expect(page.getByTestId('indicio-review-label')).toHaveText('não verificado');
    await expect(page.getByTestId('indicio-evidence-list').getByRole('listitem')).toHaveCount(1);
    await expect(page.getByText('Ele não prova irregularidade nem crime.')).toBeVisible();
  });

  test('[P1] explains a deputy with no Indício (E03-REQ-09)', async ({ page, site }) => {
    const clean = politicianId();
    await publish(site.database.jobsUrl, { politicians: [clean] });
    await page.goto(`/politicos/${clean}`);
    await expect(page.getByText('Nenhum Indício nas Regras atuais')).toBeVisible();
    await expect(page.getByTestId('indicio-card')).toHaveCount(0);
  });

  test('[P1] signs in with plain forms', async ({ page, reviewer }) => {
    await page.setExtraHTTPHeaders(forwardedFor());
    await signInWithForms(page, reviewer);
  });
});
