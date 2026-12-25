import { readFile } from 'node:fs/promises';
import { describe, expect, it } from 'bun:test';
import { compile, writeBuild } from '../src/build.js';
import { checkData } from '../src/check.js';
import { sampleWith } from './helpers.js';

describe('build', () => {
  it('compiles entities sorted by id, and the output is identical on every run', async () => {
    const root = await sampleWith();
    const { entities } = await checkData(root);
    const build = compile([...entities.values()].map((e) => e.entity));
    expect(Object.keys(build.entities)).toEqual(['event.birth-of-jesus', 'person.jesus', 'place.bethlehem-judah']);

    const path = await writeBuild(root, build);
    const first = await readFile(path, 'utf8');
    await writeBuild(root, compile([...entities.values()].reverse().map((e) => e.entity)));
    expect(await readFile(path, 'utf8')).toBe(first);
  });
});
