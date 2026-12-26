// Additive compatibility of a Parquet file with its row message (AD-14, AD-29, AD-36), the TypeScript mirror of
// `_schema_fits` in rapadura_contracts.package. Message definitions come only from the descriptor set, as in Python.
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { createFileRegistry, type DescField, type DescMessage, fromBinary, ScalarType } from '@bufbuild/protobuf';
import { FileDescriptorSetSchema } from '@bufbuild/protobuf/wkt';

/** One element of a Parquet footer. The file lists them depth first, starting with the root. */
export interface ParquetElement {
  readonly name: string;
  /** Physical type; null for a group. */
  readonly type: string | null;
  readonly repetition: string | null;
  readonly children: number;
  readonly convertedType: string | null;
}

type Node = Omit<ParquetElement, 'children'> & { readonly children: readonly Node[] };

let registry: ReturnType<typeof createFileRegistry> | undefined;

/** Descriptor of a fully qualified row message, from `RAPADURA_DESCRIPTOR_SET` or contracts/gen/rapadura.binpb. */
export function messageDescriptor(name: string): DescMessage {
  if (registry === undefined) {
    const path =
      process.env.RAPADURA_DESCRIPTOR_SET || fileURLToPath(new URL('../../gen/rapadura.binpb', import.meta.url));
    registry = createFileRegistry(fromBinary(FileDescriptorSetSchema, readFileSync(path)));
  }
  const message = registry.getMessage(name);
  if (message === undefined) throw new RangeError(`message not in the descriptor set: ${name}`);
  return message;
}

/** Physical and accepted converted types of the AD-14 map; an enum holds the value name. */
const PARQUET_TYPES: Partial<Record<ScalarType, readonly [string, readonly (string | null)[]]>> = {
  [ScalarType.STRING]: ['BYTE_ARRAY', ['UTF8']],
  [ScalarType.INT32]: ['INT32', [null, 'INT_32']],
  [ScalarType.INT64]: ['INT64', [null, 'INT_64']],
  [ScalarType.BOOL]: ['BOOLEAN', [null]],
  [ScalarType.DOUBLE]: ['DOUBLE', [null]],
};

function tree(elements: readonly ParquetElement[]): Node | null {
  let next = 0;
  const take = (): Node | null => {
    const element = elements[next];
    if (element === undefined) return null;
    next += 1;
    const children: Node[] = [];
    for (let count = 0; count < element.children; count += 1) {
      const child = take();
      if (child === null) return null;
      children.push(child);
    }
    return { ...element, children };
  };
  const root = take();
  return next === elements.length ? root : null;
}

/**
 * Whether a reader of `message` may use a file with these columns. A field only one side has is nullable. A field both
 * have keeps its type, and is never nullable where the contract requires it. A repeated name never fits.
 */
export function schemaFits(elements: readonly ParquetElement[], message: DescMessage): boolean {
  const root = tree(elements);
  return root !== null && fieldsFit(root.children, message);
}

function fieldsFit(columns: readonly Node[], message: DescMessage): boolean {
  const found = new Map(columns.map((column) => [column.name, column]));
  const known = new Map(message.fields.map((field) => [field.name, field]));
  return (
    found.size === columns.length &&
    columns.every((column) => {
      const field = known.get(column.name);
      return field ? fieldFits(column, field) : column.repetition === 'OPTIONAL';
    }) &&
    message.fields.every((field) => found.has(field.name) || field.proto.proto3Optional)
  );
}

function fieldFits(column: Node, field: DescField): boolean {
  if (column.repetition !== 'REQUIRED' && !(column.repetition === 'OPTIONAL' && field.proto.proto3Optional)) {
    return false;
  }
  if (field.fieldKind !== 'list') return valueFits(column, field);
  // The standard three levels: a LIST group, one repeated group, one element that is never null.
  const [repeated, ...others] = column.children;
  const [element, ...extra] = repeated?.children ?? [];
  return (
    column.convertedType === 'LIST' &&
    repeated?.repetition === 'REPEATED' &&
    element?.repetition === 'REQUIRED' &&
    others.length + extra.length === 0 &&
    valueFits(element, field)
  );
}

function valueFits(node: Node, field: DescField): boolean {
  if (field.message !== undefined) {
    return node.type === null && node.convertedType === null && fieldsFit(node.children, field.message);
  }
  const expected = PARQUET_TYPES[field.enum ? ScalarType.STRING : (field.scalar as ScalarType)];
  return expected !== undefined && node.type === expected[0] && expected[1].includes(node.convertedType);
}
