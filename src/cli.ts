import { relative } from 'node:path';
import { compile, writeBuild } from './build.js';
import { checkData } from './check.js';

const root = process.cwd();
const command = process.argv[2];

async function main(): Promise<number> {
  if (command !== 'check' && command !== 'build') {
    console.error('Usage: tsx src/cli.ts <check|build>');
    return 2;
  }
  const { entities, scenes, problems } = await checkData(root);
  if (problems.length > 0) {
    for (const p of problems) console.error(`✗ ${p.path}: ${p.message}`);
    console.error(`\n${problems.length} problem(s) in ${entities.size} valid entit${entities.size === 1 ? 'y' : 'ies'}.`);
    return 1;
  }
  console.log(`✓ ${entities.size} entit${entities.size === 1 ? 'y' : 'ies'} passed the structural checks.`);
  if (scenes.length > 0) console.log(`✓ ${scenes.length} scene spec${scenes.length === 1 ? '' : 's'} passed the checks against the data.`);
  if (command === 'build') {
    const path = await writeBuild(root, compile([...entities.values()].map((e) => e.entity)));
    console.log(`Wrote ${relative(root, path)}`);
  }
  return 0;
}

process.exitCode = await main();
