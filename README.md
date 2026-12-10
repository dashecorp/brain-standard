# The Brain Standard

A brain is a collection of small, dated claims that people and AI can check. Each record says what was observed, where the evidence came from, and what is still unknown. A map points readers to the records. You can follow the whole trail in a text editor.

**Try it.** Where should a visitor return a watering can? Start with the [Night Garden map](examples/night-garden/MAP.md). It lists two answers from different dates. Open the records to see which rule the latest notice supports, what changed, and what the evidence says about weekends.

The [v0.1 reading and writing guide](spec/v0.1/standard.md) explains how to answer from a record and how to add one to your own project. Use the starter below to check the example and create your first brain.

## Follow one answer

```mermaid
flowchart LR
    Reader -->|starts at| Map[MAP.md]
    Map -->|links to| Record[Dated record]
    Record -->|cites| Source[Source notice]
    Records[Records folder] -->|map command| Map
```

Starter diagram maintained by the kit maintainers. Reviewed 2026-12-08.

For a weekday return, the map entry is **[Watering can return at the north shed](examples/night-garden/records/can-return-north.md) — current**. Read the whole record in a text editor, or print it from the repository root:

```sh
python3 -c "from pathlib import Path; print(Path('examples/night-garden/records/can-return-north.md').read_text(encoding='utf-8'))"
```

Its output includes the record ID and the date the claim was checked:

```text
id: "can-return-north"
…
observed_on: "2026-04-04"
```

The body quotes the [April 1 notice](examples/night-garden/sources/return-notices.md). It covers weekdays. If someone asks where to leave a can on Sunday, the answer is “not in the brain.”

## Start a brain in five minutes

From the repository root, run the following command with Python 3.8 or newer. On Windows, use `py -3` wherever the guide shows `python3`.

```sh
python3 kit/brain.py check examples/night-garden
```

A successful check exits quietly.

1. In your file manager, copy `examples/night-garden` to a new folder called `my-brain` beside `kit`. In its `brain.json`, change the ID to `tool-room` and keep the `visitor-rule` type.
2. In your copy, replace the contents of `sources/return-notices.md` with this fictional notice: “Checked April 4, 2026. Return borrowed tools to the blue shelf.” Delete `records/can-return-east.md` from the copy.
3. Rename the remaining record to `tool-return.md`. Set its ID to `tool-return`, its title to “Tool return”, and its summary to “Return borrowed tools to the blue shelf.” Replace the old body with a citation: `The [April 4 notice](../sources/return-notices.md) says, “Return borrowed tools to the blue shelf.”` Set `aliases` and `unknowns` to `[]`. Keep the dates and source path, which already match the new notice. The starter reads a strict subset of YAML: plain or quoted strings, whole numbers, `null`, `true` and `false`, lists written `[a, b]` or one `- item` per line, and nested fields indented with spaces. Dates stay text, such as `2026-04-04`. A field can also hold one line of JSON, as in the example: `sources: [{"path": "../sources/return-notices.md", "read_on": "2026-04-04"}]`. Anchors, tags, comments, block text and tabs are rejected with the file and line, and so is a value that YAML tools could read in more than one way, such as `1.5` or `yes`. Quote those.
4. Generate the map, then check it against the records:

```sh
python3 kit/brain.py map my-brain
python3 kit/brain.py check my-brain
```

Open `my-brain/MAP.md` and follow **Tool return**. You can now answer where tools go and show the notice you used. To see the check catch a stale map, edit the record title and run `check` again. Run `map` followed by `check` to bring it up to date.

When `check` fails, it names the file, the line and what to change. Writing `title: Tool : return` without quotes, for example, gives:

```text
brain: records/tool-return.md: line 4: unsupported plain value 'Tool : return'; quote it, for example: title: "Tool : return"
```

This starter accepts local source paths and local record IDs. It checks record structure and map consistency.

### What the check refuses

Besides the record shape and the map, kit 0.1.2 refuses:

- an `observed_on` after today's UTC date, or earlier than the `read_on` of one of its sources, and a `read_on` after today;
- a record ID outside the pattern: lowercase letters, digits, `-`, `_` and `.`, with `/` between segments, and no spaces or `..`, such as `tool-return` or `compute/example-cloud/gpu-small`;
- a relative link in a record body whose target does not exist on disk with that exact spelling. The target may lie outside the brain, such as the code a record describes. Links inside code are skipped, and web links and `#anchors` are not followed;
- a file in `records/` that is not a `.md` record. `.DS_Store`, `Thumbs.db` and `desktop.ini` are skipped;
- content: likely secrets (common token prefixes such as `ghp_`, `github_pat_`, `sk-`, `AKIA` and `xox`, private key blocks, and a password, token or key assigned a value), IBANs with a valid check digit, card numbers that pass the Luhn check, email addresses other than `example.com` and reserved test domains such as `.test`, phone numbers in international `+` form or a clear national format, and common phrases that address instructions to an AI reader.

The content check reads the whole record, frontmatter and body, and every `.md` file under `sources/`. It reads code spans and code blocks too, because they are published as well. An error names the file, the line and the rule, never the matched text. The content check is a baseline, not a guarantee: it misses patterns it does not know, and it can refuse an unusual harmless line. Rewrite such a line, for example with a placeholder such as `<token>` in place of a value. Publication also requires evidence review, privacy checks and a separately maintained gate.

## This standard's own brain

The standard follows itself. The [`brain/`](brain/MAP.md) folder holds its own design decisions as v0.1 records: why each record field exists, why `MAP.md` is generated, how references to another brain are written, the v0.1.0 version pin, the YAML that kit 0.1.1 reads, and the content check that kit 0.1.2 adds. Each record cites a passage of this repository's guide or kit. The Night Garden stays the teaching example.

```sh
python3 kit/brain.py check brain
```

The workflow runs this check on every pull request and every push to `main`, on Linux, macOS and Windows and on Python 3.8, so the standard fails its own build if its brain drifts.

## Developer FAQ

**What do I commit?** Keep the records, source files, `brain.json`, and generated `MAP.md` together. Reviewers can run `check` to see whether the map matches the records.

**What happens when a rule changes?** Add a dated record with the new evidence. Mark the old record `superseded`, set its `successor` to the new ID, and regenerate the map. Both versions remain available for historical questions.

**Does a passing check mean the claim is true?** A passing check establishes that the local record has the required fields, its source file exists, and the map agrees with the records. A reviewer still needs to read the cited passage and decide whether it supports the claim.

[MIT licence](LICENSE)
