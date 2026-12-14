import type { JobType } from '../types.js';
import { issueSource } from './issues.js';
import { renderSource } from './renders.js';
import { researchSource } from './research.js';
import { reviewSource } from './review.js';
import type { JobSource } from './source.js';

export const SOURCES: Record<JobType, JobSource> = {
  revise: reviewSource,
  issue: issueSource,
  research: researchSource,
  render: renderSource,
};

export type { JobSource, SourceContext } from './source.js';
