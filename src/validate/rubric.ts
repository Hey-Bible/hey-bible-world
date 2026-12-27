export type Basis = 'scripture-explicit' | 'scholarly-consensus' | 'scholarly-majority' | 'tradition' | 'single-source' | 'divided';
export type Confidence = 'high' | 'medium' | 'low' | 'disputed';

export interface PositionLike {
  basis: Basis;
  evidence: { type: 'scripture' | 'source' }[];
  alternatives?: unknown[];
}

/** The confidence rubric from docs/validation.md: the level follows from the basis. */
export const RUBRIC: Record<Basis, Confidence> = {
  'scripture-explicit': 'high',
  'scholarly-consensus': 'high',
  'scholarly-majority': 'medium',
  tradition: 'low',
  'single-source': 'low',
  divided: 'disputed',
};

/**
 * Assigns a confidence level and lists what the basis requires but the position lacks.
 * `isMain` is true for a claim's main position, which is where alternatives are recorded.
 */
export function assess(position: PositionLike, isMain: boolean): { confidence: Confidence; problems: string[] } {
  const problems: string[] = [];
  const scripture = position.evidence.some((e) => e.type === 'scripture');
  const sources = position.evidence.filter((e) => e.type === 'source').length;
  const alternatives = position.alternatives?.length ?? 0;

  switch (position.basis) {
    case 'scripture-explicit':
      if (!scripture) problems.push('basis "scripture-explicit" needs at least one scripture citation');
      break;
    case 'scholarly-consensus':
      if (sources < 1) problems.push('basis "scholarly-consensus" needs at least one cited source');
      break;
    case 'scholarly-majority':
      if (sources < 1) problems.push('basis "scholarly-majority" needs at least one cited source');
      if (isMain && alternatives < 1) problems.push('basis "scholarly-majority" needs the minority position recorded in alternatives');
      break;
    case 'divided':
      if (isMain && alternatives < 1) problems.push('basis "divided" needs the other positions recorded in alternatives');
      break;
    case 'tradition':
    case 'single-source':
      break;
  }
  return { confidence: RUBRIC[position.basis], problems };
}
