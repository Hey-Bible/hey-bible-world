# How work gets approved

A person decides how things look, which way the project goes and what the rules are, as the [manifesto](../MANIFESTO.md#agents-do-the-work-people-set-the-direction) explains. Everything else merges by itself. This page has the exact conditions for merging and the steps of a visual review.

**Automatic merging is off** until the merge gate is built ([#10](https://github.com/Hey-Bible/hey-bible-world/issues/10)). Until then a person merges every pull request.

## What merges by itself

A data or code pull request merges without a person when all of these hold:

1. **Every check ran and passed.** A check that skipped itself, for example because a key was missing, counts as a failure.
2. **A second agent reviewed it.** The reviewer starts fresh and does not see the author's reasoning. Passing tests are not enough on their own, because the author also wrote the tests.
3. **It leaves the rules alone.** The rules are the validator, the verifier, the confidence rubric, the schemas, the source registry, CI, the runner, its prompts and its permissions. A change to any of them waits for a person. The checks run code from the pull request itself, so without this an agent could edit a check and then pass it.
4. **It is small enough to undo.** One entity or one issue per pull request, so a bad merge can be reverted without taking other work with it.

The agent that wrote a change must not be able to report its own checks as passed.

An agent that needs a person's decision asks, sets that job aside and moves on to the next one. Questions about direction go in a GitHub issue. One open question should never stop the rest of the queue.

## Visual decisions in Automate It

This is the design; review tasks are not built yet ([#9](https://github.com/Hey-Bible/hey-bible-world/issues/9)).

1. The agent renders a scene, uploads the frames and clip to R2, and creates a review-only task. The title is the question, such as "Does the shepherds' field at night look right?" The task holds a gallery of the frames and clip, with captions.
2. The reviewer approves, or rejects with a comment.
3. A rejected task goes back to the agent that created it, with the comment. The agent re-renders, adds the new frames to the **same task** and sends it back for review, so the whole exchange stays in one thread.
4. Once the reviewer approves, the agent records the outcome in the repository, such as marking the scene's look as approved and noting which render it was, in an ordinary pull request.

The task is the only record of the decision. Git records the outcome. Code that changes how something looks can merge like other code, but the new look is not used anywhere until a person approves it.
