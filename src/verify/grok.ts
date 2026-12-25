import { spawn } from 'node:child_process';
import { tmpdir } from 'node:os';
import { z } from 'zod';
import { type Judge, type Judgement, renderRequest, SYSTEM_PROMPT, VerdictSchema } from './judge.js';

export interface GrokRun {
  code: number | null;
  stdout: string;
  stderr: string;
}

/** Runs the Grok CLI once with `input` on stdin. Injected so tests never start it. */
export type RunGrok = (args: string[], input: string, env: NodeJS.ProcessEnv) => Promise<GrokRun>;

export const DEFAULT_GROK_MODEL = 'grok-4.7';

/** The part of `grok -p --output-format json` that the judge reads. */
const ResultSchema = z.object({
  type: z.string().optional(),
  message: z.string().optional(),
  stopReason: z.string().optional(),
  structuredOutput: z.unknown().optional(),
  total_cost_usd: z.number().default(0),
  usage: z
    .object({
      input_tokens: z.number().default(0),
      cache_creation_input_tokens: z.number().default(0),
      cache_read_input_tokens: z.number().default(0),
      output_tokens: z.number().default(0),
    })
    .prefault({}),
  modelUsage: z.record(z.string(), z.unknown()).default({}),
});

const { $schema: _draft, ...verdictSchema } = z.toJSONSchema(VerdictSchema);
const JSON_SCHEMA = JSON.stringify(verdictSchema);
const TIMEOUT_MS = 5 * 60_000;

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
    JSON_SCHEMA,
  ];
}

/**
 * The environment without the API key, so that Grok uses the machine's own sign-in, and with
 * Grok's loading of Claude and Cursor instructions, skills, hooks and MCP servers turned off.
 */
export function grokEnv(env: NodeJS.ProcessEnv): NodeJS.ProcessEnv {
  const { XAI_API_KEY: _key, ...rest } = env;
  const off: NodeJS.ProcessEnv = { GROK_MANAGED_MCPS_ENABLED: '0' };
  for (const app of ['CLAUDE', 'CURSOR']) {
    for (const part of ['SKILLS', 'RULES', 'AGENTS', 'MCPS', 'HOOKS']) off[`GROK_${app}_${part}_ENABLED`] = '0';
  }
  return { ...rest, ...off };
}

const runGrok: RunGrok = (args, input, env) =>
  new Promise((resolve, reject) => {
    // A neutral folder: the checkout under review must not influence its own reviewer.
    const child = spawn('grok', args, { cwd: tmpdir(), env, stdio: ['pipe', 'pipe', 'pipe'], timeout: TIMEOUT_MS });
    let stdout = '';
    let stderr = '';
    child.stdout.setEncoding('utf8').on('data', (chunk: string) => (stdout += chunk));
    child.stderr.setEncoding('utf8').on('data', (chunk: string) => (stderr += chunk));
    child.on('error', (error) => reject(new Error(`Could not start grok: ${error.message}`)));
    child.on('close', (code) => resolve({ code, stdout, stderr }));
    child.stdin.on('error', () => {}); // the exit code and stderr say why it stopped reading
    child.stdin.end(input);
  });

function readResult(stdout: string): z.infer<typeof ResultSchema> | undefined {
  try {
    return ResultSchema.safeParse(JSON.parse(stdout)).data;
  } catch {
    return undefined;
  }
}

export interface GrokOptions {
  model?: string;
  run?: RunGrok;
  env?: NodeJS.ProcessEnv;
  attempts?: number;
  sleep?: (ms: number) => Promise<void>;
}

/** A judge that asks Grok through its CLI, using the sign-in on this machine. */
export function grokJudge({
  env = process.env,
  model = env.VERIFIER_MODEL ?? DEFAULT_GROK_MODEL,
  run = runGrok,
  attempts = 3,
  sleep = (ms) => new Promise((done) => setTimeout(done, ms)),
}: GrokOptions = {}): Judge {
  const args = grokArgs(model);
  return async (input) => {
    const spent = { inputTokens: 0, outputTokens: 0, costUsd: 0 };
    let usedModel = model;
    const unverified = (reasoning: string): Judgement => ({ verdict: 'UNVERIFIED', reasoning, model: usedModel, ...spent });
    let failure = '';
    for (let attempt = 1; attempt <= attempts; attempt++) {
      if (attempt > 1) await sleep(5000 * 2 ** (attempt - 2));
      const { code, stdout, stderr } = await run(args, renderRequest(input), grokEnv(env));
      const result = readResult(stdout);
      if (result) {
        const u = result.usage;
        spent.inputTokens += u.input_tokens + u.cache_creation_input_tokens + u.cache_read_input_tokens;
        spent.outputTokens += u.output_tokens;
        spent.costUsd += result.total_cost_usd;
        usedModel = Object.keys(result.modelUsage).join(', ') || model;
      }
      if (result?.stopReason === 'refusal') return unverified('The model declined to judge this claim; a person must check it.');
      if (!result || result.type === 'error' || code !== 0 || result.stopReason !== 'end_turn') {
        failure = (result?.message || stderr.trim() || `stopped with ${result?.stopReason ?? 'no answer'}, exit code ${code}`).slice(0, 300);
        continue;
      }
      const verdict = VerdictSchema.safeParse(result.structuredOutput);
      if (!verdict.success) return unverified("The model's answer could not be parsed.");
      return { ...verdict.data, model: usedModel, ...spent };
    }
    return unverified(`Grok failed ${attempts} times: ${failure}`);
  };
}
