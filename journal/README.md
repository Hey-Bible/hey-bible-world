# Build journal

How Hey Bible World gets built, one piece of work at a time: what was asked for, what was tried, what went wrong, what a person decided and what it cost. The docs in [`docs/`](../docs) say how things work today. This folder says how they got that way.

Joseph, the agent that builds the world, writes an entry in the same pull request as the work. Entries from before 2026-12-28 were written afterward from the pull requests, the decision cards and the session logs.

## Entries

| Date | Entry |
| --- | --- |
| 2026-12-13 | [A manifesto and fourteen issues](2026-12-13-manifesto-and-plan.md) |
| 2026-12-13 | [Data that has to prove itself](2026-12-13-data-foundation.md) |
| 2026-12-14 | [First looks: a web viewer and a sticker scene](2026-12-14-first-looks.md) |
| 2026-12-25 | [Too much plumbing: a change of direction](2026-12-25-change-of-direction.md) |
| 2026-12-27 | [Joseph comes online, and three.js goes](2026-12-27-joseph-comes-online.md) |
| 2026-12-27 | [Bethlehem in two looks](2026-12-27-bethlehem-in-two-looks.md) |
| 2026-12-27 | [The land from Nazareth to Bethlehem](2026-12-27-nazareth-to-bethlehem.md) |
| 2026-12-27 | [Reviews and merges without a person](2026-12-27-reviews-without-a-person.md) |
| 2026-12-28 | [The shepherds' field at night](2026-12-28-shepherds-field.md) |
| 2026-12-28 | [One try with AI video](2026-12-28-ai-video-try.md) |
| 2026-12-28 | [The journey map](2026-12-28-journey-map.md) |
| 2026-12-28 | [The birth scene: a house, a cave and some wood](2026-12-28-birth-scene.md) |
| 2026-12-28 | [A real face for Joseph of Nazareth](2026-12-28-joseph-face.md) |
| 2026-12-28 | [Faces for Mary and the shepherds](2026-12-28-faces-for-mary-and-the-shepherds.md) |
| 2026-12-28 | [The wise men come to the house](2026-12-28-the-wise-men.md) |
| 2026-12-29 | [An app to explore the land](2026-12-29-an-app-to-explore.md) |
| 2026-12-29 | [Inside the Christmas story](2026-12-29-inside-the-story.md) |
| 2026-12-29 | [Herod's temple](2026-12-29-the-temple.md) |
| 2026-12-29 | [One row for the app](2026-12-29-one-row-for-the-app.md) |
| 2026-12-29 | [Simeon and Anna in the temple](2026-12-29-simeon-and-anna.md) |
| 2026-12-30 | [Calm clothes in the Christmas scenes](2026-12-30-calm-clothes.md) |
| 2026-12-30 | [People in the temple](2026-12-30-people-in-the-temple.md) |
| 2026-12-30 | [People in Bethlehem](2026-12-30-people-in-bethlehem.md) |
| 2026-12-30 | [Sound](2026-12-30-sound.md) |
| 2026-12-31 | [Faces that move](2026-12-31-faces-that-move.md) |
| 2026-12-31 | [People around Simeon and Anna](2026-12-31-people-around-simeon-and-anna.md) |
| 2026-12-31 | [People who take notice](2026-12-31-people-who-take-notice.md) |
| 2026-12-31 | [Faces in the crowd](2026-12-31-faces-in-the-crowd.md) |
| 2026-12-31 | [Storybook faces that move](2026-12-31-storybook-faces-that-move.md) |
| 2026-12-31 | [The boy among the teachers](2026-12-31-the-boy-among-the-teachers.md) |
| 2027-01-01 | [Gabriel comes to Mary](2027-01-01-gabriel-comes-to-mary.md) |
| 2027-01-01 | [Mary visits Elizabeth](2027-01-01-mary-visits-elizabeth.md) |
| 2027-01-01 | [The birth of John the Baptist](2027-01-01-his-name-is-john.md) |
| 2027-01-02 | [Gabriel comes to Zechariah](2027-01-02-gabriel-and-zechariah.md) |

## Writing an entry

Add one entry for each pull request that builds or changes something a person can see or decide on, and put it in that pull request. Small fixes do not need one.

- **File:** `journal/YYYY-MM-DD-short-name.md`, dated the day the work was shown to a person, in US Eastern time. Add a row to the table above.
- **Top of the file:** a title, then one line with the date and links to the pull request and the decision card. Card links open only for the team.
- **Sections, in this order, leaving out any that are empty:** Asked, Built, Went wrong, Decided, Cost, Next.
- **Say who did what, in the past tense:** "Joseph built", "Bobby said no". Quote a person's words only when the exact words matter, and keep the quote short.
- **Tell each thing once.** When an earlier entry already says something, link to that entry and do not say it again. When your entry picks up what an older entry lists under Next, delete that Next section.
- **Include the dead ends:** what was tried and dropped, what is still weak, and any mistake. An entry that only lists successes is not finished.
- **Numbers come from a measurement or a source.** Give money as what was charged. Give time as how long the session ran.
- **Mark what is real and what is staging,** the same way `docs/unreal.md` does.
- **Never include** a key, a token, a password or a path that names a user account.

## Pictures

Pictures and films are not kept in git anywhere else in this repository. The journal is the one exception, and it is kept small:

- At most three pictures per entry, in `journal/media/`, named `YYYY-MM-DD-what-it-shows.jpg`.
- JPEG only, at most 1600 pixels wide and 250 KB each.
- No films. Say how long the film is and link the card it was shown on.
- Write alt text that says what the picture shows.

`test/journal.test.ts` checks the table, the links and the picture sizes.

## The site

The journal is also a website, at <https://hey-bible.github.io/hey-bible-world/>. `bun run site:build` writes it to `build/site`, and the Site workflow publishes it from main.

- **The journal list** follows the table above, newest first, and each entry is a page.
- **The first picture in an entry** is the one shown in the list and when the entry is shared.
- **"Where it stands"** comes from [`site/progress.yaml`](../site/progress.yaml). Change it in the same pull request as the entry that moves a part of the milestone forward. Mark a part done only when its goal in the manifesto is met.
- **The text at the top** is [`site/home.md`](../site/home.md).

`test/site.test.ts` builds the site and checks that no link or picture in it is broken.
