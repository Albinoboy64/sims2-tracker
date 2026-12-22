"""(8.47, OUTSTANDING 16 and 17) New shapes of the game's own clothes, hair, glasses and jewellery.

Made as hairstyles.py makes a hairstyle: the game's model, shape, mesh nodes and meshes copied byte for byte under new names, with only the
meshes' points moved, so bones, weights, groups and layers stay the game's and it moves on a Sim as the game's does. The pictures stay the
game's too. What moves the points is either the player's sliders (SLIDERS) or a copy of the shape they changed in Blender (obj_text, read_obj).

In clothes only cloth moves: the game's clothes pictures are see-through where skin shows. The neck, the waist where a top meets a bottom,
and the feet are held still, so nothing comes apart from the head or from what's worn with it."""
import math
import re
import struct
import uuid
import zlib

import ccscan
from studio import accessories, cc_check, hairstyles
from studio import dbpf_write as w
from studio import recolour as rc

T = cc_check.T
E_NORM, E_UV = 0x3B83078B, 0xBB8307AB
CLOTHES = {4: "top", 8: "full outfit", 16: "bottom"}
NECK = {1: 0.69, 2: 1.13, 4: 1.54}          # (how high the top of a body is, by age bit: 1.65 from young adult on; read from the game's meshes)
# {what: [(key, label, lowest, highest, unit)]}; every one starts at 0, the game's own shape
SLIDERS = {
    "clothes": [("fit", "Looser or tighter", -8, 40, "mm"), ("flare", "Wider towards the hem", 0, 80, "mm"), ("length", "Skirt length", -40, 40, "%")],
    "hair": [("length", "Length", -50, 80, "%"), ("full", "Fullness", -10, 40, "%"), ("top", "Height on top", -10, 40, "%")],
    "glasses": [("size", "Size", -15, 25, "%"), ("tall", "Lens height", -30, 60, "%"), ("wide", "Width", -8, 12, "%")],
    "jewellery": [("size", "Size", -30, 80, "%"), ("length", "Length", -40, 150, "%")],
}
MOST_MOVE = {"clothes": 0.6, "hair": 0.6, "glasses": 0.15, "jewellery": 0.15}   # (how far a Blender shape may take a point, in metres)
FAMILY_NS = uuid.UUID("a4f1c1de-52a5-4c1e-9f0b-3f6b2e0c7d15")


class ShapeError(ValueError):
    """Why a shape couldn't be made, as a plain phrase."""


