import { appendFile } from 'node:fs/promises';
import { renderReport } from './report.js';
import { runValidation } from './run.js';

async function main(): Promise<number> {
  const { structural, content, ok } = await runValidation(process.cwd());
  const report = renderReport(structural, content);
  console.log(report);
  if (process.env.GITHUB_STEP_SUMMARY) await appendFile(process.env.GITHUB_STEP_SUMMARY, report);
  return ok ? 0 : 1;
}

main().then(
  (code) => {
    process.exitCode = code;
  },
  (error: Error) => {
    console.error(`✗ ${error.message}`);
    process.exitCode = 1;
  },
);
