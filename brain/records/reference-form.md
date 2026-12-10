---
id: "reference-form"
type: "design-decision"
title: "References to another brain use brain:id and references.json"
summary: "A record in another brain is cited as <brain>:<id>, and the referenced brain is declared in references.json."
aliases: ["<brain>:<id>", "references.json", "cross-brain reference"]
status: "current"
observed_on: "2026-12-10"
sources: [{"path": "../sources/guide-v0.1.md", "read_on": "2026-12-10"}, {"path": "../sources/kit-and-readme.md", "read_on": "2026-12-10"}]
links: ["field-id-type"]
unknowns: ["v0.1 does not define the fields of references.json.", "The v0.1 kit does not read references.json; its starter accepts local record IDs."]
---

The guide says: “Use `<brain>:<id>` for a record in another brain. Declare the referenced brain in `references.json` and follow references only down the declared hierarchy and within the reader’s access.” The reader opens the target record and matches its frontmatter `id` before citing it. The README says the starter “accepts local source paths and local record IDs.” [Refer to another brain](../sources/guide-v0.1.md#refer-to-another-brain) · [Starter scope](../sources/kit-and-readme.md#readmemd-starter-scope)
