import { data, type LoaderFunctionArgs, useLoaderData } from 'react-router';
import { IndicioCard, STATE_LABEL } from '../../components/indicio.tsx';
import { Mandate, politicianName } from '../../components/mandate.tsx';
import { SignOut } from '../../components/sign-out.tsx';
import { getServices, requireReviewer } from '../../server/context.ts';
import { getProfile } from '../../server/db/publication.ts';
import { decisionHistory } from '../../server/db/reviews.ts';

export async function loader({ context, params, request }: LoaderFunctionArgs) {
  const reviewer = await requireReviewer(context, request);
  const { db } = getServices(context);
  const profile = await getProfile(db, params.politicianId ?? '');
  if (!profile) throw data(null, { status: 404 });
  const history = await decisionHistory(
    db,
    profile.indicios.map(({ id }) => id),
  );
  return { reviewer: reviewer.name, ...profile, history };
}

export default function ReviewPolitician() {
  const { reviewer, indicios, history, ...politician } = useLoaderData<typeof loader>();
  const name = politicianName(politician);
  return (
    <>
      <title>{`Revisão de ${name} | Rapadura`}</title>
      <h1>Revisão de {name}</h1>
      <SignOut reviewer={reviewer} />
      <p>
        <a href="/review">Todos os parlamentares</a>
      </p>
      <Mandate politician={politician} />
      {indicios.length === 0 && <p>Nenhum Indício nas Regras atuais.</p>}
      {indicios.map((indicio) => {
        const decisions = history.filter(({ indicioId }) => indicioId === indicio.id);
        return (
          <IndicioCard key={indicio.id} indicio={indicio}>
            <form method="post" action="/review/decisions">
              <input type="hidden" name="indicioId" value={indicio.id} />
              <input type="hidden" name="ruleVersion" value={indicio.ruleVersion} />
              <label htmlFor={`reason-${indicio.id}`}>Motivo (só revisores veem)</label>
              <textarea id={`reason-${indicio.id}`} name="reason" maxLength={2000} required />
              <button type="submit" name="decision" value="confirm" data-testid="review-confirm">
                Confirmar
              </button>{' '}
              <button type="submit" name="decision" value="discard" data-testid="review-discard">
                Descartar
              </button>
            </form>
            {decisions.length > 0 && (
              <>
                <h3>Histórico</h3>
                <ol data-testid="review-history">
                  {decisions.map((entry) => (
                    <li key={entry.seq}>
                      {STATE_LABEL[entry.decision]} por {entry.reviewer} em{' '}
                      <time dateTime={entry.decidedAt.toISOString()}>{entry.decidedAt.toISOString()}</time>, Regra
                      versão {entry.ruleVersion}: {entry.reason}
                    </li>
                  ))}
                </ol>
              </>
            )}
          </IndicioCard>
        );
      })}
    </>
  );
}
