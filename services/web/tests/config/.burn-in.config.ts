import type { BurnInConfig } from '@seontechnologies/playwright-utils/burn-in';

// Burn-in for changed Playwright specs on PRs (ci-burn-in.md): flakiness is caught before merge, not after.
const config: BurnInConfig = {
  skipBurnInPatterns: ['**/config/**', '**/*.md', '**/README*', '**/unit/**'],
  testPatterns: ['**/*.spec.ts'],
  burnInTestPercentage: 1,
  burnIn: { repeatEach: 5, retries: 0 },
};

export default config;
