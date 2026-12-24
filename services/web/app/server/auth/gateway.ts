import { z } from 'zod';
import type { Auth } from './auth.ts';
import { AUTH_BASE_PATH, CLIENT_IP_HEADER } from './auth.ts';

// Postgres refuses NUL in text; as a bad request it never gets there.
const email = z
  .string()
  .max(254)
  .refine((value) => !value.includes('\0'));
const secret = z.string().min(1).max(128);

/**
 * The only paths of the login library the internet can reach, with the only fields each one takes (AD-37). The library
 * offers dozens more, sign-up included. Strict objects also refuse `trustDevice` (skips the second factor for 30 days)
 * and `rememberMe` (changes the session length).
 */
const PATHS = {
  '/sign-in/email': { method: 'POST', body: z.strictObject({ email, password: secret }) },
  '/two-factor/verify-totp': { method: 'POST', body: z.strictObject({ code: z.string().regex(/^[0-9]{6}$/) }) },
  '/two-factor/verify-backup-code': { method: 'POST', body: z.strictObject({ code: secret }) },
  '/request-password-reset': { method: 'POST', body: z.strictObject({ email }), reset: true },
  '/reset-password': { method: 'POST', body: z.strictObject({ token: secret, newPassword: secret }), reset: true },
  '/sign-out': { method: 'POST', body: z.strictObject({}) },
  '/get-session': { method: 'GET', body: null },
} as const satisfies Record<string, { method: string; body: z.ZodType | null; reset?: true }>;

export type AuthPath = keyof typeof PATHS;

const isAuthPath = (path: string): path is AuthPath => Object.hasOwn(PATHS, path);

const refuse = (status: number, code: string) => Response.json({ code }, { status });

export type AuthGateway = {
  /** Serve a request that arrived at `/api/auth/*`. */
  handle(request: Request): Promise<Response>;
  /** Call one path on behalf of a form of ours, with the visitor's cookies and address. */
  call(request: Request, path: AuthPath, body: Record<string, unknown>): Promise<Response>;
};

export function createAuthGateway(options: {
  auth: Pick<Auth, 'handler'>;
  origin: string;
  resetEnabled: boolean;
}): AuthGateway {
  const { auth, origin, resetEnabled } = options;

  async function forward(request: Request, path: AuthPath, body: unknown): Promise<Response> {
    const route = PATHS[path];
    if ('reset' in route && !resetEnabled) return refuse(404, 'NOT_FOUND');
    if (route.method === 'POST' && request.headers.get('origin') !== origin) return refuse(403, 'INVALID_ORIGIN');
    const headers = new Headers();
    for (const name of ['cookie', 'origin', 'user-agent', CLIENT_IP_HEADER]) {
      const value = request.headers.get(name);
      if (value !== null) headers.set(name, value);
    }
    const target = new URL(`${AUTH_BASE_PATH}${path}`, origin);
    if (route.body === null) return auth.handler(new Request(target, { method: route.method, headers }));
    const parsed = route.body.safeParse(body);
    if (!parsed.success) return refuse(400, 'INVALID_BODY');
    headers.set('content-type', 'application/json');
    return auth.handler(new Request(target, { method: route.method, headers, body: JSON.stringify(parsed.data) }));
  }

  return {
    async handle(request) {
      const path = new URL(request.url).pathname.slice(AUTH_BASE_PATH.length);
      if (!isAuthPath(path) || PATHS[path].method !== request.method) return refuse(404, 'NOT_FOUND');
      let body: unknown = {};
      if (request.method === 'POST') {
        try {
          const text = await request.text();
          body = text === '' ? {} : JSON.parse(text);
        } catch {
          return refuse(400, 'INVALID_BODY');
        }
      }
      return forward(request, path, body);
    },
    call: forward,
  };
}
