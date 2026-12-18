import { authStorageInit, configureAuthSession } from '@seontechnologies/playwright-utils/auth-session';
import { betterAuthProvider } from './auth-fixture.ts';

/**
 * Order matters (auth-session.md): storage, then session config, then provider. Tokens are fetched lazily by
 * the `authToken` fixture, so suites that never log in (public profile, unit-level API checks) need no reviewer.
 *
 * TODO(E03, B-3): create the test reviewer here with the `create-reviewer` CLI, export its credentials and TOTP
 * secret (RAPADURA_TEST_REVIEWER_*), and clone one database per worker from the migrated template.
 */
export default async function globalSetup(): Promise<void> {
  authStorageInit();
  configureAuthSession({
    environment: betterAuthProvider.getEnvironment(),
    debug: process.env.DEBUG_AUTH === 'true',
  });
}
