import { describe, expect, it } from 'bun:test';
import type { CliRun } from '../src/verify/cli-judge.js';
import { claudeCodeArgs, claudeCodeJudge, signInEnv } from '../src/verify/claude-code.js';
import { SYSTEM_PROMPT } from '../src/verify/judge.js';

const input = { subject: 'Bethlehem', claim: 'In Judea', isView: false, evidence: ['Matt 2:1\n2:1 Bethlehem of Judea'] };

/** What `claude -p --output-format json` prints, trimmed to the parts that matter. */
const answer = (over: object = {}): CliRun => ({
  code: 0,
  stderr: '',
  stdout: JSON.stringify({
    is_error: false,
    stop_reason: 'tool_use',
    total_cost_usd: 0.01,
    usage: { input_tokens: 2, cache_creation_input_tokens: 1000, cache_read_input_tokens: 200, output_tokens: 50 },
    modelUsage: { 'claude-opus-5-5': {} },
    structured_output: { verdict: 'SUPPORTS', reasoning: 'It says so.' },
    ...over,
  }),
});

/** A judge that gets the given runs in order, with a record of what was asked. */
function judgeWith(...runs: CliRun[]) {
  const calls: { args: string[]; input: string; env: NodeJS.ProcessEnv }[] = [];
  const waits: number[] = [];
  const judge = claudeCodeJudge({
    env: { PATH: '/bin', ANTHROPIC_API_KEY: 'x' },
    run: async (args, text, env) => {
      calls.push({ args, input: text, env });
      return runs[calls.length - 1] as CliRun;
    },
    sleep: async (ms) => void waits.push(ms),
  });
  return { judge, calls, waits };
}

describe('claudeCodeJudge', () => {
  it('returns the verdict with all tokens counted', async () => {
    const { judge, calls } = judgeWith(answer());
    expect(await judge(input)).toEqual({ verdict: 'SUPPORTS', reasoning: 'It says so.', model: 'claude-opus-5-5', inputTokens: 1202, outputTokens: 50, costUsd: 0.01 });
    expect(calls[0]?.input).toContain('<entry>Bethlehem</entry>\n<claim>\nIn Judea\n</claim>');
    expect(calls[0]?.input).toContain('Bethlehem of Judea');
  });

  it('gives the model no tools or local settings, and uses the sign-in and not an API key', async () => {
    const args = claudeCodeArgs('claude-opus-5-5');
    expect(args[args.indexOf('--tools') + 1]).toBe('');
    expect(args).toEqual(expect.arrayContaining(['--safe-mode', '--strict-mcp-config', '--no-session-persistence']));
    expect(args[args.indexOf('--system-prompt') + 1]).toBe(SYSTEM_PROMPT);
    const schema = JSON.parse(args[args.indexOf('--json-schema') + 1] as string);
    expect(schema.required).toEqual(['verdict', 'reasoning']);
    expect(schema).not.toHaveProperty('$schema'); // the CLI refuses to start with it
    expect(signInEnv({ PATH: '/bin', ANTHROPIC_API_KEY: 'x', ANTHROPIC_AUTH_TOKEN: 'y' })).toEqual({ PATH: '/bin' });
    const { judge, calls } = judgeWith(answer());
    await judge(input);
    expect(calls[0]?.env).toEqual({ PATH: '/bin' });
  });

  it('tries again after a failure and counts what each try spent', async () => {
    const { judge, waits } = judgeWith(answer({ is_error: true, result: 'Overloaded' }), answer());
    expect(await judge(input)).toMatchObject({ verdict: 'SUPPORTS', outputTokens: 100, costUsd: 0.02 });
    expect(waits).toEqual([5000]);
  });

  it('says why when every try fails', async () => {
    const failed = { code: 1, stdout: '', stderr: 'Please run /login' };
    const { judge, waits } = judgeWith(failed, failed, failed);
    expect(await judge(input)).toMatchObject({ verdict: 'UNVERIFIED', reasoning: 'Claude Code failed 3 times: Please run /login' });
    expect(waits).toEqual([5000, 10000]);
  });

  it('never passes a refusal or an unreadable answer', async () => {
    const refused = judgeWith(answer({ stop_reason: 'refusal', structured_output: undefined }));
    expect(await refused.judge(input)).toMatchObject({ verdict: 'UNVERIFIED', reasoning: expect.stringContaining('declined') });
    const garbled = judgeWith(answer({ structured_output: { verdict: 'MAYBE', reasoning: '' } }));
    expect(await garbled.judge(input)).toMatchObject({ verdict: 'UNVERIFIED', reasoning: expect.stringContaining('could not be parsed') });
    expect(garbled.calls).toHaveLength(1);
  });
});
