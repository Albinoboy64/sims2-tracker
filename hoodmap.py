"""Neighborhood map (read-only): the land, water, roads, bridges, trees and lots of a neighborhood,
and who lived where over time.

Everything a map needs is in the neighborhood's own file, the same way for main neighborhoods, the
areas attached to them (University, Downtown, shopping districts, vacation spots, the secret society,
the magic realm) and custom neighborhoods. Worked out on 2026-12-01 from three saves and the game's 13
neighborhood templates, every one read to its last byte:

- 0xABCB5DA4, the land: version, 128, 128, water level (float), terrain type ("Temperate", "Desert",
  "Concrete"...), then 129 x 129 heights (floats, 10 world units apart, x changing fastest).
- 0xABD0DC63, decorations and roads: version, then sections of (u16 kind, u32 count). Kind 8 is trees
  (the first section) and other decorations (the last), 38 bytes each: 2, centre x y z, box x0 y0 x1 y1,
  ... Kind 3 is road tiles (124 bytes each) and then bridges (165 bytes each): the same centre and box,
  then the tile's corners.
- 0x0BF999E7, one record per lot (SimPE's "LTXT" layout): size, type, the road's side in the lot's own
  frame, name, description ... then a corner x, y (in 10-unit tiles), elevation, lot number and which
  side of the lot the road is on in the neighborhood. With the corner rule in LOT_SIDE, 299 of the 306
  lots in those neighborhoods sit beside their road without crossing one (the rest cross a road end).

Shown the way the game's camera looks at it: Belladonna Cove's sea at the bottom and its "East" lots
on the right (checked against teoalida.com's area list), which is the file's x axis reversed.
"""
import base64
import os
import re
import struct
import threading
import zipfile

from dbpf import Package

T_TERRAIN, T_DECOR, T_LOT_INFO = 0xABCB5DA4, 0xABD0DC63, 0x0BF999E7
T_FAMI, T_SDSC, T_STR, T_IMG = 0x46414D49, 0xAACE2EFB, 0x53545223, 0x856DDBAC
TILES = 128          # a neighborhood is 128 x 128 tiles of 10 world units
WORLD = TILES * 10.0
# Lot corner -> lot rectangle, by the side of the lot the road is on (in the file's own axes).
LOT_SIDE = {0: (1, 0, "left"), 1: (0, -1, "bottom"), 2: (-1, 0, "right"), 3: (0, 1, "top")}
FLIP_SIDE = {"left": "right", "right": "left", "top": "top", "bottom": "bottom"}
LOT_TYPES = {0: "House", 1: "Community lot", 2: "Dorm", 3: "Greek house", 4: "Secret society", 5: "Hotel",
             6: "Secret vacation lot", 7: "Hobby lot", 8: "Apartment building", 9: "Apartment",
             10: "Magic realm lot"}


def _u32(d, o):
    return struct.unpack_from("<I", d, o)[0]


# ---------------------------------------------------------------- the land

def terrain(d):
    """Heights as base64 little-endian uint16 (row by row, x already reversed), with what they mean."""
    water = struct.unpack_from("<f", d, 16)[0]
    n = _u32(d, 20)
    kind = d[24:24 + n].decode("ascii", "replace").strip() if n < 64 else ""
    o = 24 + n
    o += 12 + _u32(d, o + 8)          # block id, version, "c2DArray"
    w, h = struct.unpack_from("<II", d, o)
    o += 8
    if w * h > 600 * 600:
        raise ValueError("terrain too big")
    vals = struct.unpack_from("<%df" % (w * h), d, o)
    lo, hi = min(vals), max(vals)
    step = max((hi - lo) / 65000.0, 1e-3)
    q = bytearray(w * h * 2)
    for y in range(h):
        row = vals[y * w:(y + 1) * w]
        for x in range(w):
            struct.pack_into("<H", q, 2 * (y * w + x), int(round((row[w - 1 - x] - lo) / step)))
    return {"water": round(water, 3), "kind": kind or "Temperate", "size": [w, h], "lo": lo, "step": step,
            "h": base64.b64encode(bytes(q)).decode("ascii")}


def _box(r, o):
    """Centre and box of a record, with x reversed: [cx, cy, x0, y0, x1, y1] rounded to 0.1."""
    cx, cy, _z, x0, y0, x1, y1 = struct.unpack_from("<7f", r, o + 1)
    return [round(WORLD - cx, 1), round(cy, 1), round(WORLD - x1, 1), round(y0, 1), round(WORLD - x0, 1), round(y1, 1)]


