"""The game's object error logs, read and explained (objecterrors.py, outstanding 45). Every log here is made up, in the
layout of the real ones (which name their players' Sims, so none is kept with the tests)."""
import os
import shutil
import tempfile
import unittest
from unittest import mock

import helpers  # noqa: F401  (keeps tests away from the real game)
import ccscan
import objecterrors as O

NOW = 1_800_000_000
IDLE = ("Idle", 280, "global", "N001_User00001 - Zoë")
LOOP = ("Function - Main - Loop", 8283, "PersonGlobals", "N001_User00001 - Zoë")
DRIVER = ("Sub - Create Driver", 8241, "CarGlobals", "Car - Example")


def log(name="N001_User00001 - Zoë", error="Slot number out of range.", steps=(IDLE, LOOP), tail=True):
    """A made-up log: `steps` are (tree, id, from, stack object) with the one it stopped at first."""
    out = ["Build: 1.17.0.66", "at Oct 11 2008,15:12:07", "", "Object id: 24", f"name: {name}", f"Stack size: {len(steps)}",
           f"Error: {error}", "Iterations: 1923"]
    for n, (tree, tid, where, obj) in enumerate(steps):
        out += [f"  Frame {len(steps) - 1 - n}:", "    Stack Object id: 24"] + ([f"    Stack Object name: {obj}"] if obj else []) \
            + ["    Node: 0", f"    Tree: id {tid} name '{tree}' version -32745", f"    from {where}", "    Prim state: 0", "    Params: 1    Locals:"]
    if tail:
        out += ["", "", "Global Simulator Variables", " = 17", "My Object:", "  Frame 9:", "    Tree: id 1 name 'Not a step' version 1", "Motives:"]
    return "\r\n".join(out) + "\r\n"


OBJECT_ERROR = log(name="<b>Ottoman</b> - Chair by Example", error="Undefined Transition.",
                   steps=(("Interaction - Sit", 4099, "Chair by Example", "<b>Ottoman</b> - Chair by Example"),)).replace("\r\n", "\n")


def beh(*trees):
    """One package's record from the Downloads check: these behaviours."""
    return {"size": 1, "mtime": 1, "rec": {"beh": [[O.BHAV, g, i, "d", ""] for g, i in trees], "guids": []}}


