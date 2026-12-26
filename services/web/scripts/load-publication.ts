// just web::load-publication
import { loadPublication } from '../app/server/jobs/load-publication.ts';
import { runJob } from './job-command.ts';

await runJob('load_publication', loadPublication);
