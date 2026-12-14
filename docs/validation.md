# Data validation

Every pull request that changes data must pass two checks before a person reviews it: a **validator script** and a **verifier agent**. They catch mistakes early so the reviewer can spend their time on judgment calls. A pull request merges only after both checks pass and a person approves it in Automate It.

> Status: design. The validator and verifier described here have not been built yet.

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

The schema shown is a sketch. The real one will be settled while building the Nativity milestone. The coordinates and the Justin Martyr quote are placeholders until the validator checks them against the real sources.

## 1. The validator script

The validator is plain code with no AI. It runs as a required GitHub Actions check on every pull request.

| Check | What the code does |
|---|---|
| Format | Confirms required fields exist and values come from the allowed lists. |
| Verse exists | Looks up each reference in a versification table (book, chapter, verse counts). |
| Verse mentions the subject | Loads the cited verses from a Hebrew or Greek text tagged with Strong's numbers and confirms the entry's Strong's number (here H1035 or G965) appears. Works for every translation. |
| Source is approved | Confirms the source is in the `sources/` registry, with its license recorded and its text stored in the repository. |
| Quote is real | Finds the quoted passage in our copy of the source at the cited section. |
| Coordinates are sane | Confirms points fall inside the project's map area, and flags any that are far from the OpenBible.info geocoding unless the entry records a competing position. |
| Timeline is consistent | Confirms people are born before they die, parents are older than their children, people are alive during the events they take part in, and places exist in the periods they are used for. |
| Confidence follows the rubric | Assigns each claim's confidence from its evidence. Agents supply evidence and never choose the level. |

## 2. The verifier agent

The script can prove that Micah 5:2 mentions Bethlehem. It cannot prove that Micah 5:2 says Bethlehem was Micah's home (it does not; Micah 1:1 calls him "Micah of Moresheth"). A second model, which never sees the first agent's reasoning, gets only the claim and the full text of its evidence:

> Claim: "Bethlehem was the home of the prophet Micah."
> Evidence: [text of Micah 5:2]
> Does the evidence support the claim? Answer SUPPORTS, DOES NOT SUPPORT, or PARTIAL, with one sentence of reasoning.

Any answer other than SUPPORTS fails the check.

## 3. Human review in Automate It

When both checks pass, the runner creates an Automate It review task for the pull request. Each new or changed claim becomes a card showing the claim, its evidence, its confidence level, the verifier's verdict and any alternatives on record. The reviewer approves or rejects the whole pull request, so agents keep pull requests small (about one entity each).

- **Approve** sets the required `automate-it/review` check to success, and GitHub merges the pull request.
- **Reject** sets the check to failure and posts the reviewer's comment on the pull request. The runner picks up the rejection and starts an agent run to revise it. A new commit gets a new review.

The reviewer focuses on what the checks cannot catch: a claim that is well-sourced but wrong because the source is wrong, a disputed question presented too confidently, and anything touching how Jesus or God's presence is depicted.

We record every case where the checks passed something the reviewer rejected, to learn where the validator and verifier fall short.

## Confidence rubric (draft)

| Evidence | Level |
|---|---|
| Scripture states it directly | high |
| Identification with broad archaeological and scholarly agreement | high |
| Most scholars agree; a serious minority disagrees | medium (alternatives recorded) |
| One ancient tradition or a single source | low |
| Scholars divided | disputed (each position recorded and cited) |
