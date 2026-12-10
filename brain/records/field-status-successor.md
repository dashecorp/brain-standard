---
id: "field-status-successor"
type: "design-decision"
title: "Record status and successor fields"
summary: "A replaced record stays in the brain as superseded and names its replacement in successor."
aliases: ["status", "successor", "superseded"]
status: "current"
observed_on: "2026-12-10"
sources: [{"path": "../sources/guide-v0.1.md", "read_on": "2026-12-10"}]
links: []
unknowns: []
---

The guide says: “When evidence replaces it, keep the old record, set its status to `superseded`, and name the replacement ID in `successor`.” For a historical question the reader cites the record that covers the period; for a current question the reader follows each `successor` to a current record. “A review should catch a missing or circular successor.” [Guide field table](../sources/guide-v0.1.md#record-fields) · [Read a brain](../sources/guide-v0.1.md#read-a-brain)
