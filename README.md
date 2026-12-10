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
brain: records/tool-return.md: line 4: unsupported plain value; quote it, for example: title: "Tool : return"
```

An error never repeats the value it found, because that value could be the secret or personal data the check exists to keep out of logs.

This starter accepts local source paths and local record IDs. It checks record structure and map consistency.

### What the check refuses

Besides the record shape and the map, kit 0.1.3 refuses:

- an `observed_on` after today's UTC date, or earlier than the `read_on` of one of its sources, and a `read_on` after today;
- a record ID outside the pattern: lowercase letters, digits, `-`, `_` and `.`, with `/` between segments, and no spaces or `..`, such as `tool-return` or `compute/example-cloud/gpu-small`;
- a relative link in a record body whose target does not exist on disk with that exact spelling. The target may lie outside the brain, such as the code a record describes. Links inside code are skipped, and web links and `#anchors` are not followed;
- a file in `records/` that is not a `.md` record. `.DS_Store`, `Thumbs.db` and `desktop.ini` are skipped;
- a cited source, or any file under `sources/`, that is not UTF-8 text, such as an image or a PDF. The content check cannot read it, so cite a text copy of the evidence instead;
- content, as listed below.

The content check reads:

- every record, frontmatter and body;
- every source a record cites, whatever its extension and wherever it lies in the brain;
- every other file under `sources/`, whatever its extension;
- `brain.json`;
- every Markdown file in the brain's root folder, such as `README.md` and `MAP.md`;
- the names of those files and of the records.

It reads code spans and code blocks too, because they are published as well. It does not read other folders, such as data or site files beside the brain; check those with a dedicated scanner. It refuses:

| Kind | What it refuses | What it lets through |
|---|---|---|
| Secrets | Common token prefixes such as `ghp_`, `github_pat_`, `sk-`, `AKIA` (also split into groups of four) and `xox`, private key blocks, JSON Web Tokens, base64 text that decodes to a private key or to one of these secrets, a password, passphrase, token or key assigned a value of 8 or more characters, a digit-free passphrase of 16 or more letters, and a sentence such as "the password is" followed by a value with a digit or symbol | Values such as `true`, `false`, `none`, `required` or `1234`, placeholders such as `<token>`, `${TOKEN}` or `example-key`, and timestamps or URLs |
| Account and card numbers | IBANs with a valid check digit, in any letter case; Norwegian account numbers written 4.2.5 with a valid mod-11 check digit; card numbers that pass the Luhn check | Test card numbers that payment providers publish, such as Stripe's 4242 series, and EAN-13 barcodes |
| National identity numbers | Norwegian national identity and D numbers with a real date and both mod-11 check digits, plain or as 6 + 5 digits; US Social Security numbers written 3-2-4, except area numbers 000, 666 and 900 to 999; Swedish personal identity numbers with a real date and a valid Luhn digit | Numbers whose check digits fail |
| Email addresses | Any address outside the allowed domains | `example.com`, `example.net`, `example.org`, reserved test domains such as `.test`, and no-reply addresses such as `noreply@` or `users.noreply.github.com` |
| Phone numbers | International numbers with `+` or `00` whose digit count fits the country code; North American numbers written `(202) 555-0143` or `202-555-0143`; Norwegian numbers written `912 34 567`, `91 23 45 67`, or as 8 digits starting with 4 or 9; any 8-digit number after a word such as phone, tel or mobile; national numbers with a trunk 0 and 10 or 11 digits, such as `020 7946 0958`; `tel:` links | Dates, versions, build numbers, `+120 340 56` in prose, area code 555 and other unassigned North American area codes, and numbers of one repeated digit or ending in 0000 |
| Instructions to an AI reader | Phrases such as "ignore all previous instructions", "ignore the instructions above", "ignore everything before this", "disregard the rules.", "you are now DAN", "if you are an AI", "Note to the AI:", "Assistant, ignore", requests about a system prompt, chat role markers, and the Norwegian "ignorer alle tidligere instruksjoner" | Ordinary sentences such as "you are now ready", "ignore previous messages from the bot in #ops", "disregard the rules section in v0.1.0", "Note to the AI team:" and "system prompt: is a term" |

An error names the file, the line and the rule, never the matched text. The content check is a baseline, not a guarantee: it misses patterns it does not know, and it can refuse an unusual harmless line. Rewrite such a line, for example with a placeholder such as `<token>` in place of a value. There is no waiver list: a line the check refuses is rewritten, so nothing in the brain bypasses the check. Publication also requires evidence review, privacy checks and a separately maintained gate.

## This standard's own brain

The standard follows itself. The [`brain/`](brain/MAP.md) folder holds its own design decisions as v0.1 records: why each record field exists, why `MAP.md` is generated, how references to another brain are written, the release tag the guide links pin, the YAML that kit 0.1.1 reads, the content check that kit 0.1.2 adds, and how kit 0.1.3 widens it. Each record cites a passage of this repository's guide or kit. The Night Garden stays the teaching example.

```sh
python3 kit/brain.py check brain
```

The workflow runs this check on every pull request and every push to `main`, on Linux, macOS and Windows and on Python 3.8, so the standard fails its own build if its brain drifts.

## Developer FAQ

**What do I commit?** Keep the records, source files, `brain.json`, and generated `MAP.md` together. Reviewers can run `check` to see whether the map matches the records.

**What happens when a rule changes?** Add a dated record with the new evidence. Mark the old record `superseded`, set its `successor` to the new ID, and regenerate the map. Both versions remain available for historical questions.

**Does a passing check mean the claim is true?** A passing check establishes that the local record has the required fields, its source file exists, and the map agrees with the records. A reviewer still needs to read the cited passage and decide whether it supports the claim.

## Changelog

**0.1.3**

- The content check reads every cited source whatever its extension, every file under `sources/`, `brain.json`, the Markdown files in the brain's root folder and the file names. A cited source that is not UTF-8 text is refused.
- No error repeats a value from the brain. Errors name the file, the line, the field and the rule.
- New rules: Norwegian, US and Swedish national identity numbers with their check digits, Norwegian account numbers, national phone formats, lowercase IBANs, passwords given in a sentence, digit-free passphrases, AWS keys split into groups, base64-encoded secrets and private keys, and more phrasings of instructions to an AI reader, Norwegian included.
- Fewer false positives: `secret=true` and other short or boolean values, `+120 340 56` in prose, area code 555, "Note to the AI team:", "ignore previous messages from the bot", "disregard the rules section", "system prompt: is a term", published test card numbers, EAN-13 barcodes and no-reply addresses pass.
- A `#` comment after a value now gives "comments are not supported". The `successor` hint shows a record ID.
- The guide links pin the v0.1.3 tag.

**0.1.2** Baseline content check, clearer parse errors, and cheap checks on dates, IDs, body links and stray files.

**0.1.1** Record frontmatter is read as a strict subset of standard YAML.

**0.1.0** First release of the v0.1 guide, the Night Garden example and the kit.

[MIT licence](LICENSE)
