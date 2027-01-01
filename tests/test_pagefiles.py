"""(8.31) The page put together from index.html and its parts in page/ (pagefiles.py)."""
import json
import os
import re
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

    def test_a_script_takes_its_parts_the_same_way(self):
        """(8.33) Studio's scene.js: "// include scene/x.js" lines, its parts in scene/ beside it."""
        self.write("scene/a.js", b"  const a = 1;\n")
        self.write("scene.js", b"(() => {\n// include scene/a.js\n})();\n")
        self.assertEqual(pagefiles.page_bytes(self.tmp, "scene.js"), b"(() => {\n  const a = 1;\n})();\n")
        self.assertEqual(pagefiles.where(self.tmp, 2, "scene.js"), "scene/a.js line 1")
        # (8.37) the Lot maker's script the same way, its parts in lotmaker/
        self.write("lotmaker/b.js", b"  const b = 2;\n")
        self.write("lotmaker.js", b"(() => {\n// include lotmaker/b.js\n})();\n")
        self.assertEqual(pagefiles.page_bytes(self.tmp, "lotmaker.js"), b"(() => {\n  const b = 2;\n})();\n")
        self.write("maker/d.js", b"  const d = 4;\n")   # (Make for the game's, E13)
        self.write("maker.js", b"(() => {\n// include maker/d.js\n})();\n")
        self.assertEqual(pagefiles.page_bytes(self.tmp, "maker.js"), b"(() => {\n  const d = 4;\n})();\n")
        self.write("videoedit/c.js", b"  const c = 3;\n")
        self.write("videoedit.js", b"(() => {\n// include videoedit/c.js\n})();\n")
        self.assertEqual(pagefiles.page_bytes(self.tmp, "videoedit.js"), b"(() => {\n  const c = 3;\n})();\n")

    def test_a_page_errors_places_name_their_own_files(self):
        """(8.34) tracker.log's page errors: the put-together page's line numbers become each part's own."""
        self.write("page/a.js", b"let a;\r\nboom();\r\n")
        self.write("index.html", b"<script>\r\n<!-- include page/a.js -->\r\nlater();\r\n</script>\r\n")
        self.write("studio/web/scene/b.js", b"  one;\n  two;\n")
        self.write("studio/web/scene.js", b"(() => {\n// include scene/b.js\n})();\n")
        self.write("studio/web/shell.js", b"x\n")
        stack = ("TypeError: boom is not a function\n    at go (http://127.0.0.1:8722/:3:1)\n"
                 "    at http://127.0.0.1:8722/index.html:4:7\n    at http://127.0.0.1:8722/?v=2#map:1:2\n"
                 "    at s (http://127.0.0.1:8722/studio/scene.js:3:9)\n    at http://127.0.0.1:8722/studio/shell.js:1:4\n"
                 "    at http://127.0.0.1:8722/phone:5:5\n    at http://127.0.0.1:8722/studio/gone.js:2:2\n    at <anonymous>")
        self.assertEqual(pagefiles.places(self.tmp, stack),
                         "TypeError: boom is not a function\n    at go (page/a.js:2:1)\n"
                         "    at index.html:3:7\n    at index.html:1:2\n"
                         "    at s (studio/web/scene/b.js:2:9)\n    at studio/web/shell.js:1:4\n"
                         "    at http://127.0.0.1:8722/phone:5:5\n    at http://127.0.0.1:8722/studio/gone.js:2:2\n    at <anonymous>")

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

    def test_scene_has_every_part_too(self):
        web = os.path.join(ROOT, "studio", "web")
        if not os.path.isdir(web):
            self.skipTest("the studio folder isn't here")
        names = pagefiles.part_names(web, "scene.js")
        self.assertTrue(names)
        for rel in names:
            self.assertTrue(os.path.isfile(os.path.join(web, rel)), rel)
        self.assertNotIn(b"// include scene/", pagefiles.page_bytes(web, "scene.js"))

    def test_every_icon_asked_for_by_name_is_drawn(self):
        """(2426) The "Version ... is ready" notice asked for an icon the set hadn't got, and showed an empty space."""
        text = pagefiles.page_text(ROOT)
        web = os.path.join(ROOT, "studio", "web")
        for folder, _, files in os.walk(web):
            for name in files:
                if name.endswith(".js"):
                    with open(os.path.join(folder, name), encoding="utf-8") as f:
                        text += f.read()
        icons = json.loads(re.search(r"const ICONS = (\{.*?\});", text, re.S).group(1))
        asked = set(re.findall(r"""\bic\(\s*["']([\w-]+)["']""", text)) | set(re.findall(r'data-ic="([\w-]+)"', text))
        self.assertGreater(len(asked), 20)
        self.assertEqual(sorted(n for n in asked if n.removesuffix("_filled") not in icons), [])


if __name__ == "__main__":
    unittest.main()
