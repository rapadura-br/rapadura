import { execFileSync } from 'node:child_process';
import { prepareTemplate } from './database.ts';

export const PLAYWRIGHT_TEMPLATE = 'web_template_playwright';

/** Build the service once and migrate the database that each worker clones (site-fixture.ts). */
export default async function globalSetup(): Promise<void> {
  execFileSync('pnpm', ['exec', 'react-router', 'build'], { stdio: ['ignore', 'ignore', 'inherit'] });
  await prepareTemplate(PLAYWRIGHT_TEMPLATE);
}
