import { type ChildProcess, execFile, spawn } from 'node:child_process';
import { once } from 'node:events';
import { type AddressInfo, createServer } from 'node:net';
import { createInterface } from 'node:readline';
import { fileURLToPath } from 'node:url';
import { promisify } from 'node:util';
import { type APIRequestContext, type Browser, test as base, type Page } from '@playwright/test';
import type { Credentials } from '../../app/server/auth/enrollment.ts';
import { totpFromBase32 } from '../../app/server/auth/totp.ts';
import { cloneDatabase, dropDatabase, query, type TestDatabase } from './database.ts';
import { reviewerFactory } from './factories/reviewer.ts';
import { PLAYWRIGHT_TEMPLATE } from './global-setup.ts';
import { type Mailbox, startMailbox } from './smtp.ts';

export type Reviewer = Credentials & { name: string };

export type Site = {
  url: string;
  database: TestDatabase;
  mailbox: Mailbox;
  /** Everything the service wrote so far. */
  logs(): string;
  /** Run the real `create-reviewer --json` command (B-3). */
  createReviewer(name?: string): Promise<Reviewer>;
  /** Run the real `load-publication` command on a local storage root. Returns what it wrote to the log. */
  loadPublication(root: string): Promise<string>;
  /** Run the real `just run-pipeline` on `fixtures/ceap`, from the collection to this site. Returns what it logged. */
  runPipeline(root: string): Promise<string>;
};

type WorkerFixtures = { site: Site };
type TestFixtures = {
  /** One per test: a TOTP code works once, so two logins of one reviewer would need to wait for the next code. */
  reviewer: Reviewer;
  /** HTTP client with a complete reviewer session. Sends the `Origin` a browser would. */
  reviewerRequest: APIRequestContext;
  reviewerPage: Page;
};

let addresses = 0;
/** The test plays the proxy: each caller gets its own address, so one login limit never reaches another test. */
export const forwardedFor = (): Record<string, string> => {
  addresses += 1;
  return { 'x-forwarded-for': `203.0.${Math.trunc(addresses / 250)}.${(addresses % 250) + 1}` };
};

async function freePort(): Promise<number> {
  const probe = createServer().listen(0, '127.0.0.1');
  await once(probe, 'listening');
  const { port } = probe.address() as AddressInfo;
  probe.close();
  await once(probe, 'close');
  return port;
}

/** The tools of this machine (uv, just, their caches), without its Rapadura settings or storage credentials. */
const toolEnv = (): NodeJS.ProcessEnv =>
  Object.fromEntries(Object.entries(process.env).filter(([name]) => !/^(RAPADURA|AWS)_/.test(name)));

async function startService(env: NodeJS.ProcessEnv, output: string[]): Promise<ChildProcess> {
  const service = spawn(process.execPath, ['server/main.js'], { env, stdio: ['ignore', 'pipe', 'pipe'] });
  service.stderr.on('data', (chunk) => output.push(String(chunk)));
  await new Promise<void>((resolve, reject) => {
    service.once('exit', (code) => reject(new Error(`the service exited with ${code}: ${output.join('\n')}`)));
    createInterface({ input: service.stdout }).on('line', (line) => {
      output.push(line);
      if (line.includes('"server_started"')) resolve();
    });
  });
  return service;
}

/** Complete login over HTTP. The cookies stay in `request`. */
export async function signIn(request: APIRequestContext, url: string, reviewer: Reviewer): Promise<void> {
  const headers = { origin: url, ...forwardedFor() };
  const password = await request.post(`${url}/api/auth/sign-in/email`, {
    headers,
    data: { email: reviewer.email, password: reviewer.password },
  });
  if (!password.ok()) throw new Error(`reviewer sign-in failed with ${password.status()}`);
  const code = await request.post(`${url}/api/auth/two-factor/verify-totp`, {
    headers,
    data: { code: totpFromBase32(reviewer.totpSecret) },
  });
  if (!code.ok()) throw new Error(`reviewer TOTP verification failed with ${code.status()}`);
}

