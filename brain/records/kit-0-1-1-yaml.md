---
id: "kit-0-1-1-yaml"
type: "design-decision"
title: "Kit 0.1.1 reads a strict subset of standard YAML"
summary: "Kit 0.1.1 reads record frontmatter as a strict YAML subset and rejects values that YAML tools could read differently."
aliases: ["kit 0.1.1", "YAML", "frontmatter"]
status: "current"
observed_on: "2026-12-10"
sources: [{"path": "../sources/kit-and-readme.md", "read_on": "2026-12-10"}]
links: ["release-v0-1-0", "kit-0-1-2-content-check"]
unknowns: []
---

The README lists among this brain’s records “the YAML that kit 0.1.1 reads”. The kit’s comment says frontmatter “is read as a small, strict YAML subset” and everything else is rejected, “including plain values that YAML readers disagree on, so an accepted record reads the same in other YAML tools. Dates and timestamps stay strings.” [README](../sources/kit-and-readme.md#readmemd-this-standards-own-brain) · [Kit comment](../sources/kit-and-readme.md#kitbrainpy-frontmatter-comment)
