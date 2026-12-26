/**
 * What the relay keeps of a webhook: which system, which event and which ids. Titles,
 * comments and everything else a person typed are dropped here and never reach the runner.
 */
export interface Envelope {
  source: 'github' | 'automate-it';
  event: string;
  ids: Record<string, string | number>;
  /** When the relay received it. */
  receivedAt: string;
}

/** An envelope as the relay sends it. The listener replies `{ "ack": id }` once it has acted on it. */
export interface QueuedEnvelope extends Envelope {
  /** Queue position. Always increases, so it is also the delivery order. */
  id: number;
}

/** The issue label the runner works from (`issueLabel` in the runner's config). */
const ISSUE_LABEL = 'agent';
const AUTOMATE_IT_EVENTS = new Set(['task.approved', 'task.rejected', 'task.commented']);

/** Thrown for a correctly signed body that is missing what its event should have. */
export class MalformedEvent extends Error {}

type Fields = Record<string, unknown> | undefined;
const field = (value: unknown, name: string) => (value as Fields)?.[name];

function numberId(value: unknown, what: string): number {
  if (!Number.isSafeInteger(value) || (value as number) < 1) throw new MalformedEvent(`${what} is missing`);
  return value as number;
}

function textField(value: unknown, what: string): string {
  if (typeof value !== 'string' || !value) throw new MalformedEvent(`${what} is missing`);
  return value;
}

function textId(value: unknown, what: string): string {
  if (typeof value !== 'string' || !/^[\w-]{1,64}$/.test(value)) throw new MalformedEvent(`${what} is missing`);
  return value;
}

/** Reduces a GitHub webhook to an envelope, or null if the runner has no use for it. */
export function fromGitHub(event: string | null, body: unknown, receivedAt: string): Envelope | null {
  const action = field(body, 'action');
  if (event === 'pull_request_review') {
    const review = field(body, 'review');
    if (action !== 'submitted' || field(review, 'state') !== 'changes_requested') return null;
    const ids = {
      pullRequest: numberId(field(field(body, 'pull_request'), 'number'), 'pull_request.number'),
      review: numberId(field(review, 'id'), 'review.id'),
    };
    return { source: 'github', event, ids, receivedAt };
  }
  if (event === 'issues') {
    if (action !== 'labeled' || field(field(body, 'label'), 'name') !== ISSUE_LABEL) return null;
    return { source: 'github', event, ids: { issue: numberId(field(field(body, 'issue'), 'number'), 'issue.number') }, receivedAt };
  }
  // A merged or closed pull request can make room for more research.
  if (event === 'pull_request' && action === 'closed') {
    return { source: 'github', event, ids: { pullRequest: numberId(field(field(body, 'pull_request'), 'number'), 'pull_request.number') }, receivedAt };
  }
  // A change to main can add to the research queue. A push has no id the runner needs.
  if (event === 'push') {
    const branch = textField(field(field(body, 'repository'), 'default_branch'), 'repository.default_branch');
    return field(body, 'ref') === `refs/heads/${branch}` ? { source: 'github', event, ids: {}, receivedAt } : null;
  }
  return null;
}

/** Reduces an Automate It webhook. Reads the event type from the signed body, not from the unsigned header. */
export function fromAutomateIt(body: unknown, receivedAt: string): Envelope | null {
  const event = field(body, 'type');
  if (typeof event !== 'string' || !AUTOMATE_IT_EVENTS.has(event)) return null;
  const ids = {
    workspace: textId(field(field(body, 'workspace'), 'id'), 'workspace.id'),
    task: textId(field(field(body, 'task'), 'id'), 'task.id'),
  };
  return { source: 'automate-it', event, ids, receivedAt };
}

/** The event's own id. It is inside the signed body and the same on every retry. */
export const automateItEventId = (body: unknown) => textId(field(body, 'id'), 'id');
