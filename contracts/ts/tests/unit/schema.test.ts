import { describe, expect, it } from 'vitest';
import { messageDescriptor, type ParquetElement, schemaFits } from '../../src/index.ts';

const INDICIO = messageDescriptor('rapadura.publication.v1.Indicio');

const text = (name: string, repetition = 'REQUIRED'): ParquetElement => ({
  name,
  type: 'BYTE_ARRAY',
  repetition,
  children: 0,
  convertedType: 'UTF8',
});
const number = (name: string, type: string, repetition = 'REQUIRED', convertedType: string | null = null) => ({
  name,
  type,
  repetition,
  children: 0,
  convertedType,
});
const group = (name: string, children: number, repetition = 'REQUIRED', convertedType: string | null = null) => ({
  name,
  type: null,
  repetition,
  children,
  convertedType,
});

/** The minimal contract of AD-17, as pyarrow writes it. */
const CORE = [text('dataset'), text('raw_key'), text('record_key')];
const BEFORE = [text('id'), text('politician_id'), text('rule_id'), number('rule_version', 'INT32'), text('severity')];
const AFTER = [text('match_basis'), number('needs_rereview', 'BOOLEAN')];

const indicio = (
  evidence: ParquetElement[] = CORE,
  columns: { before?: ParquetElement[]; more?: ParquetElement[] } = {},
) => {
  const { before = BEFORE, more = [] } = columns;
  return [
    group('schema', before.length + 1 + AFTER.length + more.length),
    ...before,
    group('evidence', 1, 'REQUIRED', 'LIST'),
    group('list', 1, 'REPEATED'),
    group('element', evidence.length),
    ...evidence,
    ...AFTER,
    ...more,
  ];
};

describe('messageDescriptor', () => {
  it('refuses a message outside the contracts', () => {
    expect(() => messageDescriptor('rapadura.publication.v1.Unknown')).toThrow(RangeError);
  });
});

describe('schemaFits (AD-14, AD-36)', () => {
  it.each([
    ['the minimal contract', indicio()],
    ['some optional fields', indicio([...CORE, text('issue_date', 'OPTIONAL')])],
    ['an optional field sent as required', indicio([...CORE, text('issue_date')])],
    ['another writer', indicio([...CORE, number('document_value_cents', 'INT64', 'OPTIONAL', 'INT_64')])],
    ['a later optional column', indicio(CORE, { more: [number('later', 'DOUBLE', 'OPTIONAL')] })],
    ['a later optional field inside evidence', indicio([...CORE, number('later', 'DOUBLE', 'OPTIONAL')])],
    ['another order', indicio([...CORE].reverse(), { before: [...BEFORE].reverse() })],
  ])('accepts %s', (_name, elements) => {
    expect(schemaFits(elements, INDICIO)).toBe(true);
  });

  it.each([
    ['a required column is missing', indicio(CORE, { before: BEFORE.slice(1) })],
    ['a required field of evidence is missing', indicio(CORE.slice(1))],
    ['a later column is required', indicio(CORE, { more: [text('later')] })],
    ['a later field of evidence is required', indicio([...CORE, text('later')])],
    ['a required column may be null', indicio(CORE, { before: [text('id', 'OPTIONAL'), ...BEFORE.slice(1)] })],
    ['a required field of evidence may be null', indicio([text('dataset', 'OPTIONAL'), ...CORE.slice(1)])],
    [
      'a column changes type',
      indicio(CORE, { before: [...BEFORE.slice(0, 3), number('rule_version', 'INT64'), text('severity')] }),
    ],
    [
      'a number holds a date',
      indicio([...CORE, number('document_value_cents', 'INT64', 'OPTIONAL', 'TIMESTAMP_MICROS')]),
    ],
    ['text is raw bytes', indicio([number('dataset', 'BYTE_ARRAY'), ...CORE.slice(1)])],
    ['a column repeats', indicio(CORE, { more: [text('later', 'OPTIONAL'), text('later', 'OPTIONAL')] })],
    ['a scalar repeats', indicio([text('dataset', 'REPEATED'), ...CORE.slice(1)])],
    ['a field holds a group', indicio([group('dataset', 1), text('x'), ...CORE.slice(1)])],
    [
      'evidence is not a list',
      indicio().map((node) => (node.name === 'evidence' ? { ...node, convertedType: null } : node)),
    ],
    [
      'a citation may be null',
      indicio().map((node) => (node.name === 'element' ? { ...node, repetition: 'OPTIONAL' } : node)),
    ],
    ['the list is a column', [group('schema', 1), text('evidence')]],
    ['the footer is cut', indicio().slice(0, -1)],
    ['the footer has more than its root', [...indicio(), text('later', 'OPTIONAL')]],
    ['the footer is empty', []],
  ])('refuses when %s', (_name, elements) => {
    expect(schemaFits(elements, INDICIO)).toBe(false);
  });
});
