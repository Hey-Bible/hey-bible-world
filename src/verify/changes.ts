import { execFileSync } from 'node:child_process';
import { parse } from 'yaml';
import type { Entity } from '../types.js';

export interface PositionRef {
  entity: string;
  /** "claim-id" or "claim-id/alternative 2". */
  where: string;
}

interface ClaimLike {
  id: string;
  alternatives?: unknown[];
  [key: string]: unknown;
}

/** Each position in an entity, keyed by where it is, with its content for comparison. */
function positions(entity: Entity | undefined): Map<string, string> {
  const out = new Map<string, string>();
  for (const claim of (entity?.claims as ClaimLike[] | undefined) ?? []) {
    const { alternatives, ...main } = claim;
    out.set(claim.id, JSON.stringify(main));
    (alternatives ?? []).forEach((alt, i) => out.set(`${claim.id}/alternative ${i + 1}`, JSON.stringify({ ...(alt as object), claim_id: claim.id })));
  }
  return out;
}

/** Positions that are new or different in `head` compared with `base`. */
export function changedPositions(base: Entity | undefined, head: Entity): PositionRef[] {
  const before = positions(base);
  return [...positions(head)].filter(([where, content]) => before.get(where) !== content).map(([where]) => ({ entity: head.id, where }));
}

/** Reads an entity file as it was at a git ref, or undefined if it did not exist there. An unknown ref is an error. */
export function entityAt(root: string, ref: string, path: string): Entity | undefined {
  const git = (...args: string[]) => execFileSync('git', args, { cwd: root, encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'] });
  if (git('ls-tree', '--name-only', ref, '--', path) === '') return undefined;
  return parse(git('show', `${ref}:${path}`)) as Entity;
}
