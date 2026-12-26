import { describe, expect, it, vi } from 'vitest';
import { getProfile, listPoliticians } from '../../app/server/db/publication.ts';
import { decisionHistory, saveDecision } from '../../app/server/db/reviews.ts';
import { query } from '../support/database.ts';
import { indicioFactory, politicianId, publish } from '../support/factories/publication.ts';
import { setupHarness } from '../support/services.ts';
import { VITEST_TEMPLATE } from '../support/vitest-global-setup.ts';

const harness = setupHarness('reviews');

async function reviewerId(): Promise<string> {
  const { email } = await harness.reviewer();
  const [row] = await query<{ id: string }>(harness.database.ownerUrl, 'select id from "user" where email = $1', [
    email,
  ]);
  if (!row) throw new Error('reviewer not found');
  return row.id;
}

const stateOf = async (politician: string, indicio: string) =>
  (await getProfile(harness.services.db, politician))?.indicios.find(({ id }) => id === indicio)?.state;

describe('before the first publication', () => {
  it('has no profile, no deputy and nothing to decide', async () => {
    const { db } = harness.services;
    expect(await getProfile(db, politicianId())).toBeNull();
    expect(await listPoliticians(db)).toEqual([]);
    const decision = {
      indicioId: 'a'.repeat(64),
      ruleVersion: 1,
      decision: 'confirmed',
      reason: 'x',
      reviewerId: 'x',
    } as const;
    expect(await saveDecision(db, decision)).toEqual({ ok: false, error: 'not_found' });
  });
});

describe('decisions', () => {
  it('keeps every decision and shows the last one (E03-REQ-05, E03-REQ-08)', async () => {
    const { db } = harness.services;
    const indicio = indicioFactory();
    await publish(harness.database.jobsUrl, { indicios: [indicio] });
    const base = { indicioId: indicio.id, ruleVersion: 1, reviewerId: await reviewerId() };
    expect(await stateOf(indicio.politicianId, indicio.id)).toBe('unverified');

    const first = new Date('2026-12-24T12:00:00Z');
    expect(await saveDecision(db, { ...base, decision: 'confirmed', reason: 'confere' }, first)).toEqual({
      ok: true,
      politicianId: indicio.politicianId,
    });
    expect(await stateOf(indicio.politicianId, indicio.id)).toBe('confirmed');
    // An earlier clock does not matter: the order of saving decides.
    const second = new Date('2026-12-24T11:00:00Z');
    await saveDecision(db, { ...base, decision: 'discarded', reason: 'nota corrigida' }, second);
    expect(await stateOf(indicio.politicianId, indicio.id)).toBe('discarded');

    const history = await decisionHistory(db, [indicio.id]);
    expect(history).toMatchObject([
      { decision: 'discarded', reason: 'nota corrigida', decidedAt: second, ruleVersion: 1 },
      { decision: 'confirmed', reason: 'confere', decidedAt: first, ruleVersion: 1 },
    ]);
  });

  it('refuses an unknown Indício and another rule version without writing (E03-REQ-06)', async () => {
    const { db } = harness.services;
    const indicio = indicioFactory({ ruleVersion: 2 });
    await publish(harness.database.jobsUrl, { indicios: [indicio] });
    const base = { decision: 'confirmed', reason: 'confere', reviewerId: await reviewerId() } as const;
    expect(await saveDecision(db, { ...base, indicioId: 'f'.repeat(64), ruleVersion: 2 })).toMatchObject({
      error: 'not_found',
    });
    for (const ruleVersion of [1, 3]) {
      expect(await saveDecision(db, { ...base, indicioId: indicio.id, ruleVersion })).toMatchObject({ error: 'stale' });
    }
    expect(await decisionHistory(db, [indicio.id])).toEqual([]);
  });

  it('gives concurrent saves one order', async () => {
    const { db } = harness.services;
    const indicio = indicioFactory();
    await publish(harness.database.jobsUrl, { indicios: [indicio] });
    const base = {
      indicioId: indicio.id,
      ruleVersion: 1,
      decision: 'confirmed',
      reviewerId: await reviewerId(),
    } as const;
    const results = await Promise.all(
      Array.from({ length: 8 }, (_, index) => saveDecision(db, { ...base, reason: `motivo ${index}` })),
    );
    expect(results.every(({ ok }) => ok)).toBe(true);
    expect(await decisionHistory(db, [indicio.id])).toHaveLength(8);
  });

  it('waits for the lock, then judges the publication that is current by then', async () => {
    const { db } = harness.services;
    const indicio = indicioFactory();
    await publish(harness.database.jobsUrl, { runId: '20261224T040000Z-aaaa', indicios: [indicio] });
    const reviewer = await reviewerId();
    const { default: pg } = await import('pg');
    const loader = new pg.Client({ connectionString: harness.database.jobsUrl });
    await loader.connect();
    await loader.query('begin');
    const { REVIEW_LOCK } = await import('../../app/server/db/reviews.ts');
    await loader.query('select pg_advisory_xact_lock($1)', [REVIEW_LOCK]);
    await loader.query('update indicios set rule_version = 2 where id = $1', [indicio.id]);
    const save = saveDecision(db, {
      indicioId: indicio.id,
      ruleVersion: 1,
      decision: 'confirmed',
      reason: 'confere',
      reviewerId: reviewer,
    });
    // The save is really waiting for the lock, not just slow.
    await vi.waitFor(async () => {
      const waiting = await query(
        harness.database.ownerUrl,
        `select 1 from pg_locks l join pg_database d on d.oid = l.database
         where l.locktype = 'advisory' and not l.granted and d.datname = current_database()`,
      );
      expect(waiting).toHaveLength(1);
    });
    await loader.query('commit');
    await loader.end();
    expect(await save).toEqual({ ok: false, error: 'stale' });
  });
});

