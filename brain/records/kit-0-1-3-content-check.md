---
id: "kit-0-1-3-content-check"
type: "design-decision"
title: "Kit 0.1.3 widens the content check and keeps values out of errors"
summary: "Kit 0.1.3 runs the content check on every cited source, every file under sources/, brain.json and the Markdown files in the brain root, adds national identity numbers, and keeps values out of every error."
aliases: ["kit 0.1.3", "content check", "national identity numbers", "redaction", "error messages"]
status: "superseded"
successor: "kit-0-1-4-content-check"
observed_on: "2026-12-10"
sources: [{"path": "../sources/history-v0.1.3.md", "read_on": "2026-12-10"}]
links: ["kit-0-1-1-yaml", "release-v0-1-3"]
unknowns: ["Which patterns the content check misses in practice; the repository records no measurement beyond its tests."]
---

The kit declares `__version__ = "0.1.3"`. Its comment says the content check “reads every record, frontmatter and body, every cited source and every file under sources/ whatever the extension, brain.json, and the Markdown files in the brain's root folder”, and that it refuses “national identity numbers” besides secrets, account and card numbers, contact details and instructions to an AI reader. A second comment says “Errors never repeat a value from the brain: they name the file, the line, the field and the rule.” The README lists the same files, adds “the names of those files and of the records”, says the check “does not read other folders, such as data or site files beside the brain”, and that “There is no waiver list”. The guide says “Kit 0.1.3 adds national identity numbers” and calls the check “a baseline, not a guarantee”. [Kit version](../sources/history-v0.1.3.md#kitbrainpy-version) · [Kit comment](../sources/history-v0.1.3.md#kitbrainpy-content-check-comment) · [Error comment](../sources/history-v0.1.3.md#kitbrainpy-error-comment) · [README coverage](../sources/history-v0.1.3.md#readmemd-content-check-coverage) · [README baseline](../sources/history-v0.1.3.md#readmemd-content-check-baseline) · [Guide tooling](../sources/history-v0.1.3.md#guide-tooling)
