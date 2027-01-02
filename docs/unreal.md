# The Unreal scenes

Unreal Engine 5.9 draws the world. Nothing in the project is made by hand: scripts build it from the data in this repository, so `unreal/Content` is not in git.

The project holds a small C++ module, the app. Compile it once, and again after a change in `unreal/Source`, or the editor and the commands below refuse to start. It needs Xcode (27.2 works with Unreal 5.9.0 on macOS 27.2) and takes about 20 seconds.

```sh
"/Users/Shared/Epic Games/UE_5.9/Engine/Build/BatchFiles/RunUBT.sh" HeyBibleWorldEditor Mac Development -Project="$PWD/unreal/HeyBibleWorld.uproject" -NoHotReload
```

## Build Bethlehem

Needs Unreal 5.9, Blender 5.3 and about 2 GB of space.

```sh
bun run sources:fetch                                   # heights and textures
bun run unreal:area place.bethlehem-judah               # 10 km of land, 5 m apart
bun run unreal:area place.bethlehem-judah --samples 1501 --spacing 40 --name bethlehem-judah-wide   # 60 km, for the horizon

Blender --background --factory-startup --python-exit-code 1 --python unreal/Models/build.py
UnrealEditor-Cmd unreal/HeyBibleWorld.uproject -run=pythonscript -script=unreal/Scripts/bethlehem.py -unattended -AllowCommandletRendering
```

This makes two levels, `/Game/Bethlehem/Realistic` and `/Game/Bethlehem/Storybook`. They hold the same land, houses, trees and cameras. Only surfaces, light and ink lines differ (`unreal/Scripts/looks.py` and `shaders/`).

## Build the land from Nazareth to Bethlehem

Build Bethlehem first: its houses, trees and materials are used here too.

```sh
bun run unreal:journey                                  # heights, water, river and roads from the data

<Blender's own python3> unreal/Models/journey.py        # numpy only; a minute
<Blender's own python3> unreal/Models/temple.py         # the temple in Jerusalem, and its floor for the app
UnrealEditor-Cmd unreal/HeyBibleWorld.uproject -run=pythonscript -script=unreal/Scripts/journey.py -unattended -AllowCommandletRendering
```

This makes `/Game/Journey/Realistic`, `/Game/Journey/Storybook` and `/Game/Journey/Map` (both roads on bare land, seen from high up). They hold 104 by 178 km of land, 41 million triangles, twelve villages and both roads. `unreal/journey.yaml` says which places the roads join and how big each village is.

## Build the app

The app lets you walk, fly or follow a road over the land, change the look, read what we know of a place, and stand inside the four scenes of the Nativity while they play. Build the land from Nazareth to Bethlehem and the four scenes first.

```sh
bun run unreal:explore                                  # the text about each place and scene, from data/ and scenes/
<Blender's own python3> unreal/Models/explore.py        # the ground to walk on, what blocks the way, where you arrive
<Blender's own python3> unreal/Models/moments.py        # the same for the four scenes, and their clocks

"/Users/Shared/Epic Games/UE_5.9/Engine/Build/BatchFiles/RunUAT.sh" BuildCookRun -project="$PWD/unreal/HeyBibleWorld.uproject" -platform=Mac -clientconfig=Development -build -cook -stage -pak -map=/Game/Journey/Storybook+/Game/Journey/Realistic+/Game/Shepherds/Storybook+/Game/Shepherds/Realistic+/Game/Birth/Storybook+/Game/Birth/Realistic+/Game/Magi/Storybook+/Game/Magi/Realistic+/Game/Presentation/Storybook+/Game/Presentation/Realistic -unattended -nop4
```

This takes about four minutes and makes `unreal/Saved/StagedBuilds/Mac/HeyBibleWorld.app` (8.7 GB; 2.2 GB without the scenes, whose people are saved as a shape for every frame). Take the app from there: the copy that `-archive` makes lacks its libraries and data, and does not start. After a change in the code or the text only, `-skipcook` saves time.

How it is put together, in `unreal/Source/HeyBibleWorld`:

- `HbwExplorer` holds the places and where the visitor is. It outlives a level, so the look changes on the spot.
- `HbwTraveller` walks, flies and follows roads. It reads the height of the ground from `ground.bin` and not from physics. Houses and walls block the way; trees do not. The temple has a floor file of its own (`temple.floor`), like the scenes, so its steps, gates and columns are exact to 25 cm. Near the temple the sun moves to the east, because the golden front looks that way. Under the roofs of its covered walks the realistic picture gets brighter, as eyes do.
- `HbwStage` plays a scene around the visitor. It moves what the scene scripts tagged, as `render.py` does for the films, and holds the last picture. The scenes are at the same place on the map as the land, so going in and out only changes the level. To keep them fast, only the two strongest lamps throw shadows, and shadows are coarser than in the films.
- `HbwCrowd` sets down the people in the courts of the temple, and the people, animals, jars and well of Bethlehem, and walks them round. There is one for each place, with a list of its own (`crowd_temple.json`, `crowd_bethlehem.json`), and one for a scene that has people around it (`crowd_presentation.json`, `crowd_teachers.json`). In Bethlehem it takes the height from the land. The visitor steps around everybody. Whoever walks goes through a visitor who stands still, because pushing would carry the view along. The crowds of the land are not there while a scene plays. If `crowd` in `moments.py` names one for the scene, that one is there instead.
- `HbwOverlay` draws the names, the buttons and the page about a place, which also lists the keys. The bar and the round (i) that opens the page stand in one row at the top, and the page and the list of places open under it. The words for how sure we are stand for the four levels in [validation.md](validation.md).
- `HbwSound` plays what the visitor hears: sounds all around, sounds from one spot, and steps, of the visitor and of whoever walks nearby. `sounds.json` says what is where and how loud. Loudness follows from the distance and is worked out in `HbwSound`, not by the engine. The people of the land are silent while a scene plays, but a scene with a crowd of its own has groups that are heard. **Sound off** in the bar, or M, turns everything off.
- `HbwDemo` plays a script of keys and clicks, takes pictures and measures speed. `unreal/Scripts/explore_check.json` clicks through the app, and `explore_film.json` makes its film. `temple_check.json` and `temple_film.json` do the same for the temple, and `crowd_check.json` and `crowd_film.json` for the people in it. `village_check.json` and `village_film.json` show the people in Bethlehem. `sound_check.json` turns the sound off and on, and `sound_film.json` and `well_film.json` make films with sound. `faces_film.json` shows the moving faces of the four scenes from close by. `court_film.json` shows the people around Simeon and Anna, `notice_film.json` people who take notice, and `crowd_faces_film.json` their faces from close by. `flicker_check.json` films still views, and `flicker.py` counts what changes in them. `story_check.json` and `story_film.json` do the same for the scenes at Bethlehem, and `presentation_check.json` clicks through the one in the temple. The app runs in a sandbox and cannot read a script from elsewhere, so sign a copy again without it:

