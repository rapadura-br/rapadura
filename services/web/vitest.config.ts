import { defineConfig } from 'vitest/config';

export default defineConfig({
  test: {
    include: ['tests/{unit,integration}/**/*.test.ts', 'app/**/*.test.ts'],
    // The integration tests need Postgres: `just services-up postgres`.
    globalSetup: './tests/support/vitest-global-setup.ts',
    reporters: process.env.CI ? ['default', 'junit'] : ['default'],
    outputFile: { junit: 'test-results/junit-vitest.xml' },
    coverage: {
      provider: 'v8',
      // Coverage gate (80%, test design) applies to the server core, not to test support.
      include: ['app/server/**/*.ts'],
      exclude: ['app/server/**/*.test.ts'],
      reporter: ['text', 'cobertura'],
      reportsDirectory: 'coverage',
      thresholds: { lines: 80 },
    },
  },
});
