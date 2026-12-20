"""(8.31) The page put together from index.html and its parts in page/ (pagefiles.py)."""
import os
import time
import unittest

import helpers  # noqa: F401 (puts the app folder on the import path)
import pagefiles
from helpers import TempCase

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class PutTogether(TempCase):
    def write(self, rel, data):
        path = os.path.join(self.tmp, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(data)

    def test_each_include_line_becomes_its_part_exactly(self):
        self.write("page/a.css", b"p { x }\r\n")
        self.write("page/b.js", b"let b = 1;\r\nlet c = 2;\r\n")
        self.write("index.html", b"<style>\r\n<!-- include page/a.css -->\r\n</style>\r\n<script>\r\n  <!-- include page/b.js -->\r\n</script>\r\n")
        self.assertEqual(pagefiles.page_bytes(self.tmp),
                         b"<style>\r\np { x }\r\n</style>\r\n<script>\r\nlet b = 1;\r\nlet c = 2;\r\n</script>\r\n")
        self.assertEqual(pagefiles.part_names(self.tmp), ["page/a.css", "page/b.js"])
        self.assertEqual([pagefiles.where(self.tmp, n) for n in range(1, 8)],
                         ["index.html line 1", "page/a.css line 1", "index.html line 3", "index.html line 4",
                          "page/b.js line 1", "page/b.js line 2", "index.html line 6"])

    def test_a_page_without_parts_is_read_as_it_is(self):
        self.write("phone.html", b"<html>\n<!-- a comment -->\n</html>\n")
        self.assertEqual(pagefiles.page_bytes(self.tmp, "phone.html"), b"<html>\n<!-- a comment -->\n</html>\n")

    def test_only_files_in_page_are_included(self):
        """A line naming a file outside page/ (or with ..) is left as it is, never read."""
        self.write("secret.js", b"no\n")
        body = b"<!-- include page/../secret.js -->\n<!-- include secret.js -->\n<!-- include page/x.py -->\n"
        self.write("index.html", body)
        self.assertEqual(pagefiles.page_bytes(self.tmp), body)

    def test_a_missing_part_is_an_error(self):
        self.write("index.html", b"<!-- include page/gone.js -->\n")
        with self.assertRaises(OSError):
            pagefiles.page_bytes(self.tmp)
        with self.assertRaises(OSError):
            pagefiles.stamp(self.tmp)

    def test_the_stamp_changes_with_any_part(self):
        self.write("page/a.css", b"a\n")
        self.write("index.html", b"<!-- include page/a.css -->\n")
        before = pagefiles.stamp(self.tmp)
        time.sleep(0.01)
        self.write("page/a.css", b"ab\n")
        self.assertNotEqual(pagefiles.stamp(self.tmp), before)


class ThePage(unittest.TestCase):
    def test_every_part_is_there_and_none_is_left_over(self):
        names = pagefiles.part_names(ROOT)
        self.assertTrue(names)
        for rel in names:
            self.assertTrue(os.path.isfile(os.path.join(ROOT, rel)), rel)
        self.assertNotIn(b"<!-- include page/", pagefiles.page_bytes(ROOT), "a part never includes another")


if __name__ == "__main__":
    unittest.main()
