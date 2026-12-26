# Waking the agent without polling

The runner starts a fresh agent run for each job. Without the relay it finds jobs only by checking GitHub on a schedule, which means a delay after every decision and a steady stream of calls that mostly find nothing. Automate It and GitHub can both announce a decision the moment it happens with a webhook, but a webhook needs a public address to call, and the self-hosted runner doesn't have one.

A small relay on Cloudflare bridges the gap:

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
- **An hourly safety net.** A scheduled pass still runs every hour, because GitHub doesn't automatically send a webhook again when a delivery fails. The runner also looks for work when the listener connects and when a run succeeds, so a queue keeps moving without waiting for an event or the hour.

Nothing in the relay runs AI, and nothing on the runner's machine accepts incoming connections.

## Doing this in your own project

You need four things: a service that sends signed webhooks, a Cloudflare Worker with a Durable Object to verify and queue them, a small process on your machine that keeps a WebSocket open to the Worker, and a job runner that treats each event as a prompt to re-check state rather than as a command. The relay code is in [`relay/`](../relay), and [`runner/README.md`](../runner/README.md#the-wake-relay) has the setup steps.

One trap to avoid: neither GitHub nor Automate It signs the header that carries the delivery id. If you drop repeated events by that header alone, anyone who captures a signed request can replay it under a new id. Use something the signature covers, such as an event id inside the signed body, or the signature itself.

## Interactive Claude Code sessions

The relay wakes the runner, which starts new agent runs. Pushing an event into a Claude Code session that's already open is a different problem. Claude Code has two research-preview features for it, MCP events and channels, and both currently work only in a local terminal session. We don't depend on either.
