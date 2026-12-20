# How review works

Agents on our Mac Mini work around the clock, and a person approves everything they produce. This page covers where each kind of decision is made, and how a decision reaches the agent within seconds even though the Mac Mini sits on a home network that nothing outside can call.

## One home for every decision

| Kind of work | Where a person decides | What they see | When they say no |
|---|---|---|---|
| Data: people, places, events, claims | A pull request on GitHub | The diff, plus the validator and verifier results ([validation.md](validation.md)) | They request changes; the agent revises the same pull request |
| Code: the validator, runner, viewer, render scripts | A pull request on GitHub | The diff and CI | Normal code review |
| Visual: renders, maps, character designs, 3D models | A review task in [Automate It](https://automate.it.com) | The frames, the clip or the model, with the question being asked | They reject with a comment; the task goes back to the agent |

Each decision is recorded in exactly one place. An earlier design sent data reviews through Automate It as well and copied each decision onto the pull request as a commit status. That left two records of every decision, and the agent had to follow the copy on GitHub while the original sat in Automate It. Text is best reviewed as a diff and pictures are best reviewed as pictures, so each kind of decision now lives where it is easiest to make.

## Visual decisions in Automate It

1. The agent renders a scene, uploads the frames and clip to R2, and creates a review-only task. The title is the question, such as "Does the shepherds' field at night look right?" The task holds a gallery of the frames and clip, with captions.
2. The reviewer approves, or rejects with a comment.
3. A rejected task goes back to the agent that created it, with the comment. The agent re-renders, adds the new frames to the **same task** and sends it back for review, so the whole exchange stays in one thread.
4. Once the reviewer approves, the agent records the outcome in the repository, such as marking the scene's look as approved and noting which render it was, in an ordinary pull request.

The task is the only record of the decision. Git records the outcome.

## Waking the agent without polling

The runner starts a fresh agent run for each job. It used to find jobs only by checking GitHub every few minutes, which meant a delay after every review and a steady stream of calls that mostly found nothing. Automate It and GitHub can both announce a decision the moment it happens with a webhook, but a webhook needs a public address to call, and the Mac Mini doesn't have one.

A small relay on Cloudflare bridges the gap:

```mermaid
sequenceDiagram
    participant R as Reviewer
    participant A as Automate It / GitHub
    participant W as Cloudflare Worker (public URL)
    participant L as Listener on the Mac Mini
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
- **The listener** on the Mac Mini opens a WebSocket to the Worker and keeps it open. The Mac Mini makes the connection, so no port on the home network is ever opened. If the Mac Mini is off, envelopes wait in the queue and arrive in order when it reconnects.
- **Events are hints, never instructions.** The listener doesn't pass the webhook's contents to an agent. It tells the runner which job to look at, and the runner reads the real state from GitHub or Automate It before it acts, the same as a scheduled pass. A forged, repeated or out-of-order event can at most trigger a pass that finds nothing to do.
- **A slow backstop.** The scheduled pass still runs every 30 minutes, to catch anything a webhook missed.

Nothing in the relay runs AI, and nothing on the Mac Mini accepts incoming connections.

### Status

Built and tested locally in [#25](https://github.com/Hey-Bible/hey-bible-world/pull/25), and not deployed yet. Automate It events depend on webhook support in Automate It ([workingdevshero/automate-it#1782](https://github.com/workingdevshero/automate-it/pull/1782)).

### Doing this in your own project

You need four things: a service that sends signed webhooks, a Cloudflare Worker with a Durable Object to verify and queue them, a small process on your machine that keeps a WebSocket open to the Worker, and a job runner that treats each event as a prompt to re-check state rather than as a command. The relay code is in `relay/`, and `runner/README.md` has the setup steps.

One trap to avoid: neither GitHub nor Automate It signs the header that carries the delivery id. If you drop repeated events by that header alone, anyone who captures a signed request can replay it under a new id. Use something the signature covers, such as an event id inside the signed body, or the signature itself.

### Interactive Claude Code sessions

The relay wakes the runner, which starts new agent runs. Pushing an event into a Claude Code session that's already open is a different problem. Claude Code has two research-preview features for it, MCP events and channels, and both currently work only in a local terminal session. We don't depend on either.
