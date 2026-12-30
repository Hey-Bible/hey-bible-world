# Simeon and Anna in the temple

2026-12-29 · [pull request 45](https://github.com/Hey-Bible/hey-bible-world/pull/45) · cards: [what to build next](https://automate.it.com/app/hey-bible-world/task/e674351d-7397-49dc-a467-cf830735372b), [the scene](https://automate.it.com/app/hey-bible-world/task/03908898-2f83-460b-976e-27fed3468739)

## Asked

Joseph proposed to put the first people into [the temple](2026-12-29-the-temple.md): Mary and Joseph bring the baby Jesus forty days after his birth, and Simeon and Anna meet them (Luke 2:22-38). Bobby said yes.

## Built

- **The scene in both looks,** 28 seconds long and in four parts. Mary and Joseph walk in with the child and two doves. Simeon takes him in his arms, looks up and thanks God. Anna comes up and gives thanks too.
- **It plays in the app** like [the three scenes at Bethlehem](2026-12-29-inside-the-story.md), inside the temple that was already there. A visitor walks around while it plays.
- **Two new people.** Simeon and Anna have lifelike old faces in the realistic look, his with a white beard and hers with grey hair.
- **A real hand-over.** The child leaves Mary's hands and comes to rest in Simeon's arms. Until now nobody in a scene had passed anything to anybody.

![Simeon takes the child from Mary, with Joseph and the doves beside them, in the realistic look](media/2026-12-29-simeon-takes-the-child.jpg)

![For a moment both Mary and Simeon hold the child on their hands, in the storybook look](media/2026-12-29-both-hold-the-child-storybook.jpg)

![Anna gives thanks beside Simeon, in the realistic look](media/2026-12-29-anna-gives-thanks.jpg)

The film is 56 seconds long and shows the scene in both looks. With all five people in view, the app draws 60 pictures a second in the storybook look and about 53 in the realistic look.

## Went wrong

- **Clothes stopped moving** 23 seconds in, because the cloth was only worked out for the length of the older scenes. A scene that is too long now stops the build with a message.
- **Clothes caught on people.** The long skirts stayed stuck above the knee after the last step, so the steps are shorter and the cloth is smoother.
- **Holes in Joseph's mantle.** The step that keeps one layer of clothes outside the next took points beside a sharp fold for points that had sunk in, and pulled them inwards. The first repair was a wrong guess and changed nothing. The second corrected the rule. The older scenes were made before this repair and keep their clothes as they are.
- **The first hand-over looked wrong.** Bobby saw two faults. In the storybook look the four hands held each other under the child, and he went over from elbow to elbow. Now the hands follow the child: Mary holds him out on her palms, for a moment both of them hold him, and then Simeon draws him in. In the realistic look Simeon walked up with his arms already out, because his mantle had torn at his hands when they hung down. Now they hang at his sides until the hand-over begins, and move out around the edge of the mantle.
- **Anna held her arms strangely.** Bobby saw that too. She waited and walked with her hands clasped far out in front of her. Now her arms hang and swing a little as she walks, and she lifts her hands only when she has arrived.
- **The clothes twitched.** Bobby saw this in the film. Simulated cloth never comes to rest: on people who stood still it shook by 0.5 to 3 mm in every frame. The step that keeps the layers apart made it worse. It looked at each frame alone, so a point could jump by up to 41 cm and back. Now the shaking is evened out before the layers are laid over each other, and on people who stand still less than 0.1 mm is left. The storybook people came down hard at every step, and now they step softly. The older scenes at Bethlehem still have the twitch. Looking closely also showed a spot of skin that came through Simeon's tunic below the collar. It belongs to the chest that comes with his lifelike head. Making that chest smaller did not help, so his tunic is a little wider at the throat.
- **Storybook people smeared in the app.** While they moved, the child's wrappings turned grey and hands went grainy. The film did not show it. The sleeves were cut into triangles in a new way in almost every frame, so Unreal took each frame for a new shape and lost the motion. Now the triangles stay the same. The older storybook scenes had the same fault and are written again too.

Luke does not say where in the temple this happened. We chose the Court of the Women, because Mary and Anna could both be there, and the page says so. Luke does not say which of the two kinds of birds they brought, so the doves are a choice as well. So are the clothes, the faces and where everyone stands. Nobody speaks, and the faces do not move yet. The court is empty apart from these five, though on a real day it would have been full of people.

## Decided

Bobby asked for the repairs named above: the hand-over, the arms of Simeon and Anna, and the clothes. Then Bobby said yes to the scene on 2026-12-30.

## Cost

Nothing extra, and no new account.
