import type { JobSource } from './source.js';

/**
 * Merged scene specs that have no render yet.
 *
 * TODO(#13): scene specs (`scenes/<story>/<scene>.yaml`) and the headless Blender
 * renderer do not exist yet. When they do, list the specs on the default branch,
 * skip those whose render is already published, and return one `render` job per
 * spec. Render jobs call Blender directly with no agent, so they will need their
 * own handler in `job.ts` rather than a prompt template.
 */
export const renderSource: JobSource = {
  type: 'render',
  async discover() {
    return [];
  },
};
