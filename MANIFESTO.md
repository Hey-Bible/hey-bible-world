# The Hey Bible World Manifesto

Imagine standing on the ridge above Nazareth, then following Joseph and Mary south along the road they may have taken to Bethlehem, with every hill, village and well in its place and a source behind each one. Hey Bible World is building that world: a 3D reconstruction of the lands of the Bible, built from cited data, that anyone can explore, film, map or query.

## What we are building

We are building one source of truth and four ways to see it.

The source of truth is a **knowledge graph** of the Bible's people, places, events, objects and time periods, joined to **terrain** for the ancient Near East and Mediterranean. Every entry records the verses it comes from, the scholarship it relies on and how confident we are in it.

From that graph we produce:

1. **An explorable 3D world.** Walk or fly through the land at any point in the biblical timeline.
2. **Animated scenes.** Rendered clips of biblical events for the Hey Bible podcast, the app, churches, classrooms and social media.
3. **Maps and stills.** Journey maps, city plans and illustrations generated from the same data, so a map and a scene of the same event always agree.
4. **An open dataset and API.** The graph itself, published openly and served through the Hey Bible API, MCP server, CLI and SDK, so other people and AI agents can build on it.

The data does not depend on any one art style. The same geometry can render in the Hey Bible Storybook Sticker look for families, or in a realistic look for a documentary. When we add a new look, we write a new renderer and leave the data alone.

## Who it is for

- **Families and kids** reading the Bible together, who should be able to see where a story happened.
- **Teachers and churches** who need accurate, ready-to-use visuals for lessons and sermons.
- **Students and scholars** who want the citations, the alternatives and the precise geography.
- **Creators and AI agents** making their own Bible media, who need a dependable dataset to start from.

A single entry serves all four: the family sees the scene, the teacher sees the map, the scholar opens the sources, and an agent queries the record.

## Principles

### Scripture comes first, and every claim is cited

The text of the Bible is our primary source. Every person, place and event in the graph links to the verses that mention it. Anything added from outside Scripture (archaeology, historical records, geography, tradition) links to its source and is labeled as coming from outside the text.

### Every fact carries a confidence level

Some things are certain: Jerusalem is where it is. Many are not. Scholars disagree about the location of Mount Sinai, the year of Jesus' birth and the plan of Solomon's temple. For each claim we record its sources, a confidence level and the reasoning behind that level. When a scene needs one answer, we render the best-supported option as the default and keep the alternatives on record, so a viewer can see that other options exist and switch to them where the tools allow.

### Disagreement stays visible

We do not settle open questions by leaving them out. When the evidence is divided, the dataset says so, names the main positions and cites each one. A reader should be able to tell the difference between what the text says, what scholars have concluded and what we chose for a picture.

### We depict God with reverence and restraint

- **Jesus** appears as a person, a first-century Jewish man of his time and place.
- **God the Father and the Holy Spirit** are never drawn as a human figure. We show them the way the text describes them: light, a voice, cloud, fire, wind, a dove.
- **Angels** follow their descriptions in the text, which are often stranger and more striking than the familiar winged figures.
- **People** look like they came from the time and region they lived in. Clothing, buildings and objects follow the archaeology of their period.

### Scope: the 66 books, plus their world

The dataset covers the 66 books of the Protestant canon. Around them we add the historical context needed to build the world, such as Assyria, Babylon, Persia, Greece and Rome, along with the archaeological record. Context entries are always tagged as outside Scripture.

### Open by default

The repository is public from the first commit. Code is MIT licensed. Data is licensed CC BY-SA, which keeps the dataset open for everyone who builds on it and matches the share-alike terms of the sources we expect to build on. Every imported source keeps its attribution, and we check each source's license before we import it.

### Agents do the legwork; people direct the art

Most of the work is gathering, cross-checking, structuring and scripting, and AI agents running around the clock can do that well. Taste, truth and theology are human responsibilities. We split the work this way:

