import { expect, it } from 'vitest';
import { setupHarness } from '../support/services.ts';

const harness = setupHarness('reset_disabled', { RAPADURA_SMTP_URL: '', RAPADURA_SMTP_FROM: '' });

it('answers 404 to both reset paths without an SMTP server', async () => {
  const asked = await harness.send('/request-password-reset', { body: { email: 'nobody@example.test' } });
  const reset = await harness.send('/reset-password', { body: { token: 'x', newPassword: 'a-long-password' } });
  expect([asked.status, reset.status]).toEqual([404, 404]);
});
