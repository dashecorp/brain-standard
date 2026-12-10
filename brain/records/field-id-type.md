---
id: "field-id-type"
type: "design-decision"
title: "Record id and type fields"
summary: "Each record carries a stable ID unique in its brain and a type the brain declares in brain.json."
aliases: ["id", "type", "record identity"]
status: "current"
observed_on: "2026-12-10"
sources: [{"path": "../sources/guide-v0.1.md", "read_on": "2026-12-10"}, {"path": "../sources/kit-and-readme.md", "read_on": "2026-12-10"}]
links: ["reference-form"]
unknowns: []
---

The guide asks for “a stable ID unique in this brain and a type listed in its `brain.json`.” A reader cites the ID with the answer, so the ID has to stay put. The kit rejects an ID containing `:`, the character that marks a reference to another brain. [Guide field table](../sources/guide-v0.1.md#record-fields) · [Kit check](../sources/kit-and-readme.md#kitbrainpy-local-record-ids)
