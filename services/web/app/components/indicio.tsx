import type { ReactNode } from 'react';
import type { PublishedIndicio } from '../server/db/publication.ts';
import type { ReviewState } from '../server/db/review-state.ts';
import { CitationItem } from './citation.tsx';

export const STATE_LABEL: Record<ReviewState, string> = {
  unverified: 'não verificado',
  confirmed: 'confirmado',
  discarded: 'descartado',
};

const STATE_MEANING: Record<ReviewState, string> = {
  unverified: 'Um programa encontrou este ponto. Nenhuma pessoa conferiu ainda.',
  confirmed: 'Uma pessoa conferiu que o achado corresponde aos registros citados. Isso não prova irregularidade.',
  discarded: 'Uma pessoa conferiu e descartou este ponto.',
};

const RULE_TEXT: Record<string, string> = {
  ceap_invalid_supplier_document: 'O CNPJ ou CPF do fornecedor informado na despesa tem dígito verificador inválido.',
};

export function IndicioCard({ indicio, children }: { indicio: PublishedIndicio; children?: ReactNode }) {
  return (
    <article data-testid="indicio-card" data-indicio-id={indicio.id}>
      <h2>Algo a checar</h2>
      <p>{RULE_TEXT[indicio.ruleId] ?? 'Uma Regra apontou este registro.'}</p>
      <p>
        Revisão: <strong data-testid="indicio-review-label">{STATE_LABEL[indicio.state]}</strong>.{' '}
        {STATE_MEANING[indicio.state]}
      </p>
      <p>
        Regra <code>{indicio.ruleId}</code>, versão {indicio.ruleVersion}
      </p>
      <h3>Registros citados</h3>
      <ul data-testid="indicio-evidence-list">
        {indicio.evidence.map((citation) => (
          <CitationItem key={`${citation.dataset}:${citation.rawKey}:${citation.recordKey}`} citation={citation} />
        ))}
      </ul>
      {children}
    </article>
  );
}
