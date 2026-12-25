import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { Ajv2020, type ErrorObject, type ValidateFunction } from 'ajv/dist/2020.js';
import addFormats from 'ajv-formats';
import { ENTITY_KINDS, type EntityKind, type LoadedFile, type Problem } from './types.js';

const schemaDir = new URL('../schema/', import.meta.url);

function readSchema(name: string): Record<string, unknown> {
  return JSON.parse(readFileSync(fileURLToPath(new URL(name, schemaDir)), 'utf8'));
}

let ajvInstance: Ajv2020 | undefined;

function getAjv(): Ajv2020 {
  if (ajvInstance) return ajvInstance;
  const ajv = new Ajv2020({ allErrors: true, strict: true, strictRequired: false, allowUnionTypes: true });
  (addFormats as unknown as (a: Ajv2020) => void)(ajv);
  ajv.addSchema(readSchema('common.schema.json'));
  ajvInstance = ajv;
  return ajv;
}

/** Compiles a schema file from schema/ (sharing common.schema.json). */
const compiled = new Map<string, ValidateFunction>();

export function compileSchema(name: string): ValidateFunction {
  let validate = compiled.get(name);
  if (!validate) {
    validate = getAjv().compile(readSchema(name));
    compiled.set(name, validate);
  }
  return validate;
}

let validators: Record<EntityKind, ValidateFunction> | undefined;

function getValidators(): Record<EntityKind, ValidateFunction> {
  if (validators) return validators;
  const built = {} as Record<EntityKind, ValidateFunction>;
  for (const kind of ENTITY_KINDS) {
    built[kind] = compileSchema(`${kind}.schema.json`);
  }
  validators = built;
  return built;
}

/** Turns Ajv's errors into one readable line each, pointing at the field. */
export function describeErrors(errors: ErrorObject[] | null | undefined): string[] {
  if (!errors) return [];
  const lines = new Set<string>();
  for (const error of errors) {
    // oneOf/anyOf summaries repeat what their branches already said.
    if (error.keyword === 'oneOf' || error.keyword === 'anyOf' || error.keyword === 'if') continue;
    const at = error.instancePath || '(top level)';
    if (error.keyword === 'unevaluatedProperties' || error.keyword === 'additionalProperties') {
      const extra =
        (error.params as { unevaluatedProperty?: string; additionalProperty?: string }).unevaluatedProperty ??
        (error.params as { additionalProperty?: string }).additionalProperty;
      lines.add(`${at}: unknown field "${extra}"`);
    } else if (error.keyword === 'const' || error.keyword === 'enum') {
      const allowed = (error.params as { allowedValues?: unknown[]; allowedValue?: unknown }).allowedValues ??
        [(error.params as { allowedValue?: unknown }).allowedValue];
      lines.add(`${at}: must be one of ${allowed.map((v) => JSON.stringify(v)).join(', ')}`);
    } else {
      lines.add(`${at}: ${error.message ?? error.keyword}`);
    }
  }
  return [...lines];
}

/** Validates one entity file against the schema for its folder. */
export function checkFile(file: LoadedFile): Problem[] {
  const validate = getValidators()[file.kind];
  if (validate(file.data)) return [];
  return describeErrors(validate.errors).map((message) => ({ path: file.path, message }));
}
