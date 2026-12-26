"""Do the new tests catch what they were written for? (item 316) Each commit's new and changed tests are run against the
code from just before that commit, where they ought to fail, and against the commit itself, where they ought to pass.

    py -B tools\\old_code_check.py                    what isn't pushed yet, and what isn't committed
    py -B tools\\old_code_check.py v8.72..HEAD        every commit in a range
    ... --out <file.json> --workers 4

What it says of each test:
  passes on the old code   it didn't catch the change, nor on the release before it (a fix may be a commit of its own). Fine
                           for a test of something that already worked; not for a test of a fault.
  only missing names       it failed because a function or argument wasn't there yet, not because the answer was wrong.
                           The fault itself may still go through another door, so look at how the test gets there. The files the
                           change added are put with the old code first, so a new module's own tests aren't listed (counted
                           as "of a new part").
  stopped on another error it failed there on an error, not on an answer: often the change's own (a crash that was mended), but it
                           can be a helper or a list the old code didn't have yet. Look before counting it.
  couldn't be judged       it was skipped, took too long, or doesn't pass on the new code here either.
  (counted only)           it failed on an answer: it catches the change. (on v8.72): on that release, having passed on the commit before.
The page's own checks (tests/page_checks*.js) run as a few long tests, so they aren't judged here. The copies go in a
temp folder and are removed; nothing in this one is touched.
"""
import argparse
import ast
import concurrent.futures
import json
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGE = ("tests/test_page.py", "tests/test_studio_page.py")
MISSING = ("AttributeError", "ImportError", "ModuleNotFoundError", "NameError", "TypeError", "FileNotFoundError")
LIMIT = 240   # seconds for one commit's tests

RUNNER = r'''
import json, os, sys, unittest
sys.path.insert(0, os.getcwd())
got = {}
class R(unittest.TestResult):
    def note(self, test, how, err=None):
        test = getattr(test, "test_case", test)
        if got.get(test.id(), ["passed"])[0] == "passed":
            got[test.id()] = [how] + ([err[0].__name__, str(err[1])[:160]] if err else [])
    def addSuccess(self, t): self.note(t, "passed")
    def addSkip(self, t, why): self.note(t, "skipped", (Exception, why))
    def addFailure(self, t, e): self.note(t, "failed", e)
    def addError(self, t, e): self.note(t, "failed", e)
    def addSubTest(self, t, s, e):
        if e: self.note(t, "failed", e)
for mod, names in json.loads(sys.argv[2]).items():
    try:
        m = __import__(mod)
        for n in names:
            try:
                unittest.defaultTestLoader.loadTestsFromName(n, m).run(R())
                setup = [k for k in got if k.startswith("setUp")]   # (the class's own set-up failed, before the test)
                if setup and mod + "." + n not in got:
                    got[mod + "." + n] = got[setup[0]]
                for k in setup: del got[k]
            except BaseException as e:
                got[mod + "." + n] = ["failed", type(e).__name__, str(e)[:160]]
    except BaseException as e:
        for n in names: got[mod + "." + n] = ["failed", type(e).__name__, str(e)[:160]]
json.dump(got, open(sys.argv[1], "w"))
'''


def git(*a, env=None, check=True):
    r = subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
    if check and r.returncode:
        raise RuntimeError(f"git {' '.join(a)}: {r.stderr.strip()}")
    return r.stdout


def methods(source):
    """{"Class.test_name": its code, with the file's layout and comments left out}"""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return {}
    return {f"{c.name}.{f.name}": ast.dump(f) for c in tree.body if isinstance(c, ast.ClassDef)
            for f in c.body if isinstance(f, ast.FunctionDef) and f.name.startswith("test")}


def changed_tests(before, after):
    """({module: [names]} new, the same for changed) between two versions of the test files, {path: source} each."""
    new, changed = {}, {}
    for path, source in after.items():
        old, mod = methods(before.get(path) or ""), os.path.basename(path)[:-3]
        for name, code in methods(source).items():
            if name not in old:
                new.setdefault(mod, []).append(name)
            elif old[name] != code:
                changed.setdefault(mod, []).append(name)
    return new, changed


