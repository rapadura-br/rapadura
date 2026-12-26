import type { Citation } from '../server/db/citation.ts';

const REAIS = new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL' });

/** Exact for any int64: the amount never passes through a floating-point number. */
export function formatCents(cents: bigint): string {
  const digits = (cents < 0n ? -cents : cents).toString().padStart(3, '0');
  return REAIS.format(
    `${cents < 0n ? '-' : ''}${digits.slice(0, -2)}.${digits.slice(-2)}` as Intl.StringNumericLiteral,
  );
}

const formatDate = (date: string): string => date.split('-').reverse().join('/');

/** One cited expense. A field the publication does not have is left out, never guessed. */
export function CitationItem({ citation }: { citation: Citation }) {
  const { issueDate, documentValueCents, documentUrl, supplierIsIndividual, supplierName } = citation;
  const supplier = supplierIsIndividual ? 'pessoa física' : supplierName;
  return (
    <li>
      {(issueDate || documentValueCents !== null || supplier) && (
        <dl>
          {issueDate && (
            <>
              <dt>Data do documento</dt>
              <dd>
                <time dateTime={issueDate}>{formatDate(issueDate)}</time>
              </dd>
            </>
          )}
          {documentValueCents !== null && (
            <>
              <dt>Valor do documento</dt>
              <dd>{formatCents(documentValueCents)}</dd>
            </>
          )}
          {supplier && (
            <>
              <dt>Fornecedor</dt>
              <dd>{supplier}</dd>
            </>
          )}
        </dl>
      )}
      {documentUrl && (
        <p>
          <a href={documentUrl} rel="noreferrer">
            Ver o documento no site da Câmara
          </a>
        </p>
      )}
      <p>
        Fonte: <code>{citation.dataset}</code>, registro <code>{citation.recordKey}</code>, arquivo{' '}
        <code>{citation.rawKey}</code>
      </p>
    </li>
  );
}
