import { z } from 'zod';

const url = z.url();

const schema = z
  .object({
    RAPADURA_ENV: z.enum(['development', 'test', 'production']).default('development'),
    RAPADURA_PUBLIC_URL: url,
    RAPADURA_DATABASE_URL: z.string().min(1),
    RAPADURA_AUTH_SECRET: z.string().min(32),
    RAPADURA_PORT: z.coerce.number().int().min(0).max(65535).default(3000),
    // Express `trust proxy` value, e.g. `loopback` or the Caddy subnet. Empty: the socket address is the client.
    RAPADURA_TRUSTED_PROXY: z.string().default(''),
    RAPADURA_LOGIN_RATE_LIMIT_MAX: z.coerce.number().int().min(1).default(5),
    RAPADURA_LOGIN_RATE_LIMIT_WINDOW_S: z.coerce.number().int().min(1).default(60),
    RAPADURA_SMTP_URL: z.string().default(''),
    RAPADURA_SMTP_FROM: z.string().default(''),
  })
  .refine((env) => env.RAPADURA_ENV !== 'production' || env.RAPADURA_PUBLIC_URL.startsWith('https://'), {
    path: ['RAPADURA_PUBLIC_URL'],
    message: 'must use https in production',
  })
  .refine((env) => env.RAPADURA_SMTP_URL === '' || env.RAPADURA_SMTP_FROM !== '', {
    path: ['RAPADURA_SMTP_FROM'],
    message: 'is required with RAPADURA_SMTP_URL',
  });

export type Config = {
  /** The site is served over https: Secure cookies, HSTS, and no command prints a secret as JSON. */
  readonly secure: boolean;
  /** Origin of the site, without a trailing slash. */
  readonly origin: string;
  readonly databaseUrl: string;
  readonly authSecret: string;
  readonly port: number;
  readonly trustedProxy: string;
  readonly loginRateLimit: { readonly max: number; readonly window: number };
  readonly smtp: { readonly url: string; readonly from: string } | null;
};

export function loadConfig(env: NodeJS.ProcessEnv): Config {
  const result = schema.safeParse(env);
  if (!result.success) {
    // Names and reasons only: a value may be a credential (INV-7).
    const problems = result.error.issues.map((issue) => `${issue.path.join('.')}: ${issue.message}`);
    throw new Error(`invalid configuration: ${problems.join('; ')}`);
  }
  const value = result.data;
  return {
    secure: value.RAPADURA_PUBLIC_URL.startsWith('https://'),
    origin: new URL(value.RAPADURA_PUBLIC_URL).origin,
    databaseUrl: value.RAPADURA_DATABASE_URL,
    authSecret: value.RAPADURA_AUTH_SECRET,
    port: value.RAPADURA_PORT,
    trustedProxy: value.RAPADURA_TRUSTED_PROXY,
    loginRateLimit: { max: value.RAPADURA_LOGIN_RATE_LIMIT_MAX, window: value.RAPADURA_LOGIN_RATE_LIMIT_WINDOW_S },
    smtp: value.RAPADURA_SMTP_URL ? { url: value.RAPADURA_SMTP_URL, from: value.RAPADURA_SMTP_FROM } : null,
  };
}
