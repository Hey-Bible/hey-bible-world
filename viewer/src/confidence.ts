import type { Basis, Position } from './data.js';

export type Confidence = 'high' | 'medium' | 'low' | 'disputed';

/**
 * The draft confidence rubric from docs/validation.md. Entries never state a level; the validator
 * assigns it from the basis. Until the data build records the validator's level, the viewer derives
 * it the same way, and prefers a recorded level when one is present.
 */
export const RUBRIC: Record<Basis, Confidence> = {
  'scripture-explicit': 'high',
  'scholarly-consensus': 'high',
  'scholarly-majority': 'medium',
  tradition: 'low',
  'single-source': 'low',
  divided: 'disputed',
};

const LEVELS = new Set<string>(['high', 'medium', 'low', 'disputed']);

export function confidenceOf(position: Pick<Position, 'basis' | 'confidence'>): Confidence {
  if (position.confidence && LEVELS.has(position.confidence)) return position.confidence as Confidence;
  return RUBRIC[position.basis] ?? 'low';
}

export const CONFIDENCE_LABELS: Record<Confidence, string> = {
  high: 'High confidence',
  medium: 'Medium confidence',
  low: 'Low confidence',
  disputed: 'Disputed',
};

export const BASIS_LABELS: Record<Basis, string> = {
  'scripture-explicit': 'Stated in Scripture',
  'scholarly-consensus': 'Scholarly consensus',
  'scholarly-majority': 'Most scholars; a minority disagrees',
  tradition: 'Tradition',
  'single-source': 'A single source',
  divided: 'Scholars are divided',
};