```sh
cp -Rc unreal/Saved/StagedBuilds/Mac/HeyBibleWorld.app /tmp/HeyBibleWorld.app && codesign --force --sign - /tmp/HeyBibleWorld.app
/tmp/HeyBibleWorld.app/Contents/MacOS/HeyBibleWorld -HbwDemo=<folder>/demo.json   # pictures and notes.txt go to the same folder; add -UseFixedTimeStep -FPS=30 for a film, and run it again with -HbwRecord for the sound of each shot
```

macOS checks a new copy of the app before its first start. For about a minute nothing happens and the log stays empty. Later starts take a few seconds, so start a new copy once after you install it.

A demo script is a list of steps. Each has `t`, the seconds since the start, and `do`; list them in the order of `t`.

| `do` | Other fields | What it does |
| --- | --- | --- |
| `down`, `up` | `key` | Presses or lets go of a key, by Unreal's name for it (`W`, `LeftShift`) |
| `click` | `x`, `y` | Clicks at a part (0 to 1) of the window's width and height. The bar is centred and the page is as wide as the bar, so a new button moves them all: measure these again, or use a key, `enter` or `go` where the click itself is not what you check |
| `cursor` | `dx`, `dy` | Moves the mouse by so many pixels; between `down` and `up` of `LeftMouseButton` it is a drag |
| `turn` | `heading`, `tilt`, `over` | Turns the head to these degrees in `over` seconds |
| `stand` | `x`, `y`, `above`, `heading`, `tilt` | Puts the visitor there, `above` metres over the ground; more than 5 is flying |
| `go` | `place` | Goes to a place, by its id |
| `read` | `place` | Opens the page about a place |
| `enter` | `scene` | Goes into a scene, by the id of its plan |
| `clock` | `at`, `play` | Puts the scene at this second, playing or not |
| `onstage` | `right`, `ahead`, `turn`, `tilt` | Puts the visitor so many metres from the viewpoint of the scene. With `up`, the eyes stay so many metres above the floor, like a camera on a stand: that can be nearer to somebody than a visitor comes |
| `lens` | `degrees` | How wide the picture is: 70 is usual, 30 brings a face close. A new level starts with 70 again |
| `console` | `line` | Runs a line on Unreal's console |
| `shot` | `name` | Takes one picture, `<name>.png` |
| `film` | `on` | Starts or stops saving every frame to `frames/` |
| `measure` | `on`, and `name` when it stops | Measures the frame times in between and writes them to `notes.txt` |
| `note` | `name` | Writes where the visitor is to `notes.txt` |
| `quit` | | Closes the app |

The app draws 720 lines in the storybook look and 600 in the realistic look, and scales the picture up. On the Mini (M6, 1920 x 1080) the usual frame is then 16.7 ms in both, 60 a second. The scenes are heavier. Close to the people, while they move, on 2026-12-29:

| Scene | Storybook | Realistic |
| --- | --- | --- |
| Shepherds' field | 19.5 ms (51 a second) | 23.1 ms (43 a second) |
| Birth | 18.4 ms (54 a second) | 26.5 ms (38 a second) |
| Wise men | 20.3 ms (49 a second) | 26.3 ms (38 a second) |

The faces that move cost nothing that can be measured: at one spot in each scene, the frame took as long before as after (2026-12-30).

In the courts of the temple, with 194 people, the usual frame on 2026-12-30 is 18 ms (55 a second) in the storybook look and 23 ms (43 a second) in the realistic look. Without people it was 16.7 ms in both.

In Bethlehem, with 157 people, animals and things, it is 17 ms (58 a second or more) in the storybook look. In the realistic look it is 23 ms on arrival (43 a second) and 27 ms at the well (37 a second), where most of them are in sight.

The ink of the storybook look is drawn before the frames are smoothed over time. Drawn after it, every line crawls while you stand still. Two different surfaces must not lie in one plane, or the picture flickers between them: Nanite rounds to 1 cm, so keep them 6 cm apart (`SKIN` in `temple.py`; `test_temple.py` checks it).

Almost all of the extra time in the scenes goes into shadows. With a shadow for every lamp, the wise men took 44 ms in the realistic look.

The app may use no network and no files of yours. It is signed for this Mac only: another Mac refuses to open it.

## Build the shepherds' field

Build the journey first: this scene stands on its land. The plan is [`scenes/nativity/shepherds.yaml`](../scenes/nativity/shepherds.yaml) (its fields are described in [`scene.schema.json`](../schema/scene.schema.json)); the scripts add nothing to the story that the plan does not list.

```sh
bun run unreal:scene nativity/shepherds                 # the plan, on the map

<Blender's own python3> unreal/Models/shepherds.py     # finer ground under the actors, what stands where, the cameras
Blender --background --factory-startup --python-exit-code 1 --python unreal/Models/cast_story.py -- shepherds   # the people, sheep and fire, moving
BLENDER_USER_RESOURCES=build/tools/blender Blender --background --python-exit-code 1 --python unreal/Models/cast_real.py -- shepherds   # the realistic cast; see below
<Blender's own python3> unreal/Models/face_life.py shepherds   # what the realistic faces do
UnrealEditor unreal/HeyBibleWorld.uproject -ExecutePythonScript="$PWD/unreal/Scripts/faces.py" -unattended   # the heads, once; needs MetaHuman Creator Core Data, see below
UnrealEditor-Cmd unreal/HeyBibleWorld.uproject -run=pythonscript -script=unreal/Scripts/shepherds.py -unattended -AllowCommandletRendering
```

