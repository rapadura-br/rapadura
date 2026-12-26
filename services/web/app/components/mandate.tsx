import type { Politician } from '../server/db/publication.ts';

/** The name the Câmara reports. Without one, the public id. */
export const politicianName = ({ deputyName, politicianId }: Politician): string => deputyName ?? politicianId;

export function Mandate({ politician }: { politician: Politician }) {
  const { politicianId, party, state } = politician;
  return (
    <div data-testid="politician-mandate">
      <p>
        Cadastro na Câmara: <code>{politicianId}</code>
      </p>
      {party && <p>Partido informado pela Câmara: {party}</p>}
      {state && <p>UF informada pela Câmara: {state}</p>}
      {party && <p>A fonte traz um só partido por parlamentar. Ele pode não ser o da data de cada despesa.</p>}
    </div>
  );
}
