import { reviewerFactory } from '../support/factories/reviewer.ts';
import { expect, log, test } from '../support/merged-fixtures.ts';

/**
 * Reference API spec for E03 (P0-006, R-011). Marked fixme until the web service exists; ATDD (`AT`) turns
 * these red against the real routes, the E03 stories turn them green.
 */
test.describe('Reviewer authentication (AD-22)', () => {
  test.fixme('[P0] exposes no sign-up route', async ({ apiRequest }) => {
    await log.step('Try the Better Auth sign-up endpoint');
    const { status } = await apiRequest({
      method: 'POST',
      path: '/api/auth/sign-up/email',
      body: reviewerFactory(),
    });
    expect(status).toBe(404);
  });

  test.fixme('[P0] rejects a review decision without a reviewer session', async ({ apiRequest }) => {
    const { status } = await apiRequest({
      method: 'POST',
      path: '/review/decisions',
      body: { indicioId: '0'.repeat(64), decision: 'confirm', reason: 'sem sessão' },
    });
    expect(status).toBe(401);
  });
});
