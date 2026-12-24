import { betterAuth } from 'better-auth';
import { drizzleAdapter } from 'better-auth/adapters/drizzle';
import { APIError } from 'better-auth/api';
import { twoFactor } from 'better-auth/plugins/two-factor';
import { and, eq, lt } from 'drizzle-orm';
import type { Config } from '../config.ts';
import type { Database } from '../db/client.ts';
import * as schema from '../db/schema.ts';
import { errorFields, type Logger } from '../log.ts';
import type { SendMail } from '../mail.ts';

export const AUTH_BASE_PATH = '/api/auth';
/** Set by the server on every request, so a client cannot choose the address the rate limiter counts. */
export const CLIENT_IP_HEADER = 'x-rapadura-client-ip';
export const SESSION_SECONDS = 12 * 60 * 60;
export const RESET_LINK_SECONDS = 30 * 60;
export const MIN_PASSWORD_LENGTH = 12;

/** A TOTP code is accepted for three steps of 30 seconds. After this time a repeated value is a new code. */
const TOTP_REUSE_MS = 2 * 60 * 1000;
/** A reset sends an email, so its limit is per hour, not per login window. */
const RESET_REQUEST_WINDOW_S = 60 * 60;

/** Record the code. False when the reviewer already used it. */
async function spendTotpCode(db: Database, userId: string, code: string): Promise<boolean> {
  const { usedTotpCodes } = schema;
  const now = new Date();
  await db
    .delete(usedTotpCodes)
    .where(and(eq(usedTotpCodes.userId, userId), lt(usedTotpCodes.usedAt, new Date(now.getTime() - TOTP_REUSE_MS))));
  const spent = await db.insert(usedTotpCodes).values({ userId, code, usedAt: now }).onConflictDoNothing().returning();
  return spent.length === 1;
}

export type AuthDependencies = {
  config: Pick<Config, 'origin' | 'authSecret' | 'secure' | 'loginRateLimit'>;
  db: Database;
  logger: Logger;
  sendMail: SendMail | null;
  /** Only the server commands enroll a reviewer. The web service never does (AD-37). */
  enrollment?: boolean;
};

export function createAuth({ config, db, logger, sendMail, enrollment = false }: AuthDependencies) {
  const limit = { window: config.loginRateLimit.window, max: config.loginRateLimit.max };
  return betterAuth({
    appName: 'Rapadura',
    baseURL: config.origin,
    basePath: AUTH_BASE_PATH,
    secret: config.authSecret,
    trustedOrigins: [config.origin],
    telemetry: { enabled: false },
    // The library may put an email in a message: only the level and the fact are kept.
    logger: {
      log: (level) => {
        if (level === 'error') logger.error({ event: 'auth_library_error' });
      },
    },
    // Without it the library prints unexpected errors to stderr, with the query parameters.
    onAPIError: { throw: true },
    database: drizzleAdapter(db, { provider: 'pg', schema, transaction: true }),
    emailAndPassword: {
      enabled: true,
      disableSignUp: !enrollment,
      minPasswordLength: MIN_PASSWORD_LENGTH,
      revokeSessionsOnPasswordReset: true,
      resetPasswordTokenExpiresIn: RESET_LINK_SECONDS,
      // Other links already sent, and logins with the old password waiting for the second factor.
      onPasswordReset: async ({ user }) => {
        await db.delete(schema.verification).where(eq(schema.verification.value, user.id));
      },
      ...(sendMail && {
        // Not awaited: the answer must take the same time for a known and an unknown email.
        sendResetPassword: async ({ user, token }: { user: { email: string }; token: string }) => {
          sendMail({
            to: user.email,
            subject: 'Rapadura: trocar a senha',
            text: [
              'Alguém pediu para trocar a senha da sua conta de revisão.',
              '',
              `${config.origin}/entrar/nova-senha?token=${encodeURIComponent(token)}`,
              '',
              'O link vale por 30 minutos e uma única vez. Depois da troca, o login continua pedindo o segundo fator.',
              'Se não foi você, ignore esta mensagem.',
            ].join('\n'),
          }).catch((error: unknown) => logger.error({ event: 'reset_mail_failed', ...errorFields(error) }));
        },
      }),
    },
    session: { expiresIn: SESSION_SECONDS, disableSessionRefresh: true, cookieCache: { enabled: false } },
    verification: { storeIdentifier: 'hashed' },
    rateLimit: {
      enabled: !enrollment,
      storage: 'database',
      ...limit,
      customRules: {
        '/sign-in/email': limit,
        '/two-factor/verify-totp': limit,
        '/two-factor/verify-backup-code': limit,
        '/request-password-reset': { window: RESET_REQUEST_WINDOW_S, max: limit.max },
        '/reset-password': limit,
        '/get-session': false,
        '/sign-out': false,
      },
    },
    advanced: {
      useSecureCookies: config.secure,
      ipAddress: { ipAddressHeaders: [CLIENT_IP_HEADER] },
      defaultCookieAttributes: { httpOnly: true, sameSite: 'lax' },
    },
    databaseHooks: {
      session: {
        create: {
          // Better Auth alone gives a full session to an account that has not enrolled TOTP.
          before: async (session, context) => {
            if (enrollment) return;
            const [reviewer] = await db
              .select({ enrolled: schema.user.twoFactorEnabled })
              .from(schema.user)
              .where(eq(schema.user.id, session.userId));
            if (!reviewer?.enrolled) return false;
            if (
              context?.path === '/two-factor/verify-totp' &&
              !(await spendTotpCode(db, session.userId, String(context.body?.code)))
            ) {
              throw new APIError('UNAUTHORIZED', { code: 'INVALID_CODE', message: 'Invalid code' });
            }
          },
        },
      },
    },
    plugins: [twoFactor({ issuer: 'Rapadura' })],
  });
}

export type Auth = ReturnType<typeof createAuth>;
