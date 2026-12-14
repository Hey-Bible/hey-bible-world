import { totals, type RunSummary } from './records.js';

export const fmtTokens = (n: number) => (n >= 1e6 ? `${(n / 1e6).toFixed(1)}M` : n >= 1e3 ? `${(n / 1e3).toFixed(1)}k` : String(n));

export function formatRuns(runs: RunSummary[]): string {
  const lines = runs.map((run) => {
    const f = run.finished;
    const status = f ? f.status : 'running or abandoned';
    const cost = f?.costUsd != null ? `$${f.costUsd.toFixed(4)}` : '-';
    const tokens = f ? `in ${fmtTokens(f.tokens.input)} out ${fmtTokens(f.tokens.output)} cache r/w ${fmtTokens(f.tokens.cacheRead)}/${fmtTokens(f.tokens.cacheCreation)}` : '';
    const minutes = f ? `${(f.durationMs / 60_000).toFixed(1)} min` : '';
    const pr = f?.pullRequestUrl ? ` ${f.pullRequestUrl}` : '';
    return `${run.startedAt}  ${status.padEnd(9)} ${run.jobKey}  ${f?.model ?? ''} ${minutes} ${cost} ${tokens}${pr}\n    log: ${run.logPath}`;
  });
  const t = totals(runs);
  lines.push(
    `\n${t.runs} run(s), ${t.succeeded} succeeded, $${t.costUsd.toFixed(2)} total. Tokens: in ${fmtTokens(t.tokens.input)}, out ${fmtTokens(t.tokens.output)}, cache read ${fmtTokens(t.tokens.cacheRead)}, cache write ${fmtTokens(t.tokens.cacheCreation)}.`,
  );
  return lines.join('\n');
}
