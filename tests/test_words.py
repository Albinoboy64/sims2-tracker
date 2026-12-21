"""Audit PG10-PG13: the words rules in CLAUDE.md, checked in the page's source."""
import os
import re
import unittest

import helpers  # noqa: F401  (puts the app folder on the path)

import pagefiles
import server


class PageWordsTests(unittest.TestCase):
    """Audit PG10-PG13: the words rules in CLAUDE.md, checked in the page's source (What's new keeps its old wording)."""

    def setUp(self):
        page = pagefiles.page_text(server.HERE)   # (8.31: index.html with its parts in page/)
        # (8.34) What's new is left out exactly: it's page/whats_new.js. Before, the cut ran from the list to the first
        # line starting "];", but the list ends "]]];", so about 1,000 lines after it went unchecked.
        with open(os.path.join(server.HERE, "page", "whats_new.js"), encoding="utf-8", newline="") as f:
            whats_new = f.read()
        self.assertEqual(page.count(whats_new), 1)
        self.page = page.replace(whats_new, "")

    def test_everything_but_whats_new_is_checked(self):
        """(8.34) The checks read every part of the page but What's new: the tours, the start of the table and the rest."""
        self.assertNotIn("const WHATS_NEW = [", self.page)
        for rel in pagefiles.part_names(server.HERE):
            if rel == "page/whats_new.js":
                continue
            with open(os.path.join(server.HERE, rel), encoding="utf-8", newline="") as f:
                with self.subTest(part=rel):
                    self.assertIn(f.read(), self.page)

    def test_no_pointers_to_places_that_are_gone(self):
        """(8.37) Text that sent players to a tab, list or button that no longer exists, or by an old name."""
        with open(os.path.join(server.HERE, "studio", "web", "shell.js"), encoding="utf-8") as f:
            studio = f.read()
        for gone in ("Guides → Checklists", "Studio's Made items", "Start Studio (test)", "passed a test in the game itself",
                     "<b>Set the scale</b>", "<b>Room size</b> (Snug", "the Downloads check's extra tools"):
            with self.subTest(gone=gone):
                self.assertNotIn(gone, self.page)
                self.assertNotIn(gone, studio)

    def test_tooltips_are_twelve_words_or_fewer(self):
        """(Phase 7) Every tooltip in the page and Studio's scripts, a ${...} part counting as one word. Two of the
        Lot maker's had 13 and 14."""
        import glob
        pat = re.compile(r'''\btitle\s*=\s*(\\?["'])((?:(?!\1).){3,600}?)\1''')
        files = {"index.html": self.page}
        for f in sorted(glob.glob(os.path.join(server.HERE, "studio", "web", "*.js"))):   # (8.33: scene.js with its parts)
            files[os.path.basename(f)] = pagefiles.page_text(os.path.dirname(f), os.path.basename(f))
        seen = 0
        for name, text in files.items():
            for m in pat.finditer(text):
                seen += 1
                words = re.sub(r"\$\{[^}]*\}", "X", m.group(2)).split()
                with self.subTest(file=name, tip=m.group(2)[:80]):
                    self.assertLessEqual(len(words), 12)
        self.assertGreater(seen, 300, "the tooltips were found")

    def test_labels_are_in_sentence_case(self):
        for old in ("Add Note", "Put in My Game", "Choose a Different Founder", ">Close Family<", "Wants &amp; Fears",
                    "Versions &amp; Backups", "Versions & Backups"):
            self.assertNotIn(old, self.page)

    def test_no_ticks_or_decorative_emoji_in_these_messages_and_titles(self):
        for old in ('"Note added ✓"', '"Note saved ✓"', "🔍 Searching", "⬇ Installed", "title: `📦", 'title: "📦', "title: `🏭",
                    "title: `✅", "🔎 Also in", "✓ Shortcut"):
            self.assertNotIn(old, self.page)
        self.assertNotIn("\"Couldn't save: \" + e.message", self.page, "errors end with Try again.")

    def test_screen_readers_hear_the_same_word(self):
        self.assertNotIn('aria-label="Neighborhood', self.page)

    def test_one_handler_for_the_slash_key(self):
        self.assertEqual(len(re.findall(r'key === "/"', self.page)), 1)

    def test_tool_names_match_the_screen_in_the_readme_too(self):
        """Audit DC5: one spelling for each tool, as the side bar writes it (folder names on disk keep theirs)."""
        with open(os.path.join(server.HERE, "README.md"), encoding="utf-8") as f:
            readme = f.read()
        for text in (self.page, readme):
            for old in ("Custom Content →", "**Custom Content**", "open Custom Content", "🧵 Custom Content", "Health Check",
                        "Fresh Maxis Start", "Versions & Backups"):
                self.assertNotIn(old, text)
