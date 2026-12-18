import { expect, test } from '../support/merged-fixtures.ts';

/**
 * Reference UI spec for the AD-24 end-to-end run (P0-012, P0-011, P0-010). Marked fixme until the CEAP fixture
 * flows through ingestion -> intelligence -> web loader (E03/E04). Selectors are the data-testids agreed in the
 * test-design handoff.
 */
test.describe('Politician profile', () => {
  test.fixme('[P0] shows the Indício from the CEAP fixture as unverified, with its evidence', async ({
    page,
    interceptNetworkCall,
  }) => {
    // Network-first: declare the spy before navigating. TODO(E03): set the real profile data route.
    const profileData = interceptNetworkCall({ url: '**/politicos/**' });

    await page.goto('/politicos/camara:204554');
    await profileData;

    const card = page.getByTestId('indicio-card').first();
    await expect(card).toBeVisible();
    await expect(card.getByTestId('indicio-review-label')).toHaveText(/não verificado/iu);
    await expect(card.getByTestId('indicio-evidence-list').getByRole('listitem')).not.toHaveCount(0);
  });
});
