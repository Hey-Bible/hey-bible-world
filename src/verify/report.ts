import type { VerifyResult } from './verify.js';

const ICONS: Record<string, string> = { SUPPORTS: '✅', PARTIAL: '⚠️', 'DOES NOT SUPPORT': '❌', UNVERIFIED: '❔' };

/** A Markdown report for the GitHub check summary. */
export function renderVerifyReport(result: VerifyResult): string {
  const lines = ['# Evidence verification', ''];
  if (result.error) return `${[...lines, `❌ ${result.error}`].join('\n')}\n`;
  if (result.positions.length === 0) return `${[...lines, '✅ No new or changed claims to verify.'].join('\n')}\n`;

  const failed = result.positions.filter((p) => p.verdict !== 'SUPPORTS').length;
  lines.push(
    failed === 0
      ? `✅ The evidence supports all ${result.positions.length} new or changed claim(s).`
      : `❌ ${failed} of ${result.positions.length} claim(s) are not fully supported by their evidence.`,
    '',
  );
  lines.push('| | Entity | Claim | Verdict | Reasoning |', '|---|---|---|---|---|');
  const cell = (s: string) => s.replace(/\|/g, '\\|').replace(/\n/g, ' ');
  for (const p of result.positions) {
    lines.push(`| ${ICONS[p.verdict] ?? ''} | \`${p.entity}\` (${p.where}) | ${cell(p.claim)} | ${p.verdict} | ${cell(p.reasoning)} |`);
  }
  const tokensIn = result.positions.reduce((n, p) => n + p.inputTokens, 0);
  const tokensOut = result.positions.reduce((n, p) => n + p.outputTokens, 0);
  const cost = result.positions.reduce((n, p) => n + p.costUsd, 0);
  const models = [...new Set(result.positions.map((p) => p.model))].join(', ');
  lines.push('', `Model: ${models}. Tokens: ${tokensIn} in, ${tokensOut} out. Cost: $${cost.toFixed(4)}.`);
  return `${lines.join('\n')}\n`;
}
