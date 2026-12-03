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


def scan_downloads(folder):
    """What a Downloads folder holds: {"files", "size", "parts": {key: [file names]}, "unreadable"}."""
    out = {"folder": folder, "exists": os.path.isdir(folder), "files": 0, "size": 0, "parts": {}, "unreadable": 0}
    if not out["exists"]:
        return out
    for dp, _, fn in os.walk(folder):
        for f in fn:
            if not f.lower().endswith(".package"):
                continue
            path = os.path.join(dp, f)
            out["files"] += 1
            try:
                out["size"] += os.path.getsize(path)
                with open(path, "rb") as fh:
                    if fh.read(4) != b"DBPF":   # damaged, or not a Sims 2 package at all
                        out["unreadable"] += 1
                        continue
                for e in face3d._package_index(path):
                    if e[0] == face3d.T_GZPS:
                        out["parts"].setdefault((e[1], e[2]), []).append(os.path.relpath(path, folder))
            except (OSError, ValueError, IndexError):
                out["unreadable"] += 1
    return out


def check(hood_dir, location, game, names=None, progress=None):
    """Custom content in one neighbourhood. `game` = (parts, groups) from GameParts.ready().
    `names` = {guid: (first, last)}. Returns a summary for the page."""
    parts, groups = game
    dl = scan_downloads(os.path.join(location, "Downloads"))
    missing, using, checked = [], 0, 0
    import sims2data
    chars = sorted(os.listdir(os.path.join(hood_dir, "Characters")) if os.path.isdir(os.path.join(hood_dir, "Characters")) else [])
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
            "checked": checked, "sims_using_cc": using, "missing": missing}
