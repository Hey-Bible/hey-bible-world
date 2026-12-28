import { checkData } from '../check.js';
import { missingVerses } from '../scenes.js';
import { loadRegistry } from '../sources/registry.js';
import type { Problem } from '../types.js';
import { loadBibleIndex } from './bible.js';
import { SourceTexts } from './texts.js';
import { type ValidationResult, validateEntities } from './validate.js';

export interface RunResult {
  structural: Problem[];
  /** Undefined when the structural checks failed, because content checks need valid structure. */
  content?: ValidationResult;
  ok: boolean;
}

/** Structural checks, then content checks against the cached sources. */
export async function runValidation(root: string, { cacheDerived = true } = {}): Promise<RunResult> {
  const { entities, scenes, problems } = await checkData(root);
  if (problems.length > 0) return { structural: problems, ok: false };
  const registry = await loadRegistry(root);
  const bible = await loadBibleIndex(root, registry, { cacheDerived });
  const missing = scenes.flatMap((scene) => missingVerses(scene, bible));
  if (missing.length > 0) return { structural: missing, ok: false };
  const content = await validateEntities(new Map([...entities].map(([id, e]) => [id, e.entity])), {
    bible,
    texts: new SourceTexts(root, registry),
  });
  return { structural: [], content, ok: content.errors.length === 0 };
}
