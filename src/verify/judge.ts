import Anthropic from '@anthropic-ai/sdk';
import { betaZodOutputFormat } from '@anthropic-ai/sdk/helpers/beta/zod';
import { z } from 'zod';

export const VERDICTS = ['SUPPORTS', 'DOES NOT SUPPORT', 'PARTIAL'] as const;
export type Verdict = (typeof VERDICTS)[number] | 'UNVERIFIED';

export interface JudgeInput {
  claim: string;
  /** Evidence as plain text, already resolved from the sources. */
  evidence: string[];
}

export interface Judgement {
  verdict: Verdict;
  reasoning: string;
  model: string;
  inputTokens: number;
  outputTokens: number;
  costUsd: number;
}

export type Judge = (input: JudgeInput) => Promise<Judgement>;

/** Opus 5.5 by default; override with VERIFIER_MODEL. */
export const DEFAULT_MODEL = 'claude-opus-5-5';

/** USD per million tokens [input, output], for the cost record. Unknown models record cost 0. */
const PRICES: Record<string, [number, number]> = {
  'claude-opus-5-5': [4, 20],
  'claude-opus-5': [5, 25],
  'claude-opus-4-8': [5, 25],
  'claude-sonnet-5-5': [2, 10],
  'claude-haiku-5-5': [0.1, 0.5],
};

export function costUsd(model: string, inputTokens: number, outputTokens: number): number {
  const [input, output] = PRICES[model] ?? [0, 0];
  return (inputTokens * input + outputTokens * output) / 1e6;
}

export const VerdictSchema = z.object({
  verdict: z.enum(VERDICTS),
  reasoning: z.string(),
});

export const SYSTEM_PROMPT = `You check citations for Hey Bible World, an open dataset of the people, places and events of the Bible. Each request gives you one claim and the evidence cited for it. Decide whether that evidence, read on its own, supports the claim as stated.

- SUPPORTS: the evidence states or directly implies the claim.
- PARTIAL: the evidence supports part of the claim, or a weaker or vaguer version of it.
- DOES NOT SUPPORT: the evidence does not establish the claim. This includes evidence that is about the right subject but says something else, such as a prophecy about a place offered as evidence for who lived there.

Judge only the link between this evidence and this claim. Use your knowledge of the languages, translations and historical context to read the evidence correctly, but do not fill gaps with facts the evidence does not contain, and do not judge whether the claim is true by other means. Scripture evidence is given as STEPBible's word-by-word Greek or Hebrew with English glosses.

Give the verdict and one plain sentence of reasoning a reviewer can check.`;

export function renderRequest(input: JudgeInput): string {
  const evidence = input.evidence.map((e, i) => `<evidence index="${i + 1}">\n${e}\n</evidence>`).join('\n');
  return `<claim>\n${input.claim}\n</claim>\n${evidence}`;
}

/** A judge that asks Claude, with structured output and server-side refusal fallbacks. */
export function claudeJudge(client = new Anthropic({ maxRetries: 4 }), model = process.env.VERIFIER_MODEL ?? DEFAULT_MODEL): Judge {
  return async (input) => {
    const response = await client.beta.messages.parse({
      model,
      max_tokens: 4000,
      betas: ['server-side-fallback-2026-07-01'],
      fallbacks: 'default',
      output_config: { effort: 'medium', format: betaZodOutputFormat(VerdictSchema) },
      system: SYSTEM_PROMPT,
      messages: [{ role: 'user', content: renderRequest(input) }],
    });
    const usage = { inputTokens: response.usage.input_tokens, outputTokens: response.usage.output_tokens };
    const cost = costUsd(response.model, usage.inputTokens, usage.outputTokens);
    if (response.stop_reason === 'refusal') {
      const category = response.stop_details?.category ?? 'unknown';
      return { verdict: 'UNVERIFIED', reasoning: `The model declined to judge this claim (category: ${category}); a person must check it.`, model: response.model, ...usage, costUsd: cost };
    }
    const parsed = response.parsed_output;
    if (!parsed) {
      return { verdict: 'UNVERIFIED', reasoning: `The model's answer could not be parsed (stop reason: ${response.stop_reason}).`, model: response.model, ...usage, costUsd: cost };
    }
    return { verdict: parsed.verdict, reasoning: parsed.reasoning, model: response.model, ...usage, costUsd: cost };
  };
}