describe('publication', () => {
  it('returns to "não verificado" when the rule changes, whatever the signal says (AD-35)', async () => {
    const { db } = harness.services;
    const indicio = indicioFactory();
    await publish(harness.database.jobsUrl, { runId: '20261224T050000Z-0001', indicios: [indicio] });
    const decision = {
      indicioId: indicio.id,
      decision: 'discarded',
      reason: 'ok',
      reviewerId: await reviewerId(),
    } as const;
    await saveDecision(db, { ...decision, ruleVersion: 1 });
    await publish(harness.database.jobsUrl, {
      runId: '20261224T060000Z-0002',
      indicios: [{ ...indicio, ruleVersion: 2, needsRereview: false }],
    });
    expect(await stateOf(indicio.politicianId, indicio.id)).toBe('unverified');
    await saveDecision(db, { ...decision, ruleVersion: 2, decision: 'confirmed' });
    await publish(harness.database.jobsUrl, {
      runId: '20261224T070000Z-0003',
      indicios: [{ ...indicio, ruleVersion: 2, needsRereview: true }],
    });
    expect(await stateOf(indicio.politicianId, indicio.id)).toBe('confirmed');
  });

  it('keeps the history of an Indício that left the publication', async () => {
    const { db } = harness.services;
    const indicio = indicioFactory();
    await publish(harness.database.jobsUrl, { runId: '20261224T080000Z-0004', indicios: [indicio] });
    await saveDecision(db, {
      indicioId: indicio.id,
      ruleVersion: 1,
      decision: 'confirmed',
      reason: 'confere',
      reviewerId: await reviewerId(),
    });
    await publish(harness.database.jobsUrl, { runId: '20261224T090000Z-0005', politicians: [indicio.politicianId] });
    await query(harness.database.jobsUrl, `delete from publication_runs where run_id = '20261224T080000Z-0004'`);
    expect((await getProfile(db, indicio.politicianId))?.indicios).toEqual([]);
    expect(await decisionHistory(db, [indicio.id])).toHaveLength(1);
  });

  it('lists every deputy, with and without an Indício, and counts by state', async () => {
    const { db } = harness.services;
    const [busy, clean] = [politicianId(), politicianId()];
    const found = [1, 2, 3].map(() => indicioFactory({ politicianId: busy }));
    await publish(harness.database.jobsUrl, { runId: '20261224T100000Z-0006', politicians: [clean], indicios: found });
    const base = { ruleVersion: 1, reason: 'ok', reviewerId: await reviewerId() };
    await saveDecision(db, { ...base, indicioId: found[0]?.id ?? '', decision: 'confirmed' });
    await saveDecision(db, { ...base, indicioId: found[1]?.id ?? '', decision: 'confirmed' });
    await saveDecision(db, { ...base, indicioId: found[1]?.id ?? '', decision: 'discarded' });
    const listed = await listPoliticians(db);
    expect(listed).toHaveLength(2);
    expect(listed).toContainEqual(
      expect.objectContaining({ politicianId: busy, unverified: 1, confirmed: 1, discarded: 1 }),
    );
    expect(listed).toContainEqual(
      expect.objectContaining({ politicianId: clean, unverified: 0, confirmed: 0, discarded: 0 }),
    );
  });
});

