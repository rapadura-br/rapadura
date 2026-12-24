import { type ActionFunctionArgs, data, redirect } from 'react-router';
import { findReviewer } from '../../server/auth/reviewer.ts';
import { getServices } from '../../server/context.ts';
import { saveDecision } from '../../server/db/reviews.ts';
import { parseDecision } from '../../server/http/decision-request.ts';

const REFUSALS = {
  UNAUTHENTICATED: [401, 'Sua sessão terminou. Entre de novo em /entrar.'],
  INVALID_ORIGIN: [403, 'O pedido não veio deste site.'],
  INVALID_DECISION: [400, 'A decisão precisa de um motivo de até 2.000 caracteres.'],
  NOT_FOUND: [404, 'Este Indício não está mais na publicação.'],
  STALE_RULE_VERSION: [409, 'A Regra mudou desde que a página abriu. Recarregue a página e confira de novo.'],
} as const;

/** JSON for a client, a sentence for a browser form. Every text is ours: nothing of the request is echoed. */
function refuse(code: keyof typeof REFUSALS, fromForm: boolean): Response {
  const [status, message] = REFUSALS[code];
  if (!fromForm) return Response.json({ code }, { status });
  return new Response(`${message}\n\nNada foi gravado. Volte à página anterior para tentar de novo.\n`, {
    status,
    headers: { 'Content-Type': 'text/plain; charset=utf-8' },
  });
}

export function loader() {
  throw data(null, { status: 404 });
}

export async function action({ context, request }: ActionFunctionArgs) {
  const { auth, config, db } = getServices(context);
  const fromForm = !request.headers.get('content-type')?.startsWith('application/json');
  const reviewer = await findReviewer(auth, db, request.headers);
  if (!reviewer) return refuse('UNAUTHENTICATED', fromForm);
  if (request.method !== 'POST') return new Response(null, { status: 405 });
  if (request.headers.get('origin') !== config.origin) return refuse('INVALID_ORIGIN', fromForm);
  const input = await parseDecision(request);
  if (!input) return refuse('INVALID_DECISION', fromForm);

  const result = await saveDecision(db, { ...input, reviewerId: reviewer.id });
  if (!result.ok) return refuse(result.error === 'stale' ? 'STALE_RULE_VERSION' : 'NOT_FOUND', fromForm);
  if (fromForm) return redirect(`/review/politicos/${encodeURIComponent(result.politicianId)}`, 303);
  return Response.json({ indicioId: input.indicioId, decision: input.decision }, { status: 201 });
}
