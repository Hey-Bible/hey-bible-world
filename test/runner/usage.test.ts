import { readFile } from 'node:fs/promises';
import { describe, expect, it } from 'bun:test';
import { summarizeTranscript } from '../../src/runner/usage.js';

const fixture = () => readFile(new URL('./fixtures/claude-stream.jsonl', import.meta.url), 'utf8');

describe('summarizeTranscript', () => {
  it('reads model, tokens, cost and the pull request URL from a claude stream-json transcript', async () => {
    const summary = summarizeTranscript(await fixture());
    expect(summary).toEqual({
      hasResult: true,
      isError: false,
      subtype: 'success',
      model: 'claude-opus-5-5',
      models: ['claude-opus-5-5', 'claude-haiku-4-5'],
      sessionId: '5f0c7a2e-3b1d-4c8e-9a52-6d1e2f3a4b5c',
      numTurns: 31,
      costUsd: 1.8734215,
      // Summed over modelUsage, so the background model's tokens count too.
      tokens: { input: 1204 + 9120, output: 14873 + 702, cacheCreation: 84211, cacheRead: 1650320 },
      resultText: 'Opened the pull request for person.mary.\n\nhttps://github.com/Hey-Bible/hey-bible-world/pull/42',
      pullRequestUrl: 'https://github.com/Hey-Bible/hey-bible-world/pull/42',
    });
  });

  it('falls back to the top-level usage when there is no per-model breakdown', () => {
    const line = JSON.stringify({
      type: 'result',
      subtype: 'success',
      is_error: false,
      total_cost_usd: 0.5,
      usage: { input_tokens: 10, output_tokens: 20, cache_creation_input_tokens: 30, cache_read_input_tokens: 40 },
    });
    const summary = summarizeTranscript(line);
    expect(summary.tokens).toEqual({ input: 10, output: 20, cacheCreation: 30, cacheRead: 40 });
    expect(summary.costUsd).toBe(0.5);
    expect(summary.model).toBeNull();
  });

  it('reports a transcript cut off before the result as an error with no cost', async () => {
    const text = (await fixture()).split('\n').slice(0, 2).join('\n');
    const summary = summarizeTranscript(text);
    expect(summary).toMatchObject({ hasResult: false, isError: true, costUsd: null, model: 'claude-opus-5-5' });
    expect(summary.tokens).toEqual({ input: 0, output: 0, cacheCreation: 0, cacheRead: 0 });
  });

  it('reports an error result', () => {
    const summary = summarizeTranscript(JSON.stringify({ type: 'result', subtype: 'error_max_turns', is_error: true, total_cost_usd: 2 }));
    expect(summary).toMatchObject({ hasResult: true, isError: true, subtype: 'error_max_turns', costUsd: 2 });
  });
});
