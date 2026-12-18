import { rmSync } from 'node:fs';
import { test as base, type Fixtures } from '@playwright/test';
import {
  type AuthFixtures,
  type AuthProvider,
  createAuthFixtures,
  getTokenFilePath,
  type PlaywrightStorageState,
  setAuthProvider,
} from '@seontechnologies/playwright-utils/auth-session';
import { totpFromBase32 } from './helpers/totp.ts';

/**
 * Better Auth (email + password + TOTP, AD-22) as a playwright-utils AuthProvider.
 *
 * Credentials come from the environment, one set per user identifier, written by the test setup that calls
 * the `create-reviewer` CLI and reads back the TOTP secret (B-3, E03):
 *   RAPADURA_TEST_REVIEWER_EMAIL / _PASSWORD / _TOTP_SECRET
 *
 * TODO(E03, B-3): confirm the Better Auth endpoint paths and cookie names against the installed version,
 * and wire `create-reviewer` into global-setup.ts.
 */
const SESSION_COOKIE = 'better-auth.session_token';
const SIGN_IN_PATH = '/api/auth/sign-in/email';
const VERIFY_TOTP_PATH = '/api/auth/two-factor/verify-totp';

const asStorageState = (tokenData: Record<string, unknown>): PlaywrightStorageState =>
  tokenData as unknown as PlaywrightStorageState;

const requiredEnv = (name: string): string => {
  const value = process.env[name];
  if (!value) throw new Error(`${name} is not set: the reviewer test setup (B-3) must export it`);
  return value;
};

export const betterAuthProvider: AuthProvider = {
  getEnvironment: (options) => options?.environment ?? process.env.TEST_ENV ?? 'local',

  getUserIdentifier: (options) => options?.userIdentifier ?? 'reviewer',

  extractToken: (tokenData) =>
    asStorageState(tokenData).cookies.find((cookie) => cookie.name === SESSION_COOKIE)?.value ?? null,

  extractCookies: (tokenData) => asStorageState(tokenData).cookies,

  // Better Auth session tokens are opaque (not JWTs): expiry is enforced server-side. A 401 in a test
  // means the session expired; clearToken() then forces a fresh login on the next run.
  isTokenExpired: () => false,

  // The auth provider is the documented place for raw `request` calls: it runs before the fixtures exist.
  manageAuthToken: async (request, options) => {
    const baseURL = options?.baseUrl ?? process.env.BASE_URL;
    if (!baseURL) throw new Error('BASE_URL is not set');

    const signIn = await request.post(new URL(SIGN_IN_PATH, baseURL).toString(), {
      data: {
        email: requiredEnv('RAPADURA_TEST_REVIEWER_EMAIL'),
        password: requiredEnv('RAPADURA_TEST_REVIEWER_PASSWORD'),
      },
    });
    if (!signIn.ok()) throw new Error(`reviewer sign-in failed with ${signIn.status()}`);

    const verify = await request.post(new URL(VERIFY_TOTP_PATH, baseURL).toString(), {
      data: { code: totpFromBase32(requiredEnv('RAPADURA_TEST_REVIEWER_TOTP_SECRET')) },
    });
    if (!verify.ok()) throw new Error(`reviewer TOTP verification failed with ${verify.status()}`);

    return (await request.storageState()) as unknown as Record<string, unknown>;
  },

  clearToken: (options) => {
    rmSync(
      getTokenFilePath({
        environment: betterAuthProvider.getEnvironment(options),
        userIdentifier: betterAuthProvider.getUserIdentifier(options),
      }),
      { force: true },
    );
  },
};

setAuthProvider(betterAuthProvider);

// playwright-utils 4.7 declares the option fixtures as arrays rather than `[value, { option: true }]` tuples;
// the runtime values are correct tuples, so only the declared type is narrowed here.
export const test = base.extend<AuthFixtures>(createAuthFixtures() as unknown as Fixtures<AuthFixtures>);