def verdict(old, now):
    """One test's result on the old code and on the new, each [how, error, message], as a word."""
    if not now or now[0] != "passed":
        return "unsure"   # (it doesn't pass even here: it needs something this copy hasn't got)
    if not old or old[0] == "skipped":
        return "unsure"
    if old[0] == "passed":
        return "weak"
    return "missing" if old[1] in MISSING else "catches" if old[1] == "AssertionError" else "error"


def run(where, tests, out):
    """{test id: result} for the tests in a copy."""
    if os.path.exists(out):
        os.remove(out)
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    own = tempfile.mkdtemp(prefix="s2t-old-t-")
    try:
        subprocess.run([sys.executable, "-B", "-c", RUNNER, out, json.dumps(tests)], cwd=os.path.join(where, "tests"), timeout=LIMIT,
                       env=dict(env, TEMP=own, TMP=own, PYTHONIOENCODING="utf-8"), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                       creationflags=getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0))
        with open(out, encoding="utf-8") as f:
            return json.load(f)
    except (subprocess.TimeoutExpired, OSError, ValueError):
        return {}
    finally:
        shutil.rmtree(own, ignore_errors=True)


class Copy:
    """A copy of the code in a temp folder, moved from commit to commit. It has an index of its own, so the real one isn't touched."""
    def __init__(self):
        self.top = tempfile.mkdtemp(prefix="s2t-old-")
        self.dir = os.path.join(self.top, "code")
        os.makedirs(self.dir)
        self.env = dict(os.environ, GIT_DIR=os.path.join(ROOT, git("rev-parse", "--git-dir").strip()), GIT_WORK_TREE=self.dir,
                        GIT_INDEX_FILE=os.path.join(self.top, "index"))

    def at(self, rev, tests_of=None):
        git("read-tree", "--reset", "-u", rev, env=self.env)
        if tests_of:
            git("checkout", "-q", tests_of, "--", "tests", env=self.env)

    def judge(self, commit, parent):
        paths = [p for p in git("diff", "--name-only", "--diff-filter=AM", parent, commit, "--", "tests").split("\n")
                 if p.endswith(".py") and os.path.basename(p).startswith("test_") and p not in PAGE]
        read = lambda rev: {p: git("show", f"{rev}:{p}", check=False) for p in paths}
        new, changed = changed_tests(read(parent), read(commit))
        both = {m: new.get(m, []) + changed.get(m, []) for m in sorted({*new, *changed})}
        got, on = [], {}
        if both:
            self.at(parent, commit)
            old = run(self.dir, both, os.path.join(self.top, "old.json"))
            self.at(commit)
            now = run(self.dir, both, os.path.join(self.top, "now.json"))
            weak = {m: [n for n in names if verdict(old.get(f"{m}.{n}"), now.get(f"{m}.{n}")) == "weak"] for m, names in both.items()}
            tag = git("describe", "--tags", "--abbrev=0", parent, check=False).strip()
            if tag and any(weak.values()):
                self.at(tag, commit)
                later = run(self.dir, {m: n for m, n in weak.items() if n}, os.path.join(self.top, "tag.json"))
                old.update(later)
                on = {t: tag for t in later}
            word = {f"{m}.{n}": verdict(old.get(f"{m}.{n}"), now.get(f"{m}.{n}")) for m, names in both.items() for n in names}
            lacking = {m: [n for n in names if word[f"{m}.{n}"] == "missing"] for m, names in both.items()}
            added = [p for p in git("diff", "--name-only", "--diff-filter=A", parent, commit).split("\n") if p.endswith((".py", ".json")) and not p.startswith("tests/")]
            if added and any(lacking.values()):
                self.at(parent, commit)
                git("checkout", "-q", commit, "--", *added, env=self.env)
                for t, r in run(self.dir, {m: n for m, n in lacking.items() if n}, os.path.join(self.top, "added.json")).items():
                    word[t] = {"weak": "part"}.get(verdict(r, now.get(t)), verdict(r, now.get(t)))
                    old[t] = r
            for mod, names in both.items():
                for n in names:
                    a, b = old.get(f"{mod}.{n}"), now.get(f"{mod}.{n}")
                    got.append({"test": f"{mod}.{n}", "new": n in new.get(mod, []), "verdict": word[f"{mod}.{n}"], "old": a, "now": b, "on": on.get(f"{mod}.{n}", "")})
        return {"commit": commit[:7], "subject": git("log", "-1", "--format=%s", commit).strip(), "tests": got}

    def close(self):
        shutil.rmtree(self.top, ignore_errors=True)


