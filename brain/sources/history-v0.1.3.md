# Excerpts as they stood at kit 0.1.3

Passages copied word for word from files in this repository as they stood before kit 0.1.4, read on 2026-12-10. They let the superseded records keep citing the text they were written from. The current files are the authority for anything current.

## kit/brain.py version

```python
__version__ = "0.1.3"
```

## kit/brain.py error comment

```python
# Errors never repeat a value from the brain: they name the file, the line, the field and
# the rule. A value could hold the very secret or personal data the content check refuses.
```

## kit/brain.py content check comment

```python
# The content check is a baseline, not a guarantee. It refuses common shapes of secrets,
# account and card numbers, national identity numbers, personal contact details and
# instructions addressed to an AI reader. It reads every record, frontmatter and body, every
# cited source and every file under sources/ whatever the extension, brain.json, and the
# Markdown files in the brain's root folder, code spans included. It reports the file, the
# line and the rule and never the matched text, so a refused secret does not reach a log.
# A pattern it does not know passes: publication still needs a person or a dedicated
# scanner to review the record.
```

## kit/test_guide_links.py release tag

```python
REPO = "https://github.com/dashecorp/brain-standard"
REVISION = "v0.1.3"
```

## README.md starter scope

“This starter accepts local source paths and local record IDs. It checks record structure and map consistency.”

## README.md content check coverage

“The content check reads:

- every record, frontmatter and body;
- every source a record cites, whatever its extension and wherever it lies in the brain;
- every other file under `sources/`, whatever its extension;
- `brain.json`;
- every Markdown file in the brain's root folder, such as `README.md` and `MAP.md`;
- the names of those files and of the records.

It reads code spans and code blocks too, because they are published as well. It does not read other folders, such as data or site files beside the brain; check those with a dedicated scanner.”

## README.md content check baseline

“An error names the file, the line and the rule, never the matched text. The content check is a baseline, not a guarantee: it misses patterns it does not know, and it can refuse an unusual harmless line. Rewrite such a line, for example with a placeholder such as `<token>` in place of a value. There is no waiver list: a line the check refuses is rewritten, so nothing in the brain bypasses the check. Publication also requires evidence review, privacy checks and a separately maintained gate.”

## Guide worked answer links

“Open the [Night Garden map](https://github.com/dashecorp/brain-standard/blob/v0.1.3/examples/night-garden/MAP.md).”

## Guide tooling

“From kit 0.1.2 it also refuses common patterns of secrets, account and card numbers, email addresses, phone numbers and instructions addressed to an AI reader. Kit 0.1.3 adds national identity numbers and runs the check on the records, every cited source, every other file under `sources/`, `brain.json` and the Markdown files in the brain's root folder. That content check is a baseline, not a guarantee: a person still reviews each record before publication.”

## Guide refer to another brain

“Use `<brain>:<id>` for a record in another brain. Declare the referenced brain in `references.json` and follow references only down the declared hierarchy and within the reader’s access. Use the target brain’s map to locate candidate records. Open the record and match its frontmatter `id` to the reference before citing the record and date. A title or filename alone does not establish an ID. If access or resolution fails, report that gap. The Night Garden example is self-contained.”

## Guide record fields

| Field | What belongs there |
|---|---|
| `id`, `type` | A stable ID unique in this brain and a type listed in its `brain.json`. |
| `title`, `summary`, `aliases` | A short title, one sentence summarizing the claim, and alternate search terms. An empty list is fine. |
| `status`, `successor` | Use `current` for the applicable record. When evidence replaces it, keep the old record, set its status to `superseded`, and name the replacement ID in `successor`. |
| `observed_on` | The date the claim was checked, in YYYY-MM-DD format. |
| `sources` | Evidence supporting the claim. In the example each entry gives a path relative to the record and a `read_on` date. Identify the supporting passage in the body and include its effective dates when the source gives them. |
| `links`, `unknowns` | Related record IDs and questions the evidence leaves open. Use empty lists when appropriate. |
