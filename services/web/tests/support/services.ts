import { Writable } from 'node:stream';
import { afterAll, beforeAll } from 'vitest';
import { type Auth, CLIENT_IP_HEADER, createAuth } from '../../app/server/auth/auth.ts';
import { type Credentials, createReviewer } from '../../app/server/auth/enrollment.ts';
import { totpFromBase32 } from '../../app/server/auth/totp.ts';
import { type Config, loadConfig } from '../../app/server/config.ts';
import { createLogger } from '../../app/server/log.ts';
import { createServices, type Services } from '../../app/server/services.ts';
import { cloneDatabase, dropDatabase, type TestDatabase } from './database.ts';
import { reviewerFactory } from './factories/reviewer.ts';
import { type Mailbox, startMailbox } from './smtp.ts';
import { VITEST_TEMPLATE } from './vitest-global-setup.ts';

export const ORIGIN = 'http://rapadura.test';

export type Harness = {
  database: TestDatabase;
  services: Services;
  config: Config;
  enrollment: Auth;
  mailbox: Mailbox;
  logs(): string;
  reviewer(): Promise<Credentials>;
  /** POST or GET a path of the login API as a browser at `ip`. */
  send(
    path: string,
    options?: { body?: unknown; cookie?: string; ip?: string; origin?: string | null; method?: string },
  ): Promise<Response>;
  /** Cookies of a complete login. */
  signIn(credentials: Pick<Credentials, 'email' | 'password' | 'totpSecret'>, ip?: string): Promise<string>;
};

export const cookiesOf = (response: Response, previous = ''): string => {
  const jar = new Map(
    previous
      .split('; ')
      .filter(Boolean)
      .map((pair) => [pair.split('=', 1)[0], pair]),
  );
  for (const cookie of response.headers.getSetCookie()) {
    const pair = cookie.split(';', 1)[0] ?? '';
    const name = pair.split('=', 1)[0] ?? '';
    if (/max-age=0/i.test(cookie)) jar.delete(name);
    else jar.set(name, pair);
  }
  return [...jar.values()].join('; ');
};

let nextAddress = 1;
/** An address no other test uses, so the login limit of one test never reaches another. */
export const freshIp = (): string => `198.51.${Math.trunc(nextAddress / 250)}.${(nextAddress++ % 250) + 1}`;

/** One database, one mail server and one set of services per test file. */
export function setupHarness(name: string, env: NodeJS.ProcessEnv = {}): Harness {
  const harness = {} as Harness;
  let closeEnrollment = async () => {};
  beforeAll(async () => {
    const database = await cloneDatabase(VITEST_TEMPLATE, `web_vitest_${name}`);
    const mailbox = await startMailbox();
    const lines: string[] = [];
    const logger = createLogger(
      new Writable({
        write(chunk, _encoding, done) {
          lines.push(String(chunk));
          done();
        },
      }),
    );
    const config = loadConfig({
      RAPADURA_ENV: 'test',
      RAPADURA_PUBLIC_URL: ORIGIN,
      RAPADURA_DATABASE_URL: database.webUrl,
      RAPADURA_AUTH_SECRET: 'synthetic-secret-for-tests-only-0123456789',
      RAPADURA_SMTP_URL: mailbox.url,
      RAPADURA_SMTP_FROM: 'rapadura@example.test',
      ...env,
    });
    const services = createServices(config, logger);
    const commands = createServices(config, logger);
    closeEnrollment = commands.close;
    const enrollment = createAuth({ config, db: commands.db, logger, sendMail: null, enrollment: true });
    const send: Harness['send'] = (path, { body, cookie, ip = freshIp(), origin = ORIGIN, method } = {}) => {
      const headers = new Headers({ [CLIENT_IP_HEADER]: ip });
      if (cookie) headers.set('cookie', cookie);
      if (origin) headers.set('origin', origin);
      return services.gateway.handle(
        new Request(`${ORIGIN}/api/auth${path}`, {
          method: method ?? (body === undefined ? 'GET' : 'POST'),
          headers,
          ...(body !== undefined && { body: JSON.stringify(body) }),
        }),
      );
    };
    Object.assign(harness, {
      database,
      services,
      config,
      enrollment,
      mailbox,
      logs: () => lines.join(''),
      reviewer: () => {
        const { name, email } = reviewerFactory();
        return createReviewer(enrollment, commands.db, { name, email }, async ({ totpSecret }) =>
          totpFromBase32(totpSecret),
        );
      },
      send,
      signIn: async ({ email, password, totpSecret }, ip = freshIp()) => {
        const first = await send('/sign-in/email', { body: { email, password }, ip });
        const second = await send('/two-factor/verify-totp', {
          body: { code: totpFromBase32(totpSecret) },
          cookie: cookiesOf(first),
          ip,
        });
        if (!second.ok) throw new Error(`login failed with ${second.status}`);
        return cookiesOf(second);
      },
    } satisfies Harness);
  });
  afterAll(async () => {
    await harness.services?.close();
    await closeEnrollment();
    await harness.mailbox?.close();
    if (harness.database) await dropDatabase(harness.database.name);
  });
  return harness;
}