def line(commit, t):
    """One listed test: which, and why it's in the list."""
    # (1042: one that passed on the old code and gave no answer on the new was listed as "(passed)")
    why = t["now"] if t["verdict"] == "unsure" and not (t["now"] and t["now"][0] == "passed") else t["old"]
    said = "" if t["verdict"] == "weak" else "no answer in time" if not why else ": ".join([why[0]] * (why[0] == "skipped") + [why[1], why[2][:70]]) if len(why) > 2 else why[0]
    return f"  {commit} {t['test']}" + (f"  ({said})" if said else "") + (f"  (on {t['on']})" if t.get("on") and t["verdict"] != "weak" else "")


VERDICTS = {"catches": "catch the change", "part": "are of a new part", "missing": "only miss a name", "error": "stop on another error",
            "weak": "pass on the old code", "unsure": "can't be judged"}


def totals(tests):
    """How many of the tests got each verdict; together they're all of them (1042: those that stopped on another error were left out)."""
    return ", ".join(f"{sum(t['verdict'] == v for t in tests)} {words}" for v, words in VERDICTS.items())


def uncommitted():
    """A commit no branch holds, of the working files as they are, or None when nothing's changed. Made through an index of its own."""
    if not git("status", "--porcelain").strip():
        return None
    top = tempfile.mkdtemp(prefix="s2t-old-i-")
    try:
        env = dict(os.environ, GIT_INDEX_FILE=os.path.join(top, "index"))
        git("read-tree", "HEAD", env=env)
        git("add", "-A", env=env)
        return git("commit-tree", git("write-tree", env=env).strip(), "-p", "HEAD", "-m", "(not committed yet)").strip()
    finally:
        shutil.rmtree(top, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("range", nargs="?", default="origin/main..HEAD")
    ap.add_argument("--out")
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    pairs = [(c, git("rev-parse", c + "^").strip()) for c in git("rev-list", "--reverse", "--no-merges", a.range, "--", "tests").split()]
    if a.range == "origin/main..HEAD":   # (and what isn't committed: a commit no branch holds, made from the working files)
        loose = uncommitted()
        if loose:
            pairs.append((loose, git("rev-parse", "HEAD").strip()))
    if not pairs:
        return print("No commits with tests to check.")
    n = max(1, min(a.workers, len(pairs)))
    size = -(-len(pairs) // n)

    def part(some):
        copy = Copy()
        try:
            return [copy.judge(*p) for p in some]
        finally:
            copy.close()
    with concurrent.futures.ThreadPoolExecutor(n) as pool:
        done = [r for rs in pool.map(part, [pairs[i:i + size] for i in range(0, len(pairs), size)]) for r in rs]
    say = lambda s: print(s.encode(sys.stdout.encoding or "utf-8", "replace").decode(sys.stdout.encoding or "utf-8"))
    every = [t for r in done for t in r["tests"]]
    for word, head in (("weak", "New tests that pass on the old code"), ("missing", "New tests that fail there only for a missing name"),
                       ("error", "New tests that stop there on another error"), ("unsure", "New tests that couldn't be judged")):
        say(f"\n{head}:")
        for r in done:
            for t in r["tests"]:
                if t["new"] and t["verdict"] == word:
                    say(line(r["commit"], t))
    for new, what in ((True, "new"), (False, "changed")):
        say(f"\n{what}: " + totals([t for t in every if t["new"] == new]))
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            json.dump(done, f, indent=1)


if __name__ == "__main__":
    main()
