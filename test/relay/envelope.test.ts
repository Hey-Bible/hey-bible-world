import { describe, expect, it } from 'bun:test';
import { automateItEventId, fromAutomateIt, fromGitHub, MalformedEvent } from '../../relay/src/envelope.js';
import { automateItEvent, closedEvent, labeledEvent, pushEvent, reviewEvent } from './webhooks.js';

const AT = '2026-12-19T12:00:00.000Z';

describe('fromGitHub', () => {
  it('keeps only the numbers of a changes-requested review', () => {
    expect(fromGitHub('pull_request_review', reviewEvent(30, 99), AT)).toEqual({
      source: 'github',
      event: 'pull_request_review',
      ids: { pullRequest: 30, review: 99 },
      receivedAt: AT,
    });
  });

  it('keeps only the number of an issue labeled agent', () => {
    expect(fromGitHub('issues', labeledEvent(12), AT)).toEqual({ source: 'github', event: 'issues', ids: { issue: 12 }, receivedAt: AT });
  });

  it('keeps a closed pull request and a push to main, which can make room for work or add it', () => {
    expect(fromGitHub('pull_request', closedEvent(30), AT)).toEqual({ source: 'github', event: 'pull_request', ids: { pullRequest: 30 }, receivedAt: AT });
    expect(fromGitHub('push', pushEvent('refs/heads/main'), AT)).toEqual({ source: 'github', event: 'push', ids: {}, receivedAt: AT });
  });

  it.each([
    ['an opened pull request', 'pull_request', { ...closedEvent(30), action: 'opened' }],
    ['a push to another branch', 'push', pushEvent('refs/heads/agent/issue-12')],
    ['a tag named like the branch', 'push', pushEvent('refs/tags/main')],
    ['an approval', 'pull_request_review', { ...reviewEvent(30, 99), review: { id: 99, state: 'approved' } }],
    ['a dismissed review', 'pull_request_review', { ...reviewEvent(30, 99), action: 'dismissed' }],
    ['another label', 'issues', { ...labeledEvent(12), label: { name: 'bug' } }],
    ['an unlabeled issue', 'issues', { ...labeledEvent(12), action: 'unlabeled' }],
    ['a comment', 'issue_comment', { action: 'created', issue: { number: 12 } }],
    ['the ping GitHub sends for a new webhook', 'ping', { zen: 'Design for failure.' }],
    ['no event header', null, reviewEvent(30, 99)],
  ])('ignores %s', (_name, event, body) => {
    expect(fromGitHub(event, body, AT)).toBeNull();
  });

  it('rejects an id that is not a whole number', () => {
    expect(() => fromGitHub('issues', { ...labeledEvent(12), issue: { number: '12; rm -rf /' } }, AT)).toThrow(MalformedEvent);
    expect(() => fromGitHub('pull_request_review', { ...reviewEvent(30, 99), pull_request: undefined }, AT)).toThrow(MalformedEvent);
    expect(() => fromGitHub('push', { ref: 'refs/heads/undefined' }, AT)).toThrow(MalformedEvent);
  });
});

describe('fromAutomateIt', () => {
  it.each(['task.approved', 'task.rejected', 'task.commented'])('reduces %s to ids, without the comment, title or reviewer', (type) => {
    expect(fromAutomateIt(automateItEvent(type), AT)).toEqual({ source: 'automate-it', event: type, ids: { workspace: 'ws-1', task: 'task-1' }, receivedAt: AT });
  });

  it('ignores task.unapproved and anything it does not know', () => {
    expect(fromAutomateIt(automateItEvent('task.unapproved'), AT)).toBeNull();
    expect(fromAutomateIt(null, AT)).toBeNull();
  });

  it('rejects ids that are missing or not id-shaped', () => {
    expect(() => fromAutomateIt({ ...automateItEvent('task.approved'), task: {} }, AT)).toThrow(MalformedEvent);
    expect(() => fromAutomateIt({ ...automateItEvent('task.approved'), task: { id: '$(reboot)' } }, AT)).toThrow(MalformedEvent);
    expect(() => automateItEventId({})).toThrow(MalformedEvent);
  });
});
