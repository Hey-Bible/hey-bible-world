# The runner

The runner finds work for agents and starts one fresh agent run per job. It is a small dispatcher that `launchd` starts every 5 minutes on the Mac Mini, not a long-running Claude session. When there is no work, a pass reads a few things from GitHub and exits, and costs nothing.

## What a pass does

1. Stops if the runner is paused or another pass is still running.
2. Counts runs in progress. If all slots are taken (2 by default), it stops.
3. Fetches the repository and asks each job source for work, in this order:
   1. **revise**: open pull requests on `agent/` branches whose head commit has the commit status `automate-it/review` set to `failure`. The agent reads the rejection and revises. Each rejected commit is revised once; a new push that is rejected again is a new job.
   2. **issue**: open issues labeled `agent` that no open pull request already closes.
   3. **research**: the next entities in [`research/queue.yaml`](../research/queue.yaml) on `main` that have no data file on `main` and no open pull request. At most 3 research pull requests are open at a time, so reviews do not pile up.
   4. **render**: scene specs with no render. Not built yet; it waits for scene specs and the renderer (#13).
4. For each job, up to the free slots, it takes a lock on the job's branch and starts a worker process, then exits. The worker:
   - creates a git worktree for the branch under the state dir,
   - fills in the job type's prompt from [`prompts/`](prompts),
   - runs `claude -p --output-format stream-json --verbose --permission-mode auto --permission-prompts none` with the prompt on stdin,
   - records the run, removes the worktree (failed runs keep theirs for inspection), and releases the lock.

The agent opens or updates one pull request and exits. A person reviews and merges every pull request; the runner never merges anything.

A job is not started again once a run for it has succeeded, or after 2 unsuccessful runs. `npm run runner -- reset <job key>` clears that history for one job.

## Where things live

| What | Where |
|---|---|
| Run records | `~/Library/Application Support/hey-bible-world-runner/runs.jsonl` |
| Config | `~/Library/Application Support/hey-bible-world-runner/config.json` |
| Locks, job files, pause file | `~/Library/Application Support/hey-bible-world-runner/` |
| Run worktrees | `~/Library/Application Support/hey-bible-world-runner/worktrees/<run id>` |
| Each run's transcript (stream-json) | `~/Library/Logs/hey-bible-world-runner/runs/<run id>.jsonl` |
| Each run's stderr | `~/Library/Logs/hey-bible-world-runner/runs/<run id>.stderr.log` |
| Dispatcher passes | `~/Library/Logs/hey-bible-world-runner/tick.log` |
| Worker output | `~/Library/Logs/hey-bible-world-runner/worker.log` |
| launchd output | `~/Library/Logs/hey-bible-world-runner/launchd.{out,err}.log` |

A failed run's worktree is kept, detached from its branch so a retry can use the branch. Remove old ones with `git worktree remove <path>` in the runner's clone.

Set `HBW_RUNNER_STATE_DIR` to use another state dir. Run ids look like `20261213T031500Z-research-person-mary`.

### Run records

`runs.jsonl` gets one JSON line when a run starts and one when it ends. The end line holds the job type and key, start and end times, exit status, the models used, tokens in and out (including cache reads and writes, summed over every model the run used), the cost in US dollars as reported by `claude`, the session id, the transcript and stderr paths, and the pull request URL from the agent's final message. A start line with no end line is a run that is still going or whose worker died.

There is no spending limit in this code. Set limits in the AI provider's dashboard.

```sh
npm run runner -- runs              # every run, newest first, with totals
npm run runner -- runs --limit 20
npm run runner -- runs --json       # for analysis
npm run runner -- status            # paused or not, runs in progress, last 5 runs
```

## Install on the Mac Mini

You need Node 22.12 or later, `git`, the GitHub CLI (`gh auth login`, with push access to the repository) and Claude Code (`claude`, signed in). launchd runs the job in your user session, so `gh` and `claude` use the same sign-in as your terminal.

1. Clone the repository somewhere it can stay, install dependencies and check the runner works:

   ```sh
   git clone https://github.com/Hey-Bible/hey-bible-world.git ~/hey-bible-world-runner
   cd ~/hey-bible-world-runner
   npm ci
   npm run runner -- status
   ```

   This clone runs the runner and is the base for every run's worktree. The runner fetches it but never changes its working tree. To update the runner itself, `git pull && npm ci` here.

2. Optionally write a config file (see below).

3. Fill in the launchd job and load it:

   ```sh
   REPO="$HOME/hey-bible-world-runner"
   NODE="$(command -v node)"
   PATH_FOR_LAUNCHD="$(dirname "$NODE"):$(dirname "$(command -v claude)"):$(dirname "$(command -v gh)"):/usr/bin:/bin:/usr/sbin:/sbin"
   mkdir -p ~/Library/Logs/hey-bible-world-runner
   sed -e "s|__NODE__|$NODE|g" -e "s|__REPO_DIR__|$REPO|g" -e "s|__PATH__|$PATH_FOR_LAUNCHD|g" -e "s|__HOME__|$HOME|g" \
     "$REPO/runner/org.heybible.world-runner.plist.template" > ~/Library/LaunchAgents/org.heybible.world-runner.plist
   plutil -lint ~/Library/LaunchAgents/org.heybible.world-runner.plist
   launchctl bootstrap "gui/$(id -u)" ~/Library/LaunchAgents/org.heybible.world-runner.plist
   ```

   It runs a pass at load and then every 300 seconds. Check it with `launchctl print "gui/$(id -u)/org.heybible.world-runner"` and `tail -f ~/Library/Logs/hey-bible-world-runner/tick.log`.

   Keep the Mac from sleeping (System Settings > Energy, or `sudo pmset -a sleep 0`), or passes stop while it sleeps.

To try a single pass by hand before loading the job, run `npm run runner -- tick` from the clone.

## Pause and resume

```sh
npm run runner -- pause "reviewing the first research PRs"
npm run runner -- resume
```

Pausing writes a `paused` file in the state dir. Passes do nothing while it exists. Runs already in progress finish. To stop a run in progress, find its pid with `status` and `kill` it; the next pass clears its lock.

## Uninstall

```sh
launchctl bootout "gui/$(id -u)/org.heybible.world-runner"
rm ~/Library/LaunchAgents/org.heybible.world-runner.plist
```

The run records and logs stay where they are until you delete them.

## Config

`config.json` in the state dir overrides any of these defaults:

```json
{
  "repo": "Hey-Bible/hey-bible-world",
  "repoDir": "(the directory the runner is started from)",
  "worktreesDir": "(state dir)/worktrees",
  "logDir": "~/Library/Logs/hey-bible-world-runner",
  "promptsDir": "(this folder)/prompts",
  "concurrency": 2,
  "runTimeoutMinutes": 120,
  "lockTtlMinutes": 180,
  "maxAttempts": 2,
  "sources": ["revise", "issue", "research", "render"],
  "maxOpenResearchPullRequests": 3,
  "reviseBranchPrefix": "agent/",
  "reviewStatusContext": "automate-it/review",
  "issueLabel": "agent",
  "researchQueuePath": "research/queue.yaml",
  "keepFailedWorktrees": true,
  "claude": {
    "bin": "claude",
    "model": null,
    "permissionMode": "auto",
    "extraArgs": ["--permission-prompts", "none"]
  },
  "ghBin": "gh",
  "gitBin": "git"
}
```

Paths in `config.json` must be absolute. Notes:

- `claude.model`: `null` uses the CLI's default model. Set an alias such as `"opus"` or a full model name to pin one.
- `claude.permissionMode`: `auto` lets the agent work without prompts while Claude Code screens risky actions. `--permission-prompts none` makes anything that would need a person's approval fail instead of waiting forever. `bypassPermissions` skips every check; only use it if the box holds nothing an agent could leak.
- `lockTtlMinutes` must be longer than `runTimeoutMinutes`. A lock whose process has died is cleared at the next pass; one older than the TTL is cleared even if the process seems alive.
- `reviseBranchPrefix`: set it to `""` to also revise people's own pull requests when the reviewer rejects them.
- To leave a source out, remove it from `sources`.

## Locking

Each job is locked by its branch (`agent/issue-12`, `agent/research-person-mary`, or a pull request's branch), so two runs never take the same job or work on the same branch. A lock is a file created with an exclusive create, so only one process can take it. A lock is stale when its process has died or it is older than `lockTtlMinutes`; a stale lock is removed under a separate breaker directory, after checking it is still the same stale lock, so a fresh lock is never removed by mistake. A second lock keeps two passes from claiming jobs at the same time.

## Prompts

One template per agent job type in [`prompts/`](prompts): `issue.md`, `research.md` and `revise.md`. Render jobs will call Blender directly with no agent. `{{name}}` placeholders are filled by the dispatcher. Every template gets `repo`, `branch`, `jobKey` and `runId`, plus its source's values:

| Template | Values |
|---|---|
| `issue.md` | `issueNumber`, `issueTitle`, `issueUrl` |
| `research.md` | `entityId`, `entityName`, `entityPath`, `entityNotes` |
| `revise.md` | `prNumber`, `prTitle`, `prUrl`, `headSha`, `reviewContext`, `reviewDescription`, `reviewUrl` |

A placeholder with no value fails the run before the agent starts.

## Code

The code is in [`../src/runner`](../src/runner) and the tests in [`../test/runner`](../test/runner). Tests never start `claude` or call GitHub: `gh`, `git` and the agent are injected, and usage parsing is tested against a recorded transcript in `test/runner/fixtures/`.
