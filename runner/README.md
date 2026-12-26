# The runner

The runner takes jobs from a queue and starts one fresh agent for each. It is a service that `launchd` keeps running on a self-hosted Mac. The queue is [pg-boss](https://pgboss.io) in a Postgres database, so jobs, retries, priorities, dependencies, schedules and the dashboard come from pg-boss. The code here is what is specific to this project: launching Claude Code in a clean worktree, signing in to GitHub, and deciding what counts as work.

The agents and the 3D work run on the Mac. Only the queue and the run history are in the database.

## The queues

| Queue | What is in it |
|---|---|
| `tasks` | Issues labeled `agent`, and pull requests where a person requested changes. Requested changes go first. |
| `research` | Entities to research, one pull request each. |
| `merged` | One job per research entity. Nothing works it. It is completed when the entity's data file is on `main`, and research that refers to the entity waits for it. |
| `sync` | Asks the runner to look at GitHub. It runs at startup and every hour. |
| `backup` | Copies the database to the Mac, every night at 03:30 UTC. |

`tasks` and `research` run one agent each, so research never holds up a fix and at most two agents run at once.

**How work gets in.** A `sync` job reads GitHub and adds what is new:

- Open issues labeled `agent` that no open pull request closes.
- Open pull requests on `agent/` branches where a person requested changes on the current head commit. Only reviewers with write access count, because anyone can review a public repository.

It also completes `merged` jobs whose file has reached `main`. A job's id is made from its key (`issue:12`, `revise:34@<review id>`, `research:person.mary`), so the same work is never added twice. Webhooks will send a `sync` job as soon as something happens; until then, use `bun run runner sync`.

Research is added from a list, such as [`seeds/nativity.json`](seeds/nativity.json). Each entry is `{ id, name, notes?, after? }`: `notes` are hints for the agent, and `after` lists entities that must be on `main` first. Each entry also waits for the one `maxOpenResearchPullRequests` places before it, so at most that many research pull requests are open at once. After seeding, the database is the queue and the file is only a record of what was added.

**What a run does.** The runner:

1. creates a git worktree for the job's branch under the state dir,
2. fills in the job type's prompt from [`prompts/`](prompts),
3. runs `claude -p --output-format stream-json --verbose --permission-mode auto --permission-prompts none` with the prompt on stdin,
4. records the run and removes the worktree (failed runs keep theirs for inspection).

The agent opens or updates one pull request and exits. Neither the runner nor its agents merge anything or turn on auto-merge. [How work gets approved](../docs/review.md) says who does.

**When a run goes wrong.** A failed job is retried once, two minutes later, and then stays `failed` until someone runs it again. Two jobs on the same branch never run at once. A running job reports in every 30 seconds. If the runner dies, pg-boss gives the job its retry about seven minutes later. Cancelling a job in the dashboard stops its agent at the next report.

## Commands

```sh
bun run runner status                       # counts, runs in progress, failed jobs, last backup, last 5 runs
bun run runner runs --limit 20              # runs with tokens and cost; --json for analysis
bun run runner pause                        # start no more agents; runs in progress finish
bun run runner resume
bun run runner sync                         # look at GitHub now
bun run runner seed runner/seeds/nativity.json
bun run runner again research:person.mary   # run a failed, cancelled or finished job again
bun run runner merged person.mary           # let research that waits for an entity start anyway
bun run runner backup                       # back up now
```

These work from any computer with the connection string, except `backup`, which writes to the computer it runs on.

If a research pull request is closed without merging, the research after it keeps waiting. Run the job again, or use `merged` to let the rest go on without it.

## Dashboard

pg-boss has a web dashboard for viewing, adding, retrying and cancelling jobs, and for pausing queues:

```sh
HOST=127.0.0.1 PORT=3000 DATABASE_URL="$(cat ~/.config/hey-bible-world-runner/database-url)" bunx @pg-boss/dashboard@2.1.1
```

Then open http://127.0.0.1:3000. Keep `HOST=127.0.0.1`: without it, anyone on the network can change the queue.

## Where things live

| What | Where |
|---|---|
| Jobs | `pgboss` schema in the database, created by pg-boss |
| Run history: tokens, cost, status, pull request | `runner.runs` in the database, created by [`supabase/migrations`](../supabase/migrations) |
| Database backups, the last 90 | `~/Library/Application Support/hey-bible-world-runner/backups/` |
| Config | `~/Library/Application Support/hey-bible-world-runner/config.json` |
| GitHub App token, installation id and bot identity cache (0600) | `~/Library/Application Support/hey-bible-world-runner/github-app/` |
| gh shim, credential helper, commit hook | `~/Library/Application Support/hey-bible-world-runner/auth/` |
| Run worktrees | `~/Library/Application Support/hey-bible-world-runner/worktrees/<run id>` |
| Each run's transcript and stderr | `~/Library/Logs/hey-bible-world-runner/runs/<run id>.{jsonl,stderr.log}` |
| The runner's own log | `~/Library/Logs/hey-bible-world-runner/runner.{log,err.log}` |

A failed run's worktree is kept, detached from its branch so a retry can use the branch. Remove old ones with `git worktree remove <path>` in the runner's clone. Set `HBW_RUNNER_STATE_DIR` to use another state dir.

The cost of a run is what `claude` reports. There is no spending limit in this code. Set limits in the AI provider's dashboard.

## Backups

Every night the runner copies the jobs and the run history to a dated file with `pg_dump`, and keeps the last 90. `status` shows the newest one. The database host's own backups cover the last few days.

To restore into an empty database:

```sh
pg_restore --no-owner --exit-on-error -d "<connection string>" queue-2026-12-26.dump
```

These copies are on one Mac, and so are the transcripts. Neither has a second copy yet.

## Install on a Mac

You need [Bun](https://bun.sh) 1.4 or later, `git`, the GitHub CLI (`gh`, installed but not signed in), Claude Code (`claude`, signed in) and `pg_dump` at least as new as the database's Postgres (`brew install libpq`; set `pgDumpBin` if it is not on PATH). The runner signs in to GitHub as a GitHub App, not as a person, so do not run `gh auth login` for the runner's user.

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
   ```

   The clone from step 3 runs the runner and is the base for every run's worktree. The runner fetches it but never changes its working tree. To update the runner itself, `git pull && bun install --frozen-lockfile` there.

6. Connect the database. Use a Postgres project of its own, not one that holds people's data. Save its connection string where only the runner's user can read it, then create the run history table:

   ```sh
   (umask 077 && pbpaste > ~/.config/hey-bible-world-runner/database-url)
   psql "$(cat ~/.config/hey-bible-world-runner/database-url)" -f supabase/migrations/20261225000000_runner_runs.sql
   ```

   pg-boss creates its own tables when the runner starts. The runner is told about new jobs with Postgres notifications, which need a direct connection or a session pooler (port 5432 on Supabase), not a transaction pooler (port 6543). If notifications stop, it still checks every 30 seconds.

7. Fill in the launchd job and load it:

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

   It starts at login and again if it ever exits. Check it with `launchctl print "gui/$(id -u)/org.heybible.world-runner"` and `tail -f ~/Library/Logs/hey-bible-world-runner/runner.log`.

   Keep the Mac from sleeping (System Settings > Energy, or `sudo pmset -a sleep 0`), or work stops while it sleeps.

To try it by hand before loading the job, run `bun run runner work` from the clone and stop it with Ctrl-C.

To restart it, for example after an update, run `pause` and wait for `status` to show nothing running, then `launchctl kickstart -k "gui/$(id -u)/org.heybible.world-runner"` and `resume`. Restarting without a pause stops the agents and uses up one attempt of each of their jobs.

## GitHub sign-in

With `githubApp` in `config.json`, nothing in a run uses a person's sign-in:

- **Tokens.** `src/runner/github-app.ts` signs an RS256 JWT with the app's key (`node:crypto`, no dependencies), exchanges it for an installation token and caches the token in `<state dir>/github-app/token-<hash>.json` (mode 0600). A cached token is reused until fewer than 10 minutes remain. Installation tokens last an hour and runs up to two, so every `git` and `gh` call asks for a token and gets a fresh one when needed. The installation id and the bot identity are looked up once and cached there too.
- **Which repositories.** The app is installed on every Hey Bible repository, but each token is limited to `repo` from the config. To let an issue's run change another repository, a person adds a label such as `repo:hey-bible-web` to the issue. The runner's app can edit labels too, so a label counts only when the account that last added it is a person with write access. Tokens are cached separately for each set of repositories.
- **A limit to know about.** Runs use the same macOS user that can read the app's key and the database connection string, so this narrows what a run gets, and does not stop one that goes looking for them. Moving them to a separate user would.
- **The runner** gives its own `gh` calls the token (GH_TOKEN) and its `git fetch` the credential helper.
- **Each run** gets an environment that points at scripts the runner writes to `<state dir>/auth/`:
  - `bin/gh`, first on PATH: sets GH_TOKEN from `runner token` and execs the real `gh` (found on PATH when the script is written, so it never calls itself);
  - `bin/git-credential-hey-bible-runner`: the git credential helper for `https://github.com`, user `x-access-token`. It is set with `GIT_CONFIG_*` variables, after an empty entry that clears other helpers (such as the macOS keychain);
  - `hooks/commit-msg` (as `core.hooksPath`): adds a `Runner: <runnerName>` trailer to every commit;
  - `claude-env.sh`, set as `CLAUDE_ENV_FILE`: Claude Code sources it before each Bash command, and it keeps `bin/` first on PATH even if a shell profile reorders PATH;
  - the scripts switch to the runner's own clone before starting Bun. Bun loads `.env` and runs the preloads in `bunfig.toml` from the folder it starts in, so starting in the agent's worktree would let a pull request run code while a token is made.
  - `GIT_AUTHOR_*` and `GIT_COMMITTER_*` are the bot: `<slug>[bot]` and `<bot user id>+<slug>[bot]@users.noreply.github.com`, with the slug from `GET /app`.
  - `GH_CONFIG_DIR` is an empty folder, so a `gh` that somehow bypasses the shim has no sign-in to fall back on, and GH_TOKEN and GITHUB_TOKEN are removed.
- **Labels.** The runner creates the `runnerLabel` label (`agent:runner`) at startup, and the prompts tell agents to put it on every pull request they open.

Without `githubApp`, the runner uses the ambient `gh` and `git` sign-in of the user it runs as, and writes none of this.

`bun run runner token` prints a token (the shim uses it); `bun run runner token git-credential get` is the credential helper. Neither is meant to be run by hand.

## Uninstall

```sh
launchctl bootout "gui/$(id -u)/org.heybible.world-runner"
rm ~/Library/LaunchAgents/org.heybible.world-runner.plist
```

The database, backups and logs stay where they are until you delete them.

## Config

`config.json` in the state dir overrides any of these defaults:

```json
{
  "repo": "Hey-Bible/hey-bible-world",
  "repoDir": "(the directory the runner is started from)",
  "worktreesDir": "(state dir)/worktrees",
  "logDir": "~/Library/Logs/hey-bible-world-runner",
  "promptsDir": "(this folder)/prompts",
  "databaseUrlPath": "~/.config/hey-bible-world-runner/database-url",
  "runTimeoutMinutes": 120,
  "maxOpenResearchPullRequests": 3,
  "reviseBranchPrefix": "agent/",
  "issueLabel": "agent",
  "keepFailedWorktrees": true,
  "claude": {
    "bin": "claude",
    "model": null,
    "permissionMode": "auto",
    "extraArgs": ["--permission-prompts", "none"]
  },
  "ghBin": "gh",
  "pgDumpBin": "pg_dump",
  "gitBin": "git",
  "githubApp": null,
  "runnerName": "self-hosted-mac",
  "runnerLabel": "agent:runner"
}
```

Paths in `config.json` must be absolute. Notes:

- `claude.model`: `null` uses the CLI's default model. Set an alias such as `"opus"` or a full model name to pin one.
- `claude.permissionMode`: `auto` lets the agent work without prompts while Claude Code screens risky actions. `--permission-prompts none` makes anything that would need a person's approval fail instead of waiting forever. `bypassPermissions` skips every check; only use it if the box holds nothing an agent could leak.
- `reviseBranchPrefix`: set it to `""` to also revise people's own pull requests when a reviewer requests changes.
- `githubApp`: `{ "appId": 123456, "installationId": 789, "privateKeyPath": "/Users/wdh/.config/hey-bible-world-runner/app.pem" }`. Only `appId` is required; `installationId` is looked up from the repository owner's organization, and `privateKeyPath` defaults to `~/.config/hey-bible-world-runner/app.pem`. `null` means the ambient sign-in (see GitHub sign-in).
- `runnerName`: the value of the `Runner:` trailer on every commit. `runnerLabel`: the label on every pull request the runner opens.

## Prompts

One template per agent job type in [`prompts/`](prompts): `issue.md`, `research.md` and `revise.md`. `{{name}}` placeholders are filled by the runner. Every template gets `repo`, `branch`, `jobKey` and `runId`, plus its source's values:

| Template | Values |
|---|---|
| `issue.md` | `issueNumber`, `issueTitle`, `issueUrl`, `extraRepos` |
| `research.md` | `entityId`, `entityName`, `entityPath`, `entityNotes` |
| `revise.md` | `prNumber`, `prTitle`, `prUrl`, `headSha`, `reviewers`, `reviewIds`, `reviewUrl` |

A placeholder with no value fails the run before the agent starts.

## Code

The code is in [`../src/runner`](../src/runner) and the tests in [`../test/runner`](../test/runner). Tests use the real pg-boss on [PGlite](https://pglite.dev), a Postgres that runs inside the test process, so they need no database server. They never start `claude` or call GitHub: `gh` and the agent are injected, and usage parsing is tested against a recorded transcript in `test/runner/fixtures/`.