def _smooth(a, b, x):
    t = max(0.0, min(1.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


# ---------------------------------------------------------------- a mesh, with where its points are

def read(d):
    """{"parts": [{"at": the offset of its positions, "v", "n", "uv"}], "groups": [(name, its part, [corner numbers])], "hull": (offset,
    [points]) or None} of a GMDC, walked as hairstyles._gmdc_places walks it. ShapeError if it isn't laid out so."""
    try:
        pos, hull = hairstyles._gmdc_places(d)
    except (hairstyles.HairstyleError, struct.error, IndexError) as e:
        raise ShapeError("its mesh isn't one the tracker can change") from e
    o = [8 + 16 * struct.unpack_from("<I", d, 4)[0]]

    def u32():
        v, = struct.unpack_from("<I", d, o[0]); o[0] += 4; return v

    def s7():
        n = d[o[0]]; o[0] += 1 + n; return d[o[0] - n:o[0]].decode("latin1")

    def words(size=2):
        n = u32(); at = o[0]; o[0] += size * n; return at, n
    words(4); s7(); u32(); u32(); s7(); u32(); u32(); s7()
    els = []
    for _ in range(u32()):
        ident, rep, size = struct.unpack_from("<I", d, o[0] + 4)[0], struct.unpack_from("<I", d, o[0] + 8)[0], struct.unpack_from("<I", d, o[0] + 20)[0]
        els.append((ident, rep, o[0] + 24, size)); o[0] += 24 + size
        words()
    parts = []
    for _ in range(u32()):
        at, n = words()
        mine = [els[k] for k in struct.unpack_from("<%dH" % n, d, at)]
        count = u32(); u32()
        for _a in range(3):
            words()

        def floats(ident, each):
            e = next((x for x in mine if x[0] == ident and x[1] == 0 and x[3] == 4 * each * count), None)
            return [struct.unpack_from("<%df" % each, d, e[2] + 4 * each * k) for k in range(count)] if e else None
        v, nn, uv = floats(hairstyles.E_POS, 3), floats(E_NORM, 3), floats(E_UV, 2)
        if v is None or nn is None or uv is None:
            raise ShapeError("its mesh isn't one the tracker can change")
        parts.append({"at": pos[len(parts)][0], "v": v, "n": nn, "uv": uv})
    groups = []
    for _ in range(u32()):
        u32(); part = u32(); name = s7()
        at, n = words()
        groups.append((name, part, list(struct.unpack_from("<%dH" % n, d, at))))
        u32(); words()
    if any(p >= len(parts) or any(c >= len(parts[p]["v"]) for c in f) for _, p, f in groups):
        raise ShapeError("its mesh isn't one the tracker can change")
    return {"parts": parts, "groups": groups, "hull": (hull[0], [struct.unpack_from("<3f", d, hull[0] + 12 * k) for k in range(hull[1])]) if hull else None}


def _nearest(points, wanted):
    """The number of the point nearest each wanted place."""
    cell, grid = 0.05, {}
    for k, p in enumerate(points):
        grid.setdefault(tuple(int(math.floor(c / cell)) for c in p), []).append(k)
    out = []
    for q in wanted:
        c, best = [int(math.floor(x / cell)) for x in q], None
        for r in range(0, 5):
            near = [k for a in range(-r, r + 1) for b in range(-r, r + 1) for e in range(-r, r + 1) if max(abs(a), abs(b), abs(e)) == r
                    for k in grid.get((c[0] + a, c[1] + b, c[2] + e), ())]
            if best is not None:
                near.append(best)
            if near:
                was, best = best, min(near, key=lambda k: math.dist(points[k], q))
                if was is not None or r and math.dist(points[best], q) <= r * cell:
                    break
        out.append(best if best is not None else min(range(len(points)), key=lambda k: math.dist(points[k], q)))
    return out


def write(d, m, new):
    """The mesh d with its points at new ([[(x, y, z)] a part]), its bounding shape's points moved as the nearest of them were."""
    out = bytearray(d)
    for p, V in zip(m["parts"], new):
        for k, v in enumerate(V):
            if not all(math.isfinite(x) and abs(x) < 10 for x in v):
                raise ShapeError("that moves it somewhere the game can't draw")
            struct.pack_into("<3f", out, p["at"] + 12 * k, *v)
    if m["hull"]:
        at, pts = m["hull"]
        old, now = [v for p in m["parts"] for v in p["v"]], [v for V in new for v in V]
        for k, (q, j) in enumerate(zip(pts, _nearest(old, pts))):
            struct.pack_into("<3f", out, at + 12 * k, *(q[c] + now[j][c] - old[j][c] for c in range(3)))
    return bytes(out)


# ---------------------------------------------------------------- the sliders

def _welded(m):
    """[(number of the place each point is at) a part], places, their normals averaged, and the places next to each."""
    ids, at, places, norms = [], {}, [], []
    for p in m["parts"]:
        mine = []
        for v, n in zip(p["v"], p["n"]):
            k = tuple(round(c * 5000) for c in v)
            if k not in at:
                at[k] = len(places); places.append(v); norms.append([0.0, 0.0, 0.0])
            for c in range(3):
                norms[at[k]][c] += n[c]
            mine.append(at[k])
        ids.append(mine)
    near = [set() for _ in places]
    for _, part, f in m["groups"]:
        for a, b, c in zip(f[::3], f[1::3], f[2::3]):
            a, b, c = ids[part][a], ids[part][b], ids[part][c]
            near[a] |= {b, c}; near[b] |= {a, c}; near[c] |= {a, b}
    for n in norms:
        size = math.sqrt(sum(c * c for c in n)) or 1.0
        n[:] = [c / size for c in n]
    return ids, places, norms, near


def pictures_of(src, items, refs, want=256):
    """{mesh group, lower case: (w, h, rgba)} of a part's own pictures, those that can't be read left out."""
    out, read_ = {}, {}
    for group, mat in rc._subsets(items, refs).items():
        d = src.ref(*mat)
        names = rc._source_textures(rc._material(d)) if d is not None else []
        if names and names[0] not in read_:
            read_[names[0]] = src.texture(names[0], want)
        if names and read_[names[0]]:
            out[group] = read_[names[0]]
    return out


def _texel(picture, u, v):
    pw, ph, px = picture
    q = 4 * ((int((v % 1.0) * ph) % ph) * pw + int((u % 1.0) * pw) % pw)
    return px[q:q + 4]


def _cloth(m, ids, count, pictures):
    """How much of each place is cloth (0 to 1), from the clothes' pictures (pictures_of's): see-through is skin. A group without one is all cloth."""
    got, n = [0.0] * count, [0] * count
    for group, part, f in m["groups"]:
        pic, uv = (pictures or {}).get(group.lower()), m["parts"][part]["uv"]
        for c in set(f):
            k = ids[part][c]
            got[k] += _texel(pic, *uv[c])[3] / 255 if pic else 1.0; n[k] += 1
    return [min(1.0, max(0.0, 1.5 * g / c - 0.25)) if c else 0.0 for g, c in zip(got, n)]


def _skirt(places, near, cloth, neck):
    """The places of a skirt or a long coat's hem: cloth joined, without going above the hips, to cloth that hangs between the legs."""
    top = 0.60 * neck
    todo = [k for k, p in enumerate(places) if cloth[k] > 0.5 and abs(p[0]) < 0.012 * neck and p[2] < 0.44 * neck]
    seen = set(todo)
    while todo:
        k = todo.pop()
        for j in near[k]:
            if j not in seen and cloth[j] > 0.5 and places[j][2] < top:
                seen.add(j); todo.append(j)
    return seen


def neck_of(ages):
    """How high the top of a body is at the youngest of these ages (a part's age bits)."""
    return NECK.get(ages & -ages, 1.65)


def _skirt_range(places, skirt, neck):
    """(shortest, longest) a skirt can be, as a part of its own length: not above where the legs under it begin, nor through the floor."""
    hip, low = 0.58 * neck, min(places[k][2] for k in skirt)
    legs = max((places[k][2] for k in range(len(places)) if k not in skirt and places[k][2] < 0.50 * neck), default=0.0)
    tall = max(hip - low, 0.05)
    return min(1.0, (hip - legs + 0.03) / tall) if legs > low else 1.0, max(1.0, (hip - 0.01) / tall)


def skirt_limits(m, ages, pictures):
    """(least, most) of the Skirt length slider for this piece, in per cent; (0, 0) when it has no skirt or no room to change."""
    ids, places, _norms, near = _welded(m)
    neck = neck_of(ages)
    skirt = _skirt(places, near, _cloth(m, ids, len(places), pictures), neck)
    if not skirt:
        return 0, 0
    lo, hi = next((x[2], x[3]) for x in SLIDERS["clothes"] if x[0] == "length")
    a, b = _skirt_range(places, skirt, neck)
    return max(lo, math.ceil(100 * (a - 1) - 1e-6)), min(hi, math.floor(100 * (b - 1) + 1e-6))


def clothes_moves(m, s, outfit, ages, pictures):
    ids, places, norms, near = _welded(m)
    cloth, neck = _cloth(m, ids, len(places), pictures), neck_of(ages)
    waist, hip = 0.70 * neck, 0.58 * neck
    skirt = _skirt(places, near, cloth, neck)
    if s["length"] and not skirt:
        raise ShapeError("it has no skirt or long hem to lengthen")
    long = 1 + s["length"] / 100
    if s["length"]:
        shortest, longest = _skirt_range(places, skirt, neck)
        long = max(shortest, min(longest, long))
    fit, flare, out = s["fit"] / 1000, s["flare"] / 1000, []
    for k, (p, n) in enumerate(zip(places, norms)):
        hold = cloth[k]
        if outfit in (4, 8):
            hold *= 1 - _smooth(neck - 0.10, neck - 0.03, p[2])
        if outfit in (4, 16):   # (where a top and a bottom meet)
            hold *= _smooth(waist - 0.02, waist + 0.08, p[2]) if outfit == 4 else 1 - _smooth(waist - 0.10, waist - 0.01, p[2])
        if k not in skirt:
            hold *= _smooth(0.02 * neck, 0.06 * neck, p[2])   # (shoes)
        flat = math.hypot(n[0], n[1])
        wide = flare * max(0.0, min(1.0, (hip - p[2]) / hip)) if p[2] < hip else 0.0
        x = p[0] + hold * (fit * n[0] + (wide * n[0] / flat if flat > 0.2 else 0))
        y = p[1] + hold * (fit * n[1] + (wide * n[1] / flat if flat > 0.2 else 0))
        z = p[2] + hold * fit * n[2]
        if k in skirt and p[2] < hip:
            z = hip - (hip - z) * long
        out.append((x, y, max(z, min(p[2], 0.0))))
    return [[out[k] for k in mine] for mine in ids]


def hair_moves(m, s, head):
    """head: ((lowest x, y, z), (highest)) of the head of that age. The length changes below the ears, the fullness round the head but not at
    the hairline over the face (the high y side), the height above the middle of the head."""
    (x0, y0, z0), (x1, y1, z1) = head
    cx, cy, tall = (x0 + x1) / 2, (y0 + y1) / 2, z1 - z0
    ear, mid = z0 + 0.42 * tall, z0 + 0.62 * tall
    out = []
    for p in m["parts"]:
        row = []
        for x, y, z in p["v"]:
            face = _smooth(cy + 0.15 * (y1 - y0), y1, y) * (1 - _smooth(0.30 * (x1 - x0), 0.52 * (x1 - x0), abs(x - cx)))
            k = 1 + s["full"] / 100 * (1 - face)
            if s["length"] and z < ear:
                z = ear - (ear - z) * (1 + s["length"] / 100)
            if s["top"] and z > mid:
                z = mid + (z - mid) * (1 + s["top"] / 100 * (1 - face))
            row.append((cx + (x - cx) * k, cy + (y - cy) * k, z))
        out.append(row)
    return out


def worn_moves(m, s, what):
    """Glasses from the middle of the frame's front; jewellery each side on its own (a pair of earrings), hanging from its top."""
    every = [v for p in m["parts"] for v in p["v"]]
    k = 1 + s["size"] / 100
    if what == "glasses":
        front = max(v[1] for v in every)
        at = [v for v in every if v[1] > front - 0.05]
        cx, cz = (min(v[0] for v in every) + max(v[0] for v in every)) / 2, (min(v[2] for v in at) + max(v[2] for v in at)) / 2
        wide, tall = 1 + s["wide"] / 100, 1 + s["tall"] / 100
        out = []
        for p in m["parts"]:   # (the arms keep their height and reach back to the ears as they did: only the front grows)
            row = []
            for x, y, z in p["v"]:
                f = _smooth(front - 0.09, front - 0.04, y)
                row.append((cx + (x - cx) * wide * (1 + (k - 1) * f), y, z + f * ((z - cz) * (k * tall - 1))))
            out.append(row)
        return out
    lo, hi = min(v[0] for v in every), max(v[0] for v in every)
    pair = lo < -0.03 and hi > 0.03 and not any(abs(v[0]) < 0.02 for v in every)
    ends = {}
    for side in (-1, 1) if pair else (0,):
        V = [v for v in every if not side or v[0] * side > 0]
        ends[side] = [(min(v[c] for v in V) + max(v[c] for v in V)) / 2 for c in (0, 1)] + [max(v[2] for v in V)]
    tall = 1 + s["length"] / 100
    hang = any(word in " ".join(g[0].lower() for g in m["groups"]) for word in ("ear", "necklace"))   # (only these hang; a ring or bracelet grows from its middle)
    if s["length"] and not hang:
        raise ShapeError("only earrings and necklaces can be made longer")
    mid = (min(v[2] for v in every) + max(v[2] for v in every)) / 2
    out = []
    for p in m["parts"]:
        row = []
        for x, y, z in p["v"]:
            a, b, c = ends[(1 if x > 0 else -1) if pair else 0]
            c = c if hang else mid
            row.append((a + (x - a) * k, b + (y - b) * k, c + (z - c) * k * tall))
        out.append(row)
    return out


def checked(what, given):
    """The sliders from a request, each a whole number in its range and any left out at 0; ShapeError otherwise."""
    if not isinstance(given, dict) or not set(given) <= {k for k, *_ in SLIDERS[what]}:
        raise ShapeError("those aren't its sliders")
    out = {}
    for k, label, lo, hi, unit in SLIDERS[what]:
        v = given.get(k, 0)
        if type(v) is not int or not lo <= v <= hi:
            raise ShapeError("%s must be from %d to %d %s" % (label.lower(), lo, hi, unit))
        out[k] = v
    return out


# ---------------------------------------------------------------- a shape changed in Blender

def obj_text(m, name):
    """The mesh as an OBJ file, every point in order, for changing in Blender."""
    rows, first = ["# Sims 2 Tracker: move the points, don't add or remove any", "o %s" % re.sub(r"[^A-Za-z0-9_]+", "_", name)], []
    n = 1
    for p in m["parts"]:
        first.append(n)
        rows += ["v %.6f %.6f %.6f" % (x, z, -y) for x, y, z in p["v"]]   # (OBJ files stand along y, the game's along z)
        n += len(p["v"])
    for p in m["parts"]:
        rows += ["vt %.6f %.6f" % (u, 1 - v) for u, v in p["uv"]]
    for gname, part, f in m["groups"]:
        rows.append("g %s" % re.sub(r"[^A-Za-z0-9_]+", "_", gname))
        rows += ["f " + " ".join("%d/%d" % (first[part] + c, first[part] + c) for c in t) for t in zip(f[::3], f[1::3], f[2::3])]
    return "\n".join(rows) + "\n"


def read_obj(text, m, what):
    """The new points ([[(x, y, z)] a part]) from an OBJ file saved after changing obj_text's: ShapeError when it has other points."""
    if len(text) > 20_000_000:
        raise ShapeError("that file is over 20 MB")
    pts = []
    for line in text.splitlines():
        if line.startswith("v "):
            try:
                x, y, z = (float(c) for c in line.split()[1:4])
            except ValueError:
                raise ShapeError("that isn't an OBJ file the tracker can read") from None
            pts.append((x, -z, y))
    old = [v for p in m["parts"] for v in p["v"]]
    if not pts:
        raise ShapeError("that isn't an OBJ file with a shape in it")
    if len(pts) != len(old):
        raise ShapeError("it has %d points and the game's has %d: move points only, without adding, removing or joining any" % (len(pts), len(old)))
    if not all(all(math.isfinite(c) for c in p) for p in pts):
        raise ShapeError("that isn't an OBJ file the tracker can read")
    far = max(math.dist(a, b) for a, b in zip(pts, old))
    if far > MOST_MOVE[what]:
        raise ShapeError("a point is %d cm from where the game has it, and at most %d cm works. If you turned or resized the whole shape, "
                         "undo that before saving" % (round(far * 100), round(MOST_MOVE[what] * 100)))
    if far < 1e-5:
        raise ShapeError("it's the same shape as the game's")
    out, at = [], 0
    for p in m["parts"]:
        out.append(pts[at:at + len(p["v"])]); at += len(p["v"])
    return out


class Mover:
    """What hairstyles.make moves a copied mesh by: whole(mesh bytes) -> mesh bytes. The sliders, or the points from read_obj for the near
    mesh, which the far one's points follow."""

    def __init__(self, what, sliders=None, outfit=0, ages=0, pictures=None, head=None, near=None, points=None):
        self.what, self.sliders, self.outfit, self.ages, self.pictures, self.head = what, sliders, outfit, ages, pictures, head
        self.near, self.points = near, points

    def moved(self, m):
        if self.points is not None:
            old, now = [v for p in self.near["parts"] for v in p["v"]], [v for V in self.points for v in V]
            if [len(p["v"]) for p in m["parts"]] == [len(p["v"]) for p in self.near["parts"]] and all(p["v"] == q["v"] for p, q in zip(m["parts"], self.near["parts"])):
                return self.points
            return [[tuple(v[c] + now[j][c] - old[j][c] for c in range(3)) for v, j in zip(p["v"], _nearest(old, p["v"]))] for p in m["parts"]]
        if self.what == "clothes":
            return clothes_moves(m, self.sliders, self.outfit, self.ages, self.pictures)
        if self.what == "hair":
            return hair_moves(m, self.sliders, self.head)
        return worn_moves(m, self.sliders, self.what)

    def whole(self, d):
        m = read(d)
        return write(d, m, self.moved(m))


# ---------------------------------------------------------------- making it

def make_part(src, key, mover, label, tag):
    """A piece of clothing or a hairstyle in its new shape, in each of its colours: hairstyles.make's answer."""
    try:
        return hairstyles.make(src, key, mover, label, tag, outfits=(1,) if mover.what == "hair" else tuple(CLOTHES))
    except hairstyles.HairstyleError as e:
        raise ShapeError(words(e)) from e


def words(e):
    """A hairstyle maker's reason in words that fit anything worn."""
    return str(e).replace("that hairstyle's", "its").replace("that hairstyle", "it").replace("the hair ", "it ")


def worn_chain(acc, src, key):
    """hairstyles.files_of for glasses or jewellery `key`, with its overlay's items, properties and list of parts."""
    got = acc.items().get(key)
    if got is None:
        raise ShapeError("the tracker can't find it in the game")
    items, props, refs = got
    try:
        return hairstyles.files_of(src, refs[props["resourcekeyidx"]], refs[props["shapekeyidx"]]), items, props, refs
    except (hairstyles.HairstyleError, KeyError, IndexError, TypeError) as e:
        raise ShapeError(words(e) if isinstance(e, hairstyles.HairstyleError) else "it isn't laid out as the game's others are") from e


def make_worn(acc, src, key, mover, label, tag):
    """Glasses or jewellery in their new shape, in the game's own colour: {"resources", "parts", "kind", "name", "what", "family", "copied"}."""
    ch, items, props, refs = worn_chain(acc, src, key)
    cat = acc.catalogue(key)
    if cat is None or accessories._holiday_only(acc, cat):
        raise ShapeError("Create-a-Sim doesn't list it")
    part = re.sub(r"[^a-z0-9]+", "", re.sub(r"^[a-z]{2}acc(essory)?", "", str(props.get("name", "")).lower()))
    base = "s2t_%s_%s_sh%s" % (rc.slug(label), rc.slug_kept(part, rc.slug(part)) if len(part) > 24 else rc.slug(part), tag)
    try:
        res, cres, shape, copied = hairstyles.copies(src, ch, mover, base)
    except hairstyles.HairstyleError as e:
        raise ShapeError(words(e)) from e
    family, inst = str(uuid.uuid5(FAMILY_NS, base)), zlib.crc32(base.encode()) | 0x80000000
    new = [(typ, k, base if k == "name" else family if k == "family" else cc_check.ZERO_GUID if k == "creator" else v) for typ, k, v in items if k not in accessories.DROP]
    refs = list(refs)
    refs[props["resourcekeyidx"]], refs[props["shapekeyidx"]] = cres, shape
    res += [(T["XMOL"], w.GROUP, inst, 0, rc.cpf_bytes(new)), (T["3IDR"], w.GROUP, inst, 0, w.part_list(refs))]
    res += accessories.listed(cat, base, inst)
    return {"resources": res, "parts": 1, "kind": "accessories", "name": base, "what": accessories.kind_of(props), "family": family, "copied": copied}


def triangles(m, pictures, skin):
    """[[part-free corner numbers]] and a colour a triangle, for the page's drawing: the picture's own under its middle, skin where it's see-through."""
    first, n = [], 0
    for p in m["parts"]:
        first.append(n); n += len(p["v"])
    tris, colours = [], []
    for group, part, f in m["groups"]:
        uv, pic = m["parts"][part]["uv"], (pictures or {}).get(group.lower())
        for t in zip(f[::3], f[1::3], f[2::3]):
            tris.append([first[part] + c for c in t])
            if pic is None:
                colours.append([150, 150, 160]); continue
            px = _texel(pic, sum(uv[c][0] for c in t) / 3, sum(uv[c][1] for c in t) / 3)
            a = px[3] / 255 if skin else 1.0
            colours.append([round(px[c] * a + (skin or (0, 0, 0))[c] * (1 - a)) for c in range(3)])
    return tris, colours
