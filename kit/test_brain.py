# SPDX-License-Identifier: MIT
import contextlib
import io
import os
from pathlib import Path
import shutil
from stat import S_IMODE
import tempfile
import unittest
from unittest.mock import patch

import brain


EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "night-garden"


class BrainCase(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.workspace = Path(temporary.name)
        self.root = self.workspace / "brain"
        shutil.copytree(EXAMPLE, self.root)
        self.east = self.root / "records" / "can-return-east.md"
        self.north = self.root / "records" / "can-return-north.md"
        self.map = self.root / "MAP.md"

    def invoke(self, command, status=0, message=None):
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            result = brain.main([command, str(self.root)])
        self.assertEqual(result, status, stderr.getvalue())
        if message is not None:
            self.assertIn(message, stderr.getvalue())

    def make_symlink(self, link, target):
        try:
            link.symlink_to(target, target_is_directory=target.is_dir())
        except OSError as error:
            if os.name == "nt" and getattr(error, "winerror", None) == 1314:
                self.skipTest("creating symlinks requires a Windows privilege")
            raise


class BrainTest(BrainCase):
    def test_example_map_is_deterministic(self):
        expected = self.map.read_text(encoding="utf-8").encode("utf-8")
        self.invoke("check")
        self.map.unlink()
        self.invoke("map")
        self.assertEqual(self.map.read_bytes(), expected)

    def test_utf8_bom_from_editor(self):
        for path in (self.root / "brain.json", self.north, self.map):
            path.write_bytes(b"\xef\xbb\xbf" + path.read_bytes())
        self.invoke("check")
        self.invoke("map")
        self.assertFalse(self.map.read_bytes().startswith(b"\xef\xbb\xbf"))

    def test_source_spelling_is_portable(self):
        record = self.east.read_text(encoding="utf-8")
        self.east.write_text(record.replace("return-notices.md", "Return-Notices.md"), encoding="utf-8")
        self.invoke("check", 1, "source is not a file")

    def test_uppercase_markdown_extension(self):
        self.north.rename(self.north.with_suffix(".MD"))
        self.invoke("map")
        self.invoke("check")
        self.assertIn("can-return-north.MD", self.map.read_text(encoding="utf-8"))

    def test_map_drift_is_detected_without_writing(self):
        self.map.write_text("old map\n", encoding="utf-8")
        self.invoke("check", 1, "missing or stale")
        self.assertEqual(self.map.read_text(encoding="utf-8"), "old map\n")

    @unittest.skipUnless(os.name == "posix", "requires POSIX file modes")
    def test_map_regeneration_preserves_file_mode(self):
        self.map.chmod(0o640)
        self.invoke("map")
        self.assertEqual(S_IMODE(self.map.stat().st_mode), 0o640)

    def test_crlf_records_and_map_are_accepted(self):
        for path in (self.east, self.north, self.map):
            path.write_bytes(path.read_text(encoding="utf-8").replace("\n", "\r\n").encode("utf-8"))
        self.invoke("check")

    def test_invalid_records_are_rejected(self):
        cases = (
            ('id: "can-return-east"', 'id: "can-return-north"', "duplicate record id"),
            ('title: "Watering can return at the east bench"', 'title: 12', "title must be"),
            ('type: "visitor-rule"', 'type: "other"', "undeclared record type"),
            ('observed_on: "2026-03-02"', 'observed_on: "2026-02-29"', "observed_on must be"),
            ('"read_on": "2026-03-02"', '"read_on": "20260302"', "read_on must be"),
            ('links: []', 'links: ["other:record"]', "unknown local record"),
            ('successor: "can-return-north"', 'successor: "missing"', "unknown local record"),
            ('successor: "can-return-north"', 'successor: "can-return-east"', "successor cycle"),
            ('../sources/return-notices.md', 'https://example.test/notice', "relative and local"),
            ('../sources/return-notices.md', '../sources/missing.md', "source is not a file"),
            ('links: []', 'links: []\nlinks: []', "duplicate field"),
        )
        original = self.east.read_text(encoding="utf-8")
        for old, new, message in cases:
            with self.subTest(message=message, new=new):
                self.east.write_text(original.replace(old, new), encoding="utf-8")
                self.invoke("check", 1, message)

    def test_record_must_have_a_body(self):
        frontmatter, _ = self.east.read_text(encoding="utf-8").split("\n---\n", 1)
        self.east.write_text(frontmatter + "\n---\n\n", encoding="utf-8")
        self.invoke("check", 1, "record body must be non-empty")

    def test_source_path_cannot_escape_through_symlink(self):
        source = self.root / "sources" / "return-notices.md"
        outside = self.workspace / "outside.md"
        source.rename(outside)
        self.make_symlink(source, outside)
        self.invoke("check", 1, "path escapes the brain root")

    def test_nested_record_directory_cannot_be_a_symlink(self):
        target = self.root / "archive"
        target.mkdir()
        self.make_symlink(self.root / "records" / "nested", target)
        self.invoke("check", 1, "record directories cannot be symlinks")

    def test_record_walk_propagates_read_errors(self):
        def inaccessible_directory(_path, *, onerror):
            onerror(PermissionError(13, "Permission denied", "records/nested"))

        with patch.object(brain.os, "walk", side_effect=inaccessible_directory):
            self.invoke("check", 1, "Permission denied")

    def test_map_path_cannot_escape_through_symlink(self):
        outside = self.workspace / "outside.md"
        self.map.rename(outside)
        expected = outside.read_bytes()
        self.make_symlink(self.map, outside)
        self.invoke("map", 1, "path escapes the brain root")
        self.invoke("check", 1, "path escapes the brain root")
        self.assertTrue(self.map.is_symlink())
        self.assertEqual(outside.read_bytes(), expected)


YAML_NORTH = """---
id: can-return-north
type: visitor-rule
title: Watering can return at the north shed
summary: 'On weekdays, visitors return watering cans to the north shed.'
aliases:
  - watering cans
  - "return point"
status: current
observed_on: 2026-04-04
sources:
  - path: ../sources/return-notices.md
    read_on: 2026-04-04
links: []
unknowns: [Where do visitors return cans on weekends?]
---

The April 1 notice covers weekdays. [Read the notice](../sources/return-notices.md).
"""

# The shape of a record in a larger engineering brain, with synthetic values.
ENGINEERING_SHAPE = """\
id: compute/example-cloud/gpu-small
type: compute
title: "Example Cloud small GPU, community tier"
summary: "Example Cloud small GPU on the community tier: 1.00 USD per hour (24 GB VRAM)."
aliases: [small gpu, example cloud small gpu, "\\"example:gpu-small\\""]
status: current
observed_on: 2026-01-15
sources:
  - id: source/example-pricing
    retrieved: 2026-01-15T10:00:00Z
    snapshot_sha256: "0000000000000000000000000000000000000000000000000000000000000000"
links: [provider/example-cloud]
unknowns: [region]
schema: 1
context_window: 128000
region: null
source_read: false
pricing:
  - surface: api
    condition: null
    input: "1.00"
review:
  state: agent-reviewed
  by: review-agent
  date: "2026-01-15"
provenance:
  - change: "2026-01-15"
    written:
      by: writing-agent
      tokens:
        input: unknown
    reviewed:
      by: review-agent
      verdict: approved
"""


class FrontmatterTest(unittest.TestCase):
    def parse(self, text):
        return brain.parse_fields(enumerate(text.split("\n"), start=2))

    def assertRejected(self, text, message, line=None):
        with self.assertRaises(ValueError) as caught:
            self.parse(text)
        self.assertIn(message, str(caught.exception))
        if line is not None:
            self.assertTrue(str(caught.exception).startswith(f"line {line}: "), str(caught.exception))

    def test_scalars(self):
        self.assertEqual(
            self.parse(
                "plain: a100 pcie\n"
                "url: https://example.test/a:b\n"
                'double: "tab\\tquote\\" \\u00e9"\n'
                "single: 'it''s # not a comment'\n"
                "count: 42\n"
                "negative: -7\n"
                "nothing: null\n"
                "tilde: ~\n"
                "empty:\n"
                "yes_flag: true\n"
                "no_flag: false\n"
                "day: 2026-04-04\n"
                "moment: 2026-11-11T19:14:32Z\n"
                'price: "1.19"'
            ),
            {
                "plain": "a100 pcie",
                "url": "https://example.test/a:b",
                "double": 'tab\tquote" \u00e9',
                "single": "it's # not a comment",
                "count": 42,
                "negative": -7,
                "nothing": None,
                "tilde": None,
                "empty": None,
                "yes_flag": True,
                "no_flag": False,
                "day": "2026-04-04",
                "moment": "2026-11-11T19:14:32Z",
                "price": "1.19",
            },
        )

    def test_flow_lists(self):
        self.assertEqual(
            self.parse('a: []\nb: [x, y z, "q, r", \'s\', 3, null]\nc: [ spaced ]'),
            {"a": [], "b": ["x", "y z", "q, r", "s", 3, None], "c": ["spaced"]},
        )

    def test_block_lists_and_nested_mappings(self):
        self.assertEqual(
            self.parse(
                "items:\n  - one\n  - 'two'\n"
                "aligned:\n- three\n"
                "nested:\n  - - inner\n    - list\n"
                "map:\n  key: value\n  deeper:\n    leaf: 1\n"
                "records:\n  - id: a\n    tags: [x]\n  -\n    id: b\n"
                "last: done"
            ),
            {
                "items": ["one", "two"],
                "aligned": ["three"],
                "nested": [["inner", "list"]],
                "map": {"key": "value", "deeper": {"leaf": 1}},
                "records": [{"id": "a", "tags": ["x"]}, {"id": "b"}],
                "last": "done",
            },
        )

    def test_one_line_json_values(self):
        self.assertEqual(
            self.parse('sources: [{"path": "a.md", "read_on": "2026-04-04"}]\nobject: {"k": [1, true]}\ntext: "x"'),
            {"sources": [{"path": "a.md", "read_on": "2026-04-04"}], "object": {"k": [1, True]}, "text": "x"},
        )

    def test_engineering_record_shape(self):
        fields = self.parse(ENGINEERING_SHAPE)
        self.assertEqual(fields["aliases"], ["small gpu", "example cloud small gpu", '"example:gpu-small"'])
        self.assertEqual(fields["observed_on"], "2026-01-15")
        self.assertEqual(fields["sources"][0]["retrieved"], "2026-01-15T10:00:00Z")
        self.assertEqual(fields["pricing"], [{"surface": "api", "condition": None, "input": "1.00"}])
        self.assertEqual(fields["review"]["date"], "2026-01-15")
        self.assertEqual(fields["provenance"][0]["written"]["tokens"], {"input": "unknown"})
        self.assertEqual(fields["provenance"][0]["reviewed"]["verdict"], "approved")
        self.assertEqual((fields["schema"], fields["context_window"], fields["source_read"]), (1, 128000, False))

    def test_rejected_forms(self):
        cases = (
            ("a: &anchor x", "anchors, aliases and tags", 2),
            ("a: *anchor", "anchors, aliases and tags", 2),
            ("a: !!str x", "anchors, aliases and tags", 2),
            ("a: |\n  text", "block scalars", 2),
            ("a: >-\n  text", "block scalars", 2),
            ("a: 1\n...\nb: 2", "expected 'field: value'", 3),
            ("%YAML 1.2", "expected 'field: value'", 2),
            ("a:\n\t- x", "tabs are not allowed", 3),
            ("a: 1\na: 2", "duplicate field 'a'", 3),
            ("m:\n  k: 1\n  k: 2", "duplicate field 'k'", 4),
            ("a: x # note", "comments are not supported", 2),
            ("# note\na: x", "comments are not supported", 2),
            ("a: 1.5", "ambiguous plain value", 2),
            ("a: 007", "ambiguous plain value", 2),
            ("a: yes", "ambiguous plain value", 2),
            ("a: True", "ambiguous plain value", 2),
            ("a: .inf", "ambiguous plain value", 2),
            ("a: 12:30", "ambiguous plain value", 2),
            ("a: b: c", "quote it", 2),
            ("a: [x, [y]]", "invalid JSON value", 2),
            ("a: {k: v}", "invalid JSON value", 2),
            ('a: [{"k": 1, "k": 2}]', "duplicate field 'k'", 2),
            ("a: [x, y", "unterminated flow list", 2),
            ("a: [x,, y]", "expected a value", 2),
            ("a: [x] tail", "unexpected text after a flow list", 2),
            ('a: "x" tail', "unexpected text after a quoted string", 2),
            ("a: 'x", "unterminated single-quoted string", 2),
            ('a: "\\q"', "invalid double-quoted string", 2),
            ("a: x\n  b: y", "unexpected indentation", 3),
            ("a:\n    b: 1\n  c: 2", "unexpected indentation", 4),
            ("  a: x", "unexpected indentation", 2),
            ("- a", "must be a mapping", 2),
            ("a:b", "expected 'field: value'", 2),
            ('"a": 1', "expected 'field: value'", 2),
        )
        for text, message, line in cases:
            with self.subTest(text=text):
                self.assertRejected(text, message, line)


class YamlRecordTest(BrainCase):
    def test_yaml_record_passes_the_same_checks(self):
        self.north.write_text(YAML_NORTH, encoding="utf-8")
        self.invoke("check")

    def test_yaml_record_keeps_check_semantics(self):
        cases = (
            ("read_on: 2026-04-04", "read_on: 20260404", "read_on must be"),
            ("observed_on: 2026-04-04", "observed_on: 2026-02-30", "observed_on must be"),
            ("title: Watering can return at the north shed", "title: 12", "title must be"),
            ("links: []", "links: [missing]", "unknown local record"),
            ("sources:\n  - path", "sources:\n  - read_on: 2026-04-04\n    path", "duplicate field 'read_on'"),
        )
        for old, new, message in cases:
            with self.subTest(message=message):
                self.north.write_text(YAML_NORTH.replace(old, new), encoding="utf-8")
                self.invoke("check", 1, message)

    def test_error_names_file_and_line(self):
        self.north.write_text(YAML_NORTH.replace("status: current", "status: &s current"), encoding="utf-8")
        self.invoke("check", 1, "line 9: anchors, aliases and tags are not supported")


if __name__ == "__main__":
    unittest.main()
