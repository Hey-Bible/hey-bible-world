import { spawn } from 'node:child_process';
import { tmpdir } from 'node:os';
import { z } from 'zod';
import { type Judge, type Judgement, renderRequest, VerdictSchema } from './judge.js';

export interface CliRun {
  code: number | null;
  stdout: string;
  stderr: string;
}

/** Runs a CLI once with `input` on stdin. Injected so tests never start one. */
export type RunCli = (args: string[], input: string, env: NodeJS.ProcessEnv) => Promise<CliRun>;

/** What one run said, read from the CLI's own output format. */
export interface CliAnswer {
  /** Why the run is worth trying again. */
  failure?: string;
  /** Set when the model declined to answer. */
  refused?: boolean;
  /** The structured answer, not yet checked. */
  verdict?: unknown;
  model?: string;
  inputTokens: number;
  outputTokens: number;
  costUsd: number;
}

export interface CliJudgeOptions {
  model?: string;
  run?: RunCli;
  env?: NodeJS.ProcessEnv;
  attempts?: number;
  sleep?: (ms: number) => Promise<void>;
}

const TIMEOUT_MS = 5 * 60_000;

// The Claude Code CLI rejects a schema that names its draft with `$schema`.
const { $schema: _draft, ...verdictSchema } = z.toJSONSchema(VerdictSchema);
export const VERDICT_JSON_SCHEMA = JSON.stringify(verdictSchema);

/** Token counts as both CLIs report them. */
export const UsageSchema = z
  .object({
    input_tokens: z.number().default(0),
    cache_creation_input_tokens: z.number().default(0),
    cache_read_input_tokens: z.number().default(0),
    output_tokens: z.number().default(0),
  })
  .prefault({});

/** What a run used, for the record. */
export function spending(result: { usage: z.infer<typeof UsageSchema>; total_cost_usd: number; modelUsage: Record<string, unknown> }) {
  const { usage } = result;
  return {
    inputTokens: usage.input_tokens + usage.cache_creation_input_tokens + usage.cache_read_input_tokens,
    outputTokens: usage.output_tokens,
    costUsd: result.total_cost_usd,
    model: Object.keys(result.modelUsage).join(', ') || undefined,
  };
}

/** Reads a CLI's JSON output, giving undefined if it is not JSON or not the expected shape. */
export function readOutput<T>(stdout: string, schema: z.ZodType<T>): T | undefined {
  try {
    return schema.safeParse(JSON.parse(stdout)).data;
  } catch (error) {
    if (error instanceof SyntaxError) return undefined; // the caller reports stderr and the exit code
    throw error;
  }
}

/** Runs `command` in a neutral folder: the checkout under review must not influence its own reviewer. */
export function cliRunner(command: string): RunCli {
  return (args, input, env) =>
    new Promise((resolve, reject) => {
      const child = spawn(command, args, { cwd: tmpdir(), env, stdio: ['pipe', 'pipe', 'pipe'], timeout: TIMEOUT_MS });
      let stdout = '';
      let stderr = '';
      child.stdout.setEncoding('utf8').on('data', (chunk: string) => (stdout += chunk));
      child.stderr.setEncoding('utf8').on('data', (chunk: string) => (stderr += chunk));
      child.on('error', (error) => reject(new Error(`Could not start ${command}: ${error.message}`)));
      child.on('close', (code) => resolve({ code, stdout, stderr }));
      child.stdin.on('error', (error: NodeJS.ErrnoException) => {
        if (error.code === 'EPIPE') return; // it exited without reading; the exit code and stderr say why
        reject(error);
      });
      child.stdin.end(input);
    });
}

/** A judge that asks a CLI, trying again when a run fails. It never turns a failure into a pass. */
export function cliJudge(
  name: string,
  { model, args, env, run, attempts = 3, sleep = (ms) => new Promise((done) => setTimeout(done, ms)) }: CliJudgeOptions & {
    model: string;
    args: string[];
    env: NodeJS.ProcessEnv;
    run: RunCli;
  },
  read: (run: CliRun) => CliAnswer,
): Judge {
  return async (input) => {
    const spent = { model, inputTokens: 0, outputTokens: 0, costUsd: 0 };
    const unverified = (reasoning: string): Judgement => ({ verdict: 'UNVERIFIED', reasoning, ...spent });
    let failure = '';
    for (let attempt = 1; attempt <= attempts; attempt++) {
      if (attempt > 1) await sleep(5000 * 2 ** (attempt - 2));
      const answer = read(await run(args, renderRequest(input), env));
      spent.model = answer.model ?? model;
      spent.inputTokens += answer.inputTokens;
      spent.outputTokens += answer.outputTokens;
      spent.costUsd += answer.costUsd;
      if (answer.refused) return unverified('The model declined to judge this claim; a person must check it.');
      if (answer.failure) {
        failure = answer.failure.slice(0, 300);
        continue;
      }
      const verdict = VerdictSchema.safeParse(answer.verdict);
      if (!verdict.success) return unverified("The model's answer could not be parsed.");
      return { ...verdict.data, ...spent };
    }
    return unverified(`${name} failed ${attempts} times: ${failure}`);
  };
}
