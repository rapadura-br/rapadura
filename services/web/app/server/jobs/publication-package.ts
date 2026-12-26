import { mkdtemp, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { DuckDBInstance } from '@duckdb/node-api';
import {
  messageDescriptor,
  type Package,
  PackageIntegrityError,
  type ParquetElement,
  schemaFits,
} from '@rapadura/contracts';
import { type Citation, publicCitation } from '../db/citation.ts';
import type { PublicationRows } from '../db/publication-load.ts';

/** Row messages of the publication, contracts/proto/rapadura/publication/v1. */
export const POLITICIAN = 'rapadura.publication.v1.Politician';
export const INDICIO = 'rapadura.publication.v1.Indicio';

/** The package is intact, but its rows break a rule of the contract. */
export class InvalidPublicationError extends Error {
  override name = 'InvalidPublicationError';
  /** The broken rule, never the data. Logs carry an error's code and leave its message out. */
  readonly code: string;

  constructor(rule: string) {
    super(rule);
    this.code = rule;
  }
}

/** An optional field is null when empty, and undefined when the package is older than the field. */
type Optional<T> = T | null | undefined;

type PoliticianRow = {
  politician_id: string;
  deputy_name: Optional<string>;
  party: Optional<string>;
  state: Optional<string>;
};

type IndicioRow = {
  id: string;
  politician_id: string;
  rule_id: string;
  rule_version: number;
  severity: string;
  match_basis: string;
  needs_rereview: boolean;
  evidence: {
    dataset: string;
    raw_key: string;
    record_key: string;
    issue_date: Optional<string>;
    /** DuckDB gives an int64 as text, which keeps every digit. */
    document_value_cents: Optional<string>;
    document_url: Optional<string>;
    supplier_is_individual: Optional<boolean>;
    supplier_name: Optional<string>;
  }[];
};

/** Rows of one message, once its columns fit the contract and its count matches the manifest (AD-14, AD-30, AD-36). */
async function readRows<Row>(source: Package, message: string): Promise<Row[]> {
  const directory = await mkdtemp(join(tmpdir(), 'rapadura-'));
  try {
    const path = join(directory, 'rows.parquet');
    await writeFile(path, await source.read(message));
    const instance = await DuckDBInstance.create(':memory:');
    const connection = await instance.connect();
    const read = async (query: string) => (await connection.runAndReadAll(query, [path])).getRowObjectsJson();
    try {
      const elements = await read(
        `select name, type, repetition_type as repetition, coalesce(num_children, 0)::integer as children,
           converted_type as "convertedType" from parquet_schema($1)`,
      ).catch((error: unknown) => {
        throw new PackageIntegrityError(`${message} is not a Parquet file`, { cause: error });
      });
      if (!schemaFits(elements as unknown as ParquetElement[], messageDescriptor(message))) {
        throw new PackageIntegrityError(`the columns of ${message} do not fit the contract`);
      }
      const rows = await read('select * from read_parquet($1)');
      if (BigInt(rows.length) !== source.files.find((file) => file.message === message)?.rowCount) {
        throw new PackageIntegrityError(`the row count of ${message} differs from the manifest`);
      }
      return rows as Row[];
    } finally {
      connection.closeSync();
      instance.closeSync();
    }
  } finally {
    await rm(directory, { recursive: true, force: true });
  }
}

const isBlank = (text: string): boolean => text.trim() === '';

function toCitations(evidence: IndicioRow['evidence']): Citation[] {
  const citations = evidence.map((row) =>
    publicCitation({
      dataset: row.dataset,
      rawKey: row.raw_key,
      recordKey: row.record_key,
      issueDate: row.issue_date ?? null,
      documentValueCents: row.document_value_cents == null ? null : BigInt(row.document_value_cents),
      documentUrl: row.document_url ?? null,
      supplierIsIndividual: row.supplier_is_individual ?? null,
      supplierName: row.supplier_name ?? null,
    }),
  );
  // One citation per record, even if the package repeats it.
  const byRecord = new Map(
    citations.map((citation) => [JSON.stringify([citation.dataset, citation.rawKey, citation.recordKey]), citation]),
  );
  return [...byRecord.values()];
}

/** A finding a reader could check: tied to the deputy by the registration, with the origin of every citation. */
const isTraceable = ({ match_basis, evidence }: IndicioRow): boolean =>
  match_basis === 'DIRECT_ID' &&
  evidence.length > 0 &&
  evidence.every((row) => !isBlank(row.dataset) && !isBlank(row.raw_key) && !isBlank(row.record_key));

/**
 * What the site may store of a publication. A finding that is not traceable is withheld and counted (INV-1, INV-4). A
 * row that breaks the contract refuses the whole package.
 */
export async function readPublication(source: Package): Promise<PublicationRows & { withheld: number }> {
  const politicians = (await readRows<PoliticianRow>(source, POLITICIAN)).map((row) => ({
    politicianId: row.politician_id,
    deputyName: row.deputy_name ?? null,
    party: row.party ?? null,
    state: row.state ?? null,
  }));
  const known = new Set(politicians.map(({ politicianId }) => politicianId));
  if (known.size !== politicians.length) throw new InvalidPublicationError('two rows for one deputy');
  if ([...known].some(isBlank)) throw new InvalidPublicationError('deputy without id');

  const rows = await readRows<IndicioRow>(source, INDICIO);
  if (new Set(rows.map(({ id }) => id)).size !== rows.length)
    throw new InvalidPublicationError('two rows for one Indício');
  for (const row of rows) {
    if (!/^[0-9a-f]{64}$/.test(row.id)) throw new InvalidPublicationError('invalid Indício id');
    if (!known.has(row.politician_id)) throw new InvalidPublicationError('Indício of an unknown deputy');
    if (isBlank(row.rule_id) || row.rule_version < 1)
      throw new InvalidPublicationError('Indício without a rule version');
  }
  const traceable = rows.filter(isTraceable);
  return {
    politicians,
    indicios: traceable.map((row) => ({
      id: row.id,
      politicianId: row.politician_id,
      ruleId: row.rule_id,
      ruleVersion: row.rule_version,
      severity: row.severity,
      matchBasis: row.match_basis,
      needsRereview: row.needs_rereview,
      evidence: toCitations(row.evidence),
    })),
    withheld: rows.length - traceable.length,
  };
}