def decorations(r):
    """{"trees": [[x, y, size]], "things": [[x0, y0, x1, y1]], "roads": [[x0, y0, x1, y1]], "bridges": [...]}
    (trees are the first section of plants; a big one is a clump of them)"""
    out = {"trees": [], "things": [], "roads": [], "bridges": []}
    o, kind8 = 4, 0
    while o + 6 <= len(r):
        kind, n = struct.unpack_from("<HI", r, o)
        o += 6
        if kind == 8:
            for k in range(n):
                b = _box(r, o + 38 * k)
                size = max(b[4] - b[2], b[5] - b[3])
                if kind8 == 0:       # plants: single trees, and clumps of them (the big ones)
                    out["trees"].append([b[0], b[1], round(size, 1)])
                elif size >= 1:      # everything else the neighborhood is decorated with
                    out["things"].append(b[2:])
            o += 38 * n
            kind8 += 1
        elif kind == 3:
            size = None
            for cand in (124, 165):   # road tiles, then bridges (only these two seen)
                end = o + cand * n
                if n == 0 or (end <= len(r) and all(r[o + cand * k] == 2 for k in range(n))
                              and (end == len(r) or (end + 6 <= len(r) and struct.unpack_from("<H", r, end)[0] in (3, 8)))):
                    size = cand
                    break
            if size is None:
                break   # a layout not seen yet: keep what was read so far
            dest = out["roads"] if size == 124 else out["bridges"]
            for k in range(n):
                dest.append(_box(r, o + size * k)[2:])
            o += size * n
        else:
            break
    return out


# ---------------------------------------------------------------- lots

def _lot(d, inst):
    v1, v2, w, dep = struct.unpack_from("<HHii", d, 0)
    typ, rot, flags = d[12], d[14], _u32(d, 15)
    q = 19
    n = _u32(d, q)
    name = d[q + 4:q + 4 + n].decode("utf-8", "replace").strip() if n < 400 else ""
    q += 4 + n
    q += 4 + _u32(d, q)                       # description
    q += 4 + 4 * struct.unpack_from("<i", d, q)[0]
    if v2 >= 7:
        q += 4
    if v2 >= 8:
        q += 4
    apartments = v1 >= 0x12 or v2 >= 0xB
    if apartments:
        q += 14
    x, y = struct.unpack_from("<ii", d, q)
    side_code = d[q + 16]
    q += 17
    q += 4 + _u32(d, q) + 1                   # ground texture, a zero byte
    if v1 >= 0xE:
        q += 4                                # business owner
    base = _u32(d, q) if apartments and q + 4 <= len(d) else 0
    ax, ay, side = LOT_SIDE.get(side_code, (0, 0, "bottom"))
    front, deep = (dep, w) if rot in (0, 2) else (w, dep)
    ww, hh = (front, deep) if side in ("top", "bottom") else (deep, front)
    x0, y0 = x + ax, y + ay
    return {"id": inst, "name": name, "type": typ, "kind": LOT_TYPES.get(typ, "Lot"),
            "x": TILES - (x0 + ww), "y": y0, "w": ww, "h": hh, "size": "%d×%d" % (w, dep),
            "road": FLIP_SIDE[side], "hidden": bool(flags & 0x10), "base": base if typ == 9 else 0}


def lots(p):
    out = []
    for e in p.of_type(T_LOT_INFO):
        try:
            out.append(_lot(p.data(e), e[2]))
        except (struct.error, ValueError, IndexError):
            continue
    return out


# ---------------------------------------------------------------- one map

_CACHE = {}
_CACHE_LOCK = threading.Lock()


def read_map(path):
    """Everything to draw one neighborhood or area file, read again only when the game changes the file."""
    st = os.stat(path)
    key = (st.st_mtime_ns, st.st_size)
    with _CACHE_LOCK:
        hit = _CACHE.get(path)
        if hit and hit[0] == key:
            return hit[1]
    p = Package(path)
    t = p.of_type(T_TERRAIN)
    r = p.of_type(T_DECOR)
    out = {"terrain": terrain(p.data(t[0])) if t else None,
           **(decorations(p.data(r[0])) if r else {"trees": [], "things": [], "roads": [], "bridges": []}),
           "lots": lots(p)}
    with _CACHE_LOCK:
        if len(_CACHE) >= 8:
            _CACHE.pop(next(iter(_CACHE)))
        _CACHE[path] = (key, out)
    return out


