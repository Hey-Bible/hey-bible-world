# People who take notice

2026-12-31 · [pull request 52](https://github.com/Hey-Bible/hey-bible-world/pull/52) · [card](https://automate.it.com/app/hey-bible-world/task/b1ebf0e1-998d-4c22-a194-b95a6420c62c)

## Asked

The places were full of people, but nobody noticed anything, not even Anna when she speaks. Bobby said yes to people who take notice, on the card about the [people around Simeon and Anna](2026-12-31-people-around-simeon-and-anna.md).

## Built

- **People look at you when you come close.** In Bethlehem and in the temple, whoever talks, listens, sits or walks turns their head to a visitor within 4.5 meters. They look for two or three seconds, go back to what they were doing, and may look up again later. Each one does it at their own moment.
- **People look at Anna when she speaks.** In the scene with [Simeon and Anna](2026-12-29-simeon-and-anna.md), those within 14 meters turn their heads to her, one after the other. That is staging: Luke 2:38 says whom she spoke to, not what they did.
- **Some do not look up:** whoever prays, whoever carries a jar, and the animals. Nobody turns their head further than 45 degrees.

![Two moments side by side in the storybook look: four people talk to one another behind Anna, and then, as she raises her hands, all four look at her.](media/2026-12-31-notice-anna.jpg)

![The same four in the realistic look from closer by: first they look at one another, then the two in front have turned their heads to the side.](media/2026-12-31-notice-realistic.jpg)

![Two moments side by side in the temple: a circle of people listening to a speaker, and then, from nearer, most of them looking at the visitor.](media/2026-12-31-notice-temple.jpg)

The film on the card is 45 seconds long, in both looks, with sound.

Speed in the packaged app on the Mini, at 1920x1080, from three places close to people, before and now. The numbers are the middle one of each run:

| Look | Before | Now |
|---|---|---|
| Storybook | 16.7 ms a frame | 16.7 ms a frame |
| Realistic | 16.7 to 20.8 ms a frame | 16.7 to 21.1 ms a frame |

## Went wrong

- **A turned head dragged the collar along.** In the first test, a boy's robe was pulled into a spike at the shoulder. Now what lies on the shoulders stays, and only the head, the hair, the beard and the head cloth turn.
- **A shoulder came through a head cloth.** When a man on the road turned his head, a piece of his robe showed through the cloth. Now the cloth gives way a little while the head is turned, and nobody turns as far as in the first try.
- **Turning faces smeared in the realistic look,** and the neck came through the collar. The renderer was not told where a head had been one frame earlier. Now it is, and the skin under a collar draws in a little.
- **At first nobody seemed to hear Anna.** The four who wait near her already faced her, so there was nothing to see. Now they stand turned to one another until she speaks. People with their backs half to her now turn as well.

Still weak: only the head turns, not the eyes or the shoulders, and the faces of the crowd still do not move. From behind and close by, the head cloth of the old men in the realistic look has small slits in it. It had them before.

## Decided

Bobby said yes to people who take notice on 2026-12-31, and to faces that move for the crowd as the next step.

## Cost

Nothing new was bought. Three models on Venice listened to the sound of the film once.
