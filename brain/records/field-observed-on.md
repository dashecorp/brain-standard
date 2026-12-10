---
id: "field-observed-on"
type: "design-decision"
title: "Record observed_on field"
summary: "observed_on holds the YYYY-MM-DD date the claim was checked, which is not always the day a change took effect."
aliases: ["observed_on", "observation date", "checked date"]
status: "current"
observed_on: "2026-12-10"
sources: [{"path": "../sources/guide-v0.1.md", "read_on": "2026-12-10"}]
links: ["field-sources"]
unknowns: []
---

The guide defines `observed_on` as “the date the claim was checked, in YYYY-MM-DD format” and tells readers to “distinguish the day a fact was checked from the day a change took effect.” Its opening says the observation date tells you “how much confidence to place in it.” [Guide field table](../sources/guide-v0.1.md#record-fields) · [Opening](../sources/guide-v0.1.md#opening)
