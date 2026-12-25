import { execFileSync } from 'node:child_process';
import { mkdtemp, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import type Anthropic from '@anthropic-ai/sdk';
import { describe, expect, it } from 'vitest';
import { changedPositions, entityAt } from '../src/verify/changes.js';
import { claudeJudge, costUsd, type Judge, type JudgeInput, renderRequest, SYSTEM_PROMPT } from '../src/verify/judge.js';
import { renderVerifyReport } from '../src/verify/report.js';
import { verify } from '../src/verify/verify.js';
import type { Entity } from '../src/types.js';
import { sampleWith } from './helpers.js';

/** A judge that records what it was asked and answers from a lookup. */
function fakeJudge(verdicts: Record<string, 'SUPPORTS' | 'PARTIAL' | 'DOES NOT SUPPORT'> = {}): Judge & { calls: JudgeInput[] } {
  const calls: JudgeInput[] = [];
  const judge = (async (input: JudgeInput) => {
    calls.push(input);
    const verdict = Object.entries(verdicts).find(([claim]) => input.claim.includes(claim))?.[1] ?? 'SUPPORTS';
    return { verdict, reasoning: `fake: ${verdict}`, model: 'claude-opus-5-5', inputTokens: 100, outputTokens: 10, costUsd: costUsd('claude-opus-5-5', 100, 10) };
  }) as Judge & { calls: JudgeInput[] };
  judge.calls = calls;
  return judge;
}

const entity = (claims: unknown[]): Entity => ({ id: 'place.x', name: 'X', claims });
const claim = (id: string, text: string, alternatives?: unknown[]) => ({ id, claim: text, basis: 'tradition', evidence: [{ type: 'scripture', ref: 'Luke 2:4' }], ...(alternatives ? { alternatives } : {}) });

describe('changedPositions', () => {
  it('treats every position of a new entity as changed', () => {
    const head = entity([claim('a', 'A', [{ claim: 'A2' }]), claim('b', 'B')]);
    expect(changedPositions(undefined, head).map((p) => p.where)).toEqual(['a', 'a/alternative 1', 'b']);
  });

  it('finds only the claims and alternatives that changed', () => {
    const base = entity([claim('a', 'A', [{ claim: 'A2' }]), claim('b', 'B')]);
    const head = entity([claim('a', 'A', [{ claim: 'A2' }, { claim: 'A3' }]), claim('b', 'B, edited'), claim('c', 'C')]);
    expect(changedPositions(base, head).map((p) => p.where)).toEqual(['a/alternative 2', 'b', 'c']);
    expect(changedPositions(base, base)).toEqual([]);
  });
});

describe('entityAt', () => {
  it('reads an entity file as it was at a git ref', async () => {
    const root = await mkdtemp(join(tmpdir(), 'hbw-git-'));
    const git = (...args: string[]) => execFileSync('git', args, { cwd: root, stdio: 'pipe' });
    git('init', '-q', '-b', 'main');
    git('config', 'user.email', 'test@example.org');
    git('config', 'user.name', 'Test');
    await writeFile(join(root, 'x.yaml'), 'id: place.x\nname: Before\nclaims: []\n');
    git('add', '.');
    git('commit', '-q', '-m', 'base');
    await writeFile(join(root, 'x.yaml'), 'id: place.x\nname: After\nclaims: []\n');
    expect(entityAt(root, 'main', 'x.yaml')?.name).toBe('Before');
    expect(entityAt(root, 'main', 'missing.yaml')).toBeUndefined();
  });
});

describe('verify', () => {
  it('sends each position with the full text of its evidence', async () => {
    const judge = fakeJudge();
    const result = await verify(await sampleWith(), { judge, all: true, cacheDerived: false });
    expect(result.ok).toBe(true);
    expect(result.positions).toHaveLength(6);

    const birthplace = judge.calls.find((c) => c.subject === 'Bethlehem' && c.claim === 'Birthplace of Jesus');
    expect(birthplace?.evidence[0]).toMatch(/^Luke 2:4-7\n2:4 /);
    expect(birthplace?.evidence[0]).toContain('[Went up]');
    expect(birthplace?.evidence[0]).toContain('[Bethlehem,]');
    expect(birthplace?.evidence[0]).toContain('\n2:7 ');

    // The verses before are there to say who "he" is, and are marked as not cited.
    expect(birthplace?.evidence[0]).toMatch(/2:7 [^]*Context, the verses just before \(not cited\):\n2:1 [^]*\n2:3 /);
    expect(birthplace?.evidence[0]?.match(/\n2:4 /g)).toHaveLength(1);

    const cave = judge.calls.find((c) => c.claim.includes('cave'));
    expect(cave?.isView).toBe(true);
    expect(cave?.evidence[0]).toContain('Dialogue with Trypho');
    expect(cave?.evidence[0]).toContain('Surrounding text:');
    expect(cave?.evidence[0]).toContain('since Joseph could not find a lodging in that village');

    const location = judge.calls.find((c) => c.claim.includes('modern Bethlehem'));
    expect(location?.evidence[0]).toContain('record "Bethlehem 1"');
    expect(location?.evidence[0]).toContain('Coordinates in this record: latitude 31.704306, longitude 35.207639');
    expect(location?.isView).toBe(false);
  });

  it('fails when the evidence does not support a claim, as in the Micah example', async () => {
    const root = await sampleWith({
      'data/places/micah-test.yaml':
        'id: place.micah-test\nname: Bethlehem\nkind: settlement\nclaims:\n  - { id: home-of-micah, claim: Bethlehem was the home of the prophet Micah, basis: scripture-explicit, evidence: [{ type: scripture, ref: "Micah 5:2" }] }\n',
    });
    const judge = fakeJudge({ 'home of the prophet Micah': 'DOES NOT SUPPORT' });
    const result = await verify(root, { judge, all: true, cacheDerived: false });
    expect(result.ok).toBe(false);
    const micah = judge.calls.find((c) => c.claim.includes('Micah'));
    expect(micah?.evidence[0]).toMatch(/^Micah 5:2\n5:2 /);
    expect(micah?.evidence[0]).toMatch(/Beth/);
    expect(renderVerifyReport(result)).toContain('| ❌ | `place.micah-test` (home-of-micah) | Bethlehem was the home of the prophet Micah | DOES NOT SUPPORT |');
  });

  it('verifies only what changed since the base ref, and nothing when nothing changed', async () => {
    const root = await sampleWith();
    const git = (...args: string[]) => execFileSync('git', args, { cwd: root, stdio: 'pipe' });
    git('init', '-q', '-b', 'main');
    git('config', 'user.email', 'test@example.org');
    git('config', 'user.name', 'Test');
    git('add', '.');
    git('commit', '-q', '-m', 'base');

    const unchanged = fakeJudge();
    expect(await verify(root, { judge: unchanged, base: 'main', cacheDerived: false })).toEqual({ positions: [], ok: true });
    expect(unchanged.calls).toEqual([]);

    await writeFile(
      join(root, 'data/people/jesus.yaml'),
      'id: person.jesus\nname: Jesus\nsex: male\nclaims:\n  - id: born-in-bethlehem\n    claim: Born in Bethlehem of Judea, in the days of Herod the king\n    basis: scripture-explicit\n    evidence:\n      - { type: scripture, ref: "Matthew 2:1" }\n',
    );
    const changed = fakeJudge();
    const result = await verify(root, { judge: changed, base: 'main', cacheDerived: false });
    expect(result.positions.map((p) => `${p.entity}#${p.where}`)).toEqual(['person.jesus#born-in-bethlehem']);
  });

  it('refuses to run on structurally invalid data', async () => {
    const result = await verify(await sampleWith({ 'data/people/bad.yaml': 'id: person.bad\n' }), { judge: fakeJudge(), all: true });
    expect(result.ok).toBe(false);
    expect(renderVerifyReport(result)).toContain('Fix the validate check first');
  });
});

describe('claudeJudge', () => {
  /** A stand-in for the SDK client that returns a canned response and records the request. */
  function stubClient(response: Record<string, unknown>) {
    const requests: Record<string, unknown>[] = [];
    const client = {
      beta: {
        messages: {
          parse: async (params: Record<string, unknown>) => {
            requests.push(params);
            return { model: 'claude-opus-5-5', usage: { input_tokens: 2000, output_tokens: 100 }, stop_reason: 'end_turn', stop_details: null, ...response };
          },
        },
      },
    } as unknown as Anthropic;
    return { client, requests };
  }

  it('returns the parsed verdict with tokens and cost, and asks for fallbacks and structured output', async () => {
    const { client, requests } = stubClient({ parsed_output: { verdict: 'PARTIAL', reasoning: 'Only half.' } });
    const result = await claudeJudge(client)({ subject: 'X', claim: 'c', isView: false, evidence: ['e'] });
    expect(result).toEqual({ verdict: 'PARTIAL', reasoning: 'Only half.', model: 'claude-opus-5-5', inputTokens: 2000, outputTokens: 100, costUsd: 0.01 });
    expect(requests[0]).toMatchObject({ model: 'claude-opus-5-5', fallbacks: 'default', betas: ['server-side-fallback-2026-07-01'], system: SYSTEM_PROMPT });
    expect((requests[0] as { output_config: { effort: string } }).output_config.effort).toBe('medium');
  });

  it('turns a refusal or an unparseable answer into UNVERIFIED, which fails the check', async () => {
    const refused = await claudeJudge(stubClient({ stop_reason: 'refusal', stop_details: { category: 'general_harms' }, parsed_output: null }).client)({ subject: 'X', claim: 'c', isView: false, evidence: [] });
    expect(refused.verdict).toBe('UNVERIFIED');
    expect(refused.reasoning).toContain('general_harms');
    const garbled = await claudeJudge(stubClient({ stop_reason: 'max_tokens', parsed_output: null }).client)({ subject: 'X', claim: 'c', isView: false, evidence: [] });
    expect(garbled.verdict).toBe('UNVERIFIED');
  });

  it('wraps the claim and each piece of evidence in tags', () => {
    const input = { subject: 'Mary', claim: 'C', isView: false, evidence: ['one', 'two'] };
    expect(renderRequest({ ...input, isView: true })).toContain('<claim kind="view">\nC\n</claim>');
    expect(renderRequest(input)).toBe('<entry>Mary</entry>\n<claim>\nC\n</claim>\n<evidence index="1">\none\n</evidence>\n<evidence index="2">\ntwo\n</evidence>');
  });

  it('prices tokens per model', () => {
    expect(costUsd('claude-opus-5-5', 1_000_000, 1_000_000)).toBe(24);
    expect(costUsd('unknown-model', 1000, 1000)).toBe(0);
  });
});

describe('renderVerifyReport', () => {
  it('says when there is nothing to verify', () => {
    expect(renderVerifyReport({ positions: [], ok: true })).toContain('No new or changed claims to verify.');
  });
});
