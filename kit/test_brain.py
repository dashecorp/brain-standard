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


class BrainTest(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main()
