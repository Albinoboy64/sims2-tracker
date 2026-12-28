"""X3: open work is kept in the repo, where any session finds it: the README's Known issues and docs/PARKED.md."""
import os
import re
import unittest
from unittest import mock

import helpers  # noqa: F401 (puts the app folder on the import path)
import pagefiles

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


class StrayCharacters(unittest.TestCase):
    def test_no_md_file_holds_one(self):
        """1013: a push of only .md files runs this file and test_words instead of the build, whose check of the sources it missed."""
        import sys
        self.enterContext(mock.patch.object(sys, "path", [os.path.join(ROOT, "tools"), *sys.path]))
        import build_portable
        for raw, bad in ((b"a\r\nb\n", 0), (b"tools\release.py", 1), (b"tools\test", 1), (b"\x00\r", 2)):
            self.assertEqual(len(build_portable.odd_characters(raw)), bad, raw)
        seen = 0
        for top, dirs, files in os.walk(ROOT):
            dirs[:] = [d for d in dirs if d not in ("dist", ".git", "__pycache__")]
            for name in (n for n in files if n.endswith(".md")):
                with open(os.path.join(top, name), "rb") as f:
                    self.assertEqual(build_portable.odd_characters(f.read()), [], os.path.join(top, name))
                seen += 1
        self.assertGreater(seen, 4)


class Credits(unittest.TestCase):
    def test_every_vendored_library_and_fetched_model_is_credited(self):
        """Phase 7 item 8: one third-party list in the app (Help, Whose work does the tracker use?), kept up to date."""
        html = pagefiles.page_text(ROOT)   # (8.31: index.html with its parts in page/)
        credits = re.search(r"\nconst CREDITS = \[(.*?)\n\];", html, re.S)
        self.assertTrue(credits, "index.html has its CREDITS list")
        for name in ("Python", "Fluent System Icons", "MediaPipe", "ONNX Runtime Web", "SFace", "OSNet", "mp4box.js", "Speex",
                     "SigLIP 2", "TripoSR", "TS2 Extender", "OpenStreetMap", "FairFace"):
            self.assertIn(name, credits.group(1))
        vendor = os.path.join(ROOT, "studio", "vendor")
        for folder, _, files in os.walk(vendor):   # each vendored library ships its licence beside it
            if any(not f.startswith("LICENSE") for f in files):
                self.assertTrue(any(f.startswith("LICENSE") for f in files), f"no licence file in {folder}")
        import sys
        sys.path.insert(0, os.path.join(ROOT, "studio"))
        import studio_server
        self.assertIn("1.31.1", credits.group(1).split("ONNX Runtime Web", 1)[1][:10], "the ONNX Runtime version credited")
        self.assertIn("vision_bundle.mjs", studio_server.MP_SHA256)
        with open(os.path.join(vendor, "mediapipe", "vision_bundle.mjs"), encoding="utf-8") as f:   # (it names its own version)
            self.assertIn("/" + re.search(r"MediaPipe Tasks Vision ([\d.]+),", credits.group(1)).group(1) + '"', f.read(), "the MediaPipe version credited")


if __name__ == "__main__":
    unittest.main()
