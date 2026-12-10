# Excerpts from the kit and the README

Passages copied word for word from files in this repository, read on 2026-12-10. The files themselves are the authority.

## kit/brain.py version

```python
__version__ = "0.1.3"
```

## kit/brain.py frontmatter comment

```python
# Frontmatter is read as a small, strict YAML subset: plain and quoted scalars, integers,
# null, true and false, flow lists, block lists and nested mappings. A value may also be
# written as one line of JSON. Everything else is rejected, including plain values that
# YAML readers disagree on, so an accepted record reads the same in other YAML tools.
# Dates and timestamps stay strings.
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

## kit/brain.py local record IDs

```python
    if ":" in record_id:
        raise FieldError("id", "record id must be local and cannot contain ':'")
```

## kit/brain.py stale map

```python
            raise ValueError("MAP.md is missing or stale. Regenerate it with the map command.")
```

## kit/test_guide_links.py release tag

```python
REPO = "https://github.com/dashecorp/brain-standard"
REVISION = "v0.1.3"
```

## README.md developer FAQ

“**What do I commit?** Keep the records, source files, `brain.json`, and generated `MAP.md` together. Reviewers can run `check` to see whether the map matches the records.”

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

## README.md this standard's own brain

“The standard follows itself. The [`brain/`](brain/MAP.md) folder holds its own design decisions as v0.1 records: why each record field exists, why `MAP.md` is generated, how references to another brain are written, the release tag the guide links pin, the YAML that kit 0.1.1 reads, the content check that kit 0.1.2 adds, and how kit 0.1.3 widens it. Each record cites a passage of this repository's guide or kit. The Night Garden stays the teaching example.”
