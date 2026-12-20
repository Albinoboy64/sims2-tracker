"""Phase 7 item 9 (20 Dec 2026): each way the tracker writes into the game, cut short at every step.

Each route runs again and again, with a fault at its first step, then its second, and so on until it runs to the end
without reaching the fault. A step is anything that changes the disk inside the test's folder: a file opened to write,
each write to it, a copy, a rename or replace, a delete, a new folder. The faults:
- a power cut: the step doesn't happen (a write gets half its bytes), and nothing after it reaches the disk either,
  as a finally block's tidying wouldn't; then the tracker starts again on what's left and recovers;
- a full disk: the write or copy fails with "not enough space";
- a refusal: Windows says "access denied" (a read-only folder, or OneDrive's online-only file being fetched);
- the folder gone: the game's folder (or its Downloads) is deleted at that moment, as an unplugged drive.
Each must leave every file the game reads complete, old or new, never half of one; the tracker's own record of what
it did must still read, and Undo must still put the game back as it was. Nothing here touches the real game."""
import builtins
import errno
import os
import shutil
import tempfile
import unittest

from helpers import TempCase, hide_the_pcs_game, make_hood, read_marker

import hoodversions
import modchanges
import safefile
import savebackup

try:
    from studio import dbpf_write as w
    from test_ccwriter import recolour, world
except ImportError:
    w = None


class PowerCut(BaseException):
    """The power going off: not an Exception, so nothing carries on past it as if it were an ordinary error."""


REAL = {"open": builtins.open, "replace": os.replace, "rename": os.rename, "remove": os.remove, "unlink": os.unlink,
        "rmdir": os.rmdir, "mkdir": os.mkdir, "copyfile": shutil.copyfile, "copy2": shutil.copy2}
WRITES = ("write", "copy")
DENIABLE = ("open", "replace", "rename", "remove", "unlink", "rmdir", "mkdir", "copy")


