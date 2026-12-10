---
id: "field-sources"
type: "design-decision"
title: "Record sources field"
summary: "sources lists the evidence for the claim, each entry with a path and the read_on date it was read."
aliases: ["sources", "read_on", "evidence"]
status: "current"
observed_on: "2026-12-10"
sources: [{"path": "../sources/guide-v0.1.md", "read_on": "2026-12-10"}]
links: ["field-observed-on"]
unknowns: []
---

The guide calls `sources` the “evidence supporting the claim. In the example each entry gives a path relative to the record and a `read_on` date.” The body identifies the supporting passage. A review should catch “an unreachable source, or a claim that goes beyond the cited passage.” [Guide field table](../sources/guide-v0.1.md#record-fields)
