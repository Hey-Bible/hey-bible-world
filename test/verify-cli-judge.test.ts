import { describe, expect, it } from 'bun:test';
import { z } from 'zod';
import { cliRunner, readOutput } from '../src/verify/cli-judge.js';

const env = { PATH: process.env.PATH };

describe('cliRunner', () => {
  it('sends the input and returns the output and exit code, from outside the checkout', async () => {
    const run = await cliRunner('sh')(['-c', 'cat; pwd; echo problem >&2; exit 3'], 'question\n', env);
    expect(run).toMatchObject({ code: 3, stderr: 'problem\n' });
    expect(run.stdout).toStartWith('question\n');
    expect(run.stdout).not.toContain(process.cwd());
  });

  it('says which program could not be started', async () => {
    await expect(cliRunner('no-such-program')([], '', env)).rejects.toThrow('Could not start no-such-program');
  });

  it('reports the exit code of a program that stops without reading its input', async () => {
    expect(await cliRunner('sh')(['-c', 'exit 4'], 'x'.repeat(1_000_000), env)).toMatchObject({ code: 4 });
  });
});

describe('readOutput', () => {
  const schema = z.object({ a: z.number() });

  it('gives undefined for output that is not JSON or has the wrong shape', () => {
    expect(readOutput('{"a": 1}', schema)).toEqual({ a: 1 });
    expect(readOutput('Please sign in', schema)).toBeUndefined();
    expect(readOutput('{"a": "one"}', schema)).toBeUndefined();
  });
});
