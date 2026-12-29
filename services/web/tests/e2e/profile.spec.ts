import { mkdtemp, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { test as base, expect } from '../support/merged-fixtures.ts';

const test = base.extend<{ storage: string }>({
  // biome-ignore lint/correctness/noEmptyPattern: Playwright requires the destructuring pattern.
  storage: async ({}, use) => {
    const root = await mkdtemp(join(tmpdir(), 'rapadura-pipeline-'));
    await use(root);
    await rm(root, { recursive: true, force: true });
  },
});

/** The AD-24 end-to-end run (P0-012, P0-011, P0-010): `fixtures/ceap` through the three services, by the real command. */
test.describe('Politician profile', () => {
  test('[P0] shows the Indício from the CEAP fixture as unverified, with its evidence', async ({
    page,
    site,
    storage,
  }) => {
    // Four jobs run here, dbt among them.
    test.setTimeout(180_000);
    await site.runPipeline(storage);

    await page.goto('/politicos/camara:001');
    await expect(page.getByRole('heading', { level: 1 })).toHaveText('Fixture Deputy 001');
    // The site of the fixture has one synthetic expense per year, and the collection takes four years.
    const cards = page.getByTestId('indicio-card');
    await expect(cards).toHaveCount(4);
    for (const card of await cards.all()) {
      await expect(card.getByTestId('indicio-review-label')).toHaveText('não verificado');
      await expect(card.getByText('ceap_invalid_supplier_document')).toBeVisible();
      const evidence = card.getByTestId('indicio-evidence-list').getByRole('listitem');
      await expect(evidence).toHaveCount(1);
      await expect(evidence).toContainText('Fixture Supplier');
      await expect(evidence).toContainText(/registro \S+, arquivo rapadura-raw\/ceap\/[0-9a-f]{64}\.csv/);
    }

    // A deputy of the same collection whose suppliers all have valid documents.
    await page.goto('/politicos/camara:62881');
    await expect(page.getByText('Nenhum Indício nas Regras atuais')).toBeVisible();
    await expect(cards).toHaveCount(0);
  });
});
