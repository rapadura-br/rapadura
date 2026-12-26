/** What a page may show about one cited expense. Every field but the first three may be absent. */
export type Citation = {
  dataset: string;
  rawKey: string;
  recordKey: string;
  /** YYYY-MM-DD, as printed on the document. */
  issueDate: string | null;
  /** Value of the document, never the refunded value. */
  documentValueCents: bigint | null;
  documentUrl: string | null;
  supplierIsIndividual: boolean | null;
  supplierName: string | null;
};

/** Eleven digits in a row, with or without separators: a CPF inside the name of a sole trader. */
const CPF_INSIDE = /(?:[0-9][ ./-]*){11}/;

function officialUrl(value: string | null): string | null {
  const url = value === null ? null : URL.parse(value);
  const official = url?.protocol === 'https:' && url.host === 'www.camara.leg.br' && !url.username && !url.password;
  return official ? url.href : null;
}

function calendarDate(value: string | null): string | null {
  if (value === null || !/^[0-9]{4}-[0-9]{2}-[0-9]{2}$/.test(value)) return null;
  const date = new Date(`${value}T00:00:00Z`);
  return !Number.isNaN(date.getTime()) && date.toISOString().startsWith(value) ? value : null;
}

/**
 * Drop what the page must not show, whatever the producer sent: the name of a person, a CPF, a link outside the Câmara
 * (INV-6, AD-41). The loader applies it before writing, and the public query before answering.
 */
export function publicCitation(citation: Citation): Citation {
  const { supplierIsIndividual, supplierName } = citation;
  return {
    dataset: citation.dataset,
    rawKey: citation.rawKey,
    recordKey: citation.recordKey,
    issueDate: calendarDate(citation.issueDate),
    documentValueCents: citation.documentValueCents,
    documentUrl: officialUrl(citation.documentUrl),
    supplierIsIndividual,
    supplierName:
      supplierIsIndividual === false && supplierName !== null && !CPF_INSIDE.test(supplierName) ? supplierName : null,
  };
}
