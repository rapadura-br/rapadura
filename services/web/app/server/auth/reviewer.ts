import { and, eq, gt } from 'drizzle-orm';
import type { Database } from '../db/client.ts';
import { session, user } from '../db/schema.ts';
import type { Auth } from './auth.ts';

export type Reviewer = { id: string; name: string };

/**
 * The reviewer of a request, or null (AD-37). The library checks the signed cookie; the second query reads the session
 * and the enrollment from Postgres, so a revoked session or a disabled second factor counts at once.
 */
export async function findReviewer(auth: Auth, db: Database, headers: Headers): Promise<Reviewer | null> {
  const current = await auth.api.getSession({ headers, query: { disableCookieCache: true } });
  if (!current) return null;
  const [reviewer] = await db
    .select({ id: user.id, name: user.name })
    .from(session)
    .innerJoin(user, eq(user.id, session.userId))
    .where(
      and(eq(session.token, current.session.token), gt(session.expiresAt, new Date()), eq(user.twoFactorEnabled, true)),
    );
  return reviewer ?? null;
}
