# The runner

The runner finds work for agents and starts one fresh agent run per job. It is a small dispatcher that `launchd` starts every 5 minutes on a self-hosted Mac. When there is no work, a pass reads a few things from GitHub and exits, and costs nothing.

## What a pass does

1. Stops if the runner is paused or another pass is still running.
2. Counts runs in progress. If all slots are taken (2 by default), it stops.
3. Fetches the repository and asks each job source for work, in this order:
   1. **revise**: open pull requests on `agent/` branches where a person requested changes on the current head commit, in a GitHub review. Only reviewers with write access count, because anyone can review a public repository. The agent reads the review, revises the same pull request and asks for another review. Each review is handled once; requesting changes again is a new job.
   2. **issue**: open issues labeled `agent` that no open pull request already closes.
   3. **research**: the next entities in [`research/queue.yaml`](../research/queue.yaml) on `main` that have no data file on `main` and no open pull request. At most 3 research pull requests are open at a time, so reviews do not pile up.
   4. **render**: scene specs with no render. Not built yet; it waits for scene specs and the renderer ([#13](https://github.com/Hey-Bible/hey-bible-world/issues/13)).
4. For each job, up to the free slots, it takes a lock on the job's branch and starts a worker process, then exits. The worker:
   - creates a git worktree for the branch under the state dir,
   - fills in the job type's prompt from [`prompts/`](prompts),
   - runs `claude -p --output-format stream-json --verbose --permission-mode auto --permission-prompts none` with the prompt on stdin,
   - records the run, removes the worktree (failed runs keep theirs for inspection), and releases the lock.

The agent opens or updates one pull request and exits. Neither the runner nor its agents merge anything or turn on auto-merge. [How work gets approved](../docs/review.md) says who does.

A job is not started again once a run for it has succeeded, or after 2 unsuccessful runs. `bun run runner reset <job key>` clears that history for one job.

## Where things live

| What | Where |
|---|---|
| Run records | `~/Library/Application Support/hey-bible-world-runner/runs.jsonl` |
| Config | `~/Library/Application Support/hey-bible-world-runner/config.json` |
| Locks, job files, pause file | `~/Library/Application Support/hey-bible-world-runner/` |
| GitHub App token, installation id and bot identity cache (0600) | `~/Library/Application Support/hey-bible-world-runner/github-app/` |
| gh shim, credential helper, commit hook | `~/Library/Application Support/hey-bible-world-runner/auth/` |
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
bun run runner runs              # every run, newest first, with totals
bun run runner runs --limit 20
bun run runner runs --json       # for analysis
bun run runner status            # paused or not, runs in progress, last 5 runs
```

## Install on a Mac

You need [Bun](https://bun.sh) 1.4 or later, `git`, the GitHub CLI (`gh`, installed but not signed in) and Claude Code (`claude`, signed in). The runner signs in to GitHub as a GitHub App, not as a person, so do not run `gh auth login` for the runner's user.

1. Create the GitHub App, once, in the Hey-Bible organization's settings (Settings > Developer settings > GitHub Apps > New GitHub App). Give it a name (for example `joseph`); its bot account is `<name>[bot]` and every runner commit and pull request comes from it.
   - Homepage URL: the repository URL. Webhook: untick **Active**.
   - Repository permissions: Contents read and write, Pull requests read and write, Issues read and write, Commit statuses read-only, Checks read-only, Actions read-only, Metadata read-only. Leave Workflows at no access: pushes that change `.github/workflows/` are rejected, and the prompts tell agents to describe such changes in the pull request instead.
   - Where can this app be installed: only this account.
   - Create it, note the **App ID**, then generate a private key (a `.pem` download).
   - Install it on the Hey-Bible organization, for all repositories.

2. Put the private key where the runner's user can read it and nobody else can:

   ```sh
   mkdir -p ~/.config/hey-bible-world-runner
   mv ~/Downloads/<app-name>.*.private-key.pem ~/.config/hey-bible-world-runner/app.pem
   chmod 700 ~/.config/hey-bible-world-runner
   chmod 600 ~/.config/hey-bible-world-runner/app.pem
   ```

3. Clone the repository somewhere it can stay and install dependencies. The repository is public, so cloning needs no sign-in:

   ```sh
   git clone https://github.com/Hey-Bible/hey-bible-world.git ~/hey-bible-world-runner
   cd ~/hey-bible-world-runner
   bun install --frozen-lockfile
   ```

4. Add `githubApp` to `config.json` in the state dir, with the App ID from step 1 (the installation id is looked up; `privateKeyPath` defaults to the path above):

   ```sh
   mkdir -p ~/Library/Application\ Support/hey-bible-world-runner
   cat > ~/Library/Application\ Support/hey-bible-world-runner/config.json <<'JSON'
   {
     "githubApp": { "appId": 123456 }
   }
   JSON
   ```

5. Check the app works. This mints a token and prints the installation, its permissions, the repositories the token reaches, the bot identity commits will use, and when the token expires. It never prints the token.

   ```sh
   bun run runner token --check
   bun run runner status
   ```

   The clone from step 3 runs the runner and is the base for every run's worktree. The runner fetches it but never changes its working tree. To update the runner itself, `git pull && bun install --frozen-lockfile` there.

6. Fill in the launchd job and load it:

   ```sh
   REPO="$HOME/hey-bible-world-runner"
   BUN="$(command -v bun)"
   PATH_FOR_LAUNCHD="$(dirname "$BUN"):$(dirname "$(command -v claude)"):$(dirname "$(command -v gh)"):/usr/bin:/bin:/usr/sbin:/sbin"
   mkdir -p ~/Library/Logs/hey-bible-world-runner
   sed -e "s|__BUN__|$BUN|g" -e "s|__REPO_DIR__|$REPO|g" -e "s|__PATH__|$PATH_FOR_LAUNCHD|g" -e "s|__HOME__|$HOME|g" \
     "$REPO/runner/org.heybible.world-runner.plist.template" > ~/Library/LaunchAgents/org.heybible.world-runner.plist
   plutil -lint ~/Library/LaunchAgents/org.heybible.world-runner.plist
   launchctl bootstrap "gui/$(id -u)" ~/Library/LaunchAgents/org.heybible.world-runner.plist
   ```

   It runs a pass at load and then every 300 seconds. Check it with `launchctl print "gui/$(id -u)/org.heybible.world-runner"` and `tail -f ~/Library/Logs/hey-bible-world-runner/tick.log`.

   Keep the Mac from sleeping (System Settings > Energy, or `sudo pmset -a sleep 0`), or passes stop while it sleeps.

To try a single pass by hand before loading the job, run `bun run runner tick` from the clone.

## GitHub sign-in

With `githubApp` in `config.json`, nothing in a run uses a person's sign-in:

- **Tokens.** `src/runner/github-app.ts` signs an RS256 JWT with the app's key (`node:crypto`, no dependencies), exchanges it for an installation token and caches the token in `<state dir>/github-app/token-<hash>.json` (mode 0600). A cached token is reused until fewer than 10 minutes remain. Installation tokens last an hour and runs up to two, so every `git` and `gh` call asks for a token and gets a fresh one when needed. The installation id and the bot identity are looked up once and cached there too.
- **Which repositories.** The app is installed on every Hey Bible repository, but each token is limited to `repo` from the config. To let an issue's run change another repository, a person adds a label such as `repo:hey-bible-web` to the issue. The runner's app can edit labels too, so a label counts only when the account that last added it is a person with write access. Tokens are cached separately for each set of repositories.
- **A limit to know about.** Runs use the same macOS user that can read the app's key, so this narrows what a run gets, and does not stop one that goes looking for the key. Moving the key to a separate user would.
- **The dispatcher** gives its own `gh` calls the token (GH_TOKEN) and its `git fetch` the credential helper.
- **Each run** gets an environment that points at scripts the runner writes to `<state dir>/auth/`:
  - `bin/gh`, first on PATH: sets GH_TOKEN from `runner token` and execs the real `gh` (found on PATH when the script is written, so it never calls itself);
  - `bin/git-credential-hey-bible-runner`: the git credential helper for `https://github.com`, user `x-access-token`. It is set with `GIT_CONFIG_*` variables, after an empty entry that clears other helpers (such as the macOS keychain);
  - `hooks/commit-msg` (as `core.hooksPath`): adds a `Runner: <runnerName>` trailer to every commit;
  - `claude-env.sh`, set as `CLAUDE_ENV_FILE`: Claude Code sources it before each Bash command, and it keeps `bin/` first on PATH even if a shell profile reorders PATH;
  - the scripts switch to the runner's own clone before starting Bun. Bun loads `.env` and runs the preloads in `bunfig.toml` from the folder it starts in, so starting in the agent's worktree would let a pull request run code while a token is made.
  - `GIT_AUTHOR_*` and `GIT_COMMITTER_*` are the bot: `<slug>[bot]` and `<bot user id>+<slug>[bot]@users.noreply.github.com`, with the slug from `GET /app`.
  - `GH_CONFIG_DIR` is an empty folder, so a `gh` that somehow bypasses the shim has no sign-in to fall back on, and GH_TOKEN and GITHUB_TOKEN are removed.
- **Labels.** The tick creates the `runnerLabel` label (`agent:runner`) once, and the prompts tell agents to put it on every pull request they open.

Without `githubApp`, the runner uses the ambient `gh` and `git` sign-in of the user it runs as, and writes none of this.

`bun run runner token` prints a token (the shim uses it); `bun run runner token git-credential get` is the credential helper. Neither is meant to be run by hand.

## Pause and resume

```sh
bun run runner pause "reviewing the first research PRs"
bun run runner resume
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
  "gitBin": "git",
  "githubApp": null,
  "runnerName": "self-hosted-mac",
  "runnerLabel": "agent:runner"
}
```

Paths in `config.json` must be absolute. Notes:

- `claude.model`: `null` uses the CLI's default model. Set an alias such as `"opus"` or a full model name to pin one.
- `claude.permissionMode`: `auto` lets the agent work without prompts while Claude Code screens risky actions. `--permission-prompts none` makes anything that would need a person's approval fail instead of waiting forever. `bypassPermissions` skips every check; only use it if the box holds nothing an agent could leak.
- `lockTtlMinutes` must be longer than `runTimeoutMinutes`. A lock whose process has died is cleared at the next pass; one older than the TTL is cleared even if the process seems alive.
- `reviseBranchPrefix`: set it to `""` to also revise people's own pull requests when a reviewer requests changes.
- To leave a source out, remove it from `sources`.
- `githubApp`: `{ "appId": 123456, "installationId": 789, "privateKeyPath": "/Users/wdh/.config/hey-bible-world-runner/app.pem" }`. Only `appId` is required; `installationId` is looked up from the repository owner's organization, and `privateKeyPath` defaults to `~/.config/hey-bible-world-runner/app.pem`. `null` means the ambient sign-in (see GitHub sign-in).
- `runnerName`: the value of the `Runner:` trailer on every commit. `runnerLabel`: the label on every pull request the runner opens.

## Locking

Each job is locked by its branch (`agent/issue-12`, `agent/research-person-mary`, or a pull request's branch), so two runs never take the same job or work on the same branch. A lock is a file created with an exclusive create, so only one process can take it. A lock is stale when its process has died or it is older than `lockTtlMinutes`; a stale lock is removed under a separate breaker directory, after checking it is still the same stale lock, so a fresh lock is never removed by mistake. A second lock keeps two passes from claiming jobs at the same time.

## Prompts

One template per agent job type in [`prompts/`](prompts): `issue.md`, `research.md` and `revise.md`. Render jobs will call Blender directly with no agent. `{{name}}` placeholders are filled by the dispatcher. Every template gets `repo`, `branch`, `jobKey` and `runId`, plus its source's values:

| Template | Values |
|---|---|
| `issue.md` | `issueNumber`, `issueTitle`, `issueUrl`, `extraRepos` |
| `research.md` | `entityId`, `entityName`, `entityPath`, `entityNotes` |
| `revise.md` | `prNumber`, `prTitle`, `prUrl`, `headSha`, `reviewers`, `reviewIds`, `reviewUrl` |

A placeholder with no value fails the run before the agent starts.

## Code

The code is in [`../src/runner`](../src/runner) and the tests in [`../test/runner`](../test/runner). Tests never start `claude` or call GitHub: `gh`, `git` and the agent are injected, and usage parsing is tested against a recorded transcript in `test/runner/fixtures/`.
