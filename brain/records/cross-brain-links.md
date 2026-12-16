---
id: "cross-brain-links"
type: "design-decision"
title: "Links to another brain are declared with a wall"
summary: "From kit 0.1.4 a record links to another brain's record in links as <brain>:<id>, and brain.json declares that brain with its wall under brains; a brain links within its own wall or down to a shared brain."
aliases: ["<brain>:<id>", "wall", "brains", "direction rule", "cross-brain link"]
status: "current"
observed_on: "2026-12-16"
sources: [{"path": "../sources/guide-v0.1.md", "read_on": "2026-12-16"}, {"path": "../sources/kit-and-readme.md", "read_on": "2026-12-16"}]
links: ["field-id-type", "field-links-unknowns-v0-1-4", "kit-0-1-4-content-check"]
unknowns: ["The guide does not say how a reader obtains access to a brain on another wall; the direction rule only refuses such links."]
---

The guide says: “A record links to a record of another brain in its `links` list, written `<brain>:<id>`”, and “There is no second field for it.” `brain.json` gives the brain’s `wall` and lists each other brain under `brains`. “The direction rule: a brain links within its own wall or down to a `shared` brain.” The README says kit 0.1.4 “adds links to another brain's records, written `<brain>:<id>`”. This brain’s own wall is `shared`, so it may link only to other shared brains. [Refer to another brain](../sources/guide-v0.1.md#refer-to-another-brain) · [Starter scope](../sources/kit-and-readme.md#readmemd-starter-scope) · [Own brain](../sources/kit-and-readme.md#readmemd-this-standards-own-brain)
