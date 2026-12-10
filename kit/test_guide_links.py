# SPDX-License-Identifier: MIT
"""Check the v0.1 guide from both addresses where readers encounter it."""

from pathlib import Path
import re
import unittest
from urllib.parse import urljoin

ROOT = Path(__file__).resolve().parents[1]
REPO = "https://github.com/dashecorp/brain-standard"
REVISION = "v0.1.3"
GUIDE = "spec/v0.1/standard.md"
EXAMPLE = "examples/night-garden"


class GuideLinksTest(unittest.TestCase):
    def test_examples_and_quick_start_resolve_from_both_locations(self):
        guide = (ROOT / GUIDE).read_text(encoding="utf-8")
        links = dict(re.findall(r"\[([^\]]+)\]\(([^)]+)\)", guide))
        targets = {
            "Night Garden map": ("blob", f"{EXAMPLE}/MAP.md"),
            "Current record": ("blob", f"{EXAMPLE}/records/can-return-north.md"),
            "Source notice": ("blob", f"{EXAMPLE}/sources/return-notices.md"),
            "example folder": ("tree", EXAMPLE),
            "five-minute starter": ("blob", "README.md#start-a-brain-in-five-minutes"),
        }
        for label, (kind, path) in targets.items():
            expected = f"{REPO}/{kind}/{REVISION}/{path}"
            for base in (f"{REPO}/blob/main/{GUIDE}", "https://www.dashecorp.com/brain/standard.md"):
                with self.subTest(label=label, base=base):
                    self.assertEqual(urljoin(base, links[label]), expected)
            local = ROOT / path.split("#")[0]
            self.assertTrue(local.is_dir() if kind == "tree" else local.is_file(), path)
        self.assertIn("## Start a brain in five minutes\n", (ROOT / "README.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