class Folder(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.dl = os.path.join(self.tmp, "Downloads")
        for d in ("Logs", "Downloads"):
            os.makedirs(os.path.join(self.tmp, d))

    def put(self, name, text, t=NOW):
        p = os.path.join(self.tmp, "Logs", name)
        with open(p, "wb") as f:
            f.write(text if isinstance(text, bytes) else text.encode("utf-8"))
        os.utime(p, (t, t))

    def package(self, name, t=NOW - 1000):
        p = os.path.join(self.dl, name)
        with open(p, "wb") as f:
            f.write(b"x")
        os.utime(p, (t, t))

    def explain(self, cache=None, **kw):
        # (a file made in a test is new to the PC, so its creation date is put back as well)
        with mock.patch.object(O, "_arrived", lambda st: st.st_mtime):
            return O.explain(self.tmp, 0, cache, self.dl, **kw)


class Reading(Folder):
    def test_a_log_is_read_step_by_step(self):
        self.put("ObjectError_N001_t3.txt", log())
        [g] = O.read(self.tmp)
        self.assertEqual((g["error"], g["who"], g["sims"], g["folder"], g["count"]), ("Slot number out of range.", ["Zoë"], True, "N001", 1))
        self.assertEqual([(f["name"], f["tree"], f["from"]) for f in g["frames"]],
                         [("Idle", 280, "global"), ("Function - Main - Loop", 8283, "PersonGlobals")], "what the object held isn't a step")
        self.assertIn("place on an object", g["why"])

    def test_the_same_error_is_told_once(self):
        self.put("ObjectError_N001_t1.txt", log(), NOW)
        self.put("ObjectError_N001_t2.txt", log(name="N001_User00002 - Max"), NOW + 60)
        self.put("ObjectError_N002_t1.txt", log(name="N002_User00003 - Max"), NOW - 60)
        self.put("ObjectError_N001_t4.txt", log(steps=(LOOP,)), NOW + 5)
        self.put("ObjectError_N001_t5.txt", log(), NOW - 10_000)
        self.put("Sims2Exception 2026.12.11 22.40.03.txt", b"not this", NOW)
        got = O.read(self.tmp, since=NOW - 1000)
        self.assertEqual([(g["count"], g["t"], g["who"], g["folder"]) for g in got],
                         [(3, NOW + 60, ["Max", "Zoë"], ""), (1, NOW + 5, ["Zoë"], "N001")])
        self.assertEqual([x["file"] for x in got[0]["logs"]], ["ObjectError_N001_t2.txt", "ObjectError_N001_t1.txt", "ObjectError_N002_t1.txt"])
        self.assertTrue(O.any_since(self.tmp, NOW))
        self.assertFalse(O.any_since(self.tmp, NOW + 61))

    def test_the_neighbourhood_from_the_files_name(self):
        """An error about an object names no neighbourhood inside (the Legacy Collection's own, 28 Dec 2026); its file does."""
        self.put("ObjectError_N002_t30570.txt", OBJECT_ERROR)
        self.assertEqual([(g["folder"], g["sims"]) for g in O.read(self.tmp)], [("N002", False)])
        self.put("ObjectError_n003_t1.txt", OBJECT_ERROR)
        self.assertEqual([g["folder"] for g in O.read(self.tmp)], [""], "two neighbourhoods")
        self.put("ObjectError_N001_t9.txt", log(name="N004_User00001 - Zoë"))
        self.assertIn("N004", [g["folder"] for g in O.read(self.tmp)], "what the log says itself comes first")

    def test_a_script_is_told_once_whichever_step_ran_it(self):
        err = "Problem executing script (ExampleScore): Run-time:\r\n(none):0: attempt to do <it>\r\nstack traceback:"
        self.put("ObjectError_N001_t1.txt", log(error=err))
        self.put("ObjectError_N001_t2.txt", log(error=err, steps=(LOOP,)))
        [g] = self.explain({}, checked=True)
        self.assertEqual((g["count"], g["why"], g["more"][0]), (2, "The script ExampleScore stopped with an error.", "(none):0: attempt to do <it>"))
        self.assertIn("can't tell which file a script itself came from", g["verdict"])

    def test_damaged_empty_and_odd_logs(self):
        self.put("ObjectError_N001_t1.txt", b"\0" * 64)
        self.put("ObjectError_N001_t2.txt", b"")
        self.put("ObjectError_N001_t3.txt", b"one line" + b" x" * 300)
        self.put("ObjectError_N001_t4.txt", log(tail=False).encode()[:290])      # cut short in the middle of a step
        self.put("ObjectError_N001_t5.txt", log().replace("Zoë", "Z@").encode().replace(b"@", b"\xeb\x7f"))   # Windows-1252 with a stray byte
        self.put("ObjectError_N001_t6.txt", log(steps=(IDLE,) * 2000))
        got = {g["logs"][0]["file"][-6:-4]: g for g in self.explain()}
        for k in ("t1", "t2"):
            self.assertIn("is empty, or isn't written", got[k]["verdict"], "(2221) its first lines aren't promised where there are none")
        self.assertIn("couldn't follow", got["t3"]["verdict"])
        self.assertEqual(len(got["t3"]["lines"][0]), 200, "long lines are cut")
        both = O.read(self.tmp)
        self.assertIn("Zë\x7f", [w for g in both for w in g["who"]], "read as Windows-1252 only on its own line")
        self.assertLessEqual(max(len(g["frames"]) for g in both), O.MAX_FRAMES)
        for where in (None, os.path.join(self.tmp, "none")):
            self.assertEqual(O.explain(where, 0, None, self.dl), [])

    def test_only_the_newest_are_read(self):
        for n in range(O.MAX_LOGS + 5):
            self.put(f"ObjectError_N001_t{n}.txt", log(), NOW + n)
        [g] = self.explain()
        self.assertEqual((g["count"], g["t"], len(g["logs"])), (O.MAX_LOGS, NOW + O.MAX_LOGS + 4, 20))

    def test_the_games_errors_in_plain_words(self):
        for error, word in (("Too many iterations.", "too many times"), ("Named tree does not exist.", "aren't there"),
                            ("Career id not found.", "career"), ("Invalid object id.", "had gone"), ("Divide by zero.", "doesn't allow"),
                            ("Missing reach animation.", "animations"), ("Attribute number out of range.", "doesn't allow"),
                            ("Inventory token index out of range.", "inventory"), ("Can't place in world for some reason", "room")):
            self.assertIn(word, O.why(error) or "", error)
        self.assertIsNone(O.why("Invalid skin color."), "one without plain words is shown in the game's own")


class Matching(Folder):
    """Each step is looked up among the behaviours in Downloads, by the group its "from" name gives."""

    def test_where_a_tree_is(self):
        key = lambda where, n=280: O.tree_key({"tree": n, "from": where})
        self.assertEqual(key("global"), (0x7FD46CD0, 280))
        self.assertEqual(key("CarGlobals"), (0x7F4EA230, 280), "as the game's own objects.package has it")
        self.assertEqual(key("personglobals"), (0x7F01EC29, 280))
        self.assertIsNone(key("", -1))
        self.assertIsNone(key("global", -1))

    def test_the_file_that_changes_the_step_comes_first(self):
        for n in ("a.package", "b.package", "c.package"):
            self.package(n)
        self.put("ObjectError_N001_t1.txt", log())
        cache = {"a.package": beh((0x7F01EC29, 8283)), "b.package": beh((0x7FD46CD0, 280)), "c.package": beh((0x7FD46CD0, 281)), "gone.package": beh((0x7FD46CD0, 280))}
        [g] = self.explain(cache, known=[{"name": "Example Mod by Someone", "files": ["b.package"]}])
        self.assertEqual([(f["file"], f["how"], f["newer"]) for f in g["files"]], [("b.package", "stopped", False), ("a.package", "before", False)])
        self.assertEqual(g["verdict"], "b.package, part of Example Mod by Someone, changes the very step it stopped at, so look there first. The one the game was using, gone.package, has left Downloads since.")
        [g] = self.explain({"a.package": cache["a.package"]})
        self.assertEqual(g["verdict"], "a.package changes a step it ran on the way there, so it may be involved.")
        self.package("a.package", NOW + 500)
        [g] = self.explain({"a.package": cache["a.package"]})
        self.assertIn("added or changed since", g["verdict"])

    def test_two_files_that_change_the_same_step(self):
        """(2212) The game keeps the one it reads last: a folder's files as Windows lists them, a subfolder when its name comes up."""
        os.makedirs(os.path.join(self.dl, "m"))
        for n in ("a.package", "z_last.package", "m\\deep.package"):
            self.package(n)
        self.put("ObjectError_N001_t1.txt", log())
        [g] = self.explain({n: beh((0x7FD46CD0, 280)) for n in ("a.package", "z_last.package", "m\\deep.package")})
        self.assertEqual([f["file"] for f in g["files"]], ["z_last.package", "m\\deep.package", "a.package"])
        self.assertEqual(g["verdict"], "3 of your files change the very step it stopped at. The game reads z_last.package last, so it uses that one: look there first.")

    def test_no_false_all_clear(self):
        """(2211) Nothing found is only said when the steps were there to look up, and the check's notes could be used."""
        self.put("ObjectError_N001_t1.txt", log())
        gone = {"gone.package": beh((0x7FD46CD0, 280)), "other.package": beh((1, 1))}
        [g] = self.explain(gone, checked=True)
        self.assertEqual((g["files"], g["verdict"]), ([], "gone.package changed the very step it stopped at, and it has left Downloads since, so it may already be put right."))
        self.package("a_old.package")   # (only the one the game was using has gone)
        [g] = self.explain({"a_old.package": beh((0x7FD46CD0, 280)), "later.package": beh((0x7FD46CD0, 280))}, checked=True)
        self.assertIn("a_old.package changes the very step it stopped at, so look there first. The one the game was using, later.package, has left Downloads since.", g["verdict"])
        os.remove(os.path.join(self.dl, "a_old.package"))
        [g] = self.explain({"other.package": beh((1, 1))}, checked=True)   # (and checked again after)
        self.assertTrue(g["verdict"].endswith("the fault may be the game's own, or a file's that had left by then."), g["verdict"])
        # (2267) that check kept what the file it missed had changed
        left = {"gone.package": {**beh((0x7FD46CD0, 280)), "t": NOW + 60}, "odd.package": 3}
        [g] = self.explain({"other.package": beh((1, 1))}, checked=True, left=left)
        self.assertEqual(g["verdict"], "gone.package changed the very step it stopped at, and it has left Downloads since, so it may already be put right.")
        [g] = self.explain({"other.package": beh((1, 1))}, checked=True, left={"gone.package": {**left["gone.package"], "t": NOW - 60}})
        self.assertIn("nothing in Downloads changed", g["verdict"], "an error from after it left")
        for kept in ({"a.package": {"rec": None}}, {"a.package": {"rec": {"beh": [[1]]}}, "b.package": beh((1, 1))}):
            [g] = self.explain(kept, checked=True)
            self.assertTrue(g["verdict"].startswith("Check Downloads"), "notes that can't be used")
        self.put("ObjectError_N001_t1.txt", log().split("    Node:")[0].encode())
        [g] = self.explain({"b.package": beh((1, 1))}, checked=True)
        self.assertIn("stops before it says which steps", g["verdict"])

    def test_the_check_keeps_what_left(self):
        """(2267) {file: what it changed}: only once it's off the disk, not one still to be read, gone again when it's back."""
        import server
        left = server.Handler._cc_left
        self.package("later.package")
        b = beh((0x7FD46CD0, 280))
        was = {"files": {"gone.package": b, "later.package": b, "hair.package": beh()}, "left": {"old.package": {**b, "t": NOW - 61 * 86400}, "back.package": {**b, "t": NOW - 9}}}
        self.assertEqual(left(was, {"back.package": beh((0x7FD46CD0, 281))}, self.dl, NOW), {"gone.package": {"rec": {"beh": b["rec"]["beh"]}, "t": NOW}})
        self.assertEqual(len(left({"files": {f"{n}.package": b for n in range(60)}}, {}, self.dl, NOW)), 50)
        self.assertEqual(left({}, {}, self.dl, NOW), {})
        # (2280) moved out of a folder, or renamed: its changes are still there; not with one of them gone
        two = beh((0x7FD46CD0, 280), (0x7FD46CD0, 281))
        for kept in ({"files": {"Mods\\mod.package": b}}, {"left": {"Mods\\mod.package": {**b, "t": NOW - 9}}}):
            self.assertEqual(left(kept, {"mod.package": two, "odd.package": 3}, self.dl, NOW), {})
        self.assertEqual(list(left({"files": {"Mods\\mod.package": two}}, {"mod.package": b}, self.dl, NOW)), ["Mods\\mod.package"])

    def test_an_object_by_its_name(self):
        self.package("ottoman.package")
        self.put("ObjectError_N001_t1.txt", OBJECT_ERROR)
        cache = {"ottoman.package": {"rec": {"beh": [], "guids": [[1234, "<b>ottoman</b> - chair by example"]]}}, "odd.package": {"rec": {"beh": [[1]], "guids": 5}}, "bad": 7}
        [g] = self.explain(cache)
        self.assertEqual(g["verdict"], "ottoman.package holds an object with this name, so that may be the one.")
        self.assertFalse(g["sims"])

    def test_a_sims_name_never_points_at_a_file(self):
        self.package("zoe.package")
        self.put("ObjectError_N001_t1.txt", log(steps=(IDLE,)))
        [g] = self.explain({"zoe.package": {"rec": {"beh": [], "guids": [[1, "N001_User00001 - Zoë"], [2, "Zoë"]]}}})
        self.assertEqual(g["files"], [])

    def test_nothing_found(self):
        self.put("ObjectError_N001_t1.txt", log(name="Car - Example", error="Undefined Transition.", steps=(("Example Wait", 8737, "CarGlobals", None), DRIVER)))
        [g] = self.explain()
        self.assertTrue(g["verdict"].startswith("Check Downloads"), "no check yet: nothing is claimed")
        [g] = self.explain({}, checked=True)
        self.assertIn("may be the game's own", g["verdict"])
        asked = []

        def has(keys):
            asked.append(keys)
            return {k: k[1] != 8737 for k in keys}
        [g] = self.explain({}, checked=True, has=has)
        self.assertEqual(asked, [{(0x7F4EA230, 8737), (0x7F4EA230, 8241)}])
        self.assertIn("“Example Wait”, isn't the game's own", g["verdict"])
        self.assertEqual([f["own"] for f in g["frames"]], [False, True])
        [g] = self.explain({}, checked=True, has=lambda keys: None)
        self.assertIn("may be the game's own", g["verdict"], "no kept index: not said either way")


if __name__ == "__main__":
    unittest.main()
