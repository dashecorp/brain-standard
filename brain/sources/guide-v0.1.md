# Excerpts from the v0.1 guide

Passages copied word for word from `spec/v0.1/standard.md` in this repository, read on 2026-12-10. The guide itself is the authority; these excerpts let the records below cite a passage inside the brain.

## Opening

“A brain keeps one independently checkable claim per record. Its map helps you find the claim. Its source and observation date tell you how much confidence to place in it.”

## Read a brain

“Open `MAP.md`. Find a relevant title, follow its path, and read the whole record, including its sources and unknowns. A title or a search result alone is insufficient evidence.”

“Check the status. For a current question, follow each `successor` until you reach a current record. If a link is missing or repeats an ID, report the gap. For a historical question, cite the record that covers the period asked about. If current records conflict, report the conflict.”

“Answer with the supporting passage, record ID, and observation date. Distinguish the day a fact was checked from the day a change took effect. Preserve qualifications such as “on weekdays.””

“When the evidence does not answer the question, say **“not in the brain”** and identify the gap.”

## Worked answer links

“Open the [Night Garden map](https://github.com/dashecorp/brain-standard/blob/v0.1.3/examples/night-garden/MAP.md).”

## Record fields

| Field | What belongs there |
|---|---|
| `id`, `type` | A stable ID unique in this brain and a type listed in its `brain.json`. |
| `title`, `summary`, `aliases` | A short title, one sentence summarizing the claim, and alternate search terms. An empty list is fine. |
| `status`, `successor` | Use `current` for the applicable record. When evidence replaces it, keep the old record, set its status to `superseded`, and name the replacement ID in `successor`. |
| `observed_on` | The date the claim was checked, in YYYY-MM-DD format. |
| `sources` | Evidence supporting the claim. In the example each entry gives a path relative to the record and a `read_on` date. Identify the supporting passage in the body and include its effective dates when the source gives them. |
| `links`, `unknowns` | Related record IDs and questions the evidence leaves open. Use empty lists when appropriate. |

“When one fact changes, add its replacement and update the old record’s status in the same change. A review should catch a missing or circular successor, an unreachable source, or a claim that goes beyond the cited passage.”

## Start a small brain

“Generate `MAP.md` from the records: one linked title and status per record, sorted by ID. The example includes the expected map for comparison.”

“Before accepting changes, use a version-pinned gate, maintained separately from record edits, to check the record shape and size, IDs and references, source dates, and map against regenerated output.”

“Check for secrets, personal data and instruction-like content before publication.”

## Tooling

“From kit 0.1.2 it also refuses common patterns of secrets, account and card numbers, email addresses, phone numbers and instructions addressed to an AI reader. Kit 0.1.3 adds national identity numbers and runs the check on the records, every cited source, every other file under `sources/`, `brain.json` and the Markdown files in the brain's root folder. That content check is a baseline, not a guarantee: a person still reviews each record before publication.”

## Refer to another brain

“Use `<brain>:<id>` for a record in another brain. Declare the referenced brain in `references.json` and follow references only down the declared hierarchy and within the reader’s access. Use the target brain’s map to locate candidate records. Open the record and match its frontmatter `id` to the reference before citing the record and date. A title or filename alone does not establish an ID. If access or resolution fails, report that gap. The Night Garden example is self-contained.”