AREA_FILE = re.compile(r"_(University|Downtown|Vacation|Suburb)(\d*)\.package$", re.I)


def area_files(hood_dir, prefix):
    """[(key, file name)]: "main" for the neighborhood itself, then each attached area that has lots."""
    out = [("main", f"{prefix}_Neighborhood.package")]
    import sims2data
    for a in sims2data.attached_areas(hood_dir, prefix):
        if a.get("file") and a.get("lots"):
            out.append((a["file"][len(prefix) + 1:-len(".package")], a["file"]))
    return out


# ---------------------------------------------------------------- lot pictures

def lot_picture(p):
    """The game's own picture of a lot (300 x 300, from the street; the one with the roof on)."""
    imgs = sorted((e for e in p.of_type(T_IMG) if e[1] == 0xFFFFFFFF), key=lambda e: e[2] & 0xFFFF)
    for e in reversed(imgs):
        d = p.data(e)
        k = d.find(b"\xff\xd8\xff")
        if k >= 0:
            return d[k:]
    return None


# ---------------------------------------------------------------- who lived where, then and now

def state_from_data(data):
    """What the map shows at one save: {"lots": {id: [name, type]}, "homes": {lot: [family id, name, [guids]]}}."""
    lots_now = {str(lot["id"]): [lot.get("name", ""), lot.get("type", 0)] for lot in data.get("lots") or []}
    homes = {}
    for f in data.get("families") or []:
        if f.get("household") and f.get("lot"):
            homes.setdefault(str(f["lot"]), [f["id"], f.get("name", ""), sorted(f.get("members") or [])])
    return {"lots": lots_now, "homes": homes}


def _state_from_package(p, area_pkgs):
    """The same from a neighborhood file (e.g. out of a backup): lots, and households with their members."""
    lots_now = {}
    for q in [p] + area_pkgs:
        for e in q.of_type(T_LOT_INFO):
            try:
                d = q.data(e)
                n = _u32(d, 19)
                lots_now[str(e[2])] = [d[23:23 + n].decode("utf-8", "replace").strip() if n < 400 else "", d[12]]
            except (struct.error, IndexError):
                continue
    strings = {e[2]: e for e in p.of_type(T_STR)}
    import sims2data
    fams = []
    for e in p.of_type(T_FAMI):
        if not 0 < e[2] < 0x7000:
            continue
        try:
            d = p.data(e)
        except (struct.error, ValueError):
            continue
        if d[:4] == b"IMAF":
            fams.append((e, d))
    # Only members who still have a Sim record count, as when the save itself is read (load_neighborhood).
    named = set()
    for (e, d) in fams:
        ver = _u32(d, 4)
        o = 0x10 + (4 if ver >= 0x4F else 0) + (4 if ver >= 0x55 else 0)
        named.update(_u32(d, o + 20 + 4 * k) for k in range(min(_u32(d, o + 16), 64)))
    present = set()
    for e in p.of_type(T_SDSC):
        try:
            d = p.data(e)
            g = sims2data._sim_guid(d, _u32(d, 4), named)
        except (struct.error, ValueError):
            continue
        if g is not None:
            present.add(g)
    homes = {}
    for (e, d) in fams:
        try:
            ver, lot = _u32(d, 4), _u32(d, 0x0C)
            if not lot:
                continue
            o = 0x10 + (4 if ver >= 0x4F else 0) + (4 if ver >= 0x55 else 0)
            count = min(_u32(d, o + 16), 64)
            ids = [_u32(d, o + 20 + 4 * k) for k in range(count)]   # each member's Sim ID
            members = sorted("%08x" % g for g in ids if g in present or not present)
            name = ""
            if e[2] in strings:
                s = sims2data.english(sims2data.read_strings(p.data(strings[e[2]])))
                name = s[0] if s else ""
            homes.setdefault(str(lot), [e[2], name, members])
        except (struct.error, ValueError, IndexError):
            continue
    return {"lots": lots_now, "homes": homes}


