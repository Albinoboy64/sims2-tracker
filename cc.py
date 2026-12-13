"""Custom content check (read-only).

Sims' hair, clothes and accessories are listed in their character files as "property sets" (GZPS),
by group and instance. The game's own parts are in its install; custom content goes in the
Downloads folder next to the Neighborhoods folder. A part found in neither is missing custom
content: in game, that Sim shows something else (or nothing) in its place.

Checked on save copies (2026-12-01): with no Downloads folder, every part 1,374 Sims use was found
in the install except 22 that the game's own townies still list but no pack contains; those all use
a group the game's own parts use, so only parts from groups the game never uses count as custom.
"""
import json
import os
import threading
import time

import ccfolder
import dbpf
import discovery
import face3d
import safefile

PARTS_VERSION = 1
RECHECK = 600   # seconds between looks at the game's packages for one that was added or patched
LOCAL_GROUP = 0xFFFFFFFF   # a part stored in the Sim's own file


class GameParts:
    """Every part (GZPS) the installed game has, cached in the data folder and read again only when
    the install changes (a pack added or updated)."""

    def __init__(self, data_dir):
        self.cache = os.path.join(data_dir, "parts_index.json")
        self.parts, self.groups = None, None
        self._lock = threading.Lock()
        self._sig, self._checked = None, 0.0

    @staticmethod
    def _packages():
        out = []
        for root in discovery.game_folders(discovery.game_installs()):
            for dp, _, fn in os.walk(root):
                low = dp.lower().split(os.sep)
                # the game's own data, not its template neighborhoods (those are saves, not parts)
                if "tsdata" not in low or "neighborhoods" in low or "neighborhoodtemplate" in low:
                    continue
                out += [os.path.join(dp, f) for f in fn if f.lower().endswith(".package")]
        return sorted(out)

    def ready(self, progress=None):
        with self._lock:
            # the game's packages are looked at again every 10 minutes, so a pack added or patched while the tracker
            # runs is noticed (audit CC7)
            if self.parts is not None and time.time() - self._checked < RECHECK:
                return self.parts, self.groups
            pkgs = self._packages()
            sig = face3d.Install._sig(pkgs)
            self._checked = time.time()
            if self.parts is not None and sig == self._sig:
                return self.parts, self.groups
            self._sig = sig
            try:
                with open(self.cache, encoding="utf-8") as f:
                    c = json.load(f)
                if c.get("version") == PARTS_VERSION and c.get("sig") == sig:
                    self.parts = {tuple(int(x, 16) for x in k.split(":")) for k in c["parts"]}
                    self.groups = {int(g, 16) for g in c["groups"]}
                    return self.parts, self.groups
            except (OSError, ValueError, KeyError):
                pass
            parts = set()
            for k, p in enumerate(pkgs):
                if progress and k % 20 == 0:
                    progress(k / max(len(pkgs), 1))
                try:
                    parts.update((e[1], e[2]) for e in face3d._package_index(p) if e[0] == face3d.T_GZPS)
                except (OSError, ValueError, IndexError):
                    continue
            groups = {g for g, _ in parts}
            try:   # a cache that can't be written is read again next time; the check goes on (audit CC7)
                safefile.write_json(self.cache, {"version": PARTS_VERSION, "sig": sig, "parts": ["%08x:%08x" % k for k in sorted(parts)],
                                                 "groups": ["%08x" % g for g in sorted(groups)]})
            except OSError:
                pass
            self.parts, self.groups = parts, groups
            return parts, groups


# What scan_downloads read from each package, by Downloads folder: {folder: {path: (size, mtime, keys or None)}}.
# Only the latest look at each folder is kept (a few folders at most), so it never grows past what's on disk.
_DL_SEEN, _DL_LOCK, _DL_FOLDERS = {}, threading.Lock(), 8


