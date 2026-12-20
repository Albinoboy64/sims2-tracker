"""Which Sims and lots depend on each custom content file (read-only).

Before a mod is put aside, the tracker says who would notice:
- Sims: a character file lists the parts (GZPS, by group and instance) the Sim wears, in every outfit;
  a part that comes from a Downloads file means that Sim uses it (see cc.py).
- Lots: each lot file has an object table (type "objt", 0x6F626A74). Every entry starts with the
  object's ID (the GUID in its OBJD), then its name, then the same ID again. Checked on Riverblossom Hills
  (2026-12-01): the table lists every kind of object the lot has loaded (166-177 a lot), the game's
  controllers and menu items included, and some kinds every lot loads (a Seasons "Holiday Roast" is in
  all 35), so it doesn't prove an object is there now; it may have been sold since. The placed objects'
  own records (0xFA1C39F7) don't point into the table in any simple way. So a custom object found in a
  lot's table is reported as "on the lot, or was": for a warning before taking a file out, the safe side.
"""
import os
import re
import struct
import threading

import face3d
import safefile
from ccscan import T

T_GZPS, T_OBJD = T["GZPS"], T["OBJD"]
T_OBJT = 0x6F626A74   # a lot's object list ("objt")

# Each character file's parts, kept between checks: {path: ((time, size), parts)}. Reading every Sim's file took
# 5 s of a 5.6 s Downloads check on a Legacy save folder with 2,568 of them, each time (Phase 7, 20 Dec); now only
# files changed since are read. Files no longer there are dropped at each check, so it stays the size of the saves.
# With `keep` (a file in the tracker's own folder) it lasts from one start to the next too.
_PARTS, _PARTS_LOCK, _LOADED = {}, threading.Lock(), set()


def _load(keep):
    if not keep or keep in _LOADED:
        return
    _LOADED.add(keep)
    try:
        import json
        with open(keep, encoding="utf-8") as f:
            got = json.load(f)
        if got.get("v") != 1:
            return
        kept = {p: ((int(t), int(n)), frozenset((int(g), int(i)) for g, i in parts)) for p, (t, n, parts) in got["files"].items()}
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return   # (none yet, or unreadable: read the files again)
    with _PARTS_LOCK:
        for p, v in kept.items():
            _PARTS.setdefault(p, v)


def _save(keep):
    with _PARTS_LOCK:
        files = {p: [t, n, sorted(parts)] for p, ((t, n), parts) in _PARTS.items()}
    try:
        safefile.write_json(keep, {"v": 1, "files": files})
    except OSError:
        pass   # (only a quicker next check lost)


def _sim_parts(path, fresh):
    """The (group, instance) of every part a character file lists, read again only when the file has changed."""
    st = os.stat(path)
    sign = (st.st_mtime_ns, st.st_size)
    with _PARTS_LOCK:
        kept = _PARTS.get(path)
    if kept and kept[0] == sign:
        return kept[1]
    parts = frozenset(tuple(int(x, 16) for x in k.split(":")) for k in face3d.character_info(path)["hair"])
    with _PARTS_LOCK:
        _PARTS[path] = (sign, parts)
    fresh.append(path)
    return parts


def downloads_index(folder):
    """{"parts": {(group, instance): [file]}, "objects": {guid: [(file, name)]}} for a Downloads folder."""
    from dbpf import qfs_decompress
    parts, objects = {}, {}
    import ccfolder   # (phase 5.5: the shared reading of the folder)
    for dp, _, fn in ccfolder.reading(folder).walk():
        for f in fn:
            if not f.lower().endswith(".package"):
                continue
            path = os.path.join(dp, f)
            rel = os.path.relpath(path, folder)
            try:
                entries = face3d._package_index(path)
                with safefile.open_shared(path) as fh:
                    for t, g, i, i2, off, size, comp in entries:
                        if t == T_GZPS:
                            parts.setdefault((g, i), []).append(rel)
                        elif t == T_OBJD:
                            fh.seek(off)
                            raw = fh.read(size)
                            d = qfs_decompress(raw, 0x80) if comp else raw[:0x80]
                            if len(d) >= 0x60:
                                guid = struct.unpack_from("<I", d, 0x5C)[0]
                                if guid:
                                    objects.setdefault(guid, []).append((rel, d[:64].split(b"\0")[0].decode("latin1", "replace")))
            except (OSError, ValueError, IndexError, struct.error):
                continue
    return {"parts": parts, "objects": objects}