def state_from_backup(zip_path):
    """Who lived where in a backup zip (only the neighborhood's own files are read, in memory)."""
    with zipfile.ZipFile(zip_path) as z:
        names = z.namelist()
        main = next((n for n in names if n.count("/") == 1 and n.endswith("_Neighborhood.package")), None)
        if not main:
            return None
        prefix = main.split("/")[1][:-len("_Neighborhood.package")]
        top = main.split("/")[0]
        p = Package(main, raw=z.read(main))
        areas = [Package(n, raw=z.read(n)) for n in names
                 if n.count("/") == 1 and n.startswith(f"{top}/{prefix}_") and AREA_FILE.search(n)]
        return _state_from_package(p, areas)


def picture_from_backup(zip_path, lot_id):
    """A lot's picture as it was in a backup, or None."""
    with zipfile.ZipFile(zip_path) as z:
        want = next((n for n in z.namelist() if n.count("/") == 2 and "/Lots/" in n
                     and n.lower().endswith(f"_lot{int(lot_id)}.package")), None)
        if not want:
            return None
        return lot_picture(Package(want, raw=z.read(want)))


# ---------------------------------------------------------------- a lot's story

STORY_FIELDS = ("new", "dead", "partner", "age", "household", "gone", "career", "level")


def residents_at(state, lot_id):
    home = state["homes"].get(str(lot_id))
    return home or None


def periods(states, lot_id):
    """The households that lived on a lot, oldest first: [{from, to, fam, name, members}] (to=None: still there)."""
    out = []
    for st in states:
        home = st["homes"].get(str(lot_id))
        cur = out[-1] if out and out[-1]["to"] is None else None
        if home and cur and cur["fam"] == home[0]:
            cur["members"] = list(dict.fromkeys(cur["members"] + list(home[2])))
            cur["name"] = home[1] or cur["name"]
            continue
        if cur:
            cur["to"] = st["stamp"]
        if home:
            out.append({"from": st["stamp"], "to": None, "fam": home[0], "name": home[1], "members": list(home[2])})
    return out


def names_over_time(states, lot_id):
    """[{at, name, type}] each time the lot was named, renamed, or changed type (and when it went)."""
    out, last = [], None
    for st in states:
        cur = st["lots"].get(str(lot_id))
        cur = tuple(cur) if cur else None
        if cur != last:
            out.append({"at": st["stamp"], "name": cur[0] if cur else None, "type": cur[1] if cur else None})
            last = cur
    return out


def age_at(rows, t, now_age):
    """A Sim's life stage at time t, from their "age" history rows (oldest first)."""
    ages = [r for r in rows if r["field"] == "age"]
    before = [r for r in ages if r["stamp"] <= t]
    if before:
        return before[-1]["new"] or now_age
    if ages:
        return ages[0]["old"] or now_age
    return now_age


def lot_story(states, lot_id, rows, sims):
    """Everything the map shows about one lot over time. `rows` = history of the Sims who lived there
    (fields in STORY_FIELDS), `sims` = {guid: current Sim}."""
    per = periods(states, lot_id)
    by_sim = {}
    for r in rows:
        by_sim.setdefault(r["subject"], []).append(r)
    events = []
    for p in per:
        for g in p["members"]:
            for r in by_sim.get(g, []):
                if r["stamp"] < p["from"] or (p["to"] is not None and r["stamp"] >= p["to"]):
                    continue
                s = sims.get(g) or {}
                who = f"{s.get('first', '')} {s.get('last', '')}".strip() or "A Sim"
                f, new = r["field"], r["new"] or ""
                if f == "dead" and new:
                    text = f"{who} died"
                elif f == "partner" and new:
                    text = f"{who}: partner {new}"
                elif f == "age" and new:
                    text = f"{who} became {'an' if new[0] in 'AEIOU' else 'a'} {new.lower()}"
                elif f == "new" and age_at(by_sim.get(g, []), r["stamp"], s.get("age", "")) in ("Baby", "Toddler"):
                    text = f"{who} was born"
                elif f == "new":
                    text = f"{who} first seen"
                elif f == "career" and new:
                    text = f"{who} joined the {new} career"
                elif f == "level" and new:
                    text = f"{who} reached level {new}"
                else:
                    continue
                events.append({"at": r["stamp"], "guid": g, "text": text})
    events.sort(key=lambda e: e["at"])
    return {"periods": per, "names": names_over_time(states, lot_id), "events": events[-200:],
            "since": states[0]["stamp"] if states else None}
