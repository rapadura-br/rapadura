import { z } from 'zod';

const MAX_REASON = 2_000;

const schema = z.strictObject({
  indicioId: z.string().regex(/^[0-9a-f]{64}$/),
  ruleVersion: z.coerce.number().int().min(1).max(2_147_483_647),
  decision: z.enum(['confirm', 'discard']).transform((value) => (value === 'confirm' ? 'confirmed' : 'discarded')),
  // Postgres refuses NUL in text; as a bad request it never gets there.
  reason: z
    .string()
    .trim()
    .min(1)
    .max(MAX_REASON)
    .refine((value) => !value.includes('\0')),
});

export type DecisionRequest = z.infer<typeof schema>;

/** The body of `POST /review/decisions`, from a form or from JSON. Null when it is not valid. */
export async function parseDecision(request: Request): Promise<DecisionRequest | null> {
  try {
    const json = request.headers.get('content-type')?.startsWith('application/json');
    const body: unknown = json ? await request.json() : Object.fromEntries(await request.formData());
    return schema.safeParse(body).data ?? null;
  } catch {
    return null;
  }
}
