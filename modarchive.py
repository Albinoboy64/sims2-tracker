"""Keeping custom content safe for good (the player decides what goes).

- The Mod Archive (<data>/Custom Content Archive): a mod put aside and then confirmed ("everything works")
  is only sent to the Recycle Bin when it can be downloaded again (its Mod The Sims page still offers it).
  Anything else (from another site, of unknown origin, or from a page that's gone) is kept here for good,
  with where it came from, until the player deletes it. Files are stored by their SHA-256, so the same mod
  is never kept twice; each game still lists it with its own place in Downloads.
- Mod-list backups (<data>/Custom Content Backups/game-<n>/<date>/): the list of every file in Downloads
  in load order, with sizes, SHA-256 and where each came from, and (if the player chose it) a zip of the
  files themselves. Kept until the player deletes them; "put back what's missing" brings back files from
  one (through a change set, so it can be undone).
"""
import json
import logging
import os
import shutil
import threading
import time
import zipfile

import modchanges
import safefile
import savebackup


log = logging.getLogger("tracker")


def _same_drive(a, b):
    return safefile.same_volume(a, b)

ARCHIVE = "Custom Content Archive"
BACKUPS = "Custom Content Backups"


class Archive:
    def __init__(self, data_dir):
        self.root = os.path.join(data_dir, ARCHIVE)
        self.lock = threading.Lock()

    def _index(self):
        """The list, to change it: raises when it's there but can't be read (never written over then)."""
        return safefile.read_list(os.path.join(self.root, "index.json"), [], "the Mod Archive's list")

    def _shown(self):
        """The list, to show it."""
        try:
            return self._index()
        except safefile.Unreadable as e:
            log.warning("%s", e)
            return []

    def _save(self, items):
        os.makedirs(self.root, exist_ok=True)
        safefile.write_json(os.path.join(self.root, "index.json"), items, indent=1)

    def list(self, inst=None):
        items = self._shown()
        return [dict(e, path=self._file(e)) for e in items if inst is None or e.get("game") == inst]

    def _file(self, e):
        """Where an entry's bytes are kept: one copy per SHA-256, under the name it was first kept as ("file")."""
        return os.path.join(self.root, e["sha256"][:2], e["sha256"], e.get("file") or e["name"])

    def add(self, inst, src, rel, source=None, reason=""):
        """Keep this file for good (moved here). Returns its entry. Each game has its own entry (with its own path
        inside Downloads and source); the same bytes kept for two games are stored once."""
        digest = modchanges.sha256(src)
        name = os.path.basename(rel)
        with self.lock:
            items = self._index()
            same = [e for e in items if e["sha256"] == digest]
            mine = next((e for e in same if e.get("game") == inst), None)
            dest = os.path.join(self.root, digest[:2], digest, name)
            kept = next((e for e in same if self._sound(e)), None)   # (read again: this one goes next)
            if kept and mine:
                safefile.remove_file(src)   # already kept: the same bytes, under the name it was first kept as
                return mine
            if kept:                    # kept for another game: listed for this one too, the bytes stored once
                entry = {"id": f"{digest[:16]}-{int(inst)}", "sha256": digest, "name": name, "file": kept.get("file") or kept["name"],
                         "rel": rel, "size": kept["size"], "game": inst, "at": time.time(), "source": source or None, "reason": reason}
                self._save(items + [entry])
                safefile.remove_file(src)   # (2369: one marked read-only too)
                return entry
            # its kept copy has gone (or it's new): keep this one, and other games' entries point at it
            items = [e for e in items if e is not mine]
            for e in items:
                if e["sha256"] == digest:
                    e["file"] = name
            if not _same_drive(src, self.root):   # a copy, not just a rename: keep the space the game needs
                savebackup.check_space(self.root, os.path.getsize(src), "keeping this mod in the Mod Archive")
            modchanges._move_checked(src, dest)
            entry = {"id": digest[:16] if not any(e["id"] == digest[:16] for e in items) else f"{digest[:16]}-{int(inst)}", "sha256": digest, "name": name, "rel": rel, "size": os.path.getsize(dest), "game": inst,
                     "at": time.time(), "source": source or None, "reason": reason}
            items.append(entry)
            try:
                self._save(items)
            except BaseException:
                modchanges._move_checked(dest, src)   # not listed, so not kept: put it back where it was
                raise
            return entry

    def _sound(self, entry):
        """Whether an entry's kept file is there and still what was kept."""
        try:
            return modchanges.sha256(self._file(entry)) == entry["sha256"]
        except OSError:
            return False

    def get(self, item_id):
        return next((e for e in self.list() if e["id"] == item_id), None)

    def delete(self, item_id):
        """Send a kept mod to the Recycle Bin and forget it."""
        import hoodversions
        with self.lock:
            items = self._index()
            entry = next((e for e in items if e["id"] == item_id), None)
            if not entry:
                return False
            left = [e for e in items if e["id"] != item_id]
            if not any(e["sha256"] == entry["sha256"] for e in left):   # another game still keeps the same bytes
                hoodversions.recycle(os.path.join(self.root, entry["sha256"][:2], entry["sha256"]))
            self._save(left)
            return True


