# Excerpts as they stood at kit 0.1.2

Passages copied word for word from files in this repository as they stood before kit 0.1.3, read on 2026-12-10. They let the superseded records keep citing the text they were written from. The current files are the authority for anything current.

## kit/brain.py version

```python
__version__ = "0.1.2"
```

## kit/brain.py content check comment

```python
# The content check is a baseline, not a guarantee. It refuses common shapes of secrets,
# account and card numbers, personal contact details and instructions addressed to an AI
# reader, anywhere in a record or a Markdown source, code spans included. It reports the
# line and the rule and never the matched text, so a refused secret does not reach a log.
# A pattern it does not know passes: publication still needs a person or a dedicated
# scanner to review the record.
```

## kit/test_guide_links.py release tag

```python
REPO = "https://github.com/dashecorp/brain-standard"
REVISION = "v0.1.0"
```

## README.md content check baseline

“The content check reads the whole record, frontmatter and body, and every `.md` file under `sources/`. It reads code spans and code blocks too, because they are published as well. An error names the file, the line and the rule, never the matched text. The content check is a baseline, not a guarantee: it misses patterns it does not know, and it can refuse an unusual harmless line. Rewrite such a line, for example with a placeholder such as `<token>` in place of a value. Publication also requires evidence review, privacy checks and a separately maintained gate.”

## Guide worked answer links

“Open the [Night Garden map](https://github.com/dashecorp/brain-standard/blob/v0.1.0/examples/night-garden/MAP.md).”

## Guide tooling

“From kit 0.1.2 it also refuses common patterns of secrets, account and card numbers, email addresses, phone numbers and instructions addressed to an AI reader. That content check is a baseline, not a guarantee: a person still reviews each record before publication.”
