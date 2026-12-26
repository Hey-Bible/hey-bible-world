import { describe, expect, it } from 'bun:test';
import type { CliRun } from '../src/verify/cli-judge.js';
import { grokArgs, grokEnv, grokJudge } from '../src/verify/grok.js';
import { SYSTEM_PROMPT } from '../src/verify/judge.js';

const input = { subject: 'Bethlehem', claim: 'In Judea', isView: false, evidence: ['Matt 2:1\n2:1 Bethlehem of Judea'] };

/** What `grok -p --output-format json` prints, trimmed to the parts that matter. */
const answer = (over: object = {}): CliRun => ({
  code: 0,
  stderr: '',
  stdout: JSON.stringify({
    text: '{}',
    stopReason: 'end_turn',
    usage: { input_tokens: 4000, cache_read_input_tokens: 1000, cache_creation_input_tokens: 0, output_tokens: 600 },
    total_cost_usd: 0.01,
    modelUsage: { 'grok-4.7-build': {} },
    structuredOutput: { verdict: 'SUPPORTS', reasoning: 'It says so.' },
    ...over,
  }),
});

function judgeWith(...runs: CliRun[]) {
  const calls: { args: string[]; input: string; env: NodeJS.ProcessEnv }[] = [];
  const waits: number[] = [];
  const judge = grokJudge({
    env: { PATH: '/bin', XAI_API_KEY: 'x' },
    run: async (args, text, env) => {
      calls.push({ args, input: text, env });
      return runs[calls.length - 1] as CliRun;
    },
    sleep: async (ms) => void waits.push(ms),
  });
  return { judge, calls, waits };
}

describe('grokJudge', () => {
  it('returns the verdict with all tokens counted', async () => {
    const { judge, calls } = judgeWith(answer());
    expect(await judge(input)).toEqual({ verdict: 'SUPPORTS', reasoning: 'It says so.', model: 'grok-4.7-build', inputTokens: 5000, outputTokens: 600, costUsd: 0.01 });
    expect(calls[0]?.input).toContain('<claim>\nIn Judea\n</claim>');
  });

  it('leaves the model no tools', () => {
    const args = grokArgs('grok-4.7');
    const value = (flag: string) => args[args.indexOf(flag) + 1];
    // An empty --tools list is ignored and leaves the shell available, so it must name a tool.
    expect(value('--tools')).toBe('read_file');
    expect(value('--disallowed-tools')).toBe(value('--tools'));
    expect(value('--deny')).toBe('*');
    expect(value('--sandbox')).toBe('read-only');
    expect(value('--max-turns')).toBe('1');
    expect(value('--system-prompt-override')).toBe(SYSTEM_PROMPT);
  });

  it('uses the sign-in and not an API key, and loads no Claude or Cursor settings', () => {
    const env = grokEnv({ PATH: '/bin', XAI_API_KEY: 'x' });
    expect(env).not.toHaveProperty('XAI_API_KEY');
    expect(env).toMatchObject({ PATH: '/bin', GROK_CLAUDE_AGENTS_ENABLED: '0', GROK_CLAUDE_HOOKS_ENABLED: '0', GROK_CURSOR_MCPS_ENABLED: '0' });
  });

  it('tries again after an error or an unfinished answer, and counts what each try spent', async () => {
    const error = { code: 1, stderr: '', stdout: JSON.stringify({ type: 'error', message: 'Rate limited' }) };
    const { judge, waits } = judgeWith(error, answer({ stopReason: 'max_turn_requests', structuredOutput: undefined }), answer());
    expect(await judge(input)).toMatchObject({ verdict: 'SUPPORTS', outputTokens: 1200, costUsd: 0.02 });
    expect(waits).toEqual([5000, 10000]);
  });

  it('says why when every try fails', async () => {
    const error = { code: 1, stderr: '', stdout: JSON.stringify({ type: 'error', message: 'Not signed in' }) };
    expect(await judgeWith(error, error, error).judge(input)).toMatchObject({ verdict: 'UNVERIFIED', reasoning: 'Grok failed 3 times: Not signed in' });
  });

  it('never passes a refusal or an unreadable answer', async () => {
    expect(await judgeWith(answer({ stopReason: 'refusal' })).judge(input)).toMatchObject({ verdict: 'UNVERIFIED', reasoning: expect.stringContaining('declined') });
    const garbled = judgeWith(answer({ structuredOutput: { verdict: 'MAYBE', reasoning: '' } }));
    expect(await garbled.judge(input)).toMatchObject({ verdict: 'UNVERIFIED', reasoning: expect.stringContaining('could not be parsed') });
  });
});