class Backups:
    def __init__(self, data_dir):
        self.root = os.path.join(data_dir, BACKUPS)
        self.data_dir = data_dir

    def _dir(self, inst):
        return os.path.join(self.root, f"game-{int(inst)}")

    def make(self, inst, downloads, sources=None, with_files=False, progress=None, stop=None):
        """A new backup of Downloads: its list (load order, sizes, SHA-256, sources) and, if asked, the files.
        `progress(fraction)`; `stop()` returning True ends it (InterruptedError) with nothing left behind (audit CS5)."""
        made = time.time()
        stem = name = time.strftime("%Y-%m-%d %H.%M.%S", time.localtime(made))
        k = 1
        while os.path.exists(os.path.join(self._dir(inst), name)) or os.path.exists(os.path.join(self._dir(inst), name + safefile.TEMP)):
            k += 1   # another backup in the same second (audit CC8)
            name = f"{stem} ({k})"
        work = os.path.join(self._dir(inst), name + safefile.TEMP)
        share = 0.3 if with_files else 1.0   # hashing, then (with the files) zipping them
        files = modchanges.snapshot(downloads, progress and (lambda f: progress(share * f)), stop,
                                    modchanges.hash_cache(self.data_dir, inst))
        if with_files:   # the zip can be as big as the mods themselves: keep the space the game needs
            savebackup.check_space(self.root, sum(r[1] for r in files), "a copy of your mods")
        os.makedirs(work, exist_ok=True)
        try:
            self._fill(work, downloads, files, sources, with_files, made, progress and (lambda f: progress(share + (1 - share) * f)), stop)
            os.replace(work, os.path.join(self._dir(inst), name))
        except BaseException:
            shutil.rmtree(work, ignore_errors=True)   # nothing half-made is left behind
            raise
        return self.info(inst, name)

    @staticmethod
    def _fill(work, downloads, files, sources, with_files, made, progress, stop=None):
        listing = {"made": made, "downloads": downloads, "files": files, "sources": sources or {}, "with_files": bool(with_files)}
        safefile.write_json(os.path.join(work, "list.json"), listing, indent=1)
        if with_files:
            with zipfile.ZipFile(os.path.join(work, "files.zip"), "w", zipfile.ZIP_DEFLATED, compresslevel=1, strict_timestamps=False) as z:   # (2361: a zip can't hold a date before 1980, so it gets that one)
                total, done = sum(r[1] for r in files) or 1, 0
                for rel, size, _ in files:
                    if stop and stop():
                        raise InterruptedError("stopped")
                    z.write(os.path.join(downloads, rel), rel.replace(os.sep, "/"))
                    done += size
                    if progress:
                        progress(done / total)

    def info(self, inst, name):
        folder = os.path.join(self._dir(inst), name)
        with open(os.path.join(folder, "list.json"), encoding="utf-8") as f:
            listing = json.load(f)
        z = os.path.join(folder, "files.zip")
        return {"name": name, "made": listing["made"], "count": len(listing["files"]), "with_files": os.path.isfile(z),
                "size": os.path.getsize(z) if os.path.isfile(z) else 0, "mods_size": sum(r[1] for r in listing["files"])}

    def list(self, inst):
        try:
            names = sorted((e.name for e in os.scandir(self._dir(inst)) if e.is_dir() and not e.name.endswith(safefile.TEMP)), reverse=True)
        except OSError:
            return []
        out = []
        for n in names:
            try:
                out.append(self.info(inst, n))
            except (OSError, ValueError, KeyError):
                continue
        return out

    def _folder(self, inst, name):
        if not isinstance(name, str) or not safefile.plain_relative(name):   # (before Windows looks: "\\\\pc\\share" would be asked for)
            raise ValueError("That saved mod list isn't there.")
        folder = os.path.join(self._dir(inst), name)
        if os.path.dirname(os.path.realpath(folder)) != os.path.realpath(self._dir(inst)) or not os.path.isfile(os.path.join(folder, "list.json")):
            raise ValueError("That saved mod list isn't there.")
        return folder

    def missing(self, inst, name, downloads):
        """Files in a backup that aren't in Downloads now (or differ): [[path inside Downloads, size, sha256]]."""
        with open(os.path.join(self._folder(inst, name), "list.json"), encoding="utf-8") as f:
            listing = json.load(f)
        now = {r[0].lower(): r[2] for r in modchanges.snapshot(downloads, cache=modchanges.hash_cache(self.data_dir, inst))}
        return [r for r in listing["files"] if now.get(r[0].lower()) != r[2]]

    def extract(self, inst, name, rels, dest):
        """{path inside Downloads: extracted file} for these files from a backup's zip (checked against its list)."""
        folder = self._folder(inst, name)
        with open(os.path.join(folder, "list.json"), encoding="utf-8") as f:
            listed = json.load(f)["files"]
        sums, sizes = {r[0]: r[2] for r in listed}, {r[0]: r[1] for r in listed}
        out = {}
        unknown = [rel for rel in rels if rel not in sums]   # checked against the list before anything is written (C1)
        if unknown:
            raise ValueError(f"{unknown[0]} isn't in that copy, so nothing was put back.")
        with zipfile.ZipFile(os.path.join(folder, "files.zip")) as z:
            names = set(z.namelist())
            gone = [rel for rel in rels if rel.replace(os.sep, "/") not in names]
            if gone:
                raise ValueError(f"{gone[0]} is missing from that copy's zip, so nothing was put back.")
            # the whole lot first, so it never stops halfway and always leaves the 1 GB the game needs (audit P9, SV3)
            savebackup.check_space(dest, sum(max(int(sizes.get(rel) or 0), z.getinfo(rel.replace(os.sep, "/")).file_size)
                                             for rel in rels), "unpacking those files")
            for rel in rels:
                target = os.path.join(dest, str(len(out)), os.path.basename(rel))
                os.makedirs(os.path.dirname(target), exist_ok=True)
                with z.open(rel.replace(os.sep, "/")) as src, open(target, "wb") as dst:
                    shutil.copyfileobj(src, dst)
                if modchanges.sha256(target) != sums.get(rel):
                    raise ValueError(f"{rel} in that copy is damaged, so nothing was put back.")
                out[rel] = target
        return out

    def delete(self, inst, name):
        import hoodversions
        hoodversions.recycle(self._folder(inst, name))
