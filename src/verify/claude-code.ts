import { z } from 'zod';
import { type CliAnswer, cliJudge, type CliJudgeOptions, type CliRun, cliRunner, readOutput, spending, UsageSchema, VERDICT_JSON_SCHEMA } from './cli-judge.js';
import { type Judge, SYSTEM_PROMPT } from './judge.js';

export const DEFAULT_CLAUDE_MODEL = 'claude-opus-5-5';

/** The part of `claude -p --output-format json` that the judge reads. */
const ResultSchema = z.object({
  is_error: z.boolean(),
  result: z.string().optional(),
  stop_reason: z.string().nullish(),
  structured_output: z.unknown().optional(),
  total_cost_usd: z.number().default(0),
  usage: UsageSchema,
  modelUsage: z.record(z.string(), z.unknown()).default({}),
});

/**
 * The judge must see only the claim and its evidence: no tools, no MCP servers, and none of the
 * machine's settings, skills or CLAUDE.md files.
 */
export function claudeCodeArgs(model: string): string[] {
  return [
    '-p',
    '--safe-mode',
    '--strict-mcp-config',
    '--no-session-persistence',
    '--tools',
    '',
    '--model',
    model,
    '--effort',
    'medium',
    '--system-prompt',
    SYSTEM_PROMPT,
    '--output-format',
    'json',
    '--json-schema',
    VERDICT_JSON_SCHEMA,
  ];
}

/** The environment without API credentials, so that the CLI uses the machine's own sign-in. */
export function signInEnv(env: NodeJS.ProcessEnv): NodeJS.ProcessEnv {
  const signInOnly = { ...env };
  delete signInOnly.ANTHROPIC_API_KEY; // with a key set, Claude Code could bill per claim
  delete signInOnly.ANTHROPIC_AUTH_TOKEN;
  return signInOnly;
}

function readClaude({ code, stdout, stderr }: CliRun): CliAnswer {
  const result = readOutput(stdout, ResultSchema);
  if (!result) return { failure: stderr.trim() || `no answer, exit code ${code}`, inputTokens: 0, outputTokens: 0, costUsd: 0 };
  const spent = spending(result);
  if (result.stop_reason === 'refusal') return { ...spent, refused: true };
  if (result.is_error || code !== 0) return { ...spent, failure: result.result || stderr.trim() || `exit code ${code}` };
  return { ...spent, verdict: result.structured_output };
}

/** A judge that asks Claude through the Claude Code CLI, using the sign-in on this machine. */
export function claudeCodeJudge(options: CliJudgeOptions = {}): Judge {
  const { env = process.env, model = env.VERIFIER_MODEL ?? DEFAULT_CLAUDE_MODEL, run = cliRunner('claude') } = options;
  return cliJudge('Claude Code', { ...options, model, args: claudeCodeArgs(model), env: signInEnv(env), run }, readClaude);
}
