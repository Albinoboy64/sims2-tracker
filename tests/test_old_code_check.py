"""tools/old_code_check.py (316): which tests are new or changed, and what their results on the old code mean."""
import os
import subprocess
import sys
import unittest
from unittest import mock

import helpers

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
import old_code_check as check  # noqa: E402

OLD = "import unittest\nimport code_it\nclass T(unittest.TestCase):\n    def test_a(self):\n        self.assertTrue(1)\n    def test_b(self):\n        self.assertTrue(1)\n"
NEW = OLD.replace("def test_a(self):\n        self", "def test_a(self):   # said\n\n        self").replace("test_b(self):\n        self.assertTrue(1)", "test_b(self):\n        self.assertTrue(2)")


class Judging(unittest.TestCase):
    def test_new_and_changed_tests(self):
        more = NEW + "    def test_c(self):\n        pass\n    def helper(self):\n        pass\n"
        self.assertEqual(check.changed_tests({"tests/test_x.py": OLD}, {"tests/test_x.py": more}), ({"test_x": ["T.test_c"]}, {"test_x": ["T.test_b"]}))
        self.assertEqual(check.changed_tests({"tests/test_x.py": ""}, {"tests/test_x.py": OLD}), ({"test_x": ["T.test_a", "T.test_b"]}, {}))

    def test_what_a_result_means(self):
        ok, wrong, gone = ["passed"], ["failed", "AssertionError", "1 != 2"], ["failed", "AttributeError", "no x"]
        for old, now, want in ((wrong, ok, "catches"), (["failed", "KeyError", "'x'"], ok, "error"), (ok, ok, "weak"), (gone, ok, "missing"), (wrong, wrong, "unsure"), (None, ok, "unsure"),
                               (["skipped", "Exception", "no Edge"], ok, "unsure")):
            self.assertEqual(check.verdict(old, now), want, (old, now))


    def test_whats_listed_says_why(self):
        """1019: the ones that couldn't be judged were only counted, and any error counted as catching the change."""
        t = {"test": "test_x.T.test_a", "verdict": "error", "old": ["failed", "KeyError", "'x'"], "now": ["passed"], "on": "v1"}
        self.assertEqual(check.line("abc", t), "  abc test_x.T.test_a  (KeyError: 'x')  (on v1)")
        for old, now, want in ((None, ["passed"], "no answer in time"), (["passed"], ["failed", "OSError", "no"], "OSError: no"),
                               (["skipped", "Exception", "no Edge"], ["passed"], "skipped: Exception: no Edge"),
                               (["passed"], None, "no answer in time")):
            self.assertIn(f"({want})", check.line("abc", dict(t, verdict="unsure", old=old, now=now)))

    def test_the_totals_are_all_of_them(self):
        """1042: a test that stopped on another error was in no total."""
        some = [{"verdict": check.verdict(old, now)} for old, now in ((["failed", "KeyError", "'x'"], ["passed"]), (["passed"], ["passed"]), (["passed"], None),
                                                                      (["failed", "AssertionError", ""], ["passed"]), (["failed", "ImportError", ""], ["passed"]))] + [{"verdict": "part"}]
        self.assertEqual(check.totals(some), "1 catch the change, 1 are of a new part, 1 only miss a name, 1 stop on another error, 1 pass on the old code, 1 can't be judged")


class ARepo(helpers.TempCase):
    def test_a_fix_its_test_and_a_test_of_nothing(self):
        """A made-up project: one test that catches the fix, one that never could, and a new part's own."""
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        repo = os.path.join(self.tmp, "repo")
        os.makedirs(os.path.join(repo, "tests"))
        self.addCleanup(helpers.remove_repo, repo)

        def git(*a):
            subprocess.run(["git", "-C", repo, "-c", "user.name=T", "-c", "user.email=t@example.invalid", *a], check=True, env=env, capture_output=True)

        def write(name, text):
            with open(os.path.join(repo, *name.split("/")), "w") as f:
                f.write(text)
        git("init", "-q", "-b", "main")
        head = "import os, sys, unittest\nsys.path.insert(0, os.path.dirname(os.getcwd()))\nimport adds\n"
        write("adds.py", "def add(a, b):\n    return a - b\n")
        write("tests/test_adds.py", head)
        git("add", ".")
        git("commit", "-q", "-m", "one")
        write("adds.py", "def add(a, b):\n    return a + b\n")
        write("part.py", "def two():\n    return 2\n")
        write("tests/test_adds.py", head + "class T(unittest.TestCase):\n    def test_sum(self):\n        self.assertEqual(adds.add(1, 1), 2)\n"
              "    def test_nothing(self):\n        self.assertEqual(adds.add(1, 0), 1)\n"
              "    def test_part(self):\n        import part\n        self.assertEqual(part.two(), 2)\n")
        git("add", ".")
        git("commit", "-q", "-m", "two")
        write("loose.txt", "not committed")
        with mock.patch.object(check, "ROOT", repo), mock.patch.dict(os.environ, {"GIT_AUTHOR_NAME": "T", "GIT_AUTHOR_EMAIL": "t@example.invalid",
                                                                                 "GIT_COMMITTER_NAME": "T", "GIT_COMMITTER_EMAIL": "t@example.invalid"}):
            copy = check.Copy()
            try:
                got = copy.judge(check.git("rev-parse", "HEAD").strip(), check.git("rev-parse", "HEAD^").strip())
            finally:
                copy.close()
            loose = check.uncommitted()
            self.assertIn("loose.txt", check.git("diff", "--name-only", "HEAD", loose))
            self.assertEqual(check.git("status", "--porcelain").strip(), "?? loose.txt", "nothing here was staged or stashed")
        self.assertEqual({t["test"].split(".")[-1]: t["verdict"] for t in got["tests"]}, {"test_sum": "catches", "test_nothing": "weak", "test_part": "part"})
        self.assertFalse(os.path.exists(copy.top))


if __name__ == "__main__":
    unittest.main()
