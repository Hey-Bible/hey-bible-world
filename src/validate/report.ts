import type { ValidationResult } from './validate.js';
import type { Problem } from '../types.js';

/** A Markdown report for the GitHub check summary, written so an agent can fix problems from it alone. */
export function renderReport(structural: Problem[], result: ValidationResult | undefined): string {
  const lines: string[] = ['# Data validation', ''];
  const errorCount = structural.length + (result?.errors.length ?? 0);
  lines.push(errorCount === 0 ? '✅ All checks passed.' : `❌ ${errorCount} problem(s) found.`, '');

  if (structural.length > 0) {
    lines.push('## Structure', '');
    for (const p of structural) lines.push(`- \`${p.path}\`: ${p.message}`);
    lines.push('', 'Content checks did not run because the structure is invalid.', '');
  }

  if (result && result.errors.length > 0) {
    lines.push('## Content', '');
    for (const e of result.errors) lines.push(`- \`${e.entity}\`${e.where ? ` (${e.where})` : ''}: ${e.message}`);
    lines.push('');
  }

  if (result && result.claims.length > 0) {
    lines.push('## Confidence levels assigned', '', '| Entity | Claim | Confidence | Alternatives |', '|---|---|---|---|');
    for (const c of result.claims) {
      const alts = c.alternatives.map((a) => `${a.text} (${a.confidence})`).join('; ') || '';
      lines.push(`| \`${c.entity}\` | ${cell(c.text)} | ${c.confidence} | ${cell(alts)} |`);
    }
    lines.push('');
  }
  return `${lines.join('\n').trimEnd()}\n`;
}

/** Text safe inside one Markdown table cell: pipes escaped, line breaks folded to spaces. */
export function cell(text: string): string {
  return text.trim().replace(/\s*\r?\n\s*/g, ' ').replace(/\|/g, '\\|');
}
