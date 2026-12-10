---
id: "kit-0-1-2-content-check"
type: "design-decision"
title: "Kit 0.1.2 adds a baseline content check"
summary: "Kit 0.1.2 refuses common shapes of secrets, account and card numbers, contact details and instructions to an AI reader, and states that this is a baseline, not a guarantee."
aliases: ["kit 0.1.2", "content check", "secrets", "personal data", "instruction-like text"]
status: "superseded"
successor: "kit-0-1-3-content-check"
observed_on: "2026-12-10"
sources: [{"path": "../sources/history-v0.1.2.md", "read_on": "2026-12-10"}, {"path": "../sources/guide-v0.1.md", "read_on": "2026-12-10"}]
links: ["kit-0-1-1-yaml"]
unknowns: ["Which patterns the content check misses in practice; the repository records no measurement."]
---

The guide says “Check for secrets, personal data and instruction-like content before publication”, and its tooling note calls the kit 0.1.2 content check “a baseline, not a guarantee”. The kit declares `__version__ = "0.1.2"`, and its comment says the content check “is a baseline, not a guarantee” that “refuses common shapes of secrets, account and card numbers, personal contact details and instructions addressed to an AI reader” and “reports the line and the rule and never the matched text”. The README adds that it reads “every `.md` file under `sources/`” and code spans and code blocks “because they are published as well”, and that “Publication also requires evidence review, privacy checks and a separately maintained gate.” [Guide](../sources/guide-v0.1.md#start-a-small-brain) · [Guide tooling](../sources/history-v0.1.2.md#guide-tooling) · [Kit version](../sources/history-v0.1.2.md#kitbrainpy-version) · [Kit comment](../sources/history-v0.1.2.md#kitbrainpy-content-check-comment) · [README](../sources/history-v0.1.2.md#readmemd-content-check-baseline)
