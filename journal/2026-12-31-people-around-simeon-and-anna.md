# People around Simeon and Anna

2026-12-31 · [pull request 51](https://github.com/Hey-Bible/hey-bible-world/pull/51) · [card](https://automate.it.com/app/hey-bible-world/task/185a8f31-8d0c-4b8b-832d-8ca1c76a4a08)

## Asked

The temple was [full of people](2026-12-30-people-in-the-temple.md), but the court was empty in the scene with [Simeon and Anna](2026-12-29-simeon-and-anna.md). Bobby said yes to filling it, on the card about [faces that move](2026-12-31-faces-that-move.md).

## Built

- **37 people in the court while the scene plays,** in both looks. They stand and talk, pray, walk past the round steps, and come and go through the east gate. The rest of the temple is as full as before, so a visitor who walks out of the scene finds people there too.
- **Room for the story.** Nobody comes nearer than 2 meters to the ways of Mary, Joseph, Simeon and Anna. A test checks it.
- **Four people who look on from the north side.** Luke 2:38 says that Anna spoke of the child to all who were waiting for Jerusalem to be set free. How many there were, and where they stood, is staging.
- **New voices, here and in the rest of the app.** You hear a friendly crowd in the open air, and soft chatter of several people when you come close to a group. No voice is ever heard alone.

![Storybook look: Joseph, Mary, Simeon with the child, and Anna stand in front, and small groups of people stand near the round steps behind them.](media/2026-12-31-court-storybook.jpg)

![Realistic look: the same moment, with Anna holding out her hand and people standing further back in the court.](media/2026-12-31-court-realistic.jpg)

![Realistic look from further away: Mary holds out the child to Simeon in a wide court, with people around them on all sides.](media/2026-12-31-court-wide.jpg)

The film on the card is 37 seconds long, in both looks, with sound. A second one, 24 seconds at the well of Bethlehem, has the new voices there.

Speed in the packaged app on the Mini, at 1920x1080, from five places in the scene, without the crowd and with it:

| Look | Before | Now |
|---|---|---|
| Storybook | 16.6 to 17.0 ms a frame | 16.7 to 16.8 ms a frame |
| Realistic | 16.7 to 18.1 ms a frame | 16.6 to 20.0 ms a frame |

16.7 ms is 60 frames a second, the most the app draws. 20.0 ms is 50.

## Went wrong

- **The four who look on were nearly black at first.** They stood in the shadow of the walls, and after a first move two of them still did. Now a test works out where the shadow falls and checks that all four faces are in the sun.
- **The voices sounded like demons.** Bobby heard it in the first film: "The sound here seems a little, demonic... can we do a better job with the background noses?" The fault was in the takes. For the [sound of the app](2026-12-30-sound.md) Joseph had asked the model for low, mumbled voices, and got growls. Cutting them up and mixing them made it worse. All of them are gone, also at Bethlehem and in the rest of the temple. The donkey and the animals in the stable, which panted as if in fear, have new sounds too.
- **Joseph cannot hear, and had only looked at pictures of the sound.** Now three AI models that can hear listen to every sound without being told what it is, and say how natural and how eerie it is. Asked about the old voices, two of them called some "demonic". That check threw out more new takes than it kept: voices reading invented words, and small groups with men in them.

Still weak: men who talk have no sound of their own, and are heard as a piece of the crowd. The people of the crowd have simple faces, which do not move. Close up they look plainer than the five in the story. They also do not take notice when Anna speaks.

## Decided

Bobby said yes to the people and the new sound on 2026-12-31, and to people who take notice as the next step.

## Cost

At most about $7 from Bobby's Venice balance, worked out from the price list, for new sounds and for the models that listened.