def _lot_names(hood_dir, prefix):
    """{lot id: lot name} from the neighbourhood file (empty if it can't be read)."""
    try:
        import hoodmap
        import sims2data
        return {lot["id"]: lot["name"] for lot in hoodmap.read_map(sims2data.hood_file(hood_dir) or os.path.join(hood_dir, f"{prefix}_Neighborhood.package"))["lots"]}
    except Exception:  # noqa: BLE001 - a lot's name is a nicety
        return {}


def _found(d, guid_bytes):
    """(GUID bytes, owners) of each GUID that appears at least twice in a lot's object list (d.count(g) >= 2).
    Many GUIDs (a whole Downloads folder's objects): one pass over the list, not one per GUID (audit CS3). Counted
    the way bytes.count counts (no overlapping matches of one GUID), so both ways find the same."""
    if len(guid_bytes) <= 32:
        return [(gb, owners) for gb, owners in guid_bytes.items() if d.count(gb) >= 2]
    count, after = {}, {}
    for k in range(len(d) - 3):
        b = d[k:k + 4]
        if b in guid_bytes and k >= after.get(b, 0):
            count[b] = count.get(b, 0) + 1
            after[b] = k + 4
    return [(gb, owners) for gb, owners in guid_bytes.items() if count.get(gb, 0) >= 2]


def dependents(location, index, hood_names=None, keep=None):
    """{Downloads file: {"sims": [(neighbourhood, Sim)], "lots": [(neighbourhood, lot, object)]}} for every
    neighbourhood in a game's save folder. `hood_names` maps a neighbourhood folder to its name; `keep` is a file
    in the tracker's own folder where each Sim's parts are kept for the next check."""
    from dbpf import qfs_decompress
    import sims2data
    out = {}
    hoods = os.path.join(location, "Neighborhoods")
    try:
        folders = sorted(d for d in os.listdir(hoods) if os.path.isdir(os.path.join(hoods, d)))
    except OSError:
        return out
    guid_bytes = {struct.pack("<I", g): owners for g, owners in index["objects"].items()}
    seen, fresh = set(), []
    _load(keep)
    for code in folders:
        hood_dir = os.path.join(hoods, code)
        hood = (hood_names or {}).get(code) or code
        chars = os.path.join(hood_dir, "Characters")
        if index["parts"] and os.path.isdir(chars):
            for f in sorted(os.listdir(chars)):
                if not f.lower().endswith(".package"):
                    continue
                path = os.path.join(chars, f)
                seen.add(path)
                try:
                    refs = _sim_parts(path, fresh)
                    who = None
                    for key in refs:
                        for rel in index["parts"].get(key, []):
                            if who is None:
                                who = " ".join(x for x in (sims2data.CHARACTERS.who(path)[1] or ()) if x) or f
                            entry = out.setdefault(rel, {"sims": [], "lots": []})
                            if (hood, who) not in entry["sims"]:
                                entry["sims"].append((hood, who))
                except (OSError, ValueError, IndexError, KeyError, struct.error):
                    continue
        lots_dir = os.path.join(hood_dir, "Lots")
        if guid_bytes and os.path.isdir(lots_dir):
            names = None
            for f in sorted(os.listdir(lots_dir)):
                if not f.lower().endswith(".package"):
                    continue
                path = os.path.join(lots_dir, f)
                try:
                    with safefile.open_shared(path) as fh:   # (a lot in the save: shared, so the game can still save it)
                        for t, g, i, i2, off, size, comp in face3d._package_index(path):
                            if t != T_OBJT:
                                continue
                            fh.seek(off)
                            raw = fh.read(size)
                            d = qfs_decompress(raw) if comp else raw
                            for gb, owners in _found(d, guid_bytes):   # an entry starts and ends with the object's ID
                                    if names is None:
                                        names = _lot_names(hood_dir, code)
                                    m = re.search(r"_lot(\d+)\.package$", f, re.I)   # any letter case (audit WC2)
                                    lot_id = int(m.group(1)) if m else None
                                    lot = names.get(lot_id) or f"Lot {lot_id}"
                                    for rel, obj in owners:
                                        entry = out.setdefault(rel, {"sims": [], "lots": []})
                                        if (hood, lot, obj) not in entry["lots"]:
                                            entry["lots"].append((hood, lot, obj))
                except (OSError, ValueError, IndexError, struct.error):
                    continue
    under = os.path.join(hoods, "")
    with _PARTS_LOCK:   # (Sims gone from this game's saves: forgotten)
        gone = [k for k in _PARTS if k.startswith(under) and k not in seen]
        for k in gone:
            del _PARTS[k]
    if keep and (fresh or gone):
        _save(keep)
    return out
