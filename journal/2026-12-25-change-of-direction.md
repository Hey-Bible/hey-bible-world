# Too much plumbing: a change of direction

2026-12-25 · pull requests [19](https://github.com/Hey-Bible/hey-bible-world/pull/19), [25](https://github.com/Hey-Bible/hey-bible-world/pull/25)

## Asked

Twelve days in, Bobby asked why the project had so much machinery and so little world.

## Built

Nothing in this repository. The part that was needed went into Automate It, which gained decision cards, a feed of events that an agent's machine connects out to, and two commands: `ait ask` to put a question to a person, and `ait run` to start a program when the answer arrives. A Mac Mini running an agent needs no public address, because it opens the connection itself.

## Went wrong

The work had gone into running agents before the world showed anything:

- **A runner** ([19](https://github.com/Hey-Bible/hey-bible-world/pull/19)): a service that takes jobs from a Postgres queue and starts a fresh agent for each one.
- **A wake relay** ([25](https://github.com/Hey-Bible/hey-bible-world/pull/25)): webhooks from GitHub and Automate It that wake the runner.

Together they came to about 6,300 lines, and neither had built a hill or a house. Bobby also said the answers he was getting were hedged, with several options where he wanted one recommendation.

## Decided

- **No new infrastructure in this repository.** Both pull requests were parked as drafts.
- **Joseph is the lead engineer.** Joseph is Claude Code running without a person at the keyboard on a Mac Mini, signed in to GitHub as its own app.
- **Bobby does not review code.** He decides tools, architecture and how things look.
- **Every decision goes through [Automate It](https://automate.it.com).** Joseph writes a card with the options, his pick and why. Bobby answers yes, no, or with a comment. The answer starts Joseph again on the Mini.
- **One clear recommendation each time,** and visible work first.

## Next

Give Joseph a sign-in and a first question to ask.
