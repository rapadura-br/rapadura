import { mergeTests } from '@playwright/test';
import { log } from '@seontechnologies/playwright-utils';
import { test as apiRequestFixture } from '@seontechnologies/playwright-utils/api-request/fixtures';
import { test as interceptFixture } from '@seontechnologies/playwright-utils/intercept-network-call/fixtures';
import { test as networkErrorFixture } from '@seontechnologies/playwright-utils/network-error-monitor/fixtures';
import { test as recurseFixture } from '@seontechnologies/playwright-utils/recurse/fixtures';
import { test as siteFixture } from './site-fixture.ts';

/** For specs without a browser: the network fixtures below always open a page, and the `api` job has no Chromium. */
export const apiTest = mergeTests(apiRequestFixture, recurseFixture, siteFixture);

/** The single entry point every browser spec imports `test` from. */
export const test = mergeTests(apiTest, interceptFixture, networkErrorFixture);

export { expect } from '@playwright/test';
export { log };
