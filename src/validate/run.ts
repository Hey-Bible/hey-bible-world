import { checkData } from '../check.js';
import { loadRegistry } from '../sources/registry.js';
import type { SceneSpec } from '../scenes.js';
import type { Problem } from '../types.js';
import { type BibleIndex, expandPassage, loadBibleIndex } from './bible.js';
import { parsePassage } from './refs.js';
import { SourceTexts } from './texts.js';
import { type Finding, type ValidationResult, validateEntities } from './validate.js';

export interface RunResult {
  structural: Problem[];
  /** Undefined when the structural checks failed, because content checks need valid structure. */
  content?: ValidationResult;
  ok: boolean;
}

/** Confirms that every verse a scene spec names exists. The other scene checks are structural. */
export function checkSceneVerses(spec: SceneSpec, bible: BibleIndex): Finding[] {
  const named = [
    ...spec.verses.map((ref) => ({ ref, where: 'verses' })),
    ...spec.shots.flatMap((s) => s.verses.map((ref) => ({ ref, where: `shots.${s.id}` }))),
  ];
  return named.flatMap(({ ref, where }) => {
    const passage = parsePassage(ref);
    const result = typeof passage === 'string' ? passage : expandPassage(bible, passage);
    return typeof result === 'string' ? [{ entity: `scenes/${spec.id}`, where, message: result }] : [];
  });
}

/** Structural checks, then content checks against the cached sources. */
export async function runValidation(root: string, { cacheDerived = true } = {}): Promise<RunResult> {
  const { entities, scenes, problems } = await checkData(root);
  if (problems.length > 0) return { structural: problems, ok: false };
  const registry = await loadRegistry(root);
  const bible = await loadBibleIndex(root, registry, { cacheDerived });
  const content = await validateEntities(new Map([...entities].map(([id, e]) => [id, e.entity])), {
    bible,
    texts: new SourceTexts(root, registry),
  });
  for (const scene of scenes) content.errors.push(...checkSceneVerses(scene.data as SceneSpec, bible));
  return { structural: [], content, ok: content.errors.length === 0 };
}
