"""Changes to a game's Downloads folder (custom content), each one reversible.

The tracker reads Downloads to check it (ccscan.py). This is the only code that changes it, and only when the
player clicks, with the game closed (the server checks both):
- Before the first change of a "change set", it records every file in Downloads (path, size and SHA-256).
  That record is also the load order: the game reads Downloads in alphabetical order of each path.
- "Put aside" moves a file out of Downloads into the change set's own folder in the tracker's data folder
  (<data>/Custom Content Changes/game-<n>/<set>/files/<action number>/<the same path>), copied and checked byte for byte
  before the original goes. Nothing is ever deleted outright.
- "Load last" renames a file inside Downloads (z_ in front of its name) so the game reads it after the files it
  clashes with; the change set records the old name.
- "Undo" puts back everything the set moved and takes out anything it put in, then compares Downloads with
  the record and says what differs (files you added yourself since are left alone).
- "It works" sends the set's folder (the put-aside files) to the Recycle Bin.
Each step is written to the set's state file before it's done, so a crash or power cut halfway is put
right the next time (see recover()).
"""
import errno
import hashlib
import json
import os
import shutil
import threading
import time

import ccfolder
import loadorder
import notices
import safefile
from winwords import why

ROOT_NAME = "Custom Content Changes"
UNDONE_NOTES, UNDONE_KEPT, UNDONE_MOST = "undone.json", 30 * 86400, 50   # (243) what was undone, for Tracker's changes


def sha256(path):
    h = hashlib.sha256()
    with safefile.open_shared(path) as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


HASHES_VERSION = 1


def hash_cache(data_dir, inst):
    """Where one game folder's file hashes are kept between records of its Downloads (audit CS3)."""
    return os.path.join(data_dir, f"sha256_cache-{int(inst)}.json")


def _load_hashes(cache, downloads):
    try:
        with open(cache, encoding="utf-8") as f:
            saved = json.load(f)
    except (OSError, ValueError, TypeError):
        return {}
    ok = (isinstance(saved, dict) and saved.get("v") == HASHES_VERSION and isinstance(saved.get("files"), dict)
          and saved.get("folder") == os.path.normcase(os.path.realpath(downloads)))
    return saved["files"] if ok else {}


def _save_hashes(cache, downloads, files):
    try:
        safefile.write_json(cache, {"v": HASHES_VERSION, "folder": os.path.normcase(os.path.realpath(downloads)), "files": files},
                            separators=(",", ":"))
    except (OSError, TypeError, ValueError):
        pass   # only a cache: the record itself is complete without it


def snapshot(downloads, progress=None, stop=None, cache=None):
    """Every file in Downloads, in the order the game reads them: [[path inside Downloads, size, sha256]].
    `cache`: a file (see hash_cache) keeping each file's hash with its size and modified time, so a file that
    hasn't changed isn't read again (audit CS3). A throwaway: damaged, another folder's or the wrong shape, it's
    ignored. `progress(fraction)` is told how far it's got; `stop()` returning True raises InterruptedError."""
    found = []
    got = ccfolder.reading(downloads, fresh=True)   # (phase 5.5: the shared reading, made again now, as this is the record)
    for dp, dirs, files in got.walk(dir_key=str.lower):
        found.extend(os.path.join(dp, f) for f in files)
    known = _load_hashes(cache, downloads) if cache else {}
    out, fresh = [], {}
    for k, full in enumerate(found):
        if stop and stop():
            if cache:
                _save_hashes(cache, downloads, {**known, **fresh})
            raise InterruptedError("stopped")
        if progress and k % 25 == 0:
            progress(k / max(1, len(found)))
        rel = os.path.relpath(full, downloads)
        try:
            st = got.stat(full)
            old = known.get(rel)
            if (isinstance(old, list) and len(old) == 3 and old[0] == st.st_size and old[1] == st.st_mtime_ns
                    and isinstance(old[2], str) and len(old[2]) == 64):
                digest = old[2]
            else:
                digest = sha256(full)
        except OSError:
            continue
        out.append([rel, st.st_size, digest])
        fresh[rel] = [st.st_size, st.st_mtime_ns, digest]
    if cache:
        _save_hashes(cache, downloads, fresh)
    if progress:
        progress(1.0)
    return sorted(out, key=lambda r: loadorder.key(r[0]))


