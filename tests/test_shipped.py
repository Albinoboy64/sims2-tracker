"""The download holds every module its own code imports (tools/shipped_imports.py; audit of 8.47, items 1 and 53)."""
import importlib.util
import os
import shutil
import sys
import tempfile
import unittest

import helpers  # noqa: F401 (puts the app folder on the import path)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def tool(name):
    spec = importlib.util.spec_from_file_location(name + "_for_test", os.path.join(ROOT, "tools", name + ".py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


class Shipped(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bp, cls.si = tool("build_portable"), tool("shipped_imports")
        cls.files = cls.bp.APP_FILES + cls.bp.studio_files()

    def test_every_import_of_the_download_is_in_it(self):
        """Audit S8 and 8.47's item 53: this used to start at server.py and never went into studio/, so Save as a
        Sims2Pack and Undo of a family and their home failed in every player's copy from 7.99."""
        self.assertIn("studio/server_parts/lot_maker.py", self.files)
        self.assertIn("ts2gen/lxnr.py", self.files)
        missing, wanted = self.si.check(self.files)
        self.assertEqual(missing, [])
        self.assertIn(("json", None), wanted)

    def test_a_file_left_out_is_found(self):
        """From inside a function in one of Studio's server parts, and through "from studio import"."""
        for gone, by in (("sims2pack.py", "studio/server_parts/lot_maker.py:"), ("studio/lotmodel.py", "imports studio.lotmodel"),
                         ("ts2gen/lxnr.py", "imports ts2gen.lxnr")):
            missing, _ = self.si.check([f for f in self.files if f != gone])
            self.assertTrue(any(by in m for m in missing), (gone, missing))

    def test_pythons_own_modules_are_in_the_downloads_python(self):
        """The build leaves parts of Python out: nothing shipped may need one of them, even through another module."""
        _, wanted = self.si.check(self.files)
        blocked = self.si.left_out(self.bp.SKIP_DIRS, self.bp.SKIP_FILES)
        self.assertEqual(self.si.runtime_missing(sys.executable, wanted, blocked), [])

    def test_a_part_of_python_left_out_is_found(self):
        tmp = tempfile.mkdtemp(prefix="s2t-test-")
        self.addCleanup(shutil.rmtree, tmp, True)
        with open(os.path.join(tmp, "a.py"), "w", encoding="utf-8") as f:
            f.write("import json\ndef later():\n    import statistics\n    from xml.etree import ElementTree\n    import nowhere\n")
        missing, wanted = self.si.check(["a.py"], tmp)
        self.assertEqual(missing, ["a.py:5 imports nowhere"])
        blocked = self.si.left_out(self.bp.SKIP_DIRS, self.bp.SKIP_FILES)
        self.assertEqual([b[0] for b in self.si.runtime_missing(sys.executable, wanted, blocked)], ["statistics"],
                         "statistics needs decimal, which the build leaves out")


if __name__ == "__main__":
    unittest.main()
