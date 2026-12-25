# How work gets approved

Our agents run on self-hosted Mac hardware and are meant to work around the clock. A person can't approve work at that pace, so most of it has to merge without one. This page says what a person decides, what merges by itself, and how a person's decision gets back to the agent.

## Where things stand

The rules below are the design, and **automatic merging is off**. A person merges every pull request until the pieces marked "not built" exist.

| Piece | State |
|---|---|
| Validator: citations, quotes, dates, coordinates | Built ([#18](https://github.com/Hey-Bible/hey-bible-world/pull/18)) |
| Verifier: does the evidence support the claim? | Built ([#20](https://github.com/Hey-Bible/hey-bible-world/pull/20)), but the GitHub check skips itself without an API key and still shows green |
| Self-hosted runner | Built ([#19](https://github.com/Hey-Bible/hey-bible-world/pull/19)), paused, no unattended run yet |
| Webhook relay | Built and tested locally ([#25](https://github.com/Hey-Bible/hey-bible-world/pull/25)), not deployed |
| Merge gate: required checks, protected files, second-agent review | Not built ([#10](https://github.com/Hey-Bible/hey-bible-world/issues/10)) |
| Visual review tasks in Automate It | Not built ([#9](https://github.com/Hey-Bible/hey-bible-world/issues/9)) |
| Daily summary of what merged | Not built |

## What a person decides

| Decision | Examples | Where |
|---|---|---|
| How it looks | Renders, maps, character designs, 3D models | A review task in [Automate It](https://automate.it.com) |
| Direction | What to build next; which position a scene shows when the evidence is divided; how Jesus and God's presence are depicted; a new kind of source; spending | A GitHub issue where the agent asks the question |
| The rules | The validator, the verifier, the confidence rubric, the schemas, the source registry, CI, the runner, its prompts and its permissions | A pull request on GitHub |

An agent that needs one of these decisions asks, sets that job aside and moves on to the next one. One open question should never stop the rest of the queue.

## What merges by itself

A data or code pull request merges without a person when all of these hold:

1. **Every check ran and passed.** A check that skipped itself, for example because a key was missing, counts as a failure.
2. **A second agent reviewed it.** The reviewer starts fresh and does not see the author's reasoning. Passing tests are not enough on their own, because the author also wrote the tests.
3. **It leaves the rules alone.** A change to any file in the "rules" row above waits for a person. The checks run code from the pull request itself, so without this an agent could edit a check and then pass it.
4. **It is small enough to undo.** One entity or one issue per pull request, so a bad merge can be reverted without taking other work with it.

The agent that wrote a change must not be able to report its own checks as passed.

## Catching what the checks miss

The checks can show that a source says something. They cannot show that the source is right. A daily summary lists what merged, and a person spot-checks a few merged claims each week. A mistake is fixed in the data, and we ask whether a check could have caught it.

## Visual decisions in Automate It

1. The agent renders a scene, uploads the frames and clip to R2, and creates a review-only task. The title is the question, such as "Does the shepherds' field at night look right?" The task holds a gallery of the frames and clip, with captions.
2. The reviewer approves, or rejects with a comment.
3. A rejected task goes back to the agent that created it, with the comment. The agent re-renders, adds the new frames to the **same task** and sends it back for review, so the whole exchange stays in one thread.
4. Once the reviewer approves, the agent records the outcome in the repository, such as marking the scene's look as approved and noting which render it was, in an ordinary pull request.

The task is the only record of the decision. Git records the outcome. Code that changes how something looks can merge like other code, but the new look is not used anywhere until a person approves it.

## Waking the agent without polling

The runner starts a fresh agent run for each job. Without the relay it finds jobs only by checking GitHub on a schedule, which means a delay after every decision and a steady stream of calls that mostly find nothing. Automate It and GitHub can both announce a decision the moment it happens with a webhook, but a webhook needs a public address to call, and the self-hosted runner doesn't have one.

A small relay on Cloudflare will bridge the gap:

```mermaid
sequenceDiagram
    participant R as Reviewer
    participant A as Automate It / GitHub
    participant W as Cloudflare Worker (public URL)
    participant L as Listener on the runner's machine
    participant J as Runner
    L->>W: opens a WebSocket and keeps it open (outbound only)
    R->>A: rejects a render with a comment
    A->>W: signed webhook: task.rejected
    W->>W: checks the signature, queues a small envelope
    W->>L: sends the envelope over the open WebSocket
    L->>J: run a pass for this task now
    J->>A: reads the task and the comment
    J->>J: starts a fresh agent run to revise
    L->>W: acknowledges; the envelope is deleted
```

- **The Worker** has the public URL. It checks every request's signature (Automate It signs the body with HMAC-SHA256 and a timestamp; GitHub sends `X-Hub-Signature-256`) and turns anything unsigned, forged or stale away. It keeps only a small envelope (which system, which event, which ids) in a Durable Object queue.
- **The listener** runs on the same machine as the runner. It opens a WebSocket to the Worker and keeps it open. The connection goes outward, so no port on our network is ever opened. If the machine is off, envelopes wait in the queue and arrive in order when it reconnects.
- **Events are hints, never instructions.** The listener doesn't pass the webhook's contents to an agent. It tells the runner which job to look at, and the runner reads the real state from GitHub or Automate It before it acts, the same as a scheduled pass. A forged, repeated or out-of-order event can at most trigger a pass that finds nothing to do.
- **A slow backstop.** The scheduled pass still runs (every 5 minutes today, every 30 once the relay is live), to catch anything a webhook missed.

Nothing in the relay runs AI, and nothing on the runner's machine accepts incoming connections.

### Status

Built and tested locally in [#25](https://github.com/Hey-Bible/hey-bible-world/pull/25), and not deployed yet. Automate It events depend on webhook support in Automate It ([workingdevshero/automate-it#1782](https://github.com/workingdevshero/automate-it/pull/1782)).

### Doing this in your own project

You need four things: a service that sends signed webhooks, a Cloudflare Worker with a Durable Object to verify and queue them, a small process on your machine that keeps a WebSocket open to the Worker, and a job runner that treats each event as a prompt to re-check state rather than as a command. The relay code is in `relay/`, and `runner/README.md` has the setup steps.

One trap to avoid: neither GitHub nor Automate It signs the header that carries the delivery id. If you drop repeated events by that header alone, anyone who captures a signed request can replay it under a new id. Use something the signature covers, such as an event id inside the signed body, or the signature itself.

### Interactive Claude Code sessions

The relay wakes the runner, which starts new agent runs. Pushing an event into a Claude Code session that's already open is a different problem. Claude Code has two research-preview features for it, MCP events and channels, and both currently work only in a local terminal session. We don't depend on either.
