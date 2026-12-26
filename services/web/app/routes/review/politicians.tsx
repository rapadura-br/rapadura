import { type LoaderFunctionArgs, useLoaderData } from 'react-router';
import { politicianName } from '../../components/mandate.tsx';
import { SignOut } from '../../components/sign-out.tsx';
import { getServices, requireReviewer } from '../../server/context.ts';
import { listPoliticians } from '../../server/db/publication.ts';

export async function loader({ context, request }: LoaderFunctionArgs) {
  const reviewer = await requireReviewer(context, request);
  return { reviewer: reviewer.name, politicians: await listPoliticians(getServices(context).db) };
}

export default function ReviewPoliticians() {
  const { reviewer, politicians } = useLoaderData<typeof loader>();
  return (
    <>
      <title>Revisão | Rapadura</title>
      <h1>Revisão</h1>
      <SignOut reviewer={reviewer} />
      <table>
        <thead>
          <tr>
            <th scope="col">Parlamentar</th>
            <th scope="col">Partido e UF</th>
            <th scope="col">Não verificados</th>
            <th scope="col">Confirmados</th>
            <th scope="col">Descartados</th>
          </tr>
        </thead>
        <tbody>
          {politicians.map((politician) => (
            <tr key={politician.politicianId} data-testid="review-politician">
              <th scope="row">
                <a href={`/review/politicos/${encodeURIComponent(politician.politicianId)}`}>
                  {politicianName(politician)}
                </a>
              </th>
              <td>{[politician.party, politician.state].filter(Boolean).join('-')}</td>
              <td>{politician.unverified}</td>
              <td>{politician.confirmed}</td>
              <td>{politician.discarded}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </>
  );
}
