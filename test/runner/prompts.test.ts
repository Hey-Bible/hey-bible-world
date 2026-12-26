import { describe, expect, it } from 'bun:test';
import { defaultConfig } from '../../src/runner/config.js';
import { loadPromptTemplate, renderPrompt } from '../../src/runner/prompts.js';

describe('renderPrompt', () => {
  it('fills placeholders and reports any without a value', () => {
    expect(renderPrompt('Issue #{{ issueNumber }} on {{branch}}', { issueNumber: '3', branch: 'agent/issue-3' })).toBe('Issue #3 on agent/issue-3');
    expect(() => renderPrompt('{{a}} {{b}} {{a}}', {})).toThrow('Prompt has no value for: a, b');
  });
});

describe('prompt templates', () => {
  const common = { repo: 'Hey-Bible/hey-bible-world', branch: 'b', jobKey: 'k', runId: 'r', runnerName: 'self-hosted-mac', runnerLabel: 'agent:runner' };
  // The variables each source provides (see the source tests).
  const vars = {
    issue: { issueNumber: '1', issueTitle: 't', issueUrl: 'u', extraRepos: 'none' },
    research: { entityId: 'person.mary', entityName: 'Mary', entityPath: 'data/people/mary.yaml', entityNotes: 'n' },
    revise: { prNumber: '1', prTitle: 't', prUrl: 'u', headSha: 's', reviewers: 'r', reviewIds: '1', reviewUrl: 'u' },
  };

  for (const [type, own] of Object.entries(vars)) {
    it(`${type}.md is filled completely by the dispatcher's variables`, async () => {
      const template = await loadPromptTemplate(defaultConfig().promptsDir, type);
      const prompt = renderPrompt(template, { ...common, ...own });
      expect(prompt).not.toMatch(/\{\{/);
      expect(prompt).toContain('Never merge');
      expect(prompt).toContain('trailer `Runner: self-hosted-mac`');
      expect(prompt).toContain('.github/workflows/');
      expect(prompt).toContain('Do not run `gh auth login`');
      if (type !== 'revise') expect(prompt).toContain('gh pr create --label agent:runner');
    });
  }

  it('tells research agents to follow the data rules', async () => {
    const template = await loadPromptTemplate(defaultConfig().promptsDir, 'research');
    for (const phrase of ['data/README.md', 'schema/', 'sources/registry.yaml', 'Never invent support', 'bun run check', 'turn on auto-merge']) {
      expect(template).toContain(phrase);
    }
  });
});
