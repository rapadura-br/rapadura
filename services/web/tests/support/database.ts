import { fileURLToPath } from 'node:url';
import { drizzle } from 'drizzle-orm/node-postgres';
import { migrate } from 'drizzle-orm/node-postgres/migrator';
import pg from 'pg';

/** Superuser of the throwaway Postgres in infra/compose.test.yaml (`just services-up postgres`). */
const ADMIN_URL =
  process.env.RAPADURA_TEST_DATABASE_URL ?? 'postgres://rapadura:rapadura-test-only@localhost:5433/rapadura_template';
const ROLE_PASSWORD = 'rapadura-test-only';

export type TestDatabase = { name: string; ownerUrl: string; webUrl: string; jobsUrl: string };

function urlFor(database: string, role?: string): string {
  const url = new URL(ADMIN_URL);
  url.pathname = `/${database}`;
  if (role) {
    url.username = role;
    url.password = ROLE_PASSWORD;
  }
  return url.toString();
}

export async function query<Row extends pg.QueryResultRow>(url: string, text: string, values: unknown[] = []) {
  const client = new pg.Client({ connectionString: url });
  await client.connect();
  try {
    return (await client.query<Row>(text, values)).rows;
  } finally {
    await client.end();
  }
}

const identifier = (name: string): string => {
  if (!/^[a-z][a-z0-9_]*$/.test(name)) throw new Error(`invalid database name: ${name}`);
  return `"${name}"`;
};

/** Create the roles of AD-39 and one migrated database that the tests clone. */
export async function prepareTemplate(template: string): Promise<void> {
  for (const role of ['rapadura_web', 'rapadura_jobs']) {
    // Two runners may start together; roles belong to the whole server.
    await query(
      ADMIN_URL,
      `do $$ begin create role ${role} login password '${ROLE_PASSWORD}';
       exception when duplicate_object or unique_violation then null; end $$`,
    );
  }
  await query(ADMIN_URL, `drop database if exists ${identifier(template)} with (force)`);
  await query(ADMIN_URL, `create database ${identifier(template)}`);
  const client = new pg.Client({ connectionString: urlFor(template) });
  await client.connect();
  try {
    await migrate(drizzle(client), { migrationsFolder: fileURLToPath(new URL('../../drizzle', import.meta.url)) });
  } finally {
    await client.end();
  }
}

export async function cloneDatabase(template: string, name: string): Promise<TestDatabase> {
  await dropDatabase(name);
  await query(ADMIN_URL, `create database ${identifier(name)} template ${identifier(template)}`);
  return {
    name,
    ownerUrl: urlFor(name),
    webUrl: urlFor(name, 'rapadura_web'),
    jobsUrl: urlFor(name, 'rapadura_jobs'),
  };
}

export async function dropDatabase(name: string): Promise<void> {
  await query(ADMIN_URL, `drop database if exists ${identifier(name)} with (force)`);
}
