// just web::export-decisions [--now]
import { readFileSync } from 'node:fs';
import { parseArgs } from 'node:util';
import { exportDecisions } from '../app/server/jobs/export-decisions.ts';
import { runJob } from './job-command.ts';

await runJob('export_decisions', (resources) => {
  const { values } = parseArgs({ options: { now: { type: 'boolean', default: false } } });
  const { version } = JSON.parse(readFileSync(new URL('../package.json', import.meta.url), 'utf8')) as {
    version: string;
  };
  return exportDecisions({ ...resources, producerVersion: version, now: values.now });
});
