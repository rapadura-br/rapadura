// just web::create-reviewer --name "Nome" --email pessoa@exemplo.org
import { parseArgs } from 'node:util';
import { createReviewer } from '../app/server/auth/enrollment.ts';
import { runReviewerCommand } from './reviewer-command.ts';

const { values } = parseArgs({
  options: { name: { type: 'string' }, email: { type: 'string' }, json: { type: 'boolean', default: false } },
});
const { name, email, json } = values;
if (!name || !email) {
  process.stderr.write('usage: create-reviewer --name <name> --email <email> [--json]\n');
  process.exit(1);
}
await runReviewerCommand('create_reviewer', (auth, db, ask) => createReviewer(auth, db, { name, email }, ask), json);
