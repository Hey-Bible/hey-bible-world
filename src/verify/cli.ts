import { appendFile, mkdir, writeFile } from 'node:fs/promises';
import { join } from 'node:path';
import { claudeCodeJudge } from './claude-code.js';
import { grokJudge } from './grok.js';
import { claudeJudge } from './judge.js';
import { renderVerifyReport } from './report.js';
import { verify } from './verify.js';

const root = process.cwd();
const all = process.argv.includes('--all');
// These use a sign-in on this machine where there is no API key, as on the Mac Mini.
const pickJudge = () => {
  if (process.argv.includes('--grok')) return grokJudge();
  if (process.argv.includes('--claude-code')) return claudeCodeJudge();
  return claudeJudge();
};
const base = process.env.VERIFY_BASE_REF ?? 'origin/main';

async function main(): Promise<number> {
  const result = await verify(root, { judge: pickJudge(), base, all });
  const report = renderVerifyReport(result);
  console.log(report);
  if (process.env.GITHUB_STEP_SUMMARY) await appendFile(process.env.GITHUB_STEP_SUMMARY, report);
  // Saved for the review bridge (#9), which shows each verdict on its claim card.
  await mkdir(join(root, 'build'), { recursive: true });
  await writeFile(join(root, 'build', 'verifier.json'), `${JSON.stringify(result, null, 2)}\n`);
  return result.ok ? 0 : 1;
}

main().then(
  (code) => {
    process.exitCode = code;
  },
  (error: Error) => {
    console.error(`✗ The verifier could not run: ${error.message}`);
    process.exitCode = 1;
  },
);
