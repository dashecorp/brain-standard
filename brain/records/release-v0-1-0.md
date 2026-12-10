---
id: "release-v0-1-0"
type: "design-decision"
title: "The v0.1 guide links pin the v0.1.0 tag"
summary: "The v0.1 guide links its worked example to the v0.1.0 tag of the dashecorp/brain-standard repository."
aliases: ["v0.1.0", "release", "version pin"]
status: "current"
observed_on: "2026-12-10"
sources: [{"path": "../sources/guide-v0.1.md", "read_on": "2026-12-10"}, {"path": "../sources/kit-and-readme.md", "read_on": "2026-12-10"}]
links: ["kit-0-1-1-yaml"]
unknowns: ["This repository does not record when the v0.1.0 tag was published."]
---

The guide links the worked example as “[Night Garden map](https://github.com/dashecorp/brain-standard/blob/v0.1.0/examples/night-garden/MAP.md)”, and `kit/test_guide_links.py` checks those links against `REVISION = "v0.1.0"`. [Guide links](../sources/guide-v0.1.md#worked-answer-links) · [Link test](../sources/kit-and-readme.md#kittest_guide_linkspy-release-tag)
