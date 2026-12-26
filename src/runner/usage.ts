import { parseJsonLines } from './jsonl.js';
import type { TokenUsage } from './types.js';

/** What the runner keeps from a `claude -p --output-format stream-json` transcript. */
export interface TranscriptSummary {
  /** Whether the transcript ended with a result message. */
  hasResult: boolean;
  isError: boolean;
  /** The result subtype, such as `success` or `error_max_turns`. */
  subtype: string | null;
  /** The main model, from the init message, or the first model in the usage breakdown. */
  model: string | null;
  /** Every model the run used, including any subagent or background models. */
  models: string[];
  sessionId: string | null;
  numTurns: number | null;
  costUsd: number | null;
  tokens: TokenUsage;
  resultText: string | null;
  /** The last pull request URL the agent mentioned in its final message. */
  pullRequestUrl: string | null;
}

interface ModelUsage {
  inputTokens?: number;
  outputTokens?: number;
  cacheReadInputTokens?: number;
  cacheCreationInputTokens?: number;
}

interface StreamMessage {
  type?: string;
  subtype?: string;
  model?: string;
  session_id?: string;
}

interface ResultMessage {
  type: 'result';
  subtype?: string;
  is_error?: boolean;
  session_id?: string;
  num_turns?: number;
  total_cost_usd?: number;
  result?: string;
  usage?: {
    input_tokens?: number;
    output_tokens?: number;
    cache_creation_input_tokens?: number;
    cache_read_input_tokens?: number;
  };
  modelUsage?: Record<string, ModelUsage>;
}

const PR_URL = /https:\/\/github\.com\/[\w.-]+\/[\w.-]+\/pull\/\d+/g;

/**
 * Reads the usage and cost from a stream-json transcript. The last line of a
 * finished run is a `result` message with `total_cost_usd`, `usage` and a
 * per-model `modelUsage` breakdown. Tokens are summed over `modelUsage` when it
 * is present, since `usage` covers only the main model.
 */
export function summarizeTranscript(text: string): TranscriptSummary {
  let model: string | null = null;
  let sessionId: string | null = null;
  let result: ResultMessage | null = null;

  const reportDamaged = (line: number) => console.error(`Transcript line ${line} is not JSON; skipped it.`);
  for (const message of parseJsonLines<StreamMessage>(text, reportDamaged)) {
    if (message.type === 'system' && message.subtype === 'init') {
      model = message.model ?? model;
      sessionId = message.session_id ?? sessionId;
    } else if (message.type === 'result') {
      result = message as ResultMessage;
    }
  }

  const tokens: TokenUsage = { input: 0, output: 0, cacheCreation: 0, cacheRead: 0 };
  const models = Object.keys(result?.modelUsage ?? {});
  if (result?.modelUsage && models.length > 0) {
    for (const usage of Object.values(result.modelUsage)) {
      tokens.input += usage.inputTokens ?? 0;
      tokens.output += usage.outputTokens ?? 0;
      tokens.cacheCreation += usage.cacheCreationInputTokens ?? 0;
      tokens.cacheRead += usage.cacheReadInputTokens ?? 0;
    }
  } else if (result?.usage) {
    tokens.input = result.usage.input_tokens ?? 0;
    tokens.output = result.usage.output_tokens ?? 0;
    tokens.cacheCreation = result.usage.cache_creation_input_tokens ?? 0;
    tokens.cacheRead = result.usage.cache_read_input_tokens ?? 0;
  }
  if (model && !models.includes(model)) models.unshift(model);

  const resultText = typeof result?.result === 'string' ? result.result : null;
  const urls = resultText?.match(PR_URL) ?? [];

  return {
    hasResult: result !== null,
    isError: result?.is_error ?? true,
    subtype: result?.subtype ?? null,
    model: model ?? models[0] ?? null,
    models,
    sessionId: result?.session_id ?? sessionId,
    numTurns: result?.num_turns ?? null,
    costUsd: typeof result?.total_cost_usd === 'number' ? result.total_cost_usd : null,
    tokens,
    resultText,
    pullRequestUrl: urls.at(-1) ?? null,
  };
}