def _move_checked(src, dst):
    """Move a file, copying and checking it first when it goes to another drive. The temporary copy ends in
    safefile.TEMP, so a crash never leaves something that looks finished. A copy leaves the 1 GB the game needs to
    save (audit 7.56: when Downloads is a junction to another drive, putting a lot aside copies gigabytes)."""
    import savebackup
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    # real paths: Downloads is often a junction to another drive, which Windows won't rename across (audit CC2)
    if safefile.same_volume(src, os.path.dirname(dst)):
        try:
            os.replace(src, dst)
            return
        except OSError as e:
            if e.errno != errno.EXDEV and getattr(e, "winerror", None) != 17:   # 17: not the same drive after all
                raise
    tmp = dst + safefile.TEMP
    savebackup.check_space(os.path.dirname(dst), os.path.getsize(src), "moving that file")
    shutil.copy2(src, tmp)
    if sha256(tmp) != sha256(src):
        try:
            safefile.remove_file(tmp)   # (1083: a read-only file's copy is read-only too, and that hid the message)
        except OSError:
            pass
        raise OSError("The copy didn't match the original, so nothing was moved.")
    os.replace(tmp, dst)
    try:
        safefile.remove_file(src)
    except OSError:   # (still held: the original stays where it was, and the copy goes, so the file isn't in both)
        try:
            safefile.remove_file(dst)
        except OSError:
            pass
        raise


def _tells(method):
    """(phase 5.4) After a change to a Downloads folder (done, stopped or failed part way), a change notice for it, so
    every reading of it is made again."""
    import functools

    @functools.wraps(method)
    def run(self, inst, *a, **k):
        try:
            return method(self, inst, *a, **k)
        finally:
            self._close_empty(inst)   # (2375: after one that failed, and one that found nothing to move)
            downloads = a[0] if a and isinstance(a[0], str) else k.get("downloads")
            notices.notify(notices.DOWNLOADS, folder=downloads, why=method.__name__)
    return run


def load_last_name(root, rel, others):
    """A new name for `rel` that the game reads after all of `others` (Load last), or None. See loadorder.later_name."""
    return loadorder.later_name(rel, others, lambda r: os.path.exists(os.path.join(root, r)))


def _moved_said(rels, most=5):
    """(2392) Which files had been set aside when something stopped the rest, by name, for the end of a message; "" for none."""
    if not rels:
        return ""
    names = [os.path.basename(r) for r in rels[:most]]
    more = len(rels) - len(names)
    return " Set aside: " + ", ".join(names) + (" and %d more" % more if more else "") + "."


