"""X3: open work is kept in the repo, where any session finds it: the README's Known issues and docs/PARKED.md."""
import os
import re
import unittest

import helpers  # noqa: F401 (puts the app folder on the import path)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as f:
        return f.read()


class OpenWorkLists(unittest.TestCase):
    def test_known_issues_and_parked_ideas_are_in_the_repo(self):
        readme, parked = read("README.md"), read("docs", "PARKED.md")
        known = re.search(r"\n## Known issues\n(.*?)\n## ", readme, re.S)
        self.assertTrue(known, "the README has a Known issues section")
        self.assertIn("(docs/PARKED.md)", known.group(1), "and it points to the parked list")
        self.assertGreaterEqual(known.group(1).count("\n- "), 1)
        for head in ("## Waiting on downloads", "## Parked by the owner", "## Not doing"):
            self.assertIn(head, parked)
        ids = re.findall(r"\b(I-[A-Z]{2}\d+|X\d+)\b", parked)
        self.assertEqual(len(ids), len(set(ids)), "each idea is listed once")
        self.assertIn("docs/PARKED.md", read("CLAUDE.md"), "sessions are told where open work lives")


if __name__ == "__main__":
    unittest.main()