def scan_downloads(folder, progress=None):
    """What a Downloads folder holds: {"files", "size", "parts": {key: [file names]}, "unreadable"}.
    A file whose size and modified time haven't changed since the last look isn't read again (audit CS4).
    `progress(fraction)` is told how far it's got."""
    out = {"folder": folder, "exists": os.path.isdir(folder), "files": 0, "size": 0, "parts": {}, "unreadable": 0}
    if not out["exists"]:
        return out
    got = ccfolder.reading(folder)   # (phase 5.5: the shared reading of the folder)
    paths = [p for p in got.files() if p.lower().endswith(".package")]
    key = os.path.normcase(os.path.realpath(folder))
    with _DL_LOCK:
        seen = dict(_DL_SEEN.get(key, {}))
    now = {}
    for n, path in enumerate(paths):
        if progress and n % 50 == 0:
            progress(n / max(1, len(paths)))
        out["files"] += 1
        try:
            st = got.stat(path)
        except OSError:
            out["unreadable"] += 1
            continue
        out["size"] += st.st_size
        old = seen.get(path)
        if old and old[0] == st.st_size and old[1] == st.st_mtime_ns:
            keys = old[2]
        else:
            try:
                with safefile.open_shared(path) as fh:
                    def read(o, n, fh=fh):
                        fh.seek(o)
                        return fh.read(n)
                    try:   # (the game's own rules: a package it won't open is unreadable, research G8)
                        entries = dbpf.read_index(read, os.fstat(fh.fileno()).st_size, bad_entry="skip")[0]
                    except dbpf.Damaged:
                        entries = None           # damaged, or not a Sims 2 package at all
                keys = [(e[1], e[2]) for e in entries if e[0] == face3d.T_GZPS] if entries is not None else None
            except (OSError, ValueError, IndexError):
                out["unreadable"] += 1
                continue                         # not kept: it may be readable next time
        now[path] = (st.st_size, st.st_mtime_ns, keys)
        if keys is None:
            out["unreadable"] += 1
            continue
        for k in keys:
            out["parts"].setdefault(k, []).append(os.path.relpath(path, folder))
    with _DL_LOCK:
        _DL_SEEN.pop(key, None)
        _DL_SEEN[key] = now
        while len(_DL_SEEN) > _DL_FOLDERS:
            _DL_SEEN.pop(next(iter(_DL_SEEN)))
    return out


def check(hood_dir, location, game, names=None, progress=None, dl_progress=None):
    """Custom content in one neighbourhood. `game` = (parts, groups) from GameParts.ready().
    `names` = {guid: (first, last)}. Returns a summary for the page. `dl_progress(fraction)` while Downloads is
    read, `progress(fraction)` while each Sim is checked."""
    parts, groups = game
    # no game parts at all: the install wasn't found, and every part would count as custom (audit P9)
    no_game = not parts
    dl = scan_downloads(os.path.join(location, "Downloads"), dl_progress)
    missing, using, checked = [], 0, 0
    import sims2data
    chars = [] if no_game else sorted(os.listdir(os.path.join(hood_dir, "Characters")) if os.path.isdir(os.path.join(hood_dir, "Characters")) else [])
    for k, f in enumerate(chars):
        if progress and k % 10 == 0:
            progress(k / max(len(chars), 1))
        if not f.lower().endswith(".package"):
            continue
        path = os.path.join(hood_dir, "Characters", f)
        try:
            refs = {tuple(int(x, 16) for x in k.split(":")) for k in face3d.character_info(path)["hair"]}
        except (OSError, ValueError, IndexError):
            continue
        checked += 1
        custom = [k for k in refs if k not in parts and k[0] != LOCAL_GROUP and k[0] not in groups]
        if not custom:
            continue
        using += 1
        gone = [k for k in custom if k not in dl["parts"]]
        if gone:
            guid, known = sims2data.CHARACTERS.who(path)
            nm = (names or {}).get(guid) or known
            missing.append({"guid": "%08x" % guid if guid is not None else "", "file": f,
                            "name": " ".join(x for x in (nm or ()) if x) or f, "parts": ["%08x:%08x" % k for k in sorted(gone)]})
    dupes = {k: v for k, v in dl["parts"].items() if len(set(v)) > 1}
    return {"downloads": {"folder": dl["folder"], "exists": dl["exists"], "files": dl["files"], "size": dl["size"],
                          "parts": len(dl["parts"]), "unreadable": dl["unreadable"],
                          "duplicates": len(dupes), "duplicate_files": sorted({f for v in dupes.values() for f in v})[:20]},
            "checked": checked, "sims_using_cc": using, "missing": missing, "no_game": no_game,
            "note": NO_GAME if no_game else ""}


NO_GAME = "The tracker couldn't find where The Sims 2 is installed, so it can't tell which parts are missing."