describe('least privilege (AD-34, AD-39)', () => {
  const denied = /permission denied|append-only/;

  it.each([
    `update review_decisions set reason = 'x'`,
    'delete from review_decisions',
    'truncate review_decisions',
    `insert into politicians values ('x', 'y')`,
    'delete from publication_runs',
    'create table intruder (id int)',
    'drop table evidence',
    'delete from "user"',
  ])('refuses the site role: %s', async (statement) => {
    await expect(query(harness.database.webUrl, statement)).rejects.toThrow(/permission denied|must be owner/);
  });

  it.each([
    'select reason from review_decisions',
    'select reviewer_id from review_decisions',
    'select * from review_decisions',
    'insert into review_decisions (indicio_id) values (null)',
    'select * from "user"',
    'select * from session',
    'select * from two_factor',
  ])('refuses the jobs role: %s', async (statement) => {
    await expect(query(harness.database.jobsUrl, statement)).rejects.toThrow('permission denied');
  });

  it('lets nobody choose the order of a decision', async () => {
    const { db } = harness.services;
    const indicio = indicioFactory();
    await publish(harness.database.jobsUrl, { runId: '20261224T100000Z-0006', indicios: [indicio] });
    const reviewer = await reviewerId();
    const [forged] = await query<{ seq: string }>(
      harness.database.webUrl,
      `insert into review_decisions (seq, indicio_id, rule_version, decision, decided_at, reason, reviewer_id,
         politician_id, rule_id, publication_run_id) overriding system value
       values (9223372036854775807, $1, 1, 'confirmed', now(), 'x', $2, 'p', 'r', 'run') returning seq`,
      [indicio.id, reviewer],
    );
    expect(Number(forged?.seq)).toBeLessThan(1_000_000);
    const correction = { indicioId: indicio.id, ruleVersion: 1, decision: 'discarded', reason: 'ok' } as const;
    await saveDecision(db, { ...correction, reviewerId: reviewer });
    expect(await stateOf(indicio.politicianId, indicio.id)).toBe('discarded');
  });

  it('gives no role the right to create temporary tables', async () => {
    // Read from the template: a clone does not inherit database privileges.
    const [row] = await query<{ web: boolean; jobs: boolean }>(
      harness.database.ownerUrl,
      `select has_database_privilege('rapadura_web', $1, 'TEMPORARY') as web,
              has_database_privilege('rapadura_jobs', $1, 'TEMPORARY') as jobs`,
      [VITEST_TEMPLATE],
    );
    expect(row).toEqual({ web: false, jobs: false });
  });

  it('refuses to change the history even for the owner', async () => {
    await expect(query(harness.database.ownerUrl, 'delete from review_decisions')).rejects.toThrow(denied);
    await expect(query(harness.database.ownerUrl, `update review_decisions set reason = 'x'`)).rejects.toThrow(denied);
  });

  it('refuses a surname-only match in the publication (INV-4)', async () => {
    const insert = `insert into indicios values ('20261224T100000Z-0006', 'x', 'y', 'r', 1, 'LOW', 'SURNAME_ONLY', false)`;
    await expect(query(harness.database.jobsUrl, insert)).rejects.toThrow('indicios_direct_match');
  });
});
