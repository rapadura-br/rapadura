// just web::reset-reviewer --email pessoa@exemplo.org
import { parseArgs } from 'node:util';
import { resetReviewer } from '../app/server/auth/enrollment.ts';
import { runReviewerCommand } from './reviewer-command.ts';

const { values } = parseArgs({ options: { email: { type: 'string' }, json: { type: 'boolean', default: false } } });
const { email, json } = values;
if (!email) {
  process.stderr.write('usage: reset-reviewer --email <email> [--json]\n');
  process.exit(1);
}
await runReviewerCommand('reset_reviewer', (auth, db, ask) => resetReviewer(auth, db, { email }, ask), json);
