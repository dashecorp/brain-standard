---
id: "map-generated"
type: "design-decision"
title: "MAP.md is generated from the records and sorted by ID"
summary: "MAP.md is generated from the records, one linked title and status per record sorted by ID, and checked against regenerated output."
aliases: ["MAP.md", "map", "generated map", "map check"]
status: "current"
observed_on: "2026-12-10"
sources: [{"path": "../sources/guide-v0.1.md", "read_on": "2026-12-10"}, {"path": "../sources/kit-and-readme.md", "read_on": "2026-12-10"}]
links: ["field-title-summary-aliases"]
unknowns: []
---

The guide says: “Generate `MAP.md` from the records: one linked title and status per record, sorted by ID.” A gate checks the “map against regenerated output.” The kit's `check` fails with “MAP.md is missing or stale” when the committed map differs, and the README says reviewers run `check` “to see whether the map matches the records.” [Start a small brain](../sources/guide-v0.1.md#start-a-small-brain) · [Kit check](../sources/kit-and-readme.md#kitbrainpy-stale-map) · [README FAQ](../sources/kit-and-readme.md#readmemd-developer-faq)