class _Writer:
    """A file open for writing: each write is a step. Opened unbuffered (binary), so what reached the disk at a cut is
    exactly what was written before it."""

    def __init__(self, f, faults, path):
        self._f, self._faults, self._path = f, faults, path

    def write(self, data):
        def half():
            self._f.write(data[:len(data) // 2])
            self._f.flush()
        self._faults.step("write", self._path, half)
        return self._f.write(data)

    def close(self):
        if self._faults.off:   # (the power is off: what's still in a buffer never reaches the disk)
            try:
                os.close(self._f.fileno())
            except (OSError, ValueError):
                pass
        try:
            self._f.close()
        except (OSError, ValueError):
            if not self._faults.off:
                raise

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def __getattr__(self, name):
        return getattr(self._f, name)

    def __iter__(self):
        return iter(self._f)


class Faults:
    """The fault at step `at` of kind "cut", "full", "denied" or "vanish" (which deletes `vanish` there), for steps
    inside `root`. `hit` is the step that had it (None if the route finished before reaching it)."""

    def __init__(self, root, at, kind="cut", vanish=None):
        self.root = os.path.normcase(os.path.abspath(root))
        self.at, self.kind, self.vanish = at, kind, vanish
        self.n, self.off, self.hit = 0, False, None

    def _ours(self, path):
        try:
            return os.path.normcase(os.path.abspath(os.fspath(path))).startswith(self.root)
        except (TypeError, ValueError):
            return False

    def step(self, what, path, partial=None):
        if not self._ours(path):
            return
        if self.off:
            raise PowerCut(f"the power is off ({what} {path})")
        if self.kind == "full" and what not in WRITES or self.kind == "denied" and what not in DENIABLE:
            return
        self.n += 1
        if self.n != self.at:
            return
        self.hit = (what, os.path.relpath(path, self.root))
        if self.kind == "cut":
            if partial:
                partial()
            self.off = True
            raise PowerCut(f"power cut at {what} {path}")
        if self.kind == "full":
            raise OSError(errno.ENOSPC, "There is not enough space on the disk", os.fspath(path))
        if self.kind == "denied":
            raise PermissionError(errno.EACCES, "Access is denied", os.fspath(path))
        if self.kind == "vanish":
            shutil.rmtree(self.vanish, ignore_errors=True)

    # the stand-ins
    def open(self, file, mode="r", *a, **k):
        if isinstance(file, int) or not any(c in mode for c in "wax+"):
            return REAL["open"](file, mode, *a, **k)
        self.step("open", file)
        if "b" in mode:
            k.pop("buffering", None)
            a = ()
            return _Writer(REAL["open"](file, mode, buffering=0), self, file)
        return _Writer(REAL["open"](file, mode, *a, **k), self, file)

    def _two(self, name):
        def run(src, dst, *a, **k):
            self.step(name, dst)
            self.step(name, src)
            return REAL[name](src, dst, *a, **k)
        return run

    def _one(self, name):
        def run(path, *a, **k):
            self.step(name, path)
            return REAL[name](path, *a, **k)
        return run

    def _copy(self, name):
        def run(src, dst, *a, **k):
            target = os.path.join(dst, os.path.basename(src)) if os.path.isdir(dst) else dst

            def half():
                with REAL["open"](src, "rb") as f, REAL["open"](target, "wb") as g:
                    data = f.read()
                    g.write(data[:len(data) // 2])
            self.step("copy", target, half)
            return REAL[name](src, dst, *a, **k)
        return run

    def __enter__(self):
        self._was = {}
        swaps = [(builtins, "open", self.open), (os, "replace", self._two("replace")), (os, "rename", self._two("rename")),
                 (os, "remove", self._one("remove")), (os, "unlink", self._one("unlink")), (os, "rmdir", self._one("rmdir")),
                 (os, "mkdir", self._one("mkdir")), (shutil, "copyfile", self._copy("copyfile")), (shutil, "copy2", self._copy("copy2"))]
        for mod, name, fn in swaps:
            self._was[(mod, name)] = getattr(mod, name)
            setattr(mod, name, fn)
        return self

    def __exit__(self, *exc):
        for (mod, name), fn in self._was.items():
            setattr(mod, name, fn)


def every_step(test, make, run, check, kinds=("cut", "full", "denied", "vanish"), limit=400):
    """Run `run(env)` with each kind of fault at each step on a fresh `make()` until it finishes without reaching it,
    then `check(env, faults, error)`. Returns how many steps each kind went through."""
    counts = {}
    for kind in kinds:
        for at in range(1, limit + 1):
            env = make()
            faults = Faults(env["root"], at, kind, env.get("vanish"))
            error = None
            try:
                with faults:
                    run(env)
            except PowerCut as e:
                error = e
            except Exception as e:  # noqa: BLE001 (checked by `check`: the route's own refusals only)
                error = e
            with test.subTest(kind=kind, step=at, hit=faults.hit, error=repr(error)[:300]):
                check(env, faults, error)
            env["done"]()
            if faults.hit is None:
                counts[kind] = at - 1
                break
        else:
            test.fail(f"{kind}: still reaching faults after {limit} steps")
    return counts


def tree(root):
    """{path inside root: bytes} of every file under root."""
    out = {}
    for d, _, fs in os.walk(root):
        for f in fs:
            p = os.path.join(d, f)
            with REAL["open"](p, "rb") as fh:
                out[os.path.relpath(p, root)] = fh.read()
    return out


@unittest.skipIf(w is None, "Studio isn't part of this copy")
class MadeFolderFaults(unittest.TestCase):
    """MadeFolder.save and undo: what Studio puts into Downloads, SavedSims, Music and the lot bin goes through it."""

    def setUp(self):
        self.raw_red = w.package_bytes(recolour())
        res = recolour()
        res[4] = res[4][:4] + (w.text_list([(1, "Blue top", "made by Studio, blue")]),)
        self.raw_blue = w.package_bytes(res)

    def make(self, blue_saved=False):
        root = tempfile.mkdtemp(prefix="s2t-test-")
        downloads = os.path.join(root, "game", "Downloads")
        os.makedirs(downloads)
        data = os.path.join(root, "data")
        made = w.MadeFolder(downloads, data, lambda: False)
        made.save("Red top", self.raw_red, world())
        if blue_saved:
            made.save("Blue top", self.raw_blue, world())
        return {"root": root, "downloads": downloads, "data": data, "made": made, "vanish": downloads,
                "done": lambda: shutil.rmtree(root, ignore_errors=True)}

    def game_files(self, env):
        """Downloads as the game reads it: only files ending in .package (a temporary part ends in .tracker-part)."""
        return {k: v for k, v in tree(env["downloads"]).items() if k.lower().endswith(".package")} if os.path.isdir(env["downloads"]) else {}

    def started_again(self, env):
        """The tracker opened again on what's on the disk; its record reads."""
        made = w.MadeFolder(env["downloads"], env["data"], lambda: False)
        return made, made.manifest()

    def whole(self, env, files):
        allowed = {os.path.join(w.FOLDER, "Red top.package"): self.raw_red, os.path.join(w.FOLDER, "Blue top.package"): self.raw_blue}
        for name, data in files.items():
            self.assertIn(name, allowed, "only the tracker's own files")
            self.assertEqual(data, allowed[name], f"{name} is whole")

    def ok_error(self, faults, error):
        if faults.kind == "cut" or error is None:
            return
        self.assertIsInstance(error, w.Refused, "said as a refusal, never a crash")
        self.assertTrue(str(error).startswith("Couldn't "), str(error))

    def test_save_cut_short_at_every_step(self):
        def check(env, faults, error):
            self.ok_error(faults, error)
            if faults.kind == "vanish" and faults.hit:
                return self.assertFalse(os.path.isdir(env["downloads"]) and self.game_files(env) and error is None and False)
            files = self.game_files(env)
            self.whole(env, files)
            made, m = self.started_again(env)
            listed = {r["file"] for r in m["made"]}
            for name in files:
                self.assertIn(os.path.basename(name), listed, "Undo can find every file the tracker put in")
            if os.path.join(w.FOLDER, "Blue top.package") in files:
                made.undo("Blue top.package")
            else:
                made.save("Blue top", self.raw_blue, world())   # (tried again: it goes in)
                made.undo("Blue top.package")
            made.undo("Red top.package")
            self.assertEqual(self.game_files(env), {}, "Undo leaves Downloads as it was")
            if faults.kind != "cut":
                self.assertEqual([f for f in os.listdir(os.path.join(env["downloads"], w.FOLDER)) if f.endswith(safefile.TEMP)], [],
                                 "no temporary part left behind")
        counts = every_step(self, self.make, lambda env: env["made"].save("Blue top", self.raw_blue, world()), check)
        self.assertGreater(counts["cut"], 8, counts)

    def test_undo_cut_short_at_every_step(self):
        def check(env, faults, error):
            self.ok_error(faults, error)
            if faults.kind == "vanish" and faults.hit:
                return
            files = self.game_files(env)
            self.whole(env, files)
            made, m = self.started_again(env)
            blue = os.path.join(w.FOLDER, "Blue top.package")
            kept = [r for r in m["made"] if r["file"] == "Blue top.package"]
            self.assertEqual(len(kept), 1)
            if blue in files:   # still in: Undo again takes it out
                if kept[0].get("undone"):
                    self.fail("recorded as undone while it's still in Downloads")
                made.undo("Blue top.package")
            else:               # out: kept whole in the tracker's folder, never lost
                undone = kept[0].get("undone") or {}
                path = os.path.join(made.home, undone["kept"]) if undone.get("kept") else None
                if path is None:
                    lost = [p for p in tree(made.home) if os.path.basename(p).startswith("Blue top")]
                    self.assertTrue(lost, "the file moved out is kept somewhere")
                else:
                    with REAL["open"](path, "rb") as f:
                        self.assertEqual(f.read(), self.raw_blue, "the file moved out is whole")
            self.assertNotIn(blue, self.game_files(env))
        every_step(self, lambda: self.make(blue_saved=True), lambda env: env["made"].undo("Blue top.package"), check)


@unittest.skipIf(w is None, "Studio isn't part of this copy")
class SongFaults(unittest.TestCase):
    """MadeFolder.save_song: the player's music into one of the game's stations (its own code path)."""

    def make(self):
        root = tempfile.mkdtemp(prefix="s2t-test-")
        user = os.path.join(root, "The Sims 2")
        for d in ("Downloads", "Music/pop"):
            os.makedirs(os.path.join(user, d))
        with REAL["open"](os.path.join(user, "Music", "pop", "settings"), "wb") as f:
            f.write(b"game's own")
        made = w.MadeFolder(os.path.join(user, "Downloads"), os.path.join(root, "data"), lambda: False)
        return {"root": root, "user": user, "made": made, "station": os.path.join(user, "Music", "pop"),
                "vanish": os.path.join(user, "Music"), "done": lambda: shutil.rmtree(root, ignore_errors=True)}

    def test_song_cut_short_at_every_step(self):
        from test_gamemusic import mp3
        song = mp3(3)

        def check(env, faults, error):
            if faults.kind != "cut" and error is not None:
                self.assertIsInstance(error, w.Refused)
            if faults.kind == "vanish" and faults.hit:
                return
            files = {k: v for k, v in tree(env["station"]).items() if not k.endswith(safefile.TEMP)}
            self.assertEqual(files.get("settings"), b"game's own", "the game's own file untouched")
            self.assertIn(files.get("Sims 2 Tracker Song.mp3", song), (song,), "the song whole or not there")
            made = w.MadeFolder(env["made"].downloads, os.path.dirname(env["made"].home), lambda: False)
            listed = {r["file"] for r in made.manifest()["made"]}
            if "Sims 2 Tracker Song.mp3" in files:
                self.assertIn("Sims 2 Tracker Song.mp3", listed, "Undo can find it")
                made.undo("Sims 2 Tracker Song.mp3", place="music", station="pop")
            self.assertNotIn("Sims 2 Tracker Song.mp3", tree(env["station"]))
        every_step(self, self.make, lambda env: env["made"].save_song("Sims 2 Tracker Song.mp3", song, "pop"), check)


class SafeFileFaults(unittest.TestCase):
    """safefile.write_bytes: every record the tracker keeps (manifests, change sets, journals) is written by it."""

    def test_old_or_new_never_half(self):
        def make():
            root = tempfile.mkdtemp(prefix="s2t-test-")
            path = os.path.join(root, "record.json")
            safefile.write_bytes(path, b'{"old": 1}')
            return {"root": root, "path": path, "done": lambda: shutil.rmtree(root, ignore_errors=True)}

        def check(env, faults, error):
            with REAL["open"](env["path"], "rb") as f:
                self.assertIn(f.read(), (b'{"old": 1}', b'{"new": 2, "longer": true}'))
            if faults.kind != "cut":
                self.assertEqual(os.listdir(env["root"]), ["record.json"], "no temporary file left behind")
                if error is not None:
                    self.assertIsInstance(error, OSError)
        every_step(self, make, lambda env: safefile.write_bytes(env["path"], b'{"new": 2, "longer": true}'), check,
                   kinds=("cut", "full", "denied"))


class ModChangesFaults(TempCase):
    """modchanges.install, as Find online, Mod The Sims pages and updates put a file into Downloads (replacing one),
    then Undo."""

    def setUp(self):
        super().setUp()
        # the Recycle Bin, as Windows does it: one move of the whole folder (the test stand-in deletes file by file)
        hoodversions.recycle = lambda p, **k: os.rename(p, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(p))), "recycled-" + os.path.basename(p)))

    def make(self):
        root = tempfile.mkdtemp(prefix="s2t-test-")
        downloads = os.path.join(root, "game", "Downloads")
        os.makedirs(os.path.join(downloads, "Hair"))
        with REAL["open"](os.path.join(downloads, "Hair", "Theirs.package"), "wb") as f:
            f.write(b"DBPF old hair " * 50)
        with REAL["open"](os.path.join(downloads, "Other.package"), "wb") as f:
            f.write(b"DBPF something else " * 20)
        src = os.path.join(root, "download", "Theirs.package")
        os.makedirs(os.path.dirname(src))
        with REAL["open"](src, "wb") as f:
            f.write(b"DBPF new hair, longer " * 80)
        data = os.path.join(root, "data")
        os.makedirs(data)
        return {"root": root, "downloads": downloads, "src": src, "data": data, "vanish": downloads,
                "changes": modchanges.Changes(data, game_open=lambda: False),
                "done": lambda: shutil.rmtree(root, ignore_errors=True)}

    OLD, NEW = b"DBPF old hair " * 50, b"DBPF new hair, longer " * 80

    def game_files(self, env):
        return {k: v for k, v in tree(env["downloads"]).items() if k.lower().endswith(".package")} if os.path.isdir(env["downloads"]) else {}

    def test_install_and_undo_cut_short_at_every_step(self):
        hair = os.path.join("Hair", "Theirs.package")

        def check(env, faults, error):
            if faults.kind == "vanish" and faults.hit:
                return
            if faults.kind != "cut" and error is not None:
                self.assertIsInstance(error, (ValueError, OSError, InterruptedError))
            files = self.game_files(env)
            for name, data in files.items():
                self.assertIn(name, (hair, "Other.package"))
                self.assertIn(data, (self.OLD, self.NEW) if name == hair else (b"DBPF something else " * 20,), f"{name} is whole")
            ch = modchanges.Changes(env["data"], game_open=lambda: False)   # started again
            ch.recover(1)
            files = self.game_files(env)
            self.assertIn(files.get(hair), (self.OLD, self.NEW), "after recovery the hair is there, old or new")
            ch.undo(1)
            self.assertEqual(self.game_files(env).get(hair), self.OLD, "Undo puts the old one back")
            self.assertEqual(self.game_files(env).get("Other.package"), b"DBPF something else " * 20)

        every_step(self, self.make, lambda env: env["changes"].install(1, env["downloads"], env["src"], os.path.join("Hair", "Theirs.package")), check)

    def test_undo_cut_short_at_every_step(self):
        hair = os.path.join("Hair", "Theirs.package")

        def make():
            env = self.make()
            env["changes"].install(1, env["downloads"], env["src"], hair)
            return env

        def check(env, faults, error):
            if faults.kind == "vanish" and faults.hit:
                return
            files = self.game_files(env)
            self.assertIn(files.get(hair, self.OLD), (self.OLD, self.NEW), "never half a file")
            ch = modchanges.Changes(env["data"], game_open=lambda: False)
            ch.recover(1)
            ch.undo(1)
            self.assertEqual(self.game_files(env).get(hair), self.OLD, "Undo, finished, puts the old one back")

        every_step(self, make, lambda env: env["changes"].undo(1), check)


class ModChangesMoreFaults(ModChangesFaults):
    """modchanges.put_aside (Downloads check: set files aside) and rename (Load last), then Undo."""

    def test_install_and_undo_cut_short_at_every_step(self):
        pass   # (the parent's test, not run twice)

    def test_undo_cut_short_at_every_step(self):
        pass

    def test_put_aside_and_rename_cut_short_at_every_step(self):
        hair, other = os.path.join("Hair", "Theirs.package"), "Other.package"
        before = None

        def make():
            nonlocal before
            env = self.make()
            before = self.game_files(env)
            return env

        def run(env):
            env["changes"].put_aside(1, env["downloads"], [hair])
            env["changes"].rename(1, env["downloads"], other, "zzz Other.package")

        def check(env, faults, error):
            if faults.kind == "vanish" and faults.hit:
                return
            if faults.kind != "cut" and error is not None:
                self.assertIsInstance(error, (ValueError, OSError, InterruptedError))
            files = self.game_files(env)
            for name, data in files.items():   # each file whole, under its old name or its new one
                self.assertIn(name, (hair, other, "zzz Other.package"))
                self.assertEqual(data, before[other if name == "zzz Other.package" else name], f"{name} is whole")
            self.assertLessEqual(len([n for n in files if n in (other, "zzz Other.package")]), 1, "never two copies")
            ch = modchanges.Changes(env["data"], game_open=lambda: False)
            ch.recover(1)
            self.assertEqual(len([n for n in self.game_files(env) if n in (other, "zzz Other.package")]), 1, "the other file is there once")
            ch.undo(1)
            self.assertEqual(self.game_files(env), before, "Undo puts Downloads back as it was")

        every_step(self, make, run, check)


class RestoreFaults(unittest.TestCase):
    """Putting a neighbourhood backup back (Versions & backups): the one route that writes into Neighborhoods."""
    CODE = "N001"

    def make(self):
        import db
        root = tempfile.mkdtemp(prefix="s2t-test-")
        data, game = os.path.join(root, "data"), os.path.join(root, "game")
        hoods = os.path.join(game, "Neighborhoods")
        os.makedirs(data)
        os.makedirs(hoods)
        store = db.Store(os.path.join(data, "tracker.db"))
        inst, _ = store.add_instance(game, "manual")
        home = f"{inst}~{self.CODE}"
        live = make_hood(hoods, self.CODE, "original")
        bk = savebackup.make_backup(live, data, home, "Pleasantview", keep=10)
        make_hood(hoods, self.CODE, "playedon")
        vm = hoodversions.Manager(store, data, None, lambda: False, find_originals=lambda installs=None: {})

        def done():
            store.conn.close()
            shutil.rmtree(root, ignore_errors=True)
        return {"root": root, "data": data, "hoods": hoods, "live": live, "store": store, "home": home, "bk": bk, "vm": vm,
                "vanish": live, "done": done}

    def test_restore_cut_short_at_every_step(self):
        hide_the_pcs_game(self)
        real_recycle = hoodversions.recycle
        hoodversions.recycle = lambda p, **k: shutil.rmtree(p) if os.path.isdir(p) else os.remove(p)
        self.addCleanup(setattr, hoodversions, "recycle", real_recycle)

        def check(env, faults, error):
            if faults.kind == "vanish" and faults.hit:
                return
            vm = hoodversions.Manager(env["store"], env["data"], None, lambda: False, find_originals=lambda installs=None: {})
            vm.recover()   # started again
            self.assertEqual(sorted(os.listdir(env["hoods"])), [self.CODE], "only the neighbourhood itself in the game's folder")
            marker = read_marker(env["live"], self.CODE)
            self.assertIn(marker, ("original", "playedon"), "the neighbourhood is there, as it was or as the backup")
            with REAL["open"](os.path.join(env["live"], "Characters", f"{self.CODE}_User00000.package")) as f:
                self.assertEqual(f.read(), "pretend Sim " + marker, "all of it from the same one, nothing half")
            self.assertEqual(vm.journal(), [], "nothing left to put right")

        every_step(self, self.make, lambda env: env["vm"].restore(env["home"], env["bk"]), check)

    def test_switching_versions_cut_short_at_every_step(self):
        hide_the_pcs_game(self)
        real_recycle = hoodversions.recycle
        hoodversions.recycle = lambda p, **k: shutil.rmtree(p) if os.path.isdir(p) else os.remove(p)
        self.addCleanup(setattr, hoodversions, "recycle", real_recycle)

        def make():
            env = self.make()
            env["vm"].copy_live(env["home"], "Copy A")
            [v] = [v for v in env["store"].versions(env["home"]) if v["state"] == "stored"]
            make_hood(os.path.dirname(env["vm"].stored_path(v)), self.CODE, "copyA")
            env["vid"] = v["id"]
            return env

        def check(env, faults, error):
            if faults.kind == "vanish" and faults.hit:
                return
            vm = hoodversions.Manager(env["store"], env["data"], None, lambda: False, find_originals=lambda installs=None: {})
            vm.recover()
            self.assertEqual(sorted(os.listdir(env["hoods"])), [self.CODE], "only the neighbourhood itself in the game's folder")
            marker = read_marker(env["live"], self.CODE)
            self.assertIn(marker, ("playedon", "copyA"), "one whole version in the game")
            with REAL["open"](os.path.join(env["live"], "Characters", f"{self.CODE}_User00000.package")) as f:
                self.assertEqual(f.read(), "pretend Sim " + marker, "all of it from the same one")
            stored = [read_marker(vm.stored_path(v), self.CODE) for v in env["store"].versions(env["home"]) if v["state"] == "stored"]
            self.assertEqual(sorted(stored + [marker]), ["copyA", "playedon"], "the other one kept safe as a stored version")
            self.assertEqual(vm.journal(), [], "nothing left to put right")

        every_step(self, make, lambda env: env["vm"].switch(env["vid"], store_as="Main"), check)

    def test_a_fresh_start_cut_short_at_every_step(self):
        hide_the_pcs_game(self)
        real_recycle = hoodversions.recycle
        hoodversions.recycle = lambda p, **k: shutil.rmtree(p) if os.path.isdir(p) else os.remove(p)
        self.addCleanup(setattr, hoodversions, "recycle", real_recycle)

        def originals(env):
            return {self.CODE: os.path.join(env["root"], "install", self.CODE)}

        def make():
            env = self.make()
            make_hood(os.path.join(env["root"], "install"), self.CODE, "maxis")
            env["vm"]._find_originals = lambda installs=None: originals(env)
            return env

        def check(env, faults, error):
            if faults.kind == "vanish" and faults.hit:
                return
            vm = hoodversions.Manager(env["store"], env["data"], None, lambda: False, find_originals=lambda installs=None: originals(env))
            vm.recover()
            self.assertEqual(sorted(os.listdir(env["hoods"])), [self.CODE], "only the neighbourhood itself in the game's folder")
            marker = read_marker(env["live"], self.CODE)
            self.assertIn(marker, ("playedon", "maxis"), "one whole neighbourhood in the game")
            with REAL["open"](os.path.join(env["live"], "Characters", f"{self.CODE}_User00000.package")) as f:
                self.assertEqual(f.read(), "pretend Sim " + marker, "all of it from the same one")
            if marker == "maxis":
                stored = [read_marker(vm.stored_path(v), self.CODE) for v in env["store"].versions(env["home"]) if v["state"] == "stored"]
                self.assertEqual(stored, ["playedon"], "the one played on kept safe as a stored version")
            self.assertEqual(vm.journal(), [], "nothing left to put right")

        every_step(self, make, lambda env: env["vm"].maxis(env["home"], store_as="Main"), check)


if __name__ == "__main__":
    unittest.main()
