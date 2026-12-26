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
  /** The list price of the tokens. A subscription is not charged for them. */
  costUsd: number;
}

export type Judge = (input: JudgeInput) => Promise<Judgement>;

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
