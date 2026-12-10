# Excerpts from the kit and the README

Passages copied word for word from files in this repository, read on 2026-12-10. The files themselves are the authority.

## kit/brain.py version

```python
__version__ = "0.1.1"
```

## kit/brain.py frontmatter comment

```python
# Frontmatter is read as a small, strict YAML subset: plain and quoted scalars, integers,
# null, true and false, flow lists, block lists and nested mappings. A value may also be
# written as one line of JSON. Everything else is rejected, including plain values that
# YAML readers disagree on, so an accepted record reads the same in other YAML tools.
# Dates and timestamps stay strings.
```

## kit/brain.py local record IDs

```python
    if ":" in record["id"]:
        raise ValueError("record id must be local and cannot contain ':'")
```

## kit/brain.py stale map

```python
            raise ValueError("MAP.md is missing or stale. Regenerate it with the map command.")
```

## kit/test_guide_links.py release tag

```python
REPO = "https://github.com/dashecorp/brain-standard"
REVISION = "v0.1.0"
```

## README.md developer FAQ

“**What do I commit?** Keep the records, source files, `brain.json`, and generated `MAP.md` together. Reviewers can run `check` to see whether the map matches the records.”

## README.md starter scope

“This starter accepts local source paths and local record IDs. It checks record structure and map consistency.”
