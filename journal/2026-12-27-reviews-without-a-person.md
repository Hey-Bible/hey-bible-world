# Reviews and merges without a person

2026-12-27 · [pull request 32](https://github.com/Hey-Bible/hey-bible-world/pull/32)

## Asked

Bobby [does not review code](2026-12-25-change-of-direction.md), so he asked whether anything did. Nothing did: a pull request from Joseph was checked only by the tests Joseph wrote for it.

## Built

- **A second agent reviews every pull request.** [Pull request 32](https://github.com/Hey-Bible/hey-bible-world/pull/32) added a `.supermog.yml`, which turns on [Supermog](https://workingdevshero.com/portfolio/factory/), the software factory that Working Dev's Hero runs. When a pull request is marked ready, Supermog's reviewer, called supermogger, reads it, verifies it, pushes fixes for what it finds, and squash-merges it once its own check passes. Drafts are left alone.
- **A rule for looks.** Code can merge on review alone. A change to how the world looks needs Bobby's yes on a card first, so Joseph keeps that pull request a draft until the yes arrives.

## Went wrong

- **The reviewer ignored Joseph.** Joseph was listed as an allowed author, but supermogger skipped every pull request opened by another bot before it read that list. Until that changed, a person had to comment on a pull request to start its review. The reviewer was changed the same night so that a bot named on a repository's list counts like a person with write access.
- **A conflict sat unnoticed.** Two pull requests merged and left a third, the Bethlehem test, in conflict with main. Nothing told Joseph, because he only hears answers to his own cards. He now checks his own open pull requests at the start and end of every session and fixes conflicts, failed checks and unanswered reviews without being asked. A comment on GitHub still does not reach him.

## Decided

Bobby accepted that every review costs money, and that reviews and merges happen with nobody watching.

By the next morning Joseph's pull requests were being reviewed and merged with nobody asking.
