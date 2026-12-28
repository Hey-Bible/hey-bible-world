# Joseph comes online, and three.js goes

2026-12-27 · [pull request 29](https://github.com/Hey-Bible/hey-bible-world/pull/29) · cards: [first decision](https://automate.it.com/app/hey-bible-world/task/86bdcc6f-88a5-4e7c-acff-a3b1813d1f57), [sign-in](https://automate.it.com/app/hey-bible-world/task/f4d814c8-7c11-4a3f-a432-cc95d4e1a9d1), [first plan](https://automate.it.com/app/hey-bible-world/task/f07acf32-f3a6-407d-8776-51587f2c80d0), [engine](https://automate.it.com/app/hey-bible-world/task/9c1e6c8f-faad-4904-b4a8-2eed387e24f3)

## Asked

Get Joseph working on the Mac Mini with nobody at its keyboard, then have him say what to build first.

## Built

- **The first decision, end to end.** Joseph put a test card in Automate It at 2:16 pm. Bobby tapped yes at 2:32 pm, and about half a minute later Claude Code started on the Mini, acted on the yes and replied on the card. That run took 9.7 seconds.
- **A sign-in of his own.** Joseph pushes and opens pull requests as the GitHub App `hey-bible-joseph`. Each call makes a new token that lasts an hour and covers only this repository, and the token is never saved to disk. [Pull request 29](https://github.com/Hey-Bible/hey-bible-world/pull/29) was the test.
- **A first plan.** Joseph read the five open drafts and asked in what order to build. His pick was the 3D world first, by reworking the three.js viewer.

## Went wrong

- **Joseph could not install everything himself.** Unreal comes through Epic's launcher, and Xcode's first-run setup needs an admin password, so Bobby did both over a screen share. Joseph's own attempt to download Apple's Metal Toolchain hung.
- **A yes arrived late.** One event runs at a time, so Bobby's yes to Unreal (below) waited behind the session his earlier comment had started. Joseph now ends a session when he is waiting on someone, so the next answer is not blocked.
- **Epic does not list macOS 27 as supported.** Joseph named that as a risk on the card and tested before committing.

## Decided

Bobby answered thirteen minutes later, with a comment and a no:

> Yes to building the 3D world first, no to three.js. I want this to be huge and eventually put out a version with hyper-realistic AAA graphics. Propose a game engine and what you need on the Mini to use it.

He also asked for two looks, storybook and realistic, and whether AI video could do the surfaces over simple 3D models.

Five minutes after that, Joseph had a new card comparing Unreal, Unity, Godot and an AI-video-only path. He recommended **Unreal Engine 5.9**: one world that wears both looks, with AI video tried later as a finish for films. His reason against video alone was that nobody can walk around inside a video. Bobby said yes fourteen minutes later and started the download.

## Next

Bobby asked whether Unreal's command-line editor with Python or Epic's MCP plugin worked on this Mac. Both did. Joseph uses the first to build the world from the data the same way every time, and the second to look at a scene in an open editor and adjust it.
