---
id: "kit-0-1-4-content-check"
type: "design-decision"
title: "Kit 0.1.4 checks decoded values and the files it generates"
summary: "Kit 0.1.4 runs the content check on each value of a record and of brain.json once its JSON escapes are decoded, and on the MAP.md, LINKS.json and inbound output it generates."
aliases: ["kit 0.1.4", "content check", "JSON escapes", "LINKS.json", "generated files"]
status: "current"
observed_on: "2026-12-16"
sources: [{"path": "../sources/kit-and-readme.md", "read_on": "2026-12-16"}, {"path": "../sources/guide-v0.1.md", "read_on": "2026-12-16"}]
links: ["kit-0-1-1-yaml", "release-v0-1-4", "cross-brain-links"]
unknowns: ["Which patterns the content check misses in practice; the repository records no measurement beyond its tests."]
---

The kit declares `__version__ = "0.1.4"`. Its comment says that from kit 0.1.4 the content check “also reads each value of a record and of brain.json once its JSON escapes are decoded, and the MAP.md, LINKS.json and inbound output the kit generates”, and that it is “a baseline, not a guarantee”. The README lists “the generated `LINKS.json` and the `inbound` output” among the files it reads, and says the rules for instructions to an AI reader “run on the records and sources, not on the files the kit generates.” The guide says “Kit 0.1.4 also reads each value once its JSON escapes are decoded, and the files it generates.” [Kit version](../sources/kit-and-readme.md#kitbrainpy-version) · [Kit comment](../sources/kit-and-readme.md#kitbrainpy-content-check-comment) · [README coverage](../sources/kit-and-readme.md#readmemd-content-check-coverage) · [Guide tooling](../sources/guide-v0.1.md#tooling)