This makes `/Game/Shepherds/Realistic` and `/Game/Shepherds/Storybook`, at night. All shots run on one clock, 22 seconds long. The cast is animated once over that clock and saved as Alembic files; each camera films its own part. `render.py` moves whatever `shepherds.py` tagged: the cast, the flicker of the fire, the light of the angel, and the numbers `Glory` and `Host` that the sky shaders read.

Without MetaHuman Creator Core Data, leave out `faces.py` and give `shepherds.py` the word `story`: `-script="unreal/Scripts/shepherds.py story"` builds only the Storybook look.

The realistic people are MakeHuman bodies in simulated wool. They need [MPFB 2.0.18](https://extensions.blender.org/add-ons/mpfb/) (sha256 `c075b3e9b94b8e5556a5f03f4653602d02ea306de08126e8f55ed6dee28a2dad`) installed under `build/tools/blender`, with two asset packs loaded into it. `bun run sources:fetch makehuman-assets` puts them (287 MB) in `sources/cache/makehuman-assets`; the plain `sources:fetch` leaves them out. `BLENDER_USER_RESOURCES` keeps it apart from your own Blender. MPFB is GPL-3 code and stays out of git; its assets are CC0.

The angel is a flat card of light that faces the camera, with a strong lamp in the same place that throws the shadows. The host is drawn by the sky.

## MetaHuman heads

Realistic people can wear a MetaHuman head, Epic's lifelike faces with real strands of beard. Joseph, Mary and the three shepherds do. The baby does not, because MetaHuman has no babies. Body, clothes and head cloth stay ours. This needs "MetaHuman Creator Core Data": in the Epic launcher, under Options of Unreal 5.9. It needs no sign-in.

```sh
UnrealEditor unreal/HeyBibleWorld.uproject -ExecutePythonScript="$PWD/unreal/Scripts/faces.py" -unattended
```

`people.py` says who has which face, skin tone and hair, and how much smaller a head must be to fit under its head cloth. `faces.py` makes `/Game/People/<name>` from it; run it once before the scene script, and again when `people.py` changes. After choosing another preset, delete that folder first. `blend` mixes the faces of several of Epic's people, and `brows` brings the brows forward. Look at a new face from close by, and check that it suits somebody from Judea or Galilee. `'face': 'metahuman'` on a look in `cast/real_people.py` takes the old head off and writes how chest, neck and head move to `<name>.head.json`. The scene's `cast` step turns that into an animation, and its `levels` step puts the head on (`heads.py`, with the arithmetic in `headfit.py`).

What we ran into:

- Without a sign-in at Epic the skin has 1K pictures and the heads have no face rig of their own: the full skin and the rig come from Epic's servers.
- **Faces move** with the rig of the standard face, `SKM_Face.dna`, which comes with Unreal. All heads share its bones and their rest turns. `face_rig.py` reads it, and `face_life.py` says what each face does: when it blinks, what it looks at, when it smiles or marvels, and when it speaks. It writes `<name>.face.json` and `<name>.face.bin` beside `<name>.head.json`, and the `cast` step adds them to the animation of the head. Run it again after every `cast_real.py`, even for one person: people look at each other, and the `cast` step refuses faces that were made for other head movements. How far lids and lips go differs a little from face to face, and one rig for all leaves that out.
- **Drawn faces follow the same script.** `cast_story.py` asks `face_life.py` what each face does and hands it to `cast/story_face.py`, which flattens and slides the drawn eyes, widens the smile and opens it. There is only one mouth: the lower edge of the smile goes down, and the dark part stays inside. The storybook crowd opens its mouths with the same points (`spoken` in `face_rows.py`), so record it again when they change. It only moves parts that were there already. `wide_open` says who has open eyes, and when. `grave` says who does not smile: nobody who speaks, and in the ring nobody who listens. Their mouths are level, and the smile comes back half a second after the last word. `storybook_faces_film.json` shows them from close by. `teachers_film.json` is the film of the scene with the teachers, in both looks.
- The strands of the beard hang on the jaw and those of the brows on the forehead. The loose lashes are left out, because they would stay where they are when the eyes close; the head has lashes of its own.
- The skin pictures live only in the editor's memory, so `faces.py` draws them on a canvas to save them. The canvas needs a gamma of 1, or brown skin turns pale.
- Hair that is bound to a head is missing or misplaced on the Mac. Unbound hair works, so `headfit.py` stretches it to the head and it hangs on the head bone.
- `faces.py` needs the full editor, as the commands say. Without its windows, `UnrealEditor-Cmd` crashes when the first picture is saved.
- An editor that has shown about twenty of Epic's people runs out of room on the graphics chip and crashes. Name one or two people to `faces.py` at a time, and restart after comparing faces.
- A beard's own shadow is a black smudge in lamplight, so hair casts none.
- From a distance Unreal swaps the strands for cheaper hair with its own materials, and a grey beard turns dark. `heads.py` gives each piece an `lod_bias` that keeps the strands, and turns off their physics: with it, they stretch into long streaks when the head moves.

## Build the birth of Jesus

Build the shepherds' field first: this scene uses its night sky, its cloth and its ink lines. Its materials are made from the field's, so whenever `shepherds.py materials` runs again, run `birth.py materials levels` again after it. The plan is [`scenes/nativity/birth.yaml`](../scenes/nativity/birth.yaml).

```sh
bun run unreal:scene nativity/birth

<Blender's own python3> unreal/Models/birth.py         # the yard cut into the hillside, what stands where, the cameras
Blender --background --factory-startup --python-exit-code 1 --python unreal/Models/stable.py              # the rock with its cave, the house, the shelter, the manger, the lamp
Blender --background --factory-startup --python-exit-code 1 --python unreal/Models/cast_story.py -- birth
BLENDER_USER_RESOURCES=build/tools/blender Blender --background --python-exit-code 1 --python unreal/Models/cast_real.py -- birth
<Blender's own python3> unreal/Models/face_life.py birth   # what the realistic faces do
UnrealEditor unreal/HeyBibleWorld.uproject -ExecutePythonScript="$PWD/unreal/Scripts/faces.py" -unattended   # the heads, once; needs MetaHuman Creator Core Data, see above
UnrealEditor-Cmd unreal/HeyBibleWorld.uproject -run=pythonscript -script=unreal/Scripts/birth.py -unattended -AllowCommandletRendering
```

This makes `/Game/Birth/Realistic` and `/Game/Birth/Storybook`. The shepherds are the same people as in the field. They walk in while the `arrival` cue of a shot runs from 0 to 1: `from` in the plan is where they start and `at` is where they stop. Name one person to `cast_real.py` to make only that one; each takes a few minutes, and several can run at the same time. Without MetaHuman Creator Core Data, leave out `faces.py` and give `birth.py` the word `story`: `-script="unreal/Scripts/birth.py story"` builds only the Storybook look, which needs no MetaHuman.

The land under the house is dug out to the height of the yard. The rock from `stable.py` stands over the hole and holds the cave.

## Build the visit of the wise men

Build the shepherds' field and the birth first: this scene uses their night, rock, shelter and lamp. The plan is [`scenes/nativity/magi.yaml`](../scenes/nativity/magi.yaml). Whenever `shepherds.py materials` runs again, run `magi.py materials levels` again after it.

```sh
bun run unreal:scene nativity/magi

<Blender's own python3> unreal/Models/magi.py          # the same hillside, what stands where, the cameras
Blender --background --factory-startup --python-exit-code 1 --python unreal/Models/room.py                # the house with its room, what stands in it, the star
Blender --background --factory-startup --python-exit-code 1 --python unreal/Models/cast_story.py -- magi
BLENDER_USER_RESOURCES=build/tools/blender Blender --background --python-exit-code 1 --python unreal/Models/cast_real.py -- magi
<Blender's own python3> unreal/Models/face_life.py magi   # what the realistic faces do
UnrealEditor unreal/HeyBibleWorld.uproject -ExecutePythonScript="$PWD/unreal/Scripts/faces.py magus1 magus2 magus3" -unattended   # their heads, once
UnrealEditor-Cmd unreal/HeyBibleWorld.uproject -run=pythonscript -script=unreal/Scripts/magi.py -unattended -AllowCommandletRendering
```

This makes `/Game/Magi/Realistic` and `/Game/Magi/Storybook`. The house is the one from the birth with its walls hollowed out (`hollow` and `open` in `build.py`), so people can walk in. They stand on its floor, not on the ground of the land: `Terrace.standing` in `magi.py` says where. Each wise man walks from `from` past `via`, the door, to `at`, and kneels while the `worship` cue runs from 0 to 1.

The child has a MakeHuman face, because MetaHuman has no children. The clothes are cut for grown people, so he is built 2.2 times as large and made small again when he is recorded (`SmallChild` in `cast/real_magi.py`).

## Build Simeon and Anna in the temple

Build the land with the temple and the shepherds' field first: this scene stands in the temple of the journey, and its people wear materials made from those of the field. The plan is [`scenes/nativity/presentation.yaml`](../scenes/nativity/presentation.yaml). Whenever `shepherds.py materials` runs again, run `presentation.py materials levels` again after it, and after a change to the temple run `presentation.py levels`.

```sh
bun run unreal:scene nativity/presentation

<Blender's own python3> unreal/Models/presentation.py   # what stands near the court, its floor, the cameras
Blender --background --factory-startup --python-exit-code 1 --python unreal/Models/cast_story.py -- presentation
BLENDER_USER_RESOURCES=build/tools/blender Blender --background --python-exit-code 1 --python unreal/Models/cast_real.py -- presentation
<Blender's own python3> unreal/Models/face_life.py presentation   # what the realistic faces do
UnrealEditor unreal/HeyBibleWorld.uproject -ExecutePythonScript="$PWD/unreal/Scripts/faces.py simeon anna" -unattended   # their heads, once
UnrealEditor-Cmd unreal/HeyBibleWorld.uproject -run=pythonscript -script=unreal/Scripts/presentation.py -unattended -AllowCommandletRendering
```

This makes `/Game/Presentation/Realistic` and `/Game/Presentation/Storybook`. It is the only scene by day. The land and the temple are those of the journey, with only the houses and trees near Jerusalem, and the sun stands where the app puts it near the temple.

The child passes from Mary to Simeon while the `giving` cue runs from 0 to 1. `Handover` in `cast/handover.py` says where he is at every moment, and both casts read it: the child follows it, and the arms of both reach for him. Who has `joins: true` in the plan is there from the start and comes up while the `joining` cue runs, as Anna does.

Here people walk in clothes down to their feet. In coarse wool a skirt stuck above the knee after the last step, so these people take shorter steps in smoother cloth (`STRIDE_M` and `GRIP` in `cast/real_temple.py`).

Simulated cloth never comes to rest: left alone, it shakes on people who stand still. `cast/steady.py` evens it out after the simulation. It works on how far each point is from the same garment carried by the bones alone (`guide` in `cast/real_cloth.py`), so arms and legs keep their movement. Only then are the layers of clothes laid over each other, and softly, because a lift that is worked out frame by frame makes points jump. `test_steady.py` tests this. Every recording prints how much each garment shakes at rest, and stops when it is more than 0.2 mm in a frame.

Every frame of an Alembic file must have the same triangles. If they change, Unreal takes each frame for a new mesh: people move in steps of a thirtieth of a second, and they smear in the app because their motion is unknown. Bending sleeves in the storybook look did this, as Blender cuts a face along its shorter side unless told otherwise. `cast_story.py` now cuts them the same way every time, reads each file back, and stops if a triangle has changed. After writing a cast again, run the `levels` step as well as `cast`: a new file can list its materials in another order, and the level gives them out by number.

## Build Jesus at twelve among the teachers

This scene needs the same things as Simeon and Anna, and stands in the outer court of the same temple. The plan is [`scenes/childhood/teachers.yaml`](../scenes/childhood/teachers.yaml).

```sh
bun run unreal:scene childhood/teachers

<Blender's own python3> unreal/Models/teachers.py
Blender --background --factory-startup --python-exit-code 1 --python unreal/Models/cast_story.py -- teachers
BLENDER_USER_RESOURCES=build/tools/blender Blender --background --python-exit-code 1 --python unreal/Models/cast_real.py -- teachers
<Blender's own python3> unreal/Models/face_life.py teachers
UnrealEditor unreal/HeyBibleWorld.uproject -ExecutePythonScript="$PWD/unreal/Scripts/faces.py teacher-old teacher-grey teacher-young" -unattended   # their heads, once
UnrealEditor-Cmd unreal/HeyBibleWorld.uproject -run=pythonscript -script=unreal/Scripts/teachers.py -unattended -AllowCommandletRendering
<Blender's own python3> unreal/Models/crowd.py   # who stands around the ring, and when they turn their heads
```

`presentation.py` and `teachers.py` share their code: `build` in `unreal/Models/presentation.py`, and `unreal/Scripts/courts.py`. The cues of this scene say how far the boy has lifted his hand (`asking`), how much the others marvel (`amazed`), how far he has turned to his mother (`turning`), how far she holds out her hands (`pleading`) and how far he has opened his to answer (`answer`). Hands that are lifted late in a shot sink as soon as the next one starts.

MetaHuman has no children, so the boy keeps the MakeHuman head that came with his body, which is twelve years old. `'face': 'own'` on his look makes it blink, speak, smile and look around: `cast/real_face.py` takes the times from `face_life.py` and the moves from `cast/face_rows.py`. He looks at the others, so they are recorded before him; after recording one of them again, record him again too. Where his head is goes to `jesus.look.json`, so that they can look at him. He is dressed 1.14 times as large, since the clothes are cut for grown people, and made small again when he is recorded (`GROWN` in `cast/real_teachers.py`).

## Build Gabriel and Mary in Nazareth

This scene needs the land, and the shared materials of the shepherds and the wise men. It plays by day, so it needs no night sky. The plan is [`scenes/nativity/annunciation.yaml`](../scenes/nativity/annunciation.yaml).

```sh
bun run unreal:scene nativity/annunciation

<Blender's own python3> unreal/Models/annunciation.py
Blender --background --factory-startup --python-exit-code 1 --python unreal/Models/yard.py
Blender --background --factory-startup --python-exit-code 1 --python unreal/Models/cast_story.py -- annunciation
BLENDER_USER_RESOURCES=build/tools/blender Blender --background --python-exit-code 1 --python unreal/Models/cast_real.py -- annunciation
<Blender's own python3> unreal/Models/face_life.py annunciation
UnrealEditor unreal/HeyBibleWorld.uproject -ExecutePythonScript="$PWD/unreal/Scripts/faces.py gabriel" -unattended   # his head, once
UnrealEditor-Cmd unreal/HeyBibleWorld.uproject -run=pythonscript -script=unreal/Scripts/annunciation.py -unattended -AllowCommandletRendering
```

The courtyard is a level floor laid over the slope, and `annunciation.py` clears away what the land has there. It takes its heights from the fine ground around the village (`Patch` in `country.py`), not from the mesh of the whole country, which lies up to half a metre lower. The house is one of the village houses, and `yard.py` builds the rest.

Mary sits as the people in the ring do. The cues say how far Gabriel has walked in (`arrival`), how far she has turned to him (`turning`), how troubled she is (`amazed`), how far he has lifted his hand to speak (`telling`), and how far she has lifted one hand to ask (`asking`) and opened both to say yes (`answer`). `glory` is how strongly he shines.

The light around Gabriel is a hull that walks with him, recorded once by `cast_story.py` (`story/glow.abc`) for both looks. Only its far side is drawn, so he stands before the light from wherever a visitor looks. `story_aura.hlsl` and `real_aura.hlsl` paint it. His robe gives light by itself: in the storybook look with a colour that ends in `_glow`, in the realistic one because his look says `shines`. `test_annunciation.py` checks that only one of them speaks at a time, and only where Luke has them speak.

## Build Mary and Elizabeth in the hill country

This scene needs the same as the one before it. The plan is [`scenes/nativity/visitation.yaml`](../scenes/nativity/visitation.yaml).

```sh
bun run unreal:scene nativity/visitation

<Blender's own python3> unreal/Models/visitation.py
Blender --background --factory-startup --python-exit-code 1 --python unreal/Models/terrace.py
Blender --background --factory-startup --python-exit-code 1 --python unreal/Models/cast_story.py -- visitation
BLENDER_USER_RESOURCES=build/tools/blender Blender --background --python-exit-code 1 --python unreal/Models/cast_real.py -- visitation
<Blender's own python3> unreal/Models/face_life.py visitation
UnrealEditor unreal/HeyBibleWorld.uproject -ExecutePythonScript="$PWD/unreal/Scripts/faces.py elizabeth" -unattended   # her head, once
UnrealEditor-Cmd unreal/HeyBibleWorld.uproject -run=pythonscript -script=unreal/Scripts/visitation.py -unattended -AllowCommandletRendering
```

`visitation.py` uses the code of `annunciation.py` with another yard and another house. The slope falls more than three metres under this yard, so `terrace.py` gives it walls that go down 3.6 metres.

The village was added to `unreal/journey.yaml` after the others. Its `seed` gives it random numbers of its own. Without that, every tree in the land would stand somewhere else. The ground of a later village is cleared after the countryside has been drawn (`off_later` in `journey.py`).

Elizabeth waits turned away from the gate (`waits_deg` in the scene). The cues say how far Mary has walked in (`arrival`), how far Elizabeth has turned to her (`turning`), how strongly she feels the child leap (`amazed`), how far she has gone to Mary (`joining`), and how far they have taken hands (`giving`, whose last third it is). `telling` is how long Elizabeth speaks, and `praise` how far Mary has lifted her face and her hands. Their hands meet half way between them, so both looks keep the distance between them in `APART_M`.

The realistic floor is `real_earth.hlsl`: photographs of soil and small stones, in the floor's own space. `bethlehem.py real` makes it, and `looks.earth` gives it to this yard, to the one in Nazareth and to the house of the wise men. The walls are `M_Real_Home`, from the same script: the stone of every house, but the same in every build, so that the house looks alike in both of its scenes. Other houses take the number that Unreal draws when a level is built.

`'shape'` on a realistic look adds MakeHuman's own body shapes, here that of a pregnant belly. `'belt_up'` ties the belt above it. `'light_hands'` keeps the cloth from resting on her hands, which lie on her own robe and would pull it up. The storybook robe is pushed out in front for it (`rounded` in `cast/story_visitation.py`).

## Build the naming of John

It plays in the yard of the visitation, so build that first. The plan is [`scenes/nativity/naming.yaml`](../scenes/nativity/naming.yaml).

```sh
bun run unreal:scene nativity/naming

mkdir -p build/unreal/naming/models && cp build/unreal/visitation/models/terrace.glb build/unreal/naming/models/
<Blender's own python3> unreal/Models/naming.py
Blender --background --factory-startup --python-exit-code 1 --python unreal/Models/cast_story.py -- naming
BLENDER_USER_RESOURCES=build/tools/blender Blender --background --python-exit-code 1 --python unreal/Models/cast_real.py -- naming
<Blender's own python3> unreal/Models/face_life.py naming
UnrealEditor unreal/HeyBibleWorld.uproject -ExecutePythonScript="$PWD/unreal/Scripts/faces.py zechariah kinsman kinswoman neighbor" -unattended   # their heads, once
UnrealEditor-Cmd unreal/HeyBibleWorld.uproject -run=pythonscript -script=unreal/Scripts/naming.py -unattended -AllowCommandletRendering
```

`cast/tablet.py` knows where the tablet is at every moment, where hands hold it, and how much is written on it. Both looks read it, so that hands, board, stick and words stay together. The words are two in Hebrew, "John is his name", made of thin strips that appear under the point of the stick. The cues say how far the woman has come with it (`joining`), how far it has passed to Zechariah (`giving`), how much he has written (`writing`), and how far he has turned it to the others (`answer`). `signing` is the kinsman who talks with his hands, and `pleading` is Zechariah who asks for the tablet with his.

Elizabeth holds her son all the time (`cradling` and `cradled`), with the arms of Mary in the temple. In the realistic look the tablet is recorded with Zechariah.

## Build Gabriel and Zechariah in the temple

It needs the land with the temple, and the night scenes and Gabriel's visit to Mary before it. The plan is [`scenes/nativity/incense.yaml`](../scenes/nativity/incense.yaml).

```sh
bun run unreal:scene nativity/incense

<Blender's own python3> unreal/Models/incense.py
Blender --background --factory-startup --python-exit-code 1 --python unreal/Models/cast_story.py -- incense
BLENDER_USER_RESOURCES=build/tools/blender Blender --background --python-exit-code 1 --python unreal/Models/cast_real.py -- incense
<Blender's own python3> unreal/Models/face_life.py incense
UnrealEditor-Cmd unreal/HeyBibleWorld.uproject -run=pythonscript -script=unreal/Scripts/incense.py -unattended -AllowCommandletRendering
```

The temple of the land is a solid block. This scene has a hollow one, `holy_house`, in its place, and only the land around it. `indoors` in `moments.py` tells the app that the scene plays inside, so that `HbwGround` does not push a visitor out of the block. No sunlight comes in: the seven lamps, the coals and Gabriel light the room.

Zechariah holds the bowl in his left hand all the time, and his right hand does everything else. The cues say how far he has come to the altar (`joining`), how far he has put the incense on the coals (`giving`), how far he has turned to the angel (`turning`), and how far his hand is lifted in fear (`amazed`), to ask (`asking`) and to his mouth when he cannot speak (`silenced`). Here `host` is how much smoke rises. Gabriel does not walk in: his `from` is beside his `at`, so he is there from the first shot with an `arrival`. Before it the light grows with `glory`, on a card of its own (`card_dawning`). That card goes out when `glory` passes 0.575, because from there on the angel brings his own light. So `glory` has to end below that in the last shot without him, and start above it in the first shot with him.

The light around Gabriel fades for a camera that is less than 1.9 m away from him, because a shell of light cannot be looked through from inside.

## Build the people in the temple and in Bethlehem

Build Bethlehem and the land with the temple first. Then record the people, import them and say where they are:

```sh
Blender --background --factory-startup --python-exit-code 1 --python unreal/Models/cast_crowd.py -- story
BLENDER_USER_RESOURCES=build/tools/blender Blender --background --python-exit-code 1 --python unreal/Models/cast_crowd.py -- real   # a minute or two for each of 31; several can run at the same time
BLENDER_USER_RESOURCES=build/tools/blender Blender --background --python-exit-code 1 --python unreal/Models/crowd_faces.py -- real   # what the faces do, once more with story
<Blender's own python3> unreal/Models/necks.py        # where the heads turn
UnrealEditor-Cmd unreal/HeyBibleWorld.uproject -run=pythonscript -script=unreal/Scripts/crowd.py -unattended -AllowCommandletRendering
bun run unreal:scene nativity/presentation            # crowd.py reads from it when Anna speaks
bun run unreal:scene childhood/teachers               # and from this one when Jesus and Mary speak
<Blender's own python3> unreal/Models/crowd.py        # who stands and walks where in the temple, after temple.py
<Blender's own python3> unreal/Models/villagers.py    # the same for Bethlehem, after journey.py
```

A scene saves its people as a new shape for every frame, which is too heavy for a crowd. Here each recording is a short loop: one stride, or eight seconds of standing, talking or praying. It is saved as one mesh and one picture, where a row holds how far each point is from its rest shape in one frame (`cast/looped.py`). The material reads the picture and moves the points (`shaders/crowd_moves.hlsl`). All copies share mesh and picture, and each gets its own moment in the loop, its own size and two dyes for its clothes.

`ROUNDS`, `WALKS`, `CIRCLES`, `TEACHERS` and `PRAYERS` in `unreal/Models/crowd.py` say who is where. `test_crowd.py` checks that nobody walks into a wall, over a step or into somebody else. The scene with Simeon and Anna has a crowd of its own, `crowd_presentation.json`: the same people, but `SCENE_ROUNDS`, `SCENE_WALKS`, `SCENE_CIRCLES`, `SCENE_PRAYERS` and `WAITING` in the court where it plays. `crowd` in `moments.py` names it, so run that too, and `sounds.py` for the voices. The tests check that everybody leaves room for the story. People on one round are all as fast as each other, so they never meet. If you change the pace, the steps follow. In both looks a foot on the ground does not slide.

In Bethlehem, `LANES` in `unreal/Models/villagers.py` names the points that a lane leads past. The script looks for the easiest way between them, around houses and trees and not up a bank. People go down a lane on its right side and come back on the other. Sitters and jars find their own places beside doors, sitters only where the late sun falls. `test_villagers.py` checks the same as `test_crowd.py`. Things that never move, such as the well (`cast/things.py`), are recordings of a single frame.

People take notice. `HbwCrowd` turns the head of whoever listens, talks, sits or walks: to a visitor who comes within 4.5 meters, for two or three seconds at a time, and to somebody who speaks in a scene (`calls()` in `crowd.py`). Nobody turns further than 45 degrees, and whoever prays or carries a jar does not look up. `necks.py` finds where each neck is, and `crowd_moves.hlsl` turns what is above it. Run `necks.py` after `cast_crowd.py` and before `unreal/Scripts/crowd.py`.

Their faces move too. After the last frame, the picture of a recording has four more rows of points: how far each goes when the face blinks, speaks, smiles or looks aside (`cast/face_rows.py`). `crowd_faces.py` puts them there without recording anybody again: for a realistic face it lays a bare MakeHuman body over the recorded head, eyes on eyes, and takes over MakeHuman's own face shapes. `crowd_moves.hlsl` blinks and speaks by the clock, each person at their own moment, and only in the recordings called `talk` does a mouth move. The app says who smiles and where the eyes go: whoever looks at the visitor does so with a small smile, and with the eyes first. Run `crowd_faces.py` again after every `cast_crowd.py`: without it, `unreal/Scripts/crowd.py` stops with an error. A number that the app changes needs its value of one frame ago beside it (`between_frames` in `unreal/Scripts/crowd.py`), or the face smears in the realistic look.

Whoever walks sets one foot nearly before the other (`APART` in `cast/real_crowd.py`). Women's hands hang a little further out than men's, or their skirts catch on them.

The realistic people wear heads from MakeHuman, not from MetaHuman: those are too heavy for so many.

## Render

`unreal/Scripts/render.py <look> <shot> [still|video|draft]` renders a shot from `shots.json`, `journey_shots.json` or the plan of a scene (re-run the model builder of its scene after editing them). Run it inside an open editor. Pictures go to `build/unreal/renders/<look>/<shot>-<mode>/`. Each render draws 300 frames before the first one it keeps, because the land only loads while it is being drawn. With fewer, roads and far land are missing.

`python3 unreal/Scripts/film.py unreal/Scripts/journey_film.json <out.mp4>` joins the rendered `video` shots into one film with captions (`shepherds_film.json`, `birth_film.json`, `magi_film.json` and `presentation_film.json` are the lists for the scenes). It needs ffmpeg and Swift.

Only one Unreal process may have the project open at a time.

## Sound

```sh
VENICE_API_KEY=... python3 unreal/Models/sound_takes.py     # makes the takes with Sonilo through Venice; costs about $2 for all of them
<Blender's own python3> unreal/Models/sounds.py             # loops, single steps and sounds.json, after crowd.py and villagers.py
UnrealEditor-Cmd unreal/HeyBibleWorld.uproject -run=pythonscript -script=unreal/Scripts/sound.py -unattended
```

The prompts are in `sound_takes.py`. The takes stay in `build/unreal/sound/raw` and are not in git. A new run gives other takes, so listen before you replace one. `sound_ear.py <files>` asks models that can hear how natural and how eerie a sound is. Never ask the sound model for a single voice or a low, mumbled one: it made growls. `BEDS` in `sounds.py` lists what is all around and in which scene. The spots come from the lists of the crowds, so whoever talks is heard where they stand. A group takes turns (`TURNS`, `CHAT`): a few seconds of chatter, then a pause. Venice's terms speak of personal, non-commercial use: clear that, or use other recordings, before the app is shared.

## What is known and what is staging

| Part | Comes from |
| --- | --- |
| Where Bethlehem is | The `location` claim of `place.bethlehem-judah` |
| The shape of the land | NASA SRTM heights, about 30 m apart (see [terrain.md](terrain.md)) |
| That it was a village | The `a-village` claim of the same place |
| Number, shape and position of the houses | Staging |
| Olive trees, terraces, scrub, rocks, the track | Staging |
| Small bumps in the ground | Staging, a few metres at most |

On the journey:

| Part | Comes from |
| --- | --- |
| Where the villages are | The `location` claim of each place |
| That there were two possible roads | The `route` claim of `event.journey-to-bethlehem`. Luke does not say which one they took |
| Which places a road passes | The claims of those places: Shunem on a well-used route, Bethel on the ridge road, Shiloh three miles east of the road, fords near Beth-shan and Jericho |
| The line of a road between two places | Staging: the easiest walk over the measured land |
| The line of the Jordan | The lowest ground in the valley today, not the river bed of that time |
| The width of the Jordan | Staging. The heights are 30 m apart, too coarse for the river, so a bed about 60 m wide is cut for it, wider than the real one |
| Sychar | Built as a village. Shechem beside it is left empty, because it was probably destroyed in 128 BC |
| Jerusalem's city wall | Staging: a plain stand-in. We have no cited line yet |
| The temple | The sizes are claims of `place.jerusalem-temple`. Where the sources disagree, the first position is built and the others are listed on its page |
| In the temple | Staging: where the courts stand on the platform, the thickness of walls, the carving, the stairs outside, the pattern of the curtain, the side of the gates that is open, and that it is finished. The royal portico has 160 columns, four rows of 40: Josephus counts 162 and does not say where the other two stood. The fortress Antonia is not built |
| The people in the temple | Staging: who they are, how many, where they stand, their clothes and what they do. That they go round against the clock and without shoes, staff or purse rests on claims of `place.jerusalem-temple`. That only Israel passes the stone barrier does too, but nothing in the picture tells who is from where |
| The people around Simeon and Anna | Staging: who they are and where they stand. That some were there who waited for Jerusalem to be set free is in Luke 2:38; how many, and that they look on from the north side, is ours |
| The people around the boy Jesus | Staging: who they are, how many and where they stand. That all who heard him were amazed is in Luke 2:47 |
| The people in Bethlehem | Staging: who they are, where they go, their clothes, the animals, and the look and place of the well. That Bethlehem had a well by its gate rests on a claim of `place.bethlehem-judah`. Our village has no gate, so the well stands where the road comes in. That women drew water towards evening and carried it on the shoulder follows Genesis 24:11 and 15, which tells of another town and a much earlier time |
| What the faces do | Staging: where people look, when they blink and smile, and how their mouths move. Only Simeon, Anna, the boy Jesus, a teacher and Mary at the ring move their lips to speak, because the text says that they do. The movement is made up and follows no words |
| Every sound | Staging: made by a sound model. What people say is the chatter of several at once, so nobody can take it for something that was said |
| Fields, desert colours, palms at Jericho | Staging |
| Land past the edge of the data | Made up, only for the horizon |
| In the app: where you arrive | Staging: the spot with the best view of the houses. For the temple, the outer court with the front of the house in sight |

In the birth scene, the `choices` in its plan say the same: the house over the cave, the wooden shelter, the animals, the lamp, the clothes and the place itself are ours. The cave of a house and the stone manger rest on claims of `event.birth-of-jesus`.

In the scene of the wise men, the house, the room, the hour, the number of the men, their ages, their clothes, what holds the gifts and the look of the star are ours. The star, the house, the child with Mary, the kneeling and the three gifts are in Matthew 2:9-11.

In the shepherds' field, the `choices` in the scene plan list what the text does not say, with a reason for each: the place of the field, the number, age and clothes of the shepherds, the fire, the flock, the lamps in Bethlehem, the shape of the light, and a night drawn brighter than a real one. `bun run check` compares the plan with the data.

The hills road comes out at 119 km. The dictionary says about 70 miles (113 km), which was not used to make it. The valley road comes out at 152 km.

The journey is on a flat map, without the curve of the earth. East-west distances are up to 1.1% too long in the north.

SRTM measured the land in 2000, with the modern town on it. Heights in the village can be some metres too high. The Dead Sea is at its level of that year too.

## Known problems on the Mac

- A sky light with real-time capture comes out far too bright (5.9.0, M6). The scenes capture the sky once instead.
- Hardware ray tracing is off.
- Importing recorded people is slow, because the threads of Unreal's Alembic importer sleep for up to a tenth of a second per frame. Add `-noperfthreads` to the command when a script imports a cast: a person of 1,800 frames then takes about a minute instead of more than three.
- Unreal keeps shadows of things that have changed: people who walked on, or land whose fine form had not been read yet. `r.Shadow.Virtual.Cache=0` in `DefaultEngine.ini` draws every shadow new.
- Lumen (bounced light) kept capturing the plants and houses again, which stalled the realistic look for about ten frames in every forty. `r.LumenScene.SurfaceCache.CardCaptureRefreshFraction=0` in `DefaultEngine.ini` stops that. Turn it back on if something in a scene ever changes its colour while it runs.

## Speed

Live at 1920 x 1080 on the Mac Mini (M6, 32 GB), looking over the village, on 2026-12-27. Not a packaged build. Both tables are from before `r.Shadow.Virtual.Cache=0` (see above), which makes both looks slower, and have not been measured again. The numbers under "Build the app" are from after it.

| Look | Settings | Usual frame |
| --- | --- | --- |
| Storybook | full | 15 ms (66 a second) |
| Realistic | high, 58% screen percentage | 24 ms (41 a second) |
| Realistic | full | 37 ms (27 a second) |

On the journey, both at full settings:

| Look | Over Nazareth | Over Jerusalem |
| --- | --- | --- |
| Storybook | 22 ms (46 a second) | 17 ms (60 a second) |
| Realistic | 39 ms (26 a second) | 35 ms (29 a second) |

An 11 second video at 1920 x 1080 renders in about a minute (realistic) or a minute and a half (storybook).

### Measure speed

`unreal/Scripts/speed.py` makes copies of the levels under `/Game/Speed` that look through one fixed camera: `Realistic` and `Storybook` over the village, and `RealisticNazareth`, `StorybookJerusalem` and so on over the journey. Build them, then run one copy for 250 frames:

```sh
UnrealEditor-Cmd unreal/HeyBibleWorld.uproject -run=pythonscript -script="unreal/Scripts/speed.py [view ...]" -unattended   # views: Nazareth, Jerusalem; none for all
UnrealEditor unreal/HeyBibleWorld.uproject /Game/Speed/StorybookNazareth -game -csvCaptureFrames=250 -csvGpuStats -ExitAfterCsvProfiling
```

The frame times are written as a CSV under `unreal/Saved/Profiling/CSV/`.
