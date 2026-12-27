import { z } from 'zod';
import { type CliAnswer, cliJudge, type CliJudgeOptions, type CliRun, cliRunner, readOutput, spending, UsageSchema, VERDICT_JSON_SCHEMA } from './cli-judge.js';
import { type Judge, SYSTEM_PROMPT } from './judge.js';

export const DEFAULT_GROK_MODEL = 'grok-4.7';

/** The part of `grok -p --output-format json` that the judge reads. */
const ResultSchema = z.object({
  type: z.string().optional(),
  message: z.string().optional(),
  stopReason: z.string().optional(),
  structuredOutput: z.unknown().optional(),
  total_cost_usd: z.number().default(0),
  usage: UsageSchema,
  modelUsage: z.record(z.string(), z.unknown()).default({}),
});

/**
 * The judge must see only the claim and its evidence. Grok ignores an empty `--tools` list and
 * keeps its shell, so the list names one tool and `--disallowed-tools` removes that one too.
 * `--deny`, the read-only sandbox and the single turn are there in case a tool gets through.
 */
export function grokArgs(model: string): string[] {
  return [
    '-p',
    '--verbatim',
    '--tools',
    'read_file',
    '--disallowed-tools',
    'read_file',
    '--deny',
    '*',
    '--permission-mode',
    'dontAsk',
    '--sandbox',
    'read-only',
    '--max-turns',
    '1',
    '--disable-web-search',
    '--no-subagents',
    '--no-memory',
    '--no-plan',
    '--no-auto-update',
    '--model',
    model,
    '--reasoning-effort',
    'medium',
    '--system-prompt-override',
    SYSTEM_PROMPT,
    '--output-format',
    'json',
    '--json-schema',
    VERDICT_JSON_SCHEMA,
  ];
}

/**
 * The environment without the API key, so that Grok uses the machine's own sign-in, and with
 * Grok's loading of Claude and Cursor instructions, skills, hooks and MCP servers turned off.
 */
export function grokEnv(env: NodeJS.ProcessEnv): NodeJS.ProcessEnv {
  const signInOnly = { ...env };
  delete signInOnly.XAI_API_KEY; // with a key set, Grok could bill per claim
  const off: NodeJS.ProcessEnv = { GROK_MANAGED_MCPS_ENABLED: '0' };
  for (const app of ['CLAUDE', 'CURSOR']) {
    for (const part of ['SKILLS', 'RULES', 'AGENTS', 'MCPS', 'HOOKS']) off[`GROK_${app}_${part}_ENABLED`] = '0';
  }
  return { ...signInOnly, ...off };
}

function readGrok({ code, stdout, stderr }: CliRun): CliAnswer {
  const result = readOutput(stdout, ResultSchema);
  if (!result) return { failure: stderr.trim() || `no answer, exit code ${code}`, inputTokens: 0, outputTokens: 0, costUsd: 0 };
  const spent = spending(result);
  if (result.stopReason === 'refusal') return { ...spent, refused: true };
  if (result.type === 'error' || code !== 0 || result.stopReason !== 'end_turn') {
    return { ...spent, failure: result.message || stderr.trim() || `stopped with ${result.stopReason ?? 'no answer'}, exit code ${code}` };
  }
  return { ...spent, verdict: result.structuredOutput };
}

/** A judge that asks Grok through its CLI, using the sign-in on this machine. */
export function grokJudge(options: CliJudgeOptions = {}): Judge {
  const { env = process.env, model = env.VERIFIER_MODEL ?? DEFAULT_GROK_MODEL, run = cliRunner('grok') } = options;
  return cliJudge('Grok', { ...options, model, args: grokArgs(model), env: grokEnv(env), run }, readGrok);
}
