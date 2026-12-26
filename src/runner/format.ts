import { totals, type RunRecord } from './records.js';

export const fmtTokens = (n: number) => (n >= 1e6 ? `${(n / 1e6).toFixed(1)}M` : n >= 1e3 ? `${(n / 1e3).toFixed(1)}k` : String(n));

function formatRun(run: RunRecord): string {
  const { tokens } = run;
  const details = [
    run.model,
    run.endedAt && `${((run.endedAt.getTime() - run.startedAt.getTime()) / 60_000).toFixed(1)} min`,
    run.costUsd !== null && `$${run.costUsd.toFixed(4)}`,
    run.endedAt && `in ${fmtTokens(tokens.input)} out ${fmtTokens(tokens.output)} cache r/w ${fmtTokens(tokens.cacheRead)}/${fmtTokens(tokens.cacheCreation)}`,
    run.pullRequestUrl,
    run.error,
  ].filter(Boolean);
  return `${run.startedAt.toISOString()}  ${run.status.padEnd(9)} ${run.jobKey}  ${details.join('  ')}\n    log: ${run.logPath}`;
}

export function formatRuns(runs: RunRecord[]): string {
  const t = totals(runs);
  return [
    ...runs.map(formatRun),
    `\n${t.runs} run(s), ${t.succeeded} succeeded, $${t.costUsd.toFixed(2)} total. Tokens: in ${fmtTokens(t.tokens.input)}, out ${fmtTokens(t.tokens.output)}, cache read ${fmtTokens(t.tokens.cacheRead)}, cache write ${fmtTokens(t.tokens.cacheCreation)}.`,
  ].join('\n');
}
