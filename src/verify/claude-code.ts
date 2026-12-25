import { spawn } from 'node:child_process';
import { tmpdir } from 'node:os';
import { z } from 'zod';
import { DEFAULT_MODEL, type Judge, type Judgement, renderRequest, SYSTEM_PROMPT, VerdictSchema } from './judge.js';

export interface ClaudeRun {
  code: number | null;
  stdout: string;
  stderr: string;
}

/** Runs the Claude Code CLI once with `input` on stdin. Injected so tests never start it. */
export type RunClaude = (args: string[], input: string, env: NodeJS.ProcessEnv) => Promise<ClaudeRun>;

/** The part of `claude -p --output-format json` that the judge reads. */
const ResultSchema = z.object({
  is_error: z.boolean(),
  result: z.string().optional(),
  stop_reason: z.string().nullish(),
  structured_output: z.unknown().optional(),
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

// The CLI rejects a schema that names its draft with `$schema`.
const { $schema: _draft, ...verdictSchema } = z.toJSONSchema(VerdictSchema);
const JSON_SCHEMA = JSON.stringify(verdictSchema);
const TIMEOUT_MS = 5 * 60_000;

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
    JSON_SCHEMA,
  ];
}

/** The environment without API credentials, so that the CLI uses the machine's own sign-in. */
export function signInEnv(env: NodeJS.ProcessEnv): NodeJS.ProcessEnv {
  const { ANTHROPIC_API_KEY: _key, ANTHROPIC_AUTH_TOKEN: _token, ...rest } = env;
  return rest;
}

const runClaude: RunClaude = (args, input, env) =>
  new Promise((resolve, reject) => {
    // A neutral folder: the checkout under review must not influence its own reviewer.
    const child = spawn('claude', args, { cwd: tmpdir(), env, stdio: ['pipe', 'pipe', 'pipe'], timeout: TIMEOUT_MS });
    let stdout = '';
    let stderr = '';
    child.stdout.setEncoding('utf8').on('data', (chunk: string) => (stdout += chunk));
    child.stderr.setEncoding('utf8').on('data', (chunk: string) => (stderr += chunk));
    child.on('error', (error) => reject(new Error(`Could not start claude: ${error.message}`)));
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

export interface ClaudeCodeOptions {
  model?: string;
  run?: RunClaude;
  env?: NodeJS.ProcessEnv;
  attempts?: number;
  sleep?: (ms: number) => Promise<void>;
}

/** A judge that asks Claude through the Claude Code CLI, using the sign-in on this machine. */
export function claudeCodeJudge({
  env = process.env,
  model = env.VERIFIER_MODEL ?? DEFAULT_MODEL,
  run = runClaude,
  attempts = 3,
  sleep = (ms) => new Promise((done) => setTimeout(done, ms)),
}: ClaudeCodeOptions = {}): Judge {
  const args = claudeCodeArgs(model);
  return async (input) => {
    const spent = { inputTokens: 0, outputTokens: 0, costUsd: 0 };
    const unverified = (reasoning: string, usedModel = model): Judgement => ({ verdict: 'UNVERIFIED', reasoning, model: usedModel, ...spent });
    let failure = '';
    for (let attempt = 1; attempt <= attempts; attempt++) {
      if (attempt > 1) await sleep(5000 * 2 ** (attempt - 2));
      const { code, stdout, stderr } = await run(args, renderRequest(input), signInEnv(env));
      const result = readResult(stdout);
      if (result) {
        const u = result.usage;
        spent.inputTokens += u.input_tokens + u.cache_creation_input_tokens + u.cache_read_input_tokens;
        spent.outputTokens += u.output_tokens;
        spent.costUsd += result.total_cost_usd;
      }
      if (!result || result.is_error || code !== 0) {
        failure = (result?.result || stderr.trim() || `exit code ${code}`).slice(0, 300);
        continue;
      }
      const usedModel = Object.keys(result.modelUsage).join(', ') || model;
      if (result.stop_reason === 'refusal') return unverified('The model declined to judge this claim; a person must check it.', usedModel);
      const verdict = VerdictSchema.safeParse(result.structured_output);
      if (!verdict.success) return unverified(`The model's answer could not be parsed (stop reason: ${result.stop_reason ?? 'unknown'}).`, usedModel);
      return { ...verdict.data, model: usedModel, ...spent };
    }
    return unverified(`Claude Code failed ${attempts} times: ${failure}`);
  };
}