- **Nothing merges without a person's approval.** Agents open pull requests, and a person reviews each one. Every decision has exactly one home, so there is never a second copy of it to keep in step:
  - **Data and code are reviewed on GitHub.** Claims, citations and scripts are text, and a pull request diff is the right way to read text. A person approves the pull request or requests changes, and the agent revises in the same pull request.
  - **Visual decisions are made in [Automate It](https://automate.it.com).** Does this render of the shepherds' field look right? Which of these three layouts of Bethlehem? An agent asks the question as a review task with the frames, clip or model attached. A rejection goes back to the agent with the reviewer's comment, and the agent answers in the same task. Once a look is approved, the agent records the outcome in the repository.
  - See [docs/review.md](docs/review.md) for both paths, and for how the reviewer's decision reaches the agent within seconds.
- **Every data pull request must pass validation before anyone reviews it.** A validator runs as a required check. It confirms that every verse reference exists and mentions what the claim is about, that every quote appears in a source we hold, that dates and coordinates are consistent, and that confidence levels follow our rubric. A separate verifier agent then judges whether each piece of evidence supports its claim. See [docs/validation.md](docs/validation.md).
- **Depictions of Jesus and of God's presence get particular care** in review, whatever the change.

## How we work

- **One machine.** An M6 Mac Mini (32 GB) is the Hey Bible World box. Heavy jobs, such as long cinematic renders and local 3D model generation, run on rented cloud GPUs by the hour. We add hardware only after the pipeline shows we would use it enough to justify the cost.
- **A fresh agent run for each job.** A small dispatcher script on the box checks for work every 30 minutes: open issues, the next entity on the research list, scene specs waiting for a render, and work a reviewer rejected. Reviews and Automate It decisions also wake it straight away, through a webhook relay described in [docs/review.md](docs/review.md). For each job it starts a fresh agent run with a prompt written for that kind of job, or calls Blender directly for a render. Everything an agent needs to remember lives in the repository, the pull request and the review task, never in a session.
- **Work queue.** Work is tracked as GitHub issues. The repository history is the project's memory.
- **Spending.** Recurring spending (AI agents, generation credits, cloud GPU time) starts at about $500 a month. Limits are set in each provider's dashboard. The runner records the tokens, cost and logs of every run so we can see where the money and time went.
- **Storage.** Git holds what is small and diffable: data, sources, scene specs and scripts. Renders are build outputs and are never committed; they go to object storage (Cloudflare R2), filed under the commit they were built from. Source 3D assets also live in R2, pinned by a manifest in git that records each file's hash.
- **Reproducibility.** Everything we produce, from terrain tiles to a finished render, is built by scripts from the data in this repository. If the data changes, we rebuild and the outputs follow.

## The first milestone: the Nativity, end to end

We prove the whole pipeline on one story before scaling it to the rest of the Bible. The first story is the birth of Jesus (Matthew 1–2, Luke 1–2).

The milestone is done when the Nativity exists in all four forms:

1. **Data.** Every person, place and event in the two accounts is in the graph with citations and confidence levels: Nazareth, Bethlehem, Jerusalem and the temple, the shepherds' fields, the route of the Magi and the flight to Egypt.
2. **World.** An explorable slice of first-century Galilee and Judea, from Nazareth to Bethlehem, with terrain and the settlements of the period.
3. **Scenes.** At least one rendered clip in the Storybook Sticker style.
4. **Maps.** A journey map generated from the same data.

The Nativity is a good first test because so much of it is debated. The year of the birth, the census under Quirinius, the meaning of the Greek word usually translated "inn", the cave tradition at Bethlehem, the route from Nazareth and the homeland of the Magi all have serious, cited positions on more than one side. If the confidence system can handle the Nativity honestly, it can handle the rest of the Bible.

## What we will not do

- Present a guess as a fact.
- Draw God the Father or the Holy Spirit as a human figure.
- Hide a disagreement among scholars to make a scene simpler.
- Import data without its attribution, or from a source whose license we have not checked.
- Let the art style change the data.
