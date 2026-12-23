"""Neighbourhood map (read-only): the land, water, roads, bridges, trees and lots of a neighbourhood,
and who lived where over time.

Everything a map needs is in the neighbourhood's own file, the same way for main neighbourhoods, the
areas attached to them (University, Downtown, shopping districts, vacation spots, the secret society,
the magic realm) and custom neighbourhoods. Worked out on 2026-12-01 from three saves and the game's 13
neighbourhood templates, every one read to its last byte:

- 0xABCB5DA4, the land: version, 128, 128, water level (float), terrain type ("Temperate", "Desert",
  "Concrete"...), then 129 x 129 heights (floats, 10 world units apart, x changing fastest).
- 0xABD0DC63, decorations and roads: version, then sections of (u16 kind, u32 count). Kind 8 is trees
  (the first section) and other decorations (the last), 38 bytes each: 2, centre x y z, box x0 y0 x1 y1,
  ... Kind 3 is road tiles (124 bytes each) and then bridges (165 bytes each): the same centre and box,
  then the tile's corners.
- 0x0BF999E7, one record per lot (SimPE's "LTXT" layout): size, type, the road's side in the lot's own
  frame, name, description ... then a corner x, y (in 10-unit tiles), elevation, lot number and which
  side of the lot the road is on in the neighbourhood. With the corner rule in LOT_SIDE, 299 of the 306
  lots in those neighbourhoods sit beside their road without crossing one (the rest cross a road end).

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
TILES = 128          # a neighborhood is 128 x 128 tiles of 10 world units (129 x 129 height points)...
WORLD = TILES * 10.0
MAX_POINTS = 1025    # ...unless a tool made it bigger (audit WC4): its own terrain record says, up to this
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
    if not (2 <= w <= MAX_POINTS and 2 <= h <= MAX_POINTS) or o + 4 * w * h > len(d):   # the record must hold it all
        raise ValueError("terrain size doesn't fit its record")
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


def _box(r, o, world=WORLD):
    """Centre and box of a record, with x reversed: [cx, cy, x0, y0, x1, y1] rounded to 0.1."""
    cx, cy, _z, x0, y0, x1, y1 = struct.unpack_from("<7f", r, o + 1)
    return [round(world - cx, 1), round(cy, 1), round(world - x1, 1), round(y0, 1), round(world - x0, 1), round(y1, 1)]


def decorations(r, world=WORLD):
    """{"trees": [[x, y, size]], "things": [[x0, y0, x1, y1]], "roads": [[x0, y0, x1, y1]], "bridges": [...]}
    (trees are the first section of plants; a big one is a clump of them)"""
    out = {"trees": [], "things": [], "roads": [], "bridges": []}
    o, kind8 = 4, 0
    while o + 6 <= len(r):
        kind, n = struct.unpack_from("<HI", r, o)
        o += 6
        if kind == 8:
            for k in range(n):
                b = _box(r, o + 38 * k, world)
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
                dest.append(_box(r, o + size * k, world)[2:])
            o += size * n
        else:
            break
    return out


# ---------------------------------------------------------------- lots

def _lot(d, inst, tiles=TILES):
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
    return {"id": inst, "name": name, "type": typ, "kind": LOT_TYPES.get(typ, "Lot"), "lw": w, "ld": dep, "rot": rot,
            "x": tiles - (x0 + ww), "y": y0, "w": ww, "h": hh, "size": "%d×%d" % (w, dep),
            "road": FLIP_SIDE[side], "hidden": bool(flags & 0x10), "base": base if typ == 9 else 0}


def lots(p, tiles=TILES):
    out = []
    for e in p.of_type(T_LOT_INFO):
        try:
            out.append(_lot(p.data(e), e[2], tiles))
        except (struct.error, ValueError, IndexError):
            continue
    return out


# ---------------------------------------------------------------- one map

_CACHE = {}
_CACHE_LOCK = threading.Lock()


def read_map(path):
    """Everything to draw one neighbourhood or area file, read again only when the game changes the file."""
    st = os.stat(path)
    key = (st.st_mtime_ns, st.st_size)
    with _CACHE_LOCK:
        hit = _CACHE.get(path)
        if hit and hit[0] == key:
            return hit[1]
    p = Package(path)
    t = p.of_type(T_TERRAIN)
    r = p.of_type(T_DECOR)

    def part(read):   # one damaged record leaves only its own part out, as with lots (found by fuzzing, 3D plan Part 6)
        try:
            return read()
        except (struct.error, ValueError, IndexError):
            return None
    land = part(lambda: terrain(p.data(t[0]))) if t else None
    tiles = land["size"][0] - 1 if land else TILES   # a square of points, one more than the tiles across
    out = {"terrain": land, "tiles": tiles,
           **((part(lambda: decorations(p.data(r[0]), tiles * 10.0)) if r else None) or {"trees": [], "things": [], "roads": [], "bridges": []}),
           "lots": lots(p, tiles)}
    with _CACHE_LOCK:
        if len(_CACHE) >= 8:
            _CACHE.pop(next(iter(_CACHE)))
        _CACHE[path] = (key, out)
    return out


AREA_FILE = re.compile(r"_(University|Downtown|Vacation|Suburb)(\d*)\.package$", re.I)


def area_files(hood_dir, prefix):
    """[(key, file name)]: "main" for the neighbourhood itself, then each attached area. An area whose lots
    couldn't be read still gets its tab (its land and roads are drawn), so it never just goes missing;
    attached_areas already leaves out the background pools of Sims that have no lots at all."""
    out = [("main", f"{prefix}_Neighborhood.package")]
    import sims2data
    for a in sims2data.attached_areas(hood_dir, prefix):
        if a.get("file"):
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


# ---------------------------------------------------------------- lots seen from above

# Each lot file holds the "imposter" the game shows from the neighborhood view: a small mesh with its own
# textures. Its ground is painted only where the lot differs from the land around it (paths, gardens, water),
# and its roofs have no texture coordinates of their own: they use the ground's (u = x / 64, v = 1 - y / 64 on
# every lot checked). Coordinates are lot tiles: the lot is 10 x width by 10 x depth, less a 10-tile strip on
# the street side, which the lot's rotation gives (0: x = 0, 1: y = max, 2: x = max, 3: y = 0).
T_GMDC, T_TXTR = 0xAC4F8687, 0x1C4A276C
E_POS, E_UV = 0x5B830781, 0xBB8307AB
STREET = {0: "x0", 1: "y1", 2: "x1", 3: "y0"}
# The map is the file's x axis reversed, so the lot is mirrored onto it: each street side and road side pair
# has one mirroring. (A, B) are the imposter's extents; each gives (map x, map y) and whether width and depth swap.
MIRROR = {"flipx": (lambda X, Y, A, B: (A - X, Y), False), "flipy": (lambda X, Y, A, B: (X, B - Y), False),
          "swap": (lambda X, Y, A, B: (Y, X), True), "anti": (lambda X, Y, A, B: (B - Y, A - X), True)}
NORMAL = {"flipx": lambda x, y: (-x, y), "flipy": lambda x, y: (x, -y), "swap": lambda x, y: (y, x), "anti": lambda x, y: (-y, -x)}
SIDE_TO = {"flipx": {"x0": "right", "x1": "left", "y0": "top", "y1": "bottom"},
           "flipy": {"x0": "left", "x1": "right", "y0": "bottom", "y1": "top"},
           "swap": {"x0": "top", "x1": "bottom", "y0": "left", "y1": "right"},
           "anti": {"x0": "bottom", "x1": "top", "y0": "right", "y1": "left"}}


def _gmdc_parts(d):
    """{group name: [((x, y, z), (u, v) or None) x 3 per triangle]} from a GMDC, following each part's index lists."""
    o = [0]

    def u32():
        v = struct.unpack_from("<I", d, o[0])[0]
        o[0] += 4
        return v

    def s7():
        o[0] += 1 + d[o[0]]
    o[0] = 12
    u32(); s7(); u32(); ver = u32(); s7(); u32(); u32(); s7()
    els = []
    for _ in range(u32()):
        u32(); ident = u32(); rep_ = u32(); u32(); u32(); bs = u32()
        els.append((ident, rep_, d[o[0]:o[0] + bs]))
        o[0] += bs
        n = u32()   # (read first: o[0] += u32() would lose the 4 bytes u32() moves on)
        o[0] += n * (2 if ver == 4 else 4)
    links = []
    for _ in range(u32()):
        n = u32()
        idx = list(struct.unpack_from("<%dH" % n, d, o[0]))
        o[0] += 2 * n
        u32(); u32()
        aliases = []
        for _ in range(3):
            n = u32()
            aliases.append(list(struct.unpack_from("<%dH" % n, d, o[0])))
            o[0] += 2 * n
        links.append((idx, aliases))
    cache = {}

    def values(e, fmt, size):
        if e not in cache:
            data = els[e][2]
            cache[e] = list(struct.iter_unpack(fmt, data[:len(data) // size * size]))
        return cache[e]
    out = {}
    for _ in range(u32()):
        u32(); li = u32()
        name = d[o[0] + 1:o[0] + 1 + d[o[0]]].decode("latin1")
        o[0] += 1 + d[o[0]]
        n = u32()
        faces = struct.unpack_from("<%dH" % n, d, o[0])
        o[0] += 2 * n
        u32()
        n = u32()
        o[0] += 2 * n
        if li >= len(links):
            continue
        idx, aliases = links[li]

        def lookup(ident, fmt, size, v):
            for j, e in enumerate(idx):
                if e < len(els) and els[e][0] == ident and els[e][1] == 0:
                    a = aliases[j] if j < 3 and aliases[j] else None
                    k = a[v] if a and v < len(a) else v
                    vals = values(e, fmt, size)
                    return vals[k] if k < len(vals) else None
            return None
        tris = []
        for q in range(0, len(faces) - 2, 3):
            tri = [(lookup(E_POS, "<3f", 12, v), lookup(E_UV, "<2f", 8, v)) for v in faces[q:q + 3]]
            if all(p for p, _ in tri):
                tris.append(tri)
        out[name] = tris
    return out


def _texture(d):
    """(w, h, RGBA bytes) of a texture stored in the lot file itself, or None."""
    import face3d
    i = d.find(b"cSGResource")
    if i < 0:
        return None
    i += 19
    i += 1 + d[i]
    w, h, fmt, _ = struct.unpack_from("<4I", d, i)
    i += 28
    i += 1 + d[i]
    count = _u32(d, i)
    i += 4
    data = None
    for _ in range(count):              # the last level is the full-size picture
        if d[i] != 0:
            return None                 # kept in another file
        size = _u32(d, i + 1)
        data = d[i + 5:i + 5 + size]
        i += 5 + size
    if data is None or not 0 < w * h <= 512 * 512:
        return None
    if fmt in (4, 5, 8):
        return w, h, face3d.dxt_decode(data, w, h, fmt)
    bpp = len(data) // (w * h)
    if bpp not in (3, 4):
        return None
    out = bytearray(w * h * 4)
    for k in range(w * h):
        b = k * bpp
        out[4 * k:4 * k + 4] = bytes((data[b + 2], data[b + 1], data[b], data[b + 3] if bpp == 4 else 255))
    return w, h, bytes(out)


def lot_from_above(path, lot, px=2):
    """PNG of a lot seen from straight above (its painted ground, and roofs shaded by their slope), turned
    and mirrored to sit in the lot's rectangle on the map, or None if the lot file has no imposter."""
    import face3d
    p = Package(path)
    gmdc = [e for e in p.of_type(T_GMDC)]
    if not gmdc:
        return None
    parts = _gmdc_parts(p.data(gmdc[0]))
    tex = {}
    for e in p.of_type(T_TXTR):
        d = p.data(e)
        k = d.find(b"cSGResource")
        nm = d[k + 20:k + 20 + d[k + 19]].decode("latin1").lower() if k >= 0 else ""
        nm = nm.split("!")[-1].replace("_txtr", "")
        if nm in ("terrain", "roofs"):
            tex[nm] = _texture(d)
    A, B = 10 * lot["lw"], 10 * lot["ld"]
    street = STREET.get(lot.get("rot"))
    how = next((k for k, to in SIDE_TO.items() if to.get(street) == lot.get("road")), None)
    if not how or not A or not B:
        return None
    fn, swapped = MIRROR[how]
    W, H = (B, A) if swapped else (A, B)
    if (W, H) != (10 * lot["w"], 10 * lot["h"]):
        return None
    W, H = W * px, H * px
    if W * H > 4096 * 4096:   # (a damaged lot's sizes: never a picture bigger than any lot the game makes, audit 20 Dec)
        return None
    img = bytearray(W * H * 4)
    ground = [v for t in parts.get("terrain", []) for v in t if v[1]]
    su = sv = None
    if len(ground) >= 3:   # the ground's mapping, for the roofs: u = a x + c, v = b y + d
        xs, ys = [v[0][0] for v in ground], [v[0][1] for v in ground]
        us, vs = [v[1][0] for v in ground], [v[1][1] for v in ground]
        if max(xs) > min(xs) and max(ys) > min(ys):
            ia, ib = xs.index(max(xs)), xs.index(min(xs))
            ja, jb = ys.index(max(ys)), ys.index(min(ys))
            a = (us[ia] - us[ib]) / (xs[ia] - xs[ib])
            b = (vs[ja] - vs[jb]) / (ys[ja] - ys[jb])
            su, sv = (a, us[ib] - a * xs[ib]), (b, vs[jb] - b * ys[jb])
    su, sv = su or (1 / 64, 0.0), sv or (-1 / 64, 1.0)
    light = (-0.5, -0.5, 0.7)                # from the top left of the map
    ll = sum(c * c for c in light) ** .5
    layers = [("terrain", sorted(parts.get("terrain", []), key=lambda t: 0))]
    roofs = [t for name, tris in parts.items() if name.startswith("roo") for t in tris]
    layers.append(("roofs", sorted(roofs, key=lambda t: sum(v[0][2] for v in t))))
    for name, tris in layers:
        if not tex.get(name):
            continue
        tw, th, trgba = tex[name]
        for tri in tris:
            shade = 1.0
            if name == "roofs":
                (p0, p1, p2) = [v[0] for v in tri]
                ux, uy, uz = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
                vx, vy, vz = p2[0] - p0[0], p2[1] - p0[1], p2[2] - p0[2]
                nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
                ln = (nx * nx + ny * ny + nz * nz) ** .5 or 1
                if nz < 0:
                    nx, ny, nz = -nx, -ny, -nz
                mx, my = NORMAL[how](nx, ny)   # on the map's axes, so the light is the same for every lot
                shade = 0.55 + 0.6 * max(0.0, (mx * light[0] + my * light[1] + nz * light[2]) / ln / ll)
            pts, uvs = [], []
            for (X, Y, _), uv in tri:
                mx, my = fn(X, Y, A, B)
                pts.append((mx * px, my * px))
                uvs.append(uv if uv and name != "roofs" else (su[0] * X + su[1], sv[0] * Y + sv[1]))
            (ax, ay), (bx, by), (cx, cy) = pts
            den = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
            if abs(den) < 1e-9:
                continue
            for yy in range(max(0, int(min(ay, by, cy))), min(H, int(max(ay, by, cy)) + 1)):
                py_ = yy + .5
                for xx in range(max(0, int(min(ax, bx, cx))), min(W, int(max(ax, bx, cx)) + 1)):
                    px_ = xx + .5
                    l1 = ((by - cy) * (px_ - cx) + (cx - bx) * (py_ - cy)) / den
                    l2 = ((cy - ay) * (px_ - cx) + (ax - cx) * (py_ - cy)) / den
                    l3 = 1 - l1 - l2
                    if l1 < -1e-6 or l2 < -1e-6 or l3 < -1e-6:
                        continue
                    u = l1 * uvs[0][0] + l2 * uvs[1][0] + l3 * uvs[2][0]
                    v = l1 * uvs[0][1] + l2 * uvs[1][1] + l3 * uvs[2][1]
                    q = (min(th - 1, max(0, int(v * th))) * tw + min(tw - 1, max(0, int(u * tw)))) * 4
                    a = trgba[q + 3]
                    if a < 8:
                        continue
                    o = (yy * W + xx) * 4
                    keep = img[o + 3] * (255 - a) // 255          # what shows through from below
                    out_a = a + keep
                    for c in range(3):
                        img[o + c] = (min(255, int(trgba[q + c] * shade)) * a + img[o + c] * keep) // out_a
                    img[o + 3] = out_a
    if not any(img[3::4]):
        return None
    return face3d.png(W, H, bytes(img))


_ABOVE = {}


_DRAWING = threading.BoundedSemaphore(2)


def cached_lot_from_above(path, lot):
    """lot_from_above, drawn again only when the game changes the lot file (or the lot is moved or turned)."""
    st = os.stat(path)
    key = (path, st.st_mtime_ns, st.st_size, lot["x"], lot["y"], lot["w"], lot["h"], lot.get("rot"), lot.get("road"))
    with _CACHE_LOCK:
        if key in _ABOVE:
            return _ABOVE[key]
    with _DRAWING:   # a map of 150 lots asks for them all at once: two drawn at a time (audit SC3)
        with _CACHE_LOCK:
            if key in _ABOVE:   # drawn by another request while this one waited
                return _ABOVE[key]
        img = lot_from_above(path, lot)
    with _CACHE_LOCK:
        while len(_ABOVE) >= 400:
            _ABOVE.pop(next(iter(_ABOVE)))
        _ABOVE[key] = img
    return img


# ---------------------------------------------------------------- who lived where, then and now

def state_from_data(data):
    """What the map shows at one save: {"lots": {id: [name, type]}, "homes": {lot: [family id, name, [guids]]}}.
    When more than one household lives on a lot (apartments, or a mod), the first is in "homes" as always and the
    others in "homes_more": {lot: [[family id, name, [guids]], ...]}, which is only there when needed."""
    lots_now = {str(lot["id"]): [lot.get("name", ""), lot.get("type", 0)] for lot in data.get("lots") or []}
    homes, more = {}, {}
    for f in data.get("families") or []:
        if f.get("household") and f.get("lot"):
            _add_home(homes, more, str(f["lot"]), [f["id"], f.get("name", ""), sorted(f.get("members") or [])])
    return _state(lots_now, homes, more)


def _add_home(homes, more, lot, home):
    if lot in homes:
        more.setdefault(lot, []).append(home)
    else:
        homes[lot] = home


def _state(lots_now, homes, more):
    out = {"lots": lots_now, "homes": homes}
    if more:
        out["homes_more"] = more
    return out


def homes_on(state, lot_id):
    """Every household on a lot in one map state, the first one first ([] if nobody lives there)."""
    lot = str(lot_id)
    first = state.get("homes", {}).get(lot)
    return ([first] if first else []) + list((state.get("homes_more") or {}).get(lot, []))


def _state_from_package(p, area_pkgs):
    """The same from a neighbourhood file (e.g. out of a backup): lots, and households with their members."""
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
        try:
            ver = _u32(d, 4)
            o = 0x10 + (4 if ver >= 0x4F else 0) + (4 if ver >= 0x55 else 0)
            named.update([_u32(d, o + 20 + 4 * k) for k in range(min(_u32(d, o + 16), 64))])
        except struct.error:   # (audit of 8.47, item 28) one record cut short is left out, not the whole backup, for good
            continue
    present = set()
    for e in p.of_type(T_SDSC):
        try:
            d = p.data(e)
            g = sims2data._sim_guid(d, _u32(d, 4), named)
        except (struct.error, ValueError):
            continue
        if g is not None:
            present.add(g)
    homes, more = {}, {}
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
            _add_home(homes, more, str(lot), [e[2], name, members])
        except (struct.error, ValueError, IndexError):
            continue
    return _state(lots_now, homes, more)


def state_from_backup(zip_path):
    """Who lived where in a backup zip (only the neighbourhood's own files are read, in memory)."""
    with zipfile.ZipFile(zip_path) as z:
        names = z.namelist()
        main = next((n for n in names if n.count("/") == 1 and n.lower().endswith("_neighborhood.package")), None)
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


def rebuilt_from_log(first, changes):
    """Earlier map states, worked back from the first real one (a save or backup) through the tracker's change
    log: each Sim who joined, left or changed household before it. Households are taken to have stayed on the
    lot they had then (moves between lots aren't in the log). [{stamp, source: "log", lots, homes}] oldest first."""
    # Every household, sharing a lot or not (audit FE4: shared-lot households used to vanish from earlier states).
    fams = [(lot, [h[0], h[1], list(h[2])]) for lot, h in first["homes"].items()]
    fams += [(lot, [h[0], h[1], list(h[2])]) for lot, hs in (first.get("homes_more") or {}).items() for h in hs]

    def named(name, g, holding):
        """The household with this name that holds (or doesn't hold) the Sim; None when there's no telling which
        (two households can share a name: a spare who moves out keeps the family name)."""
        hits = [h for _, h in fams if name and h[1] == name and (g in h[2]) == holding]
        return hits[0] if len(hits) == 1 else None

    steps = sorted((c for c in changes if c["stamp"] < first["stamp"]), key=lambda c: c["stamp"], reverse=True)
    out = []
    k = 0
    while k < len(steps):
        t = steps[k]["stamp"]
        changed = False
        while k < len(steps) and steps[k]["stamp"] == t:   # undo everything this save did
            c = steps[k]
            k += 1
            g = c["subject"]
            if c["field"] == "household":
                leave, join = named(c["new"], g, True), named(c["old"], g, False)
            elif c["field"] == "new":           # before it, the Sim wasn't in the save
                leave, join = next((h for _, h in fams if g in h[2]), None), None
            elif c["field"] == "gone" and c["new"] == "Yes":   # before it, they were still at home
                leave, join = None, named(c.get("household") or "", g, False)
            else:
                continue
            if leave and g in leave[2]:
                leave[2].remove(g)
                changed = True
            if join and g not in join[2]:
                join[2].append(g)
                changed = True
        if changed:   # how things were from the save before this one (or just before it, for the oldest)
            start = steps[k]["stamp"] if k < len(steps) else t - 1
            homes, more = {}, {}
            for lot, h in fams:
                if h[2]:
                    _add_home(homes, more, lot, [h[0], h[1], sorted(h[2])])
            out.append({"stamp": start, "source": "log", **_state(first["lots"], homes, more)})
    return out[::-1]


def periods(states, lot_id):
    """The households that lived on a lot, oldest first: [{from, to, fam, name, members}] (to=None: still there).
    Households sharing a lot (homes_more) each get their own entries."""
    out, open_ = [], {}
    for st in states:
        here = homes_on(st, lot_id)
        now = {h[0] for h in here}
        for fam in [f for f in open_ if f not in now]:
            open_.pop(fam)["to"] = st["stamp"]
        for home in here:
            cur = open_.get(home[0])
            if cur:
                cur["members"] = list(dict.fromkeys(cur["members"] + list(home[2])))
                cur["name"] = home[1] or cur["name"]
            else:
                open_[home[0]] = {"from": st["stamp"], "to": None, "fam": home[0], "name": home[1], "members": list(home[2])}
                out.append(open_[home[0]])
    return out


def _living_there(states, lot_id, by_sim):
    """{guid: [[from, to]]}: when each Sim themself lived on the lot (to None: still there). periods() lists everyone a
    household ever had there. One who was born or first seen there lived there from that day."""
    out, last = {}, None
    for st in states:
        now = {g for h in homes_on(st, lot_id) for g in h[2]}
        for g, spans in out.items():
            if spans[-1][1] is None and g not in now:
                spans[-1][1] = st["stamp"]
        for g in now:
            spans = out.setdefault(g, [])
            if not spans or spans[-1][1] is not None:
                came = [r["stamp"] for r in by_sim.get(g, []) if r["field"] == "new" and (last is None or r["stamp"] > last) and r["stamp"] <= st["stamp"]]
                spans.append([min(came, default=st["stamp"]), None])
        last = st["stamp"]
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
    events, there = [], _living_there(states, lot_id, by_sim)
    for p in per:
        for g in p["members"]:
            for r in by_sim.get(g, []):
                if r["stamp"] < p["from"] or (p["to"] is not None and r["stamp"] >= p["to"]):
                    continue
                # (112) nor from before this Sim joined the household, or after they left it (a death is seen as they go)
                if not any(a <= r["stamp"] and (b is None or r["stamp"] < b or (r["field"] == "dead" and r["stamp"] == b)) for a, b in there.get(g, [])):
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
