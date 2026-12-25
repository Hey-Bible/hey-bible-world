export const ENTITY_KINDS = ['person', 'place', 'event', 'period'] as const;
export type EntityKind = (typeof ENTITY_KINDS)[number];

/** The data folder that holds each kind of entity. */
export const KIND_FOLDERS: Record<EntityKind, string> = {
  person: 'people',
  place: 'places',
  event: 'events',
  period: 'periods',
};

export interface Entity {
  id: string;
  name: string;
  claims: unknown[];
  [key: string]: unknown;
}

/** An entity file read from disk, before validation. */
export interface LoadedFile {
  /** Path relative to the repository root, with forward slashes. */
  path: string;
  kind: EntityKind;
  data: unknown;
}

export interface Problem {
  path: string;
  message: string;
}
