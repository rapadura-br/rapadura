import { runBurnIn } from '@seontechnologies/playwright-utils/burn-in';

await runBurnIn({
  configPath: 'tests/config/.burn-in.config.ts',
  baseBranch: process.env.BURN_IN_BASE_BRANCH ?? 'main',
});
