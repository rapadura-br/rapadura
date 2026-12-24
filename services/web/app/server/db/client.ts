import { drizzle, type NodePgDatabase } from 'drizzle-orm/node-postgres';
import pg from 'pg';
import * as schema from './schema.ts';

export type Database = NodePgDatabase<typeof schema>;

export type Connection = { readonly db: Database; close(): Promise<void> };

export function connect(databaseUrl: string, onIdleError: (error: Error) => void = () => {}): Connection {
  const pool = new pg.Pool({
    connectionString: databaseUrl,
    max: 10,
    connectionTimeoutMillis: 5_000,
    statement_timeout: 10_000,
  });
  // Without a listener, a dropped idle connection would end the process.
  pool.on('error', onIdleError);
  return { db: drizzle(pool, { schema }), close: () => pool.end() };
}

/** A single connection, for jobs that hold a session lock. */
export async function connectOnce(databaseUrl: string): Promise<Connection> {
  const client = new pg.Client({ connectionString: databaseUrl, connectionTimeoutMillis: 5_000 });
  // The next query reports a lost connection; without a listener it would end the process here.
  client.on('error', () => {});
  await client.connect();
  return { db: drizzle(client, { schema }), close: () => client.end() };
}
