import Anthropic from '@anthropic-ai/sdk';
import { betaZodOutputFormat } from '@anthropic-ai/sdk/helpers/beta/zod';
import { z } from 'zod';

export const VERDICTS = ['SUPPORTS', 'DOES NOT SUPPORT', 'PARTIAL'] as const;
export type Verdict = (typeof VERDICTS)[number] | 'UNVERIFIED';

export interface JudgeInput {
  /** The name of the entry the claim belongs to. Context for the judge, not part of the claim. */
  subject: string;
  claim: string;
  /** True when the data presents the claim as one of several views or as a tradition, not as settled. */
  isView: boolean;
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

The request also names the entry that the claim belongs to. Use it only to understand what the claim is about. It is a title, not something the evidence has to show.

Some claims are marked as a view. The dataset does not say a view is true: it records a position that people hold, or a tradition, and shows it as disputed or low confidence. For a view, decide whether the evidence shows that the position has been held or proposed, or gives a reason for it. Evidence that also lists other positions, or doubts this one, still SUPPORTS it. Every specific detail in the claim, such as who held it, a date or a place, must still be in the evidence.

Judge only the link between this evidence and this claim. Use your knowledge of the languages, translations and historical context to read the evidence correctly, but do not fill gaps with facts the evidence does not contain, and do not judge whether the claim is true by other means. Scripture evidence may come with the verses just before it, marked as context that is not cited. Use them only to tell who or what the cited verses refer to, such as who "he" is or which town "the same region" is near. What the claim says happened must be in the cited verses themselves: if only the context says it, the evidence does not support it.

Do not mark a claim down for naming a person or place that the cited verses and context clearly identify in other words, or for wording that means the same as the evidence.

Scripture evidence is given as STEPBible's word-by-word Greek or Hebrew with English glosses.

Give the verdict and one plain sentence of reasoning a reviewer can check.`;

export function renderRequest(input: JudgeInput): string {
  const evidence = input.evidence.map((e, i) => `<evidence index="${i + 1}">\n${e}\n</evidence>`).join('\n');
  const kind = input.isView ? ' kind="view"' : '';
  return `<entry>${input.subject}</entry>\n<claim${kind}>\n${input.claim}\n</claim>\n${evidence}`;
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