async function signedInPage(browser: Browser, site: Site, reviewer: Reviewer): Promise<Page> {
  const context = await browser.newContext({ baseURL: site.url });
  await signIn(context.request, site.url, reviewer);
  return context.newPage();
}

export const test = base.extend<TestFixtures, WorkerFixtures>({
  site: [
    // biome-ignore lint/correctness/noEmptyPattern: Playwright requires the destructuring pattern.
    async ({}, use, { parallelIndex }) => {
      const database = await cloneDatabase(PLAYWRIGHT_TEMPLATE, `web_playwright_${parallelIndex}`);
      const mailbox = await startMailbox();
      const port = await freePort();
      const url = `http://localhost:${port}`;
      const env = {
        PATH: process.env.PATH,
        NODE_ENV: 'production',
        RAPADURA_ENV: 'test',
        RAPADURA_PUBLIC_URL: url,
        RAPADURA_PORT: String(port),
        RAPADURA_DATABASE_URL: database.webUrl,
        RAPADURA_AUTH_SECRET: 'synthetic-secret-for-tests-only-0123456789',
        RAPADURA_TRUSTED_PROXY: 'loopback',
        RAPADURA_SMTP_URL: mailbox.url,
        RAPADURA_SMTP_FROM: 'rapadura@example.test',
      };
      const output: string[] = [];
      const service = await startService(env, output);
      await use({
        url,
        database,
        mailbox,
        logs: () => output.join('\n'),
        createReviewer: async (name = reviewerFactory().name) => {
          const { email } = reviewerFactory();
          const args = ['scripts/create-reviewer.ts', '--json', '--name', name, '--email', email];
          const { stdout } = await promisify(execFile)(process.execPath, args, { env });
          return { name, ...(JSON.parse(stdout) as Credentials) };
        },
        loadPublication: async (root) => {
          const { stdout } = await promisify(execFile)(process.execPath, ['scripts/load-publication.ts'], {
            env: {
              PATH: process.env.PATH,
              RAPADURA_DATABASE_JOBS_URL: database.jobsUrl,
              RAPADURA_STORAGE_URI: `file://${root}`,
            },
          });
          return stdout;
        },
        runPipeline: async (root) => {
          // `--no-deps`: the contracts are already generated, and other workers may be reading them.
          const args = ['fixtures/ceap/with_site.py', 'just', '--no-deps', 'run-pipeline'];
          const { stdout } = await promisify(execFile)('python3', args, {
            cwd: fileURLToPath(new URL('../../../../', import.meta.url)),
            env: {
              ...toolEnv(),
              RAPADURA_DATABASE_JOBS_URL: database.jobsUrl,
              RAPADURA_STORAGE_URI: `file://${root}`,
            },
          }).catch((error: { stdout: string; stderr: string }) => {
            // The jobs log to stdout, which the message of `execFile` leaves out.
            throw new Error(`run-pipeline failed:\n${error.stdout}\n${error.stderr}`);
          });
          return stdout;
        },
      });
      service.removeAllListeners('exit');
      service.kill();
      await once(service, 'exit');
      await mailbox.close();
      await dropDatabase(database.name);
    },
    { scope: 'worker', timeout: 60_000 },
  ],

  reviewer: [async ({ site }, use) => use(await site.createReviewer()), { scope: 'test' }],

  baseURL: async ({ site }, use) => use(site.url),

  reviewerRequest: async ({ playwright, site, reviewer }, use) => {
    const request = await playwright.request.newContext({
      baseURL: site.url,
      extraHTTPHeaders: { origin: site.url },
    });
    await signIn(request, site.url, reviewer);
    await use(request);
    await request.dispose();
  },

  reviewerPage: async ({ browser, site, reviewer }, use) => {
    const page = await signedInPage(browser, site, reviewer);
    await use(page);
    await page.context().close();
  },
});

export const decisionsOf = (site: Site, indicioId: string) =>
  query<{ decision: string; reason: string; rule_version: number; reviewer_id: string }>(
    site.database.ownerUrl,
    'select decision, reason, rule_version, reviewer_id from review_decisions where indicio_id = $1 order by seq',
    [indicioId],
  );
