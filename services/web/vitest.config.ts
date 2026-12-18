import { defineConfig } from 'vitest/config';

export default defineConfig({
  test: {
    include: ['tests/unit/**/*.test.ts', 'app/**/*.test.ts'],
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
