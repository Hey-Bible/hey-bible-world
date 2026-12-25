# Data validation

Every pull request that changes data must pass two checks before it can merge: a **validator script** and a **verifier agent**.

> Status: the validator (`npm run validate`, the `validate` check) and the verifier (`npm run verify`, the `verify` check) are built. Automatic merging is not built yet, so a person merges every pull request.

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

The validator is plain code with no AI (`src/validate/`). It runs as the required `validate` check on every pull request, after downloading the pinned sources (`npm run sources:fetch`). Run it locally with `npm run validate`.

| Check | What the code does |
|---|---|
| Structure | Schema, unique ids, ids that match their folder and file name, and references to other entities that resolve (`npm run check`). |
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

## 2. The verifier agent

The script can prove that Micah 5:2 mentions Bethlehem. It cannot prove that Micah 5:2 says Bethlehem was Micah's home (it does not; Micah 1:1 calls him "Micah of Moresheth"). A second model, which never sees the first agent's reasoning, gets only the claim and the full text of its evidence:

> Claim: "Bethlehem was the home of the prophet Micah."
> Evidence: [text of Micah 5:2]
> Does the evidence support the claim? Answer SUPPORTS, DOES NOT SUPPORT, or PARTIAL, with one sentence of reasoning.

Any answer other than SUPPORTS fails the check.

How it runs:

- It checks only claims and alternatives that are new or changed compared with the pull request's base branch. `npm run verify -- --all` checks every claim.
- The name of the entry is sent as context, not as part of the claim. "Gabriel said" in a claim must still be in the evidence, but a title such as "The flight to Egypt" does not have to be.
- An alternative, or a claim whose basis is `divided` or `tradition`, is sent as a *view*. The data does not say a view is true, so the question is whether the evidence shows that people have held or proposed it.
- Scripture evidence is sent as STEPBible's word-by-word Greek or Hebrew with English glosses, so no copyrighted translation is involved. Up to 10 verses before the passage go along as context, marked as not cited, so that the judge can tell who "he" is. They cannot support the claim themselves. A quoted source is sent with about 600 characters of text on each side of the quote. A record is sent as its coordinates followed by the record itself, cut at 2,000 characters.
- The model is Claude Opus 5.5 (`claude-opus-5-5`) at medium effort with structured output. Set `VERIFIER_MODEL` to use another. Server-side refusal fallbacks are on; if the model still declines, or its answer cannot be read, the verdict is UNVERIFIED and the check fails so a person looks.
- The verdicts, with tokens and cost per claim, go to the check summary and to a `verifier` artifact (`build/verifier.json`) for the review step to show on each claim card.
- In GitHub Actions it needs an `ANTHROPIC_API_KEY` repository secret. Without one the check skips with a warning and **still shows green, so the claims were not checked**.
- `npm run verify -- --claude-code` needs no key. It asks through the Claude Code CLI with the sign-in on the machine, such as the Mac Mini's. Each claim gets a fresh session with no tools, settings or memory, so the judge sees only the claim and its evidence. A failed call is tried three times, then the verdict is UNVERIFIED with the reason. The cost it reports is the list price of the tokens, not a charge. This is less independent than the GitHub check, because the machine that writes the data also runs the judge. It does not yet run by itself or report to the pull request.
- `npm run verify -- --grok` asks Grok 4.7 through the Grok CLI, also with the machine's sign-in and no key. Grok ignores an empty tool list, so the checker removes its tools by name, denies the rest, and runs one turn in a read-only sandbox.
- Spending limits are set in the Claude Console, not in code.

## 3. After the checks

Once automatic merging is on, a data pull request that passes both checks and a second agent's review merges without a person. The conditions, and the changes that still wait for a person, are in the project's review rules (`docs/review.md`).

The checks cannot catch a claim that is well-sourced but wrong because the source is wrong, or a disputed question presented too confidently. They also do not judge a claim's `basis`: the agent picks it, and the confidence level follows from it. People spot-check merged claims for these mistakes. We record every one they find, and use that record to decide which check to tighten.

## Confidence rubric (draft)

| Evidence | Level |
|---|---|
| Scripture states it directly | high |
| Identification with broad archaeological and scholarly agreement | high |
| Most scholars agree; a serious minority disagrees | medium (alternatives recorded) |
| One ancient tradition or a single source | low |
| Scholars divided | disputed (each position recorded and cited) |
