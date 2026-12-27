# Data validation

Every pull request that changes data must pass two checks before it can merge: a **validator** (plain code) and a **verifier** (a second AI model).

> Status: the validator is built and runs on every pull request (`bun run validate`, the `validate` check). The verifier is built but is started by hand (`bun run verify`). It does not run on pull requests yet, so nothing stops a merge when it fails.

## An example entry

An agent adds Bethlehem:

```yaml
# data/places/bethlehem.yaml
id: place.bethlehem-judah
name: Bethlehem
names_original:
  - { lang: hebrew, text: "בֵּית לֶחֶם", strongs: H1035 }
  - { lang: greek,  text: "Βηθλέεμ",   strongs: G965 }

claims:
  - claim: "Birthplace of Jesus"
    evidence:
      - { type: scripture, ref: "Luke 2:4-7" }
      - { type: scripture, ref: "Matthew 2:1" }

  - claim: "Located at modern Bethlehem, south of Jerusalem"
    location: { lat: 31.7054, lon: 35.2024 }
    evidence:
      - type: source
        source: openbible-geocoding
        record: "Bethlehem 1"

  - claim: "Jesus was born in a cave"
    evidence:
      - type: source
        source: justin-martyr-dialogue-trypho
        section: "78"
        quote: "since Joseph could not find a lodging in that village, he took up his quarters in a certain cave near the village"
    evidence_kind: early-tradition
```

The schemas in [`schema/`](../schema) define the real format, described in [`data/README.md`](../data/README.md). Entries give a `basis` for each claim; the validator assigns the confidence level from it. A complete, validated version of this example lives in [`test/fixtures/sample`](../test/fixtures/sample).

## 1. The validator script

The validator is plain code with no AI (`src/validate/`). It runs as the required `validate` check on every pull request, after downloading the pinned sources (`bun run sources:fetch`). Run it locally with `bun run validate`.

| Check | What the code does |
|---|---|
| Structure | Schema, unique ids, ids that match their folder and file name, and references to other entities that resolve (`bun run check`). |
| Verse exists | Expands each passage (ranges may cross chapters) and confirms every verse exists, using English verse numbering from STEPBible's TAHOT and TAGNT. |
| Passage mentions the subject | At least one cited passage for each position must contain one of the entity's Strong's numbers. A bare number such as `G2501` matches any STEPBible suffix (`G2501G`); a suffixed one matches only that suffix. Works for every translation. |
| Source is approved | The source is in the registry with `status: imported`. Rejected sources cannot be cited. |
| Quote is real | Finds the quote in our stored copy of the source, ignoring line wrapping, curly quotes, dash variants and markup. |
| Record exists | A `record` must exist in the dataset (OpenBible.info by `friendly_id` or id, Theographic by id or `*Lookup`). Other sources must be cited with a quote. |
| Coordinates are sane | Locations must be inside the map area, and within 5 km of the coordinates of any dataset record the same position cites. |
| Timeline is consistent | Time ranges run forward, parents are born before their children, participants are alive during an event, and an event does not end before an event it follows begins. |
| Confidence follows the rubric | Assigns each position's level from its basis, and checks that the evidence fits the basis (for example, `divided` needs the other positions recorded). |

The report lists every problem by entity and claim, then the confidence level assigned to every claim. In CI it appears as the check's summary.

Known limits: a quote is matched anywhere in the source, not only in the cited section. The passage check proves a verse *mentions* the entity, not that it supports the claim; that is the verifier's job.

## 2. The verifier

The script can prove that Micah 5:2 mentions Bethlehem. It cannot prove that Micah 5:2 says Bethlehem was Micah's home (it does not; Micah 1:1 calls him "Micah of Moresheth"). A second model, which never sees the first agent's reasoning, gets only the claim and the full text of its evidence:

> Claim: "Bethlehem was the home of the prophet Micah."
> Evidence: [text of Micah 5:2]
> Does the evidence support the claim? Answer SUPPORTS, DOES NOT SUPPORT, or PARTIAL, with one sentence of reasoning.

Any answer other than SUPPORTS fails the check.

`bun run verify` checks the claims and alternatives that are new or changed compared with `origin/main`. Add `--all` to check every claim, or set `VERIFY_BASE_REF` to compare with another ref.

**Who answers.** Grok 4.7, through the Grok CLI and the machine's own sign-in. Claude writes the data, so a model from another company is a more independent check. `--claude-code` asks Claude Opus 5.5 through the Claude Code CLI instead. Neither uses an API key: the verifier removes any key from the environment, and the cost it reports is the list price of the tokens, not a charge. `VERIFIER_MODEL` picks another model.

**What it sees.** Each claim gets a fresh session outside the checkout, with no tools, web search, local settings or memory. Grok ignores an empty tool list, so its tools are removed by name, the rest are denied, and it gets one turn in a read-only sandbox.

- **Scripture** is sent as STEPBible's word-by-word Greek or Hebrew with English glosses, so no copyrighted translation is involved. Up to 10 verses before the passage go along to show who "he" is. They are marked as not cited and cannot support the claim themselves.
- **A quote** is sent with about 600 characters of the source on each side.
- **A record** is sent as its coordinates followed by the record itself, cut at 2,000 characters.
- **The entry's name** is sent as context, not as part of the claim.
- **An alternative**, or a claim whose basis is `divided` or `tradition`, is sent as a *view*. The data does not say a view is true, so the question is whether the evidence shows that people have held or proposed it.

**When it cannot answer.** A failed call is tried three times. If that fails, or the model declines or gives an unreadable answer, the verdict is UNVERIFIED and the run fails. Every verdict, with its reasoning, tokens and list price, is saved to `build/verifier.json`.

**What it cannot catch.** A claim that is well-sourced but wrong because the source is wrong. It also does not judge a claim's `basis`, which the agent picks and the confidence level follows from.

## 3. After the checks

A person merges every pull request for now. Once automatic merging is on, a data pull request that passes both checks and a second agent's review merges without a person. [`review.md`](review.md) lists the conditions and the changes that still wait for a person.

People spot-check merged claims for the mistakes the checks cannot catch, such as a disputed question presented too confidently. We record every one they find, and use that record to decide which check to tighten.

## Confidence rubric (draft)

| Evidence | Level |
|---|---|
| Scripture states it directly | high |
| Identification with broad archaeological and scholarly agreement | high |
| Most scholars agree; a serious minority disagrees | medium (alternatives recorded) |
| One ancient tradition or a single source | low |
| Scholars divided | disputed (each position recorded and cited) |
