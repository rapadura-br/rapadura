import { data, type LoaderFunctionArgs, useLoaderData } from 'react-router';
import { IndicioCard } from '../components/indicio.tsx';
import { getServices } from '../server/context.ts';
import { getProfile } from '../server/db/publication.ts';

export async function loader({ context, params }: LoaderFunctionArgs) {
  const profile = await getProfile(getServices(context).db, params.politicianId ?? '');
  if (!profile) throw data(null, { status: 404 });
  return profile;
}

export default function PoliticianProfile() {
  const { politicianId, indicios } = useLoaderData<typeof loader>();
  return (
    <>
      <title>{`${politicianId} | Rapadura`}</title>
      <h1>Parlamentar {politicianId}</h1>
      {indicios.length === 0 ? (
        <p>
          Nenhum Indício nas Regras atuais. As Regras cobrem só parte dos gastos, e isto não é um atestado sobre o
          parlamentar.
        </p>
      ) : (
        <p>Um Indício é algo a checar. Ele não prova irregularidade nem crime.</p>
      )}
      {indicios.map((indicio) => (
        <IndicioCard key={indicio.id} indicio={indicio} />
      ))}
    </>
  );
}