class Changes:
    """One open change set per game folder (instance id), kept in the data folder."""

    def __init__(self, data_dir, game_open=None):
        self.root = os.path.join(data_dir, ROOT_NAME)
        self.data_dir = data_dir
        self.lock = threading.Lock()
        # (audit 7.56) asked again once Downloads is recorded and between files, not only when the button is pressed:
        # recording a big Downloads folder can take minutes, and the game may be started meanwhile
        self.game_open, self._game_checked = game_open, 0.0

    def _game_closed(self, moved=0, every=0.0):
        """Raise InterruptedError if The Sims 2 has been opened (at most every `every` seconds)."""
        if not self.game_open or time.monotonic() - self._game_checked < every:
            return
        self._game_checked = time.monotonic()
        if self.game_open():
            raise InterruptedError("Couldn't move the files: The Sims 2 was opened. " + (f"{moved} had moved already: Undo puts them back. " if moved else "Nothing was moved. ") + "Try again once the game is closed.")

    # ---------- where things are
    def _game_dir(self, inst):
        return os.path.join(self.root, f"game-{int(inst)}")

    def _open_dir(self, inst):
        try:
            sets = sorted(e.path for e in os.scandir(self._game_dir(inst))
                          if e.is_dir() and not e.name.endswith((safefile.TEMP, " (undone)")))
        except OSError:
            return None
        return sets[-1] if sets else None

    def _state(self, folder):
        with open(os.path.join(folder, "state.json"), encoding="utf-8") as f:
            return json.load(f)

    def _save(self, folder, state):
        safefile.write_json(os.path.join(folder, "state.json"), state, indent=1)

    def status(self, inst):
        """The open change set ({"made", "actions", "files", "size"...}), or None."""
        folder = self._open_dir(inst)
        if not folder:
            return None
        try:
            st = self._state(folder)
        except (OSError, ValueError):
            return None
        st["folder"] = os.path.join(folder, "files")
        return st

    def undone_sets(self, inst, since=0):
        """(Phase 3.1) The states of this game's change sets undone since then and kept on disk (folders renamed
        " (undone)": a set the Recycle Bin took isn't there to read), each with "undone_at" (its folder's date)."""
        out = [dict(x) for x in self._undone_notes(inst) if x["undone_at"] >= since]   # (243: the bin took most sets)
        noted = {x.get("made") for x in out if not x.get("part")}
        try:
            found = [e for e in os.scandir(self._game_dir(inst)) if e.is_dir() and e.name.endswith(" (undone)")]
        except OSError:
            return out
        for e in found:
            try:
                at = e.stat().st_mtime
                if at < since:
                    continue
                st = self._state(e.path)
            except (OSError, ValueError):
                continue
            if isinstance(st, dict) and st.get("made") not in noted:
                out.append(dict(st, undone_at=at))
        return out

    def _undone_notes(self, inst):
        try:
            with open(os.path.join(self._game_dir(inst), UNDONE_NOTES), encoding="utf-8") as f:
                got = json.load(f)
        except (OSError, ValueError):
            return []
        return [x for x in got if isinstance(x, dict) and isinstance(x.get("undone_at"), (int, float)) and isinstance(x.get("actions"), list)] if isinstance(got, list) else []

    def set_aside(self, path):
        """(2374) True when an open set has this file of Downloads set aside: it's out of the game, and Undo there brings it back."""
        path = os.path.normcase(os.path.realpath(path))
        try:
            games = [int(e.name[5:]) for e in os.scandir(self.root) if e.name.startswith("game-") and e.name[5:].isdigit()]
        except OSError:
            return False
        with self.lock:
            for inst in games:
                folder = self._open_dir(inst)
                try:
                    state = self._state(folder) if folder else {}
                except (OSError, ValueError):
                    continue
                for e in state.get("actions") or []:
                    if e["kind"] == "aside" and os.path.isfile(self._kept(folder, e)) \
                            and os.path.normcase(os.path.realpath(os.path.join(state["downloads"], e["rel"]))) == path:
                        return True
        return False

    def _note_undone(self, inst, made, actions, part=False):
        """(243) Keep what was undone (names only) for Tracker's changes: the set's own record goes to the Recycle Bin."""
        if not actions:
            return
        now = time.time()
        kept = [x for x in self._undone_notes(inst) if now - x["undone_at"] <= UNDONE_KEPT][-(UNDONE_MOST - 1):]
        kept.append({"made": made, "undone_at": now, "actions": [{k: a[k] for k in ("kind", "rel", "new", "reason", "at") if k in a} for a in actions],
                     **({"part": True} if part else {})})
        try:
            safefile.write_json(os.path.join(self._game_dir(inst), UNDONE_NOTES), kept)
        except OSError:   # a line in a list: never the reason an Undo fails
            pass

    # ---------- changes
    def _start(self, inst, downloads, progress=None, stop=None):
        folder = self._open_dir(inst)
        if folder:
            return folder, self._state(folder)
        made = time.time()
        folder = os.path.join(self._game_dir(inst), time.strftime("%Y-%m-%d %H.%M.%S", time.localtime(made)))
        work = folder + safefile.TEMP
        # the record first: a Stop while it's made leaves nothing behind, and nothing has moved yet
        files = snapshot(downloads, progress, stop, hash_cache(self.data_dir, inst))
        os.makedirs(work, exist_ok=True)
        safefile.write_json(os.path.join(work, "snapshot.json"), {"downloads": downloads, "made": made, "files": files})
        state = {"made": made, "downloads": downloads, "actions": [], "pending": None, "asked_after": None}
        safefile.write_json(os.path.join(work, "state.json"), state, indent=1)
        os.replace(work, folder)   # the set only exists once its record of Downloads is complete
        return folder, state

    def _close_empty(self, inst):
        """(2375) A change that failed before anything moved leaves no open set: the page has nothing to undo in one, and
        "Find the problem file" waited for it to be finished. (A file that wouldn't move has its empty folder in the set already.)"""
        with self.lock:
            try:
                folder = self._open_dir(inst)
                state = self._state(folder) if folder else None
                if state and not state["actions"] and not state.get("pending") and not state.get("undoing") \
                        and not [f for at, _, fs in os.walk(folder) for f in fs
                                 if not f.endswith(safefile.TEMP) and (at != folder or f not in ("state.json", "snapshot.json"))]:
                    shutil.rmtree(folder)
            except (OSError, ValueError, KeyError, TypeError):   # (what went wrong first is what's said)
                pass

    @_tells
    def put_aside(self, inst, downloads, rels, reason="", progress=None, stop=None):
        """Move these files (paths inside Downloads) into the change set. Returns how many moved.
        `progress(fraction, text)`; `stop()` is honoured while Downloads is being recorded, before anything moves
        (InterruptedError). Once files start moving, it stops between files only if the game is opened or the
        drive runs short of space; every file moved is in the set, so Undo puts it back."""
        import ccscan
        with self.lock:
            folder, state = self._start(inst, downloads, progress and (lambda f: progress(0.9 * f, "Recording every file in Downloads first, so Undo can put it all back")), stop)
            self._game_closed()
            moved, gone = 0, []
            for k, rel in enumerate(rels):
                try:
                    self._game_closed(moved, every=1.0)
                except InterruptedError as e:
                    raise InterruptedError(str(e) + _moved_said(gone)) from None
                if progress:
                    progress(0.9 + 0.1 * k / max(1, len(rels)), "Moving the files")
                full = ccscan.file_in(downloads, rel)
                if full:
                    try:
                        self._aside(folder, state, full, os.path.relpath(full, os.path.realpath(downloads)), reason)
                    except ValueError as e:   # not enough space for a copy to another drive (7.56)
                        if moved:
                            raise ValueError(f"{e} {moved} file{'s were' if moved > 1 else ' was'} set aside first: Undo puts {'them' if moved > 1 else 'it'} back.{_moved_said(gone)}") from None
                        raise
                    except OSError as e:   # (2392: which file it was, and which had moved before it)
                        e.set_aside, e.stuck = _moved_said(gone), os.path.basename(rel)
                        raise
                    moved += 1
                    gone.append(rel)
            return moved

    def _aside(self, folder, state, full, rel, reason, then=None):
        # Each put-aside file gets a folder of its own (files/<action number>/<path>): the same file can be
        # put aside twice in one set (updated twice, or updated and then put aside), and the first copy,
        # the original, must never be overwritten.
        # `then`: the step pending once this one is done (install's), saved together so no crash falls between them.
        kept = os.path.join("files", str(len(state["actions"]) + 1), rel)
        entry = {"kind": "aside", "rel": rel, "kept": kept, "sha256": sha256(full), "size": os.path.getsize(full),
                 "reason": reason, "at": time.time()}
        state["pending"] = entry   # written first: a crash halfway is finished by recover()
        self._save(folder, state)
        try:
            _move_checked(full, os.path.join(folder, kept))
        except BaseException:
            if os.path.exists(full) and not os.path.exists(os.path.join(folder, kept)):
                state["pending"] = None   # nothing moved (audit P9: no step left pending for recover())
                self._save(folder, state)
            raise
        state["actions"].append(entry)
        state["pending"] = then
        self._save(folder, state)

    def _put_back(self, folder, state, rel, target):
        """(Phase 7 item 9) An update that didn't go in: the file it set aside goes back to `target` and its step is
        dropped, so Downloads never stays without it (a game saved meanwhile would lose it on every Sim using it).
        Leaves it set aside (Undo still brings it back) if it can't be moved."""
        last = state["actions"][-1] if state["actions"] else None
        if not last or last.get("kind") != "aside" or os.path.normcase(last["rel"]) != os.path.normcase(rel) or os.path.exists(target):
            return False
        kept = self._kept(folder, last)
        try:
            if sha256(kept) != last["sha256"]:
                return False
            _move_checked(kept, target)
        except (OSError, ValueError):
            return False
        state["actions"].pop()
        return True

    @staticmethod
    def _kept(folder, entry):
        """Where a put-aside file is kept in the set (sets opened before v6.48 kept it at files/<path>)."""
        return os.path.join(folder, entry.get("kept") or os.path.join("files", entry["rel"]))

    @_tells
    def install(self, inst, downloads, src, rel, reason="", kinds=(".package",)):
        """Copy a new file into Downloads at `rel` (an update, or a new file of one). A file already there is
        put aside first, so Undo brings it back. Returns the path inside Downloads.
        The new file is copied in under a temporary name and checked before the old one is set aside, so a copy
        that fails (the download gone, the disk full, a mismatch) leaves the old file where it was (audit P9). The
        copy leaves the 1 GB the game needs to save (rule SV3).
        `kinds`: what it may be (2372: a zip the Mod archive kept goes back as the zip it was)."""
        import savebackup
        if not safefile.plain_relative(rel):   # a network path is never looked up (readiness review)
            raise ValueError("That isn't a place for a package inside Downloads.")
        root = os.path.realpath(downloads)
        target = os.path.realpath(os.path.join(root, rel))
        if os.path.commonpath([root, target]) != root or target == root or not target.lower().endswith(tuple(kinds)):
            raise ValueError("That isn't a place for a package inside Downloads.")
        rel = os.path.relpath(target, root)
        with self.lock:
            folder, state = self._start(inst, downloads)
            self._game_closed()
            savebackup.check_space(os.path.dirname(target), os.path.getsize(src), "putting that file into Downloads")
            entry = {"kind": "install", "rel": rel, "sha256": sha256(src), "reason": reason, "at": time.time()}
            state["pending"] = entry   # written first: recover() removes a half-made copy
            self._save(folder, state)
            os.makedirs(os.path.dirname(target), exist_ok=True)
            tmp = target + safefile.TEMP
            try:
                shutil.copy2(src, tmp)
                if sha256(tmp) != entry["sha256"]:
                    raise ValueError("The copy didn't match the download, so it wasn't installed. Nothing was changed.")
            except BaseException:
                if os.path.exists(tmp):
                    os.remove(tmp)
                state["pending"] = None
                self._save(folder, state)
                raise
            replaced = os.path.exists(target)
            try:
                if replaced:
                    self._aside(folder, state, target, rel, "replaced by an update", then=entry)
                os.replace(tmp, target)
            except BaseException as e:
                if os.path.exists(tmp):
                    os.remove(tmp)
                state["pending"] = None
                if replaced and not os.path.exists(target):
                    self._put_back(folder, state, rel, target)   # (the old one back in Downloads at once: audit 20 Dec)
                self._save(folder, state)
                if replaced and not os.path.exists(target) and isinstance(e, OSError):
                    raise ValueError(f"Couldn't put the new {os.path.basename(target)} in: Windows wouldn't allow it. The old "
                                     "one was set aside first: Undo brings it back.") from e
                if replaced and isinstance(e, OSError):
                    raise ValueError(f"Couldn't put the new {os.path.basename(target)} in: {why(e)}. "
                                     "The old one is still there, as it was.") from e
                raise
            state["actions"].append(entry)
            state["pending"] = None
            self._save(folder, state)
            return rel

    @_tells
    def take_back(self, inst, since, note=True):
        """(Phase 7 item 9) Take back the open set's steps from number `since` on, newest first: an update with
        several files that couldn't all go in leaves none of them, and the files they replaced back where they were.
        (8.37, item 20) Also a message's Undo, which takes back only its own steps, renames included.
        A file changed since is left as it is (and its step kept, so Undo still sees it). With no step left the set
        closes, as Undo closes it (241). `note`: list it in Tracker's changes as undone. Returns how many were taken back."""
        with self.lock:
            folder = self._open_dir(inst)
            if not folder:
                return 0
            state = self._state(folder)
            downloads, back, taken = state["downloads"], 0, []
            while len(state["actions"]) > max(0, since):
                n = len(state["actions"]) - 1
                entry = state["actions"][n]
                target = os.path.join(downloads, entry["rel"])
                if entry["kind"] == "install":
                    if os.path.exists(target) and sha256(target) != entry["sha256"]:
                        break
                    if os.path.exists(target):
                        _move_checked(target, os.path.join(folder, "taken back", str(n), entry["rel"]))
                elif entry["kind"] == "aside":
                    kept = self._kept(folder, entry)
                    if os.path.exists(target) or not os.path.exists(kept):
                        break
                    _move_checked(kept, target)
                elif entry["kind"] == "rename":   # (8.37, item 20) its old name back, if it's still as the tracker left it
                    now = os.path.join(downloads, entry["new"])
                    if not os.path.exists(now) or os.path.exists(target) or sha256(now) != entry["sha256"]:
                        break
                    _move_checked(now, target)
                else:
                    break
                taken.insert(0, state["actions"].pop())
                self._save(folder, state)
                back += 1
            if note and taken:
                self._note_undone(inst, taken[0].get("at") or state.get("made"), taken, part=True)
            if back and not state["actions"]:
                try:
                    self._drop(folder, state)
                except ValueError:   # its folder is open in a window: everything is back, and the page shows no empty set
                    pass
            return back

    @_tells
    def rename(self, inst, downloads, rel, new_rel, reason=""):
        """Give a file in Downloads a new name (Load last). Undo gives it its old name back. Returns the new path."""
        if not (safefile.plain_relative(rel) and safefile.plain_relative(new_rel)):
            raise ValueError("That isn't a custom content file in Downloads.")
        root = os.path.realpath(downloads)
        src = os.path.realpath(os.path.join(root, rel))
        dst = os.path.realpath(os.path.join(root, new_rel))
        for p in (src, dst):
            if os.path.commonpath([root, p]) != root or p == root or not p.lower().endswith(".package"):
                raise ValueError("That isn't a custom content file in Downloads.")
        if not os.path.isfile(src) or os.path.exists(dst):
            raise ValueError("That file has moved, or the new name is taken. Check again first.")
        rel, new_rel = os.path.relpath(src, root), os.path.relpath(dst, root)
        with self.lock:
            folder, state = self._start(inst, downloads)
            self._game_closed()
            if os.path.exists(dst):   # (audit 7.56: a file given that name while Downloads was recorded isn't overwritten)
                raise ValueError("That file has moved, or the new name is taken. Check again first.")
            entry = {"kind": "rename", "rel": rel, "new": new_rel, "sha256": sha256(src), "reason": reason, "at": time.time()}
            state["pending"] = entry   # written first: a crash halfway is finished by recover()
            self._save(folder, state)
            try:
                _move_checked(src, dst)
            except BaseException:
                if os.path.exists(src) and not os.path.exists(dst):
                    state["pending"] = None   # (2375: nothing moved, so no step is left pending)
                    self._save(folder, state)
                raise
            state["actions"].append(entry)
            state["pending"] = None
            self._save(folder, state)
            return new_rel

    def _drop(self, folder, state):
        """A set with everything back closes: its folder to the Recycle Bin, or kept as " (undone)" if that can't be.
        Returns True if the bin took it."""
        import hoodversions
        try:
            hoodversions.shorten(folder)   # (2370)
            hoodversions.recycle(folder)
            return True
        except ValueError:   # in use, or no Recycle Bin: every file is back, so the set closes anyway (audit P9)
            self._close_undone(folder, state)
            return False

    @_tells
    def undo(self, inst, progress=None, note=True):
        """Put back everything the open set moved, then compare Downloads with its record.
        Returns {"restored": n, "differences": [...]} and closes the set (its folder goes to the Recycle Bin).
        `progress(fraction, text)`. There's no Stop: halfway, Downloads would be neither as it was nor as it is.
        `note`: list it in Tracker's changes as undone (not a round of finding the troublemaker)."""
        with self.lock:
            folder = self._open_dir(inst)
            if not folder:
                return {"restored": 0, "differences": []}
            state = self._state(folder)
            downloads = state["downloads"]
            restored = 0
            state["undoing"] = time.time()   # a crash halfway leaves this mark: the page offers to finish (I-CC3)
            self._save(folder, state)
            for n in range(len(state["actions"]) - 1, -1, -1):
                if progress:
                    progress(0.5 * (len(state["actions"]) - n) / len(state["actions"]), "Putting the files back")
                # (Phase 7 item 9) asked again between files, as setting them aside does: an Undo of many files on
                # another drive takes minutes, and the game reads Downloads once it's started
                if self.game_open and time.monotonic() - self._game_checked >= 1.0:
                    self._game_checked = time.monotonic()
                    if self.game_open():
                        raise InterruptedError(f"Couldn't finish Undo: The Sims 2 was opened. {restored} file{'' if restored == 1 else 's'} "
                                               "had been put back. Close the game, then press Undo again to finish.")
                entry = state["actions"][n]   # n in the paths below: one file changed twice keeps both copies (CC4)
                if entry["kind"] == "install":   # taken out again (kept in the set, not deleted)
                    target = os.path.join(downloads, entry["rel"])
                    if os.path.exists(target) and sha256(target) == entry["sha256"]:
                        _move_checked(target, os.path.join(folder, "installed, then undone", str(n), entry["rel"]))
                        restored += 1
                elif entry["kind"] == "rename":   # its old name back, if it's still as the tracker left it
                    now, was = os.path.join(downloads, entry["new"]), os.path.join(downloads, entry["rel"])
                    if os.path.exists(now) and not os.path.exists(was) and sha256(now) == entry["sha256"]:
                        _move_checked(now, was)
                        restored += 1
                elif entry["kind"] == "aside":
                    kept = self._kept(folder, entry)
                    target = os.path.join(downloads, entry["rel"])
                    if not os.path.exists(kept):
                        continue
                    if os.path.exists(target):
                        if sha256(target) == entry["sha256"]:
                            continue          # already back
                        _move_checked(target, os.path.join(folder, "replaced on undo", str(n), entry["rel"]))
                    _move_checked(kept, target)
                    restored += 1
            with open(os.path.join(folder, "snapshot.json"), encoding="utf-8") as f:
                before = {r[0].lower(): r for r in json.load(f)["files"]}
            now = {r[0].lower(): r for r in snapshot(downloads, progress and (lambda f: progress(0.5 + 0.5 * f, "Comparing Downloads with how it was")),
                                                      cache=hash_cache(self.data_dir, inst))}
            archived = {e["rel"].lower() for e in state["actions"] if e.get("archived")}
            diffs = [f"{before[k][0]} is {'in the Mod Archive' if k in archived else 'missing'}" for k in sorted(set(before) - set(now))]
            diffs += [f"{now[k][0]} is new (added since; left as it is)" for k in sorted(set(now) - set(before))]
            diffs += [f"{now[k][0]} has changed" for k in sorted(set(now) & set(before)) if now[k][2] != before[k][2]]
            if os.path.isdir(os.path.join(folder, "replaced on undo")):
                diffs.append("Files that were in the way are kept in " + os.path.join(folder + " (undone)", "replaced on undo"))
                self._close_undone(folder, state)
            elif not self._drop(folder, state):
                diffs.append("The change set's folder couldn't go to the Recycle Bin, so it's kept in "
                             + folder + " (undone). You can delete it yourself.")
            if note:
                self._note_undone(inst, state.get("made"), state["actions"])
            return {"restored": restored, "differences": diffs}

    def _close_undone(self, folder, state):
        """Close an undone set by renaming its folder " (undone)", kept as it is."""
        state["closed"] = "undone"
        self._save(folder, state)
        try:
            os.replace(folder, folder + " (undone)")
        except OSError:
            raise ValueError("Every file is back in Downloads, but Windows wouldn't let the tracker close the change "
                             "set's folder. Close any window showing it, then press Undo again to finish.") from None

    def confirm(self, inst, keep=None):
        """Everything works: the set closes and its put-aside files go to the Recycle Bin, except any that
        `keep(entry, path)` keeps for good first (moving them out; see modarchive.py). Returns how many it kept."""
        import hoodversions
        with self.lock:
            folder = self._open_dir(inst)
            if not folder:
                return None
            kept, state = 0, self._state(folder)
            if keep:
                for entry in state["actions"]:
                    path = self._kept(folder, entry) if entry["kind"] == "aside" else ""
                    if path and os.path.isfile(path) and keep(entry, path):
                        kept += 1
                        entry["archived"] = True   # (noted: if the set can't go to the Recycle Bin, Undo says where it is)
                        self._save(folder, state)   # (2369: after each, so one that fails doesn't lose where the others are)
            moved = hoodversions.shorten(folder)
            if moved:   # (2393: noted first. If the Recycle Bin won't have the set it stays open, and Undo has to find them)
                for entry in state["actions"]:
                    if entry["kind"] == "aside":
                        was = os.path.normcase(os.path.relpath(self._kept(folder, entry), folder))
                        entry["kept"] = moved.get(was, entry.get("kept") or os.path.join("files", entry["rel"]))
                self._save(folder, state)
            hoodversions.recycle(folder)
            return kept

    def mark_asked(self, inst, run_start):
        """The after-play question was answered "later" for this game run: ask again after the next one."""
        with self.lock:
            folder = self._open_dir(inst)
            if folder:
                state = self._state(folder)
                state["asked_after"] = run_start
                self._save(folder, state)

    @_tells
    def recover(self, inst):
        """At start: finish a move a crash cut short (its file is in Downloads, the set or both)."""
        with self.lock:
            folder = self._open_dir(inst)
            if not folder:
                return None
            state = self._state(folder)
            if state.get("undoing"):   # an Undo cut short: half-copied files go; Undo itself is finished from the page
                for n, e in enumerate(state["actions"]):
                    for half in (os.path.join(state["downloads"], e["rel"]) + safefile.TEMP,
                                 os.path.join(folder, "installed, then undone", str(n), e["rel"]) + safefile.TEMP,
                                 os.path.join(folder, "replaced on undo", str(n), e["rel"]) + safefile.TEMP):
                        if os.path.exists(half):
                            os.remove(half)
            entry = state.get("pending")
            if not entry:
                return None
            if entry["kind"] == "rename":   # a rename cut short: done if the file is under its new name
                was, now = os.path.join(state["downloads"], entry["rel"]), os.path.join(state["downloads"], entry["new"])
                if os.path.exists(now + safefile.TEMP):
                    os.remove(now + safefile.TEMP)
                if os.path.exists(now) and sha256(now) == entry["sha256"]:
                    if os.path.exists(was) and sha256(was) == entry["sha256"]:
                        os.remove(was)    # copied across a junction but the original not yet removed
                    state["actions"].append(entry)
                state["pending"] = None
                self._save(folder, state)
                return entry["rel"]
            if entry["kind"] == "install":   # a copy into Downloads cut short: its half-made file goes
                target = os.path.join(state["downloads"], entry["rel"])
                if os.path.exists(target + safefile.TEMP):
                    os.remove(target + safefile.TEMP)
                if os.path.exists(target) and sha256(target) == entry["sha256"]:
                    state["actions"].append(entry)
                elif not os.path.exists(target):   # the old one set aside, the new one not in: the old one back (item 9)
                    self._put_back(folder, state, entry["rel"], target)
                state["pending"] = None
                self._save(folder, state)
                return entry["rel"]
            src = os.path.join(state["downloads"], entry["rel"])
            kept = self._kept(folder, entry)
            # src + TEMP: an update's checked copy, waiting for this file to be set aside (only install makes it)
            updating = os.path.exists(src + safefile.TEMP)
            for half in (kept + safefile.TEMP, src + safefile.TEMP):
                if os.path.exists(half):
                    os.remove(half)
            if os.path.exists(kept) and sha256(kept) == entry["sha256"]:
                if os.path.exists(src) and sha256(src) == entry["sha256"]:
                    os.remove(src)    # the copy is safe: finish the move
                # a different file there now (put back by the player since the crash) is theirs: left alone (CC3)
                state["actions"].append(entry)
                if updating and not os.path.exists(src):   # (item 9: set aside for an update that never went in: back)
                    self._put_back(folder, state, entry["rel"], src)
            state["pending"] = None
            self._save(folder, state)
            return entry["rel"]
