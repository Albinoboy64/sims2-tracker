"""Phase 6 stage 5: furniture from measurements, starting with tables.

A made table is a copy of one of the game's own tables, so Sims use it as that table, with a shape of the player's
sizes. What it holds:
- the game table's object files (its group in the base game's objects.package: OBJD, OBJf, BHAV, BCON, SLOT, GLOB,
  TTAs, NREF, FWAV, STR#), copied byte for byte into a group of its own under the owner's narrow exception (research
  r11 Q5: code is copied, never written or edited), except:
  - the OBJD's name, GUID (new, clash-checked) and price;
  - the catalogue text (CTSS): the player's name and description;
  - the model list (STR# 0x85): the made model's name wherever the game's model was;
- the game table's model (CRES) and mesh node (GMND), copied byte for byte apart from their names and links, so the
  slots Sims use (where things go on it, where they stand) are exactly the game's: the table's height is the slot's;
- a shape (SHPE): the game's, renamed, its parts being the made mesh's groups;
- a mesh (GMDC) built here: a top and a frame (four legs, a pedestal or a solid base) to the player's sizes, inside
  the tile, its top at the slot's height, and a ground shadow;
- two materials (TXMT): the game table's own material, renamed, each with a texture of one of the game's floors as
  its finish (the floor textures repeat a tile at a time, as the made shapes need; nothing new is painted).

The game's object files are read from Base\\TSData\\Res\\Objects\\objects.package; the model's from the 3D
furniture index (face3d.Planner._objects), passed in as `scene(kind, name)`.

Stage 6 adds decor from a photo (kind "decor"): the game's Vase Collection sculpture copied the same way, its mesh a
shape from the player's photo (studio/photoshape.py: turned from an outline, or the photo-to-3D model's), one material
(the game sculpture's matte one) wearing the photo as a picture of its own.

Tables switched on in 8.23 (studio_server.MEASURED_IN_GAME, OBJD out of cc_check.AWAITING_GAME_TEST) after the
19 Dec night sitting; decor followed in 8.24 by its own switch (studio_server.DECOR_IN_GAME, 19 Dec late sitting); cc_check.check_object reads a made table on
its own terms."""
import math
import re
import struct
import zlib

import ccscan
from studio import cc_check, recolour
from studio import dbpf_write as w
from studio.plaintext import file_words, game_text
from winwords import why

T = cc_check.T
T_OBJD, T_OBJF, T_STR, T_CTSS = 0x4F424A44, 0x4F424A66, 0x53545223, 0x43545353
T_BHAV, T_BCON, T_SLOT, T_GLOB, T_TTAS, T_TTAB, T_NREF, T_FWAV = (0x42484156, 0x42434F4E, 0x534C4F54, 0x474C4F42,
                                                                   0x54544173, 0x54544142, 0x4E524546, 0x46574156)
COPIED = (T_OBJF, T_BHAV, T_BCON, T_SLOT, T_GLOB, T_TTAS, T_TTAB, T_NREF, T_FWAV, T_STR)   # (byte for byte; STR# 0x85 apart)
OBJECT_TYPES = COPIED + (T_OBJD, T_CTSS)
MODEL_LIST = 0x85
W_GUID, W_PRICE = 0x0E, 0x12       # (OBJD words after its 64-byte name: GUID low and high, price)
W_PROXY = 0x1D                      # (the proxy GUID: the object's own in 3,309 of the base game's 3,314 OBJDs)

# Each kind: the game's table it copies (its OBJD's name in the base game), its model, the slot its top is at, and
# what the player can choose. Sizes in centimetres.
KINDS = {
    "endtable": {"label": "End table", "source": "Table - End - Octagonal", "model": "tableendoctagonal",
                 "slot": "slot_table_std_0"},
    "lowtable": {"label": "Low side table", "source": "Table - Coffee End - Value 1", "model": "tablecoffeeendvalue1",
                 "slot": "slot_coffee_std_0"},
    # (stage 6) decor shaped from a photo: the game's Vase Collection (one model, no far view, a ground shadow), its
    # matte flowers material (cullMode none, so a rough shape from a photo shows both sides)
    "decor": {"label": "Decor from a photo", "source": "Sculpture - Vase Collection", "model": "sculpturevasecollection",
              "slot": None, "material": "sculpturevasecollection_flowers_lilly", "family": "decor"},
}
from studio import madeshapes  # noqa: E402  (8.47: dining tables, a desk, chairs, sofas and a bookcase)

KINDS.update(madeshapes.KINDS)
from studio import madebeds  # noqa: E402  (29 Dec 2026: a single and a double bed)

KINDS.update(madebeds.KINDS)
BODY = "body"
NAMED = tuple(T[t] for t in ("CRES", "SHPE", "GMND", "GMDC", "TXMT", "TXTR"))   # (what's numbered by its name)
DECOR_HEIGHT = 2.0   # (m: the tallest made decor; the game's Venus is 2.28)
BASES = ("four", "pedestal", "solid")
SIZE = {"width": (30, 98), "depth": (30, 98), "top": (2, 8), "leg": (3, 12)}
PRICE = (10, 5000)
PICTURE = 256        # (a finish from the player's photo: a 256 by 256 texture, DXT1, every smaller size)
SHADOW = "groundshadow"
TOP, FRAME = "top", "frame"


class MeasuredError(Exception):
    """Why a table can't be made (shown to the player)."""


# ---------------------------------------------------------------- the game's object files
def text_list(d):
    """(title, [(language, text, note)]) of a STR# or CTSS (text that isn't UTF-8 keeps its bytes, so text_bytes writes it back the same)."""
    if len(d) < 68 or struct.unpack_from("<H", d, 64)[0] != 0xFFFD:
        raise MeasuredError("one of the game table's text lists isn't laid out as the tracker reads them")
    n = struct.unpack_from("<H", d, 66)[0]
    o, out = 68, []
    for _ in range(n):
        lang = d[o]
        z = d.index(b"\0", o + 1)
        z2 = d.index(b"\0", z + 1)
        out.append((lang, d[o + 1:z].decode("utf-8", "surrogateescape"), d[z + 1:z2].decode("utf-8", "surrogateescape")))
        o = z2 + 1
    if o != len(d):
        raise MeasuredError("one of the game table's text lists isn't laid out as the tracker reads them")
    return d[:64].split(b"\0")[0].decode("latin1"), out


def object_files(parts, source, objds=1, drop=()):
    """The game table's object files: {"group", "objd": (key, bytes), "files": [(type, group, instance, i2, bytes)]}
    from the objects package's parts, for the OBJD named `source`. MeasuredError if it isn't one the tracker copies
    (one OBJD, or as many as the kind says, only the kinds of file in OBJECT_TYPES). drop: kinds left out of the copy."""
    objd = [p for p in parts if p[0] == T_OBJD and p[4][:64].split(b"\0")[0].decode("latin1", "replace") == source]
    if len(objd) != 1:
        raise MeasuredError("the game's %s isn't in its objects" % source)
    g = objd[0][1]
    files = [p for p in parts if p[1] == g and p[0] not in drop]
    if sum(p[0] == T_OBJD for p in files) != objds or any(p[0] not in OBJECT_TYPES for p in files):
        raise MeasuredError("the game's %s isn't one the tracker copies" % source)
    # (r19 Q2: 106 of the base game's 1,260 one-tile objects have code holding their own GUID, which a byte-for-byte
    # copy would go on naming; the end tables don't. Nor may anything name the group, which the copy leaves.)
    own = [struct.pack("<I", guid_of(p[4])) for p in files if p[0] == T_OBJD] + [struct.pack("<I", g)]
    if any(x in p[4] for p in files if p[0] != T_OBJD for x in own):
        raise MeasuredError("the game's %s names itself in its code, so a copy would too" % source)
    return {"group": g, "objd": objd[0], "files": files}


def _words(d):
    return list(struct.unpack_from("<%dH" % ((len(d) - 64) // 2), d, 64))


def _guid_at(objd, word):
    lo, hi = struct.unpack_from("<HH", objd, 64 + 2 * word)
    return lo | hi << 16


def guid_of(objd):
    return _guid_at(objd, W_GUID)


def new_objd(d, name, guid, price):
    """The game's OBJD with its name, GUID and price changed, and its proxy GUID too where that was its own GUID (as
    the game has it); nothing else."""
    b = bytearray(d)
    if len(d) >= 64 + 2 * (W_PROXY + 2) and guid_of(d) == _guid_at(d, W_PROXY):
        struct.pack_into("<HH", b, 64 + 2 * W_PROXY, guid & 0xFFFF, guid >> 16)
    nb = name.encode("latin1", "replace")[:63]
    b[:64] = nb + bytes(64 - len(nb))
    struct.pack_into("<HH", b, 64 + 2 * W_GUID, guid & 0xFFFF, guid >> 16)
    struct.pack_into("<H", b, 64 + 2 * W_PRICE, price)
    return bytes(b)


def text_bytes(title, lines):
    out = title.encode("latin1")[:63].ljust(64, b"\0") + struct.pack("<2H", 0xFFFD, len(lines))
    for lang, text, note in lines:
        out += bytes([lang]) + text.encode("utf-8", "surrogateescape") + b"\0" + note.encode("utf-8", "surrogateescape") + b"\0"
    return out


def text_now(raw):
    """(945) A made table's or decor's file with any text in it that isn't UTF-8 written as it is now, or `raw` itself. Up to 8.60 é and £ went
    in as one byte each, which the game shows as a wrong letter and check() refuses, so one undone then couldn't be put back."""
    out, old = [], False
    for t, g, i, i2, off, size in cc_check.read_header(bytes(raw)):
        d = bytes(raw[off:off + size])
        if t == T_CTSS:
            title, lines = text_list(d)
            now = lambda tx: re.sub(r"  +", " ", game_text(tx.encode("utf-8", "surrogateescape").decode("latin1"))).strip()[:200]
            new = [(lang, now(tx) if re.search(r"[\udc80-\udcff]", tx) else tx, note) for lang, tx, note in lines]
            # (990: a description with nothing left in it is the name again, as one is when it's made)
            new = [(lang, tx or next((n[1] for n in new if n[1]), "Made in Studio"), note) if was[1] else (lang, tx, note) for (lang, tx, note), was in zip(new, lines)]
            if new != lines:
                d, old = text_bytes(title, new), True
        out.append((t, g, i, i2, d))
    return w.package_bytes(out) if old else raw


def model_list(d, old, new):
    """The game's model list with every entry naming `old` (in any language) naming `new` instead."""
    title, lines = text_list(d)
    if not any(t.lower() == old.lower() for _, t, _ in lines):
        raise MeasuredError("the game table's model list doesn't name its model")
    return text_bytes(title, [(lang, new if t.lower() == old.lower() else t, note) for lang, t, note in lines])


# ---------------------------------------------------------------- the game's model, renamed
def object_names(d, base):
    """[(start, end, text)]: every length-prefixed name inside d that starts with `base` (any case), optionally with
    a ##0x........! group in front."""
    out, low, b = [], d.lower(), base.lower().encode("latin1")
    at = 0
    while True:
        k = low.find(b, at)
        if k < 0:
            return out
        at = k + 1
        for start in (k, k - 13):   # (bare, or after "##0x1c050000!")
            if start >= 1 and (start == k or low[start:start + 4] == b"##0x" and low[start + 12:start + 13] == b"!"):
                n = d[start - 1]
                end = start + n
                if n >= len(b) + (k - start) and end <= len(d) and all(32 <= c < 127 for c in d[start:end]):
                    if not out or out[-1][1] <= start - 1:
                        out.append((start, end, d[start:end].decode("latin1")))
                    break


def renamed(d, base, new_base, keys):
    """d with every name starting with `base` starting with `new_base` instead (with the tracker's ##0x1c050000!
    in front), and its links changed by `keys` ({(type, group, instance, i2): new key}). A link that isn't in keys
    stays the game's."""
    out, at = bytearray(), 0
    n = struct.unpack_from("<I", d, 4)[0]
    out += d[:8]
    for k in range(n):
        g, i, i2, t = struct.unpack_from("<4I", d, 8 + 16 * k)
        nt, ng, ni, ni2 = keys.get((t, g, i, i2), (t, g, i, i2))
        out += struct.pack("<4I", ng, ni, ni2, nt)
    at = 8 + 16 * n
    for start, end, text in object_names(d, base):
        bare = text.split("!", 1)[-1]
        new = w.PREFIX + new_base + bare[len(base):].lower()
        out += d[at:start - 1] + w.s7(new)
        at = end
    return bytes(out + d[at:])


def _shape_parts_at(d):
    """Where a shape's parts list starts (its count), read as cc_check.read_shape reads it."""
    r = cc_check.R(d, "shape")
    r.expect(r.u32(), 0xFFFF0001)
    r.raw(16 * r.u32())
    r.expect(r.u32(), 1)
    r.expect(r.u32(), T["SHPE"])
    r.s7(64)
    r.u32()
    ver = r.u32()
    cc_check.sg_resource(r)
    if ver not in (7, 8):
        raise MeasuredError("the game table's shape is a version the tracker doesn't copy")
    r.s7(64); r.take("2I"); r.s7(64); r.u32()
    gv = r.u32()
    r.raw(6 * r.u32())
    if gv > 3:
        r.s7()
    r.raw(4 * r.u32())
    for _ in range(r.u32()):
        if ver >= 8:
            r.raw(5); r.s7()
        else:
            r.raw(10)
    return r.o


def shape_with_parts(d, parts):
    """The shape d (already renamed) drawing `parts` [(group, material)]: the parts list rebuilt, each with the nine
    bytes the game's first part has."""
    at = _shape_parts_at(d)
    n = struct.unpack_from("<I", d, at)[0]
    if not n:
        raise MeasuredError("the game table's shape has no parts")
    r = cc_check.R(d, "shape")
    r.o = at + 4
    r.s7(); r.s7()
    tail = r.raw(9)
    rest_at = at + 4
    for _ in range(n):
        r.o = rest_at
        r.s7(); r.s7(); r.raw(9)
        rest_at = r.o
    body = struct.pack("<I", len(parts)) + b"".join(w.s7(g) + w.s7(m) + tail for g, m in parts)
    return d[:at] + body + d[rest_at:]


def shape_parts(d):
    return cc_check.read_rcol(d, T["SHPE"])["block"]["parts"]


# ---------------------------------------------------------------- the made shape
# each side of a box, by the way it faces: the two axes a finish runs along, and which way along them is to the right and up as that side's seen, the
# top's as seen from the front (+y, where a Sim comes to it), so writing in a photo reads (2305)
FACE_WAYS = {(0, 0, 1): ((0, 1), (-1, -1)), (1, 0, 0): ((1, 2), (1, 1)), (-1, 0, 0): ((1, 2), (-1, 1)), (0, 1, 0): ((0, 2), (-1, 1)), (0, -1, 0): ((0, 2), (1, 1)),
             (0, 0, -1): ((0, 1), (-1, 1))}


def _box(x0, y0, z0, x1, y1, z1, bottom=True):
    """A box's faces: (positions, normals, uvs, triangles), each face its own four corners (sharp edges), counter-
    clockwise seen from outside (as the game's meshes are), texture places in metres along the face, FACE_WAYS' way round."""
    P, N, U, F = [], [], [], []
    faces = [((0, 0, 1), [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]),
             ((1, 0, 0), [(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)]),
             ((-1, 0, 0), [(x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1)]),
             ((0, 1, 0), [(x1, y1, z0), (x0, y1, z0), (x0, y1, z1), (x1, y1, z1)]),
             ((0, -1, 0), [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)])]
    if bottom:
        faces.append(((0, 0, -1), [(x0, y1, z0), (x1, y1, z0), (x1, y0, z0), (x0, y0, z0)]))
    for n, corners in faces:
        (a, b), (ua, vb) = FACE_WAYS[n]
        k = len(P)
        for c in corners:
            P.append(c); N.append(n); U.append((ua * c[a], vb * c[b]))
        F += [k, k + 1, k + 2, k, k + 2, k + 3]
    return P, N, U, F


def middle_of(points):
    """The middle of the room some points take up."""
    return [(min(c) + max(c)) / 2 for c in zip(*points)]


def photos_centred(groups, finishes):
    """The made mesh's groups with the player's photo (a finish that's a picture, not one of the game's by name) moved so that one whole metre of
    it has its middle on the piece's, on every side (2322: its edges met down the middle of a piece on one tile). A wider or taller piece repeats it
    either way from there. Every part goes by the whole piece's middle, so the photo runs on from one to the next."""
    worn = dict(zip((TOP, FRAME), finishes))
    mid = middle_of([p for g in groups if g["name"] in worn for p in g["pos"]])
    out = []
    for g in groups:
        if isinstance(worn.get(g["name"]), tuple):
            uv = []
            for n, (u, v) in zip(g["norm"], g["uv"]):
                (a, b), (ua, vb) = FACE_WAYS[tuple(n)]
                uv.append((u + 0.5 - ua * mid[a], v + 0.5 - vb * mid[b]))
            g = dict(g, uv=uv)
        out.append(g)
    return out


def _join(boxes):
    P, N, U, F = [], [], [], []
    for p, n, u, f in boxes:
        k = len(P)
        P += p; N += n; U += u; F += [k + i for i in f]
    return P, N, U, F


def shape_groups(height, width, depth, top, base, leg):
    """The made mesh's groups for dbpf_write.mesh: the top, the frame and a ground shadow. Sizes in metres; the
    table stands on the tile's middle, its top's upper face at `height` (the slot's)."""
    hw, hd = width / 2, depth / 2
    under = height - top
    if under <= 0.05:
        raise MeasuredError("the top is too thick for a table this low")
    tops = [_box(-hw, -hd, under, hw, hd, height)]
    inset = 0.02
    if base == "four":   # (one at each corner, `inset` in from the top's edge)
        legs = []
        for sx in (-1, 1):
            for sy in (-1, 1):
                x0 = hw - inset - leg if sx > 0 else -hw + inset
                y0 = hd - inset - leg if sy > 0 else -hd + inset
                legs.append(_box(x0, y0, 0, x0 + leg, y0 + leg, under, False))
    elif base == "pedestal":
        foot = 0.03
        legs = [_box(-leg / 2, -leg / 2, foot, leg / 2, leg / 2, under, False),
                _box(-hw * 0.6, -hd * 0.6, 0, hw * 0.6, hd * 0.6, foot, False)]
    else:
        legs = [_box(-hw + inset, -hd + inset, 0, hw - inset, hd - inset, under, False)]
    out = []
    for name, boxes in ((TOP, tops), (FRAME, legs)):
        P, N, U, F = _join(boxes)
        out.append({"name": name, "pos": P, "norm": N, "uv": U, "faces": F})
    m = 0.08
    sp = [(-hw - m, -hd - m, 0.002), (hw + m, -hd - m, 0.002), (hw + m, hd + m, 0.002), (-hw - m, hd + m, 0.002)]
    out.append({"name": SHADOW, "pos": sp, "norm": [(0, 0, 1)] * 4, "uv": [(0, 1), (1, 1), (1, 0), (0, 0)],
                "faces": [0, 1, 2, 0, 2, 3], "opacity": 3})
    return out


def size_limits(k):
    """{"width", "depth", "top", "leg": (lowest, highest)} a kind takes (KINDS' row)."""
    return {f: v[1:3] for f, v in k["sizes"].items()} if k and k.get("sizes") else SIZE


def sizes_of(body, kind=None):
    """The player's sizes in metres, checked: (width, depth, top, leg) from {"width", "depth", "top", "leg"} in cm."""
    out, limits = [], size_limits(KINDS.get(kind))
    for k in ("width", "depth", "top", "leg"):
        v = body.get(k)
        lo, hi = limits[k]
        if type(v) not in (int, float) or isinstance(v, bool) or not math.isfinite(v) or not lo <= v <= hi:
            word = KINDS[kind]["sizes"][k][0].lower() if KINDS.get(kind, {}).get("sizes") else k
            raise MeasuredError("its %s must be from %d to %d%s" % (word, lo, hi, "" if word.capitalize() in madeshapes.COUNTS else " cm"))
        out.append(round(float(v), 1) / 100)
    return tuple(out)


# ---------------------------------------------------------------- making one
def free_guid(seed, taken):
    g = zlib.crc32(seed.encode("latin1")) & 0xFFFFFFFF
    for k in range(64):
        cand = (g + k * 0x9E3779B1) & 0xFFFFFFFF
        if cand not in taken and cand not in (0, 0xFFFFFFFF) and cand & 0xFF000000 != 0xFF000000:
            return cand
    raise MeasuredError("no free GUID could be found for it")


def free_group(seed, taken):
    """An object group of its own: 0x7F and a CRC-24 of the made table's name, as the game's are, stepped past any
    group the game or Downloads uses."""
    g = ccscan.crc24(seed.encode("latin1"))
    for k in range(64):
        cand = 0x7F000000 | ((g + k * 0x9E3779) & 0xFFFFFF)
        if cand not in taken:
            return cand
    raise MeasuredError("no free group could be found for it")


def _again(body):
    """What the names of a second try or later are also worked out from (body's "again"): its first ones were the game's or Downloads' already."""
    n = body.get("again", 1)
    return (n,) if n > 1 else ()


def make(objects, scene, kind, body, label, description, taken_guids, taken_groups):
    """The resources of a made table: kind (KINDS), body {"width", "depth", "top", "leg" (cm), "base" (BASES),
    "price", "top_finish", "frame_finish" (the game's floor texture names)}; objects: the base game's objects package
    parts; scene(kind, name): a model file of the game's by name ("cres", "shpe", "gmnd", "gmdc", "txmt"), or None,
    and scene("names", start): the names of its shapes, mesh nodes... that start so.
    {"resources", "name", "guid", "group", "kind", "copied": the game's model and mesh node it copies, "source": the
    game table's group}. MeasuredError if it can't be made."""
    k = KINDS.get(kind)
    if k is None:
        raise MeasuredError("that isn't a kind of table the tracker makes")
    if k.get("family") == "decor":
        return _make_decor(objects, scene, kind, k, body, label, description, taken_guids, taken_groups)
    width, depth, top, leg = sizes_of(body, kind)
    base = body.get("base")
    if base not in k.get("bases", BASES):
        raise MeasuredError("its base must be %s" % ("four legs, a pedestal or solid" if "bases" not in k else "one of those listed"))
    price = body.get("price")
    if type(price) is not int or not PRICE[0] <= price <= PRICE[1]:
        raise MeasuredError("its price must be from §%d to §%d" % PRICE)
    finishes = [body.get("top_finish"), body.get("frame_finish")]
    for f in finishes:   # (one of the game's textures by name, or the player's picture: (256, 256, RGBA bytes))
        if isinstance(f, tuple):
            if len(f) != 3 or f[:2] != (PICTURE, PICTURE) or not isinstance(f[2], (bytes, bytearray)) or len(f[2]) != PICTURE * PICTURE * 4:
                raise MeasuredError("a finish from a photo must be a %d by %d picture" % (PICTURE, PICTURE))
        elif not isinstance(f, str) or not re.fullmatch(r"[a-z0-9_\-.]{1,80}", f):
            raise MeasuredError("choose a finish for its top and its frame")
    label = (label or "").strip()
    if not 1 <= len(label) <= 40 or game_text(label) != label:
        raise MeasuredError("give it a name of up to 40 letters")
    description = game_text(description or "").strip()[:200]
    if k.get("family") == "bed":
        return _make_bed(objects, scene, kind, k, (width, depth, top, leg), body, finishes, label, description, price, taken_guids, taken_groups)
    obj = object_files(objects, k["source"], k.get("objds", 1), madeshapes.dropped(k))
    model = k["model"]
    cres, shpe = scene("cres", model + "_cres"), None
    if cres is None:
        raise MeasuredError("the game table's model isn't in the game's 3D files")
    shapes = [n for n in scene("names", model + "_") if n.endswith("_shpe") and not re.search(r"thumbnail|lod\d|shadow", n)]
    if len(shapes) != 1:
        raise MeasuredError("the game table's model isn't one the tracker copies")
    shpe = scene("shpe", shapes[0])
    gmnd_name = next((t for _s, _e, t in object_names(shpe or b"", model) if t.lower().endswith("_gmnd")), None)
    gmnd = scene("gmnd", gmnd_name.split("!")[-1].lower()) if gmnd_name else None
    gmdc_name = gmnd_name.split("!")[-1].lower()[:-5] + "_gmdc" if gmnd_name else None
    if shpe is None or gmnd is None or not gmdc_name:
        raise MeasuredError("the game table's model isn't in the game's 3D files")
    nodes = _node_heights(cres)
    if any(k.get(n) and k[n] not in nodes for n in ("slot", "hang")):
        raise MeasuredError("the game table's model has no surface slot")
    height = nodes[k["slot"]] if k.get("slot") else top
    parts = shape_parts(shpe)
    main = k.get("material") or next((m for g_, m in parts if "shadow" not in g_.lower() and m), None)
    shadow = next((m for g_, m in parts if g_.lower() == SHADOW), None)
    joints = _bones(scene("gmdc", gmdc_name)) if k.get("bones") else ()
    mat = scene("txmt", main.lower() + "_txmt") if main else None
    if mat is None or shadow is None:
        raise MeasuredError("the game table's materials aren't in the game's 3D files")

    stem = "s2t_%s_%s_%s" % (recolour.slug(label, "table"), kind,
                             "%08x" % (zlib.crc32(repr((kind, width, depth, top, leg, base, [_finish_tag(f) for f in finishes]) + _again(body)).encode()) & 0xFFFFFFFF))
    mtop, mframe = stem + "_" + TOP, stem + "_" + FRAME
    return _copied(obj, model, (cres, shpe, shapes[0], gmnd, gmnd_name, gmdc_name), mat, stem, kind, label, description, price,
                   [(SHADOW, shadow), (TOP, w.PREFIX + mtop), (FRAME, w.PREFIX + mframe)],
                   photos_centred(madeshapes.groups(k, (width, depth, top, leg), base, height, nodes[k["hang"]] if k.get("hang") else 0.0) if "shape" in k
                                  else shape_groups(height, width, depth, top, base, leg), finishes), [(mtop, finishes[0]), (mframe, finishes[1])],
                   height, taken_guids, taken_groups, joints)


def _make_bed(objects, scene, kind, k, sizes, body, finishes, label, description, price, taken_guids, taken_groups):
    """make() for a bed (studio/madebeds.py): body's "base" (its boards' style), "legs" and "bedding" (the game's own, by madebeds.BEDDING's key)."""
    legs, cover = body.get("legs"), madebeds.named(body.get("bedding"))
    if legs not in madebeds.LEGS:
        raise MeasuredError("choose its legs from those listed")
    if cover is None:
        raise MeasuredError("choose its bedding from those listed")
    obj = object_files(objects, k["source"], k["objds"])
    chain = madebeds.game_model(scene, k["model"])
    mat = scene("txmt", madebeds.frame_material(chain).lower() + "_txmt")
    if mat is None or scene("txmt", madebeds.BEDDING_NAME % cover + "_txmt") is None:
        raise MeasuredError("the game bed's materials aren't in the game's 3D files")
    stem = "s2t_%s_%s_%s" % (recolour.slug(label, "bed"), kind,
                             "%08x" % (zlib.crc32(repr((kind, sizes, body["base"], legs, cover, [_finish_tag(f) for f in finishes]) + _again(body)).encode()) & 0xFFFFFFFF))
    guid, group = free_guid(stem, taken_guids), free_group(stem, taken_groups)
    solids = photos_centred([dict(g, name=n) for n, g in madebeds.solid_groups(k, sizes, body["base"], legs)], finishes)
    res = madebeds.model_files(k, chain, stem, cover, [(g["name"], g) for g in solids], sizes[0])
    res += _materials(mat, [(stem + "_" + TOP, finishes[0]), (stem + "_" + FRAME, finishes[1])])
    res += _object_copy(obj, k["model"], stem, label, description, price, guid, group, taken_guids)
    return {"resources": res, "name": stem, "guid": guid, "group": group, "kind": kind, "height": sizes[0],
            "copied": [chain["cres"], *[chain[p][n] for p in ("body", "shadow") for n in (3, 5)]], "source": obj["group"]}


def _bones(gmdc):
    """The bones of the game's own mesh, [(turn, place)], for a made one with moving parts to move with: none of them turned."""
    if gmdc is None:
        raise MeasuredError("the game's mesh isn't in the game's 3D files")
    out = [(tuple(j[:4]), tuple(j[4:])) for j in cc_check.read_rcol(gmdc, T["GMDC"])["block"]["bones_at"]]
    if any(q != (0.0, 0.0, 0.0, 1.0) for q, _ in out):
        raise MeasuredError("the game's mesh isn't one the tracker copies")
    return out


def _copied(obj, model, chain, mat, stem, kind, label, description, price, parts, groups, finishes, height, taken_guids,
            taken_groups, joints=()):
    """make()'s resources: the game object's model chain renamed to `stem` (its shape's parts `parts`, its mesh
    `groups`), a material per (name, finish) from the game's `mat`, and its object files in a group of its own."""
    cres, shpe, shape_name, gmnd, gmnd_name, gmdc_name = chain
    guid = free_guid(stem, taken_guids)
    group = free_group(stem, taken_groups)
    new_model = stem
    # the copied model chain: its own keys first, so the links between them follow
    keys = {}
    for t, nm in ((T["CRES"], model + "_cres"), (T["SHPE"], shape_name), (T["GMND"], gmnd_name.split("!")[-1].lower()),
                  (T["GMDC"], gmdc_name)):
        g0, i0, i20 = ccscan.name_key(nm, t)
        new = w.PREFIX + new_model + nm[len(model):]
        g1, i1, i21 = ccscan.name_key(new, t)
        for gg in {0x1C0532FA, g0 if g0 is not None else 0x1C0532FA}:
            keys[(t, gg, i0, i20)] = (t, g1, i1, i21)
    res = []
    for t, d in ((T["CRES"], cres), (T["GMND"], gmnd)):
        nd = renamed(d, model, new_model, keys)
        res.append(_keyed(t, nd))
    sd = shape_with_parts(renamed(shpe, model, new_model, keys), parts)
    res.append(_keyed(T["SHPE"], sd))
    mesh_base = (new_model + gmdc_name[len(model):])[:-len("_gmdc")]
    res.append(w.mesh(mesh_base, groups, joints, click=True))
    res += _materials(mat, finishes)
    res += _object_copy(obj, model, new_model, label, description, price, guid, group, taken_guids)
    return {"resources": res, "name": new_model, "guid": guid, "group": group, "kind": kind, "height": height,
            "copied": [cres, gmnd], "source": obj["group"]}


def _materials(mat, finishes):
    """A copy of the game's material `mat` for each (name, finish), and the player's picture for a finish that is one."""
    res, m = [], cc_check.read_rcol(mat, T["TXMT"])["block"]
    base_tex = m["props"].get("stdMatBaseTextureName")
    if not base_tex:
        raise MeasuredError("the game table's material has no texture to swap")
    for mname, finish in finishes:
        if isinstance(finish, tuple):   # (the player's picture: a texture of its own, named after its material)
            res.append(picture_texture(mname, finish[2]))
            finish = w.PREFIX + mname
        props = [(pk, finish if pk.startswith("stdMatBase") and pk.endswith("TextureName") else pv) for pk, pv in m["props"].items()]
        res.append(w.material(mname, m["kind"], props, _textures(m["textures"], base_tex, finish), description=w.PREFIX + mname))
    return res


def _object_copy(obj, model, new_model, label, description, price, guid, group, taken_guids):
    """The game's object files (object_files') as a made piece's own, in the group `group` with the GUID `guid`."""
    res = []
    # the object files, in their own group (8.47: one object record a tile and one for the whole, each a GUID of its own)
    old_guid = guid_of(obj["objd"][4])
    guids, taken = {obj["objd"][2]: guid}, set(taken_guids) | {guid}
    for t, g_, i, i2, d in sorted(obj["files"], key=lambda p: p[:4]):
        if t == T_OBJD and i not in guids:
            guids[i] = free_guid("%s#%x" % (new_model, i), taken)
            taken.add(guids[i])
    for t, g_, i, i2, d in obj["files"]:
        if t == T_OBJD:
            main, plain = i == obj["objd"][2], file_words(label) or "Made item"   # (its name inside the file, in plain letters)
            d = new_objd(d, plain if main else "%s - %d" % (plain[:32], sorted(guids).index(i)), guids[i], price if main else _words(d)[W_PRICE])
        elif t == T_CTSS:
            title, lines = text_list(d)
            d = text_bytes(title, [(1, label, ""), (1, description or label, "")])
        elif t == T_STR and i == MODEL_LIST:
            d = model_list(d, model, w.PREFIX + new_model)
        elif t == T_NREF:   # (r19 Q2: a name of its own, so two objects don't share one; nothing points at it)
            d = new_model.encode("latin1")
        res.append((t, group, i, i2, d))
    if old_guid == guid:
        raise MeasuredError("no free GUID could be found for it")
    return res


def _textures(textures, base, new):
    """A material's texture list with its base texture swapped (the game's sculpture lists an environment cube too)."""
    return [new if str(x).lower() == base.lower() else x for x in textures]


def _make_decor(objects, scene, kind, k, body, label, description, taken_guids, taken_groups):
    """make() for decor from a photo: body {"shape": the mesh group photoshape.made_shape gives, "picture": (256,
    256, RGBA) (photoshape.picture's), "price"}."""
    shape, pic, price = body.get("shape"), body.get("picture"), body.get("price")
    if type(price) is not int or not PRICE[0] <= price <= PRICE[1]:
        raise MeasuredError("its price must be from §%d to §%d" % PRICE)
    if not isinstance(pic, tuple) or len(pic) != 3 or pic[:2] != (PICTURE, PICTURE) or len(pic[2]) != PICTURE * PICTURE * 4:
        raise MeasuredError("its picture must be %d by %d" % (PICTURE, PICTURE))
    if not isinstance(shape, dict) or not shape.get("faces") or len(shape["faces"]) // 3 > MAX_TRIANGLES:
        raise MeasuredError("its shape isn't one the tracker makes")
    label = (label or "").strip()
    if not 1 <= len(label) <= 40 or game_text(label) != label:
        raise MeasuredError("give it a name of up to 40 letters")
    description = game_text(description or "").strip()[:200]
    pos = shape["pos"]
    height = max(p[2] for p in pos)
    if min(p[2] for p in pos) < -1e-6 or height > DECOR_HEIGHT or max(max(abs(p[0]), abs(p[1])) for p in pos) > TILE:
        raise MeasuredError("its shape goes outside its tile")
    obj = object_files(objects, k["source"])
    model = k["model"]
    chain = _game_model(scene, model)
    mat = scene("txmt", k["material"] + "_txmt")
    shadow = next((mt for g_, mt in shape_parts(chain["shpe"]) if g_.lower() == SHADOW), None)
    if mat is None or shadow is None:
        raise MeasuredError("the game sculpture's materials aren't in the game's 3D files")
    stem = "s2t_%s_%s_%s" % (recolour.slug(label, "decor"), kind,
                             "%08x" % (zlib.crc32(repr((kind, [tuple(round(c, 4) for c in p) for p in pos], shape["faces"])).encode()
                                                  + bytes(pic[2])) & 0xFFFFFFFF))
    mbody, mshadow = stem + "_" + BODY, stem + "_" + SHADOW
    smat = scene("txmt", shadow.lower() + "_txmt")
    if smat is None:
        raise MeasuredError("the game sculpture's materials aren't in the game's 3D files")
    sm = cc_check.read_rcol(smat, T["TXMT"])["block"]
    groups = [dict(shape, name=BODY), _shadow_under(pos)]
    got = _copied(obj, model, (chain["cres"], chain["shpe"], chain["shape"], chain["gmnd"], chain["gmnd_name"],
                               chain["gmnd_name"][:-5] + "_gmdc"), mat, stem, kind, label, description, price,
                  [(SHADOW, w.PREFIX + mshadow), (BODY, w.PREFIX + mbody)], groups, [(mbody, pic)], height, taken_guids, taken_groups)
    got["resources"] += [shadow_texture(mshadow), _own_material(mshadow, sm, sm["props"].get("stdMatBaseTextureName") or "")]
    return got


SHADOW_PICTURE = 64   # (a made decor's own ground shadow: one soft oval, 8-bit alpha (format 3) as the game's shadows)


def shadow_texture(name):
    """(Sitting 3, 17 Dec: the jug's shadow was two blobs off to one side, the Vase Collection's picture of its own
    vases) a made decor's ground shadow, `name`_txtr: one soft oval filling the shadow's square, every smaller size."""
    return w.texture(name, SHADOW_PICTURE, SHADOW_PICTURE, 3, shadow_levels())


def shadow_levels():
    """The shadow's 8-bit alpha at every size, smallest first, as the game stores them."""
    n = SHADOW_PICTURE
    px = bytearray(n * n)
    for y in range(n):
        for x in range(n):
            r = math.hypot((x + 0.5) / n * 2 - 1, (y + 0.5) / n * 2 - 1)
            t = min(1.0, max(0.0, (0.95 - r) / 0.5))   # (clear just inside the square, darkest over the middle)
            px[y * n + x] = round(230 * t * t * (3 - 2 * t))
    levels = [bytes(px)]
    while n > 1:
        h = n // 2
        prev, nxt = levels[-1], bytearray(h * h)
        for y in range(h):
            for x in range(h):
                nxt[y * h + x] = (prev[2 * y * n + 2 * x] + prev[2 * y * n + 2 * x + 1] + prev[(2 * y + 1) * n + 2 * x]
                                  + prev[(2 * y + 1) * n + 2 * x + 1] + 2) // 4
        levels.append(bytes(nxt))
        n = h
    return levels[::-1]


def _own_material(mname, game, base_tex):
    """A copy of the game's material `game` (a read block) wearing the texture `mname` of its own."""
    finish = w.PREFIX + mname
    props = [(pk, finish if pk.startswith("stdMatBase") and pk.endswith("TextureName") else pv) for pk, pv in game["props"].items()]
    return w.material(mname, game["kind"], props, _textures(game["textures"], base_tex, finish), description=finish)


def _shadow_under(pos):
    """A ground shadow under a made shape's footprint, a little wider all round (as the game's are), in its tile."""
    m = 0.06
    x0 = max(-TILE, min(p[0] for p in pos) - m); x1 = min(TILE, max(p[0] for p in pos) + m)
    y0 = max(-TILE, min(p[1] for p in pos) - m); y1 = min(TILE, max(p[1] for p in pos) + m)
    sp = [(x0, y0, 0.01), (x1, y0, 0.01), (x1, y1, 0.01), (x0, y1, 0.01)]   # (1 cm up, as the game's own: 2 mm sat too close to a table top)
    return {"name": SHADOW, "pos": sp, "norm": [(0, 0, 1)] * 4, "uv": [(0, 1), (1, 1), (1, 0), (0, 0)],
            "faces": [0, 1, 2, 0, 2, 3], "opacity": 3}


def _finish_tag(f):
    return f if isinstance(f, str) else "photo%08x" % (zlib.crc32(bytes(f[2])) & 0xFFFFFFFF)


def picture_texture(name, rgba):
    """A made table's finish from the player's picture: `name`_txtr, 256 by 256, solid, DXT1 with every smaller size
    (as a made wall or floor's)."""
    from studio import paint, recolour
    b = bytearray(rgba)
    b[3::4] = b"\xff" * (len(b) // 4)
    fmt, levels = paint.dxt_levels(PICTURE, PICTURE, recolour.mip_levels(PICTURE, PICTURE, bytes(b)))
    if fmt != 4:
        raise MeasuredError("its picture couldn't be made solid")
    return w.texture(name, PICTURE, PICTURE, fmt, levels)


def _keyed(t, d):
    name = cc_check.read_rcol(d, t)["name"] if t not in (T["CRES"], T["GMND"]) else _own_name(d)
    g, i, i2 = ccscan.name_key(name, t)
    return (t, g, i, i2, d)


def _own_name(d):
    k = d.find(w.s7("cSGResource"))
    if k < 0:
        raise MeasuredError("one of the game table's model files isn't laid out as the game's are")
    o = k + len(w.s7("cSGResource")) + 8
    return d[o + 1:o + 1 + d[o]].decode("latin1")


def _node_heights(cres):
    import face3d
    return {k: v["at"][2] for k, v in face3d.object_nodes(cres).items()}


# ---------------------------------------------------------------- the checker's side (cc_check.check_object)
MAX_TRIANGLES = 2000
TILE = 0.5            # (a made table stays inside its tile: the middle to an edge)


def _by_bone(mesh, solid, bones):
    """{bone: [three corners a triangle]} of the first `solid` groups of a mesh whose every triangle moves with one bone alone, or MeasuredError."""
    import face3d
    which, much = face3d.element(mesh._g, cc_check.E_BONES, "<4B"), face3d.element(mesh._g, cc_check.E_WEIGHTS, "<3f")
    out, count = {}, sum(mesh.group_sizes[:solid])
    for tri in mesh.t[:count]:
        used = {(tuple(which[j]), tuple(much[j])) for j in tri} if max(tri) < min(len(which), len(much)) else set()
        one = next((n for n in range(len(bones)) if used == {((n, 0xFF, 0xFF, 0xFF), (1.0, 0.0, 0.0))}), None)
        if one is None:
            raise MeasuredError("part of its mesh doesn't move as one piece")
        out.setdefault(bones[one], []).append(tuple(tuple(mesh.v[j]) for j in tri))
    return out


def _same_triangles(a, b):
    """Two lists of triangles alike, in the mesh's order, to a hundredth of a millimetre (one is in a bone's own space, so its numbers are rounded)."""
    return len(a) == len(b) and all(abs(x - y) <= 1e-5 for s, t in zip(a, b) for p, q in zip(s, t) for x, y in zip(p, q))


def _game_model(scene, model):
    """The game table's model files the checker compares against, read by name."""
    shapes = [n for n in scene("names", model + "_") if n.endswith("_shpe") and not re.search(r"thumbnail|lod\d|shadow", n)]
    if len(shapes) != 1:
        raise MeasuredError("the game table's model isn't one the tracker copies")
    cres, shpe = scene("cres", model + "_cres"), scene("shpe", shapes[0])
    gm = next((t for _s, _e, t in object_names(shpe or b"", model) if t.lower().endswith("_gmnd")), None)
    gmnd = scene("gmnd", gm.split("!")[-1].lower()) if gm else None
    if cres is None or shpe is None or gmnd is None:
        raise MeasuredError("the game table's model isn't in the game's 3D files")
    return {"cres": cres, "shpe": shpe, "shape": shapes[0], "gmnd": gmnd, "gmnd_name": gm.split("!")[-1].lower()}


def _check_model(kind, k, got, of, scene, new_model):
    """MeasuredError unless a made piece's model, shape, mesh node and mesh are the game's, renamed, with a mesh of the tracker's making. Gives (the
    game's material its own are copies of, the game's shadow material)."""
    decor, model, more = k.get("family") == "decor", k["model"], kind in madeshapes.LIMITS
    gm = _game_model(scene, model)
    keys = {}
    gmdc_name = gm["gmnd_name"][:-5] + "_gmdc"
    for t, nm in ((T["CRES"], model + "_cres"), (T["SHPE"], gm["shape"]), (T["GMND"], gm["gmnd_name"]), (T["GMDC"], gmdc_name)):
        g0, i0, i20 = ccscan.name_key(nm, t)
        g1, i1, i21 = ccscan.name_key(w.PREFIX + new_model + nm[len(model):], t)
        for gg in {0x1C0532FA, g0 if g0 is not None else 0x1C0532FA}:
            keys[(t, gg, i0, i20)] = (t, g1, i1, i21)
    want = {T["CRES"]: renamed(gm["cres"], model, new_model, keys), T["GMND"]: renamed(gm["gmnd"], model, new_model, keys)}
    shadow = next((mt for g_, mt in shape_parts(gm["shpe"]) if g_.lower() == SHADOW), None)
    main = k.get("material") if more and k.get("bones") else next((mt for g_, mt in shape_parts(gm["shpe"]) if "shadow" not in g_.lower() and mt), None)
    bones = tuple(k.get("bones") or ())
    mtop, mframe = new_model + "_" + TOP, new_model + "_" + FRAME
    mbody = new_model + "_" + BODY
    own_parts = [(BODY, w.PREFIX + mbody)] if decor else [(TOP, w.PREFIX + mtop), (FRAME, w.PREFIX + mframe)]
    mshadow = new_model + "_" + SHADOW
    want[T["SHPE"]] = shape_with_parts(renamed(gm["shpe"], model, new_model, keys),
                                       [(SHADOW, w.PREFIX + mshadow if decor else shadow)] + own_parts)
    for t, d in want.items():
        key = of(t)[0]
        if got[key] != d or key[1:] != keys[next(kk for kk in keys if kk[0] == t)][1:]:
            raise MeasuredError("its %s isn't the game table's, renamed" % cc_check.WHAT[t])
    # the mesh: in its tile, its top at the slot
    nodes = _node_heights(gm["cres"])
    height = DECOR_HEIGHT if decor else nodes.get(k["slot"]) if k.get("slot") else 0.0
    mkey = of(T["GMDC"])[0]
    if height is None or mkey[1:] != keys[(T["GMDC"], 0x1C0532FA) + ccscan.name_key(gmdc_name, T["GMDC"])[1:]][1:]:
        raise MeasuredError("its mesh isn't named after its model")
    b = cc_check.read_rcol(got[mkey], T["GMDC"])["block"]
    names = [BODY, SHADOW] if decor else [TOP, FRAME, SHADOW]
    if [g_["name"] for g_ in b["groups"]] != names or bool(b["joints"]) != bool(bones) or b["morphs"] or b["triangles"] > MAX_TRIANGLES:
        raise MeasuredError("its mesh isn't one the tracker makes")
    if [g_["opacity"] for g_ in b["groups"]] != [0xFFFFFFFF] * (len(names) - 1) + [3] or [tuple(g_["bones"]) for g_ in b["groups"]] != [bones] * (len(names) - 1) + [()]:
        raise MeasuredError("its mesh isn't one the tracker makes")
    import face3d
    mesh = face3d.Mesh(got[mkey])
    if bones and [(q[:4], q[4:]) for q in map(tuple, b["bones_at"])] != _bones(scene("gmdc", gmdc_name)):
        raise MeasuredError("its moving parts don't move as the game's do")
    if not b["shape"] and not bones:   # (8.47)
        raise MeasuredError("it was made before 8.47 and can't be clicked on in the game: make it again")
    solid, at = [], 0
    for gname, n in zip(mesh.groups, mesh.group_sizes):
        if gname != SHADOW:
            solid += [tuple(tuple(mesh.v[j]) for j in tri) for tri in mesh.t[at:at + n]]
        at += n
    if bones:   # (28 Dec 2026: the clickable shape is each bone's own, in its own space)
        by_bone = _by_bone(mesh, len(names) - 1, bones)
        if b["shape"] or any(not _same_triangles([[tuple(c + d for c, d in zip(p, q[4:])) for p in tri] for tri in by_bone.get(n, [])], b["bone_shapes"][n]) for n, q in enumerate(b["bones_at"])):
            raise MeasuredError("its shape for clicking on isn't the mesh's own")
        why = madeshapes.check_moving(kind, by_bone)
        if why:
            raise MeasuredError(why)
    elif sorted(solid) != sorted(b["shape"]):
        raise MeasuredError("its shape for clicking on isn't the mesh's own")
    if more:   # (8.47: read by madeshapes.check's own numbers)
        why = madeshapes.check(kind, madeshapes.triangles(mesh), nodes.get(k["hang"], 0.0) if k.get("hang") else 0.0)
        if why:
            raise MeasuredError(why)
    at, tops = 0, []
    for gname, n in zip(mesh.groups, mesh.group_sizes):
        for tri in mesh.t[at:at + n]:
            for j in tri:
                x, y, z = mesh.v[j]
                if not more and (abs(x) > TILE + (0.1 if gname == SHADOW else 0) or abs(y) > TILE + (0.1 if gname == SHADOW else 0) \
                        or z < -1e-4 or z > height + 1e-4):
                    raise MeasuredError("its shape goes outside its tile or above its top")
                if gname == TOP:
                    tops.append(z)
        at += n
    if not decor and not more and (not tops or abs(max(tops) - height) > 1e-4):
        raise MeasuredError("its top isn't at the height things are put on it")
    return main, shadow


def check(raw, world, objects, scene):
    """None if `raw` is a made table as make() makes one from the game's own files (objects, scene as for make), else
    MeasuredError naming what's wrong. Its kind is read from its model's name (s2t_<name>_<kind>_<8 hex>). Read on its own terms: the copied files are the game's with only
    the changes make() allows; the mesh stays in its tile with its top at the slot; the materials are the game
    table's with a game texture; the GUID and group are no one else's."""
    entries = cc_check.read_header(bytes(raw))
    got = {}
    for t, g, i, i2, off, size in entries:
        if (t, g, i, i2) in got:
            raise MeasuredError("a file is in it twice")
        got[(t, g, i, i2)] = bytes(raw[off:off + size])
    # the model chain: one of each, named after one made model
    of = lambda t: [key for key in got if key[0] == t]
    if len(of(T["CRES"])) != 1:
        raise MeasuredError("it doesn't hold one model, shape, mesh node and mesh and its materials")
    cname = _own_name(got[of(T["CRES"])[0]])
    m = re.fullmatch(re.escape(w.PREFIX) + r"(s2t_[a-z0-9_]{1,60})_cres", cname)
    if not m:
        raise MeasuredError("its model isn't named as the tracker names its own")
    new_model = m.group(1)
    kind = re.fullmatch(r"s2t_[a-z0-9]{0,24}_([a-z]+)_[0-9a-f]{8}", new_model)
    k = KINDS.get(kind.group(1)) if kind else None
    if k is None:
        raise MeasuredError("its model isn't named after a kind of table the tracker makes")
    decor, bed = k.get("family") == "decor", k.get("family") == "bed"
    chain = (T["CRES"], T["SHPE"], T["GMND"], T["GMDC"])
    if any(len(of(t)) != (2 if bed else 1) for t in chain[1:]) or len(of(T["TXMT"])) != 2:   # (a table's top and frame; decor's body and its own shadow)
        raise MeasuredError("it doesn't hold one model, shape, mesh node and mesh and its materials")
    model = k["model"]
    obj = object_files(objects, k["source"], k.get("objds", 1), madeshapes.dropped(k))
    if bed:   # (its shadows have a shape and a mesh of their own)
        main, shadow = madebeds.check_model(kind.group(1), k, [(key, got[key]) for t in chain for key in of(t)], scene, new_model), None
    else:
        main, shadow = _check_model(kind.group(1), k, got, of, scene, new_model)
    mshadow = new_model + "_" + SHADOW
    own_parts = [(p, w.PREFIX + new_model + "_" + p) for p in ((BODY,) if decor else (TOP, FRAME))]
    # the materials: the game table's, each with one of the game's textures
    if decor:
        main = k["material"]
    gmat = scene("txmt", main.lower() + "_txmt") if main else None
    if gmat is None:
        raise MeasuredError("the game table's material isn't in the game's 3D files")
    gb0 = cc_check.read_rcol(gmat, T["TXMT"])["block"]
    mine = {m_.lower() + "_txmt": gb0 for _p, m_ in own_parts}
    if decor:   # (its shadow: the game sculpture's shadow material wearing a picture of its own)
        smat = scene("txmt", (shadow or "").lower() + "_txmt")
        if smat is None:
            raise MeasuredError("the game table's material isn't in the game's 3D files")
        mine[(w.PREFIX + mshadow).lower() + "_txmt"] = cc_check.read_rcol(smat, T["TXMT"])["block"]
    pictures = set()
    for key in of(T["TXMT"]):
        mb = cc_check.read_rcol(got[key], T["TXMT"])
        nm = mb["name"].lower()
        if nm not in mine or key[1:] != ccscan.name_key(mb["name"], T["TXMT"]):
            raise MeasuredError("a material isn't one of its own")
        gb = mine[nm]
        mb = mb["block"]
        tex = mb["props"].get("stdMatBaseTextureName")
        if mb["kind"] != gb["kind"] or list(mb["props"]) != list(gb["props"]) \
                or mb["textures"] != _textures(gb["textures"], gb["props"].get("stdMatBaseTextureName") or "", tex or ""):
            raise MeasuredError("a material isn't the game table's with a new texture")
        if any(v != gb["props"][pk] and not (pk.startswith("stdMatBase") and pk.endswith("TextureName")) for pk, v in mb["props"].items()):
            raise MeasuredError("a material isn't the game table's with a new texture")
        own = nm[:-len("_txmt")]   # (a picture of its own is named after its material)
        if tex and tex.lower() == own:
            pic = (T["TXTR"],) + ccscan.name_key(own + "_txtr", T["TXTR"])
            if pic not in got:
                raise MeasuredError("a material's picture isn't in it")
            img = cc_check.read_rcol(got[pic], T["TXTR"])
            if own == (w.PREFIX + mshadow).lower():
                if got[pic] != shadow_texture(mshadow)[4]:
                    raise MeasuredError("a material's picture isn't one the tracker makes")
            elif img["name"].lower() != own + "_txtr" or img["block"]["width"] != PICTURE or img["block"]["height"] != PICTURE \
                    or img["block"]["format"] != 4:
                raise MeasuredError("a material's picture isn't one the tracker makes")
            pictures.add(pic)
            continue
        if decor:
            raise MeasuredError("its material doesn't wear its own picture")
        g_, i_, i2_ = ccscan.name_key(tex or "", T["TXTR"])
        if not tex or g_ is not None or world.has(T["TXTR"], None, i_, i2_) != "game":
            raise MeasuredError("a material's texture isn't one of the game's")
    # the object files: the game table's, in a group of its own
    files = {key: d for key, d in got.items() if key[0] in OBJECT_TYPES}
    groups = {key[1] for key in files}
    if len(groups) != 1 or len(files) + sum(len(of(t)) for t in chain) + len(of(T["TXMT"])) + len(pictures) != len(got) or len(of(T["TXTR"])) != len(pictures):
        raise MeasuredError("it holds files the tracker doesn't make")
    group = groups.pop()
    if group & 0xFF000000 != 0x7F000000 or group in world.game_groups or world.group_in_downloads(group):
        raise MeasuredError("its object group is one the game or Downloads already uses")
    src = {(t, i, i2): d for t, g_, i, i2, d in obj["files"]}
    if sorted(src) != sorted((t, i, i2) for t, g_, i, i2 in files):
        raise MeasuredError("its object files aren't the game table's")
    seen = set()
    for (t, g_, i, i2), d in files.items():
        s = src[(t, i, i2)]
        if t == T_OBJD:
            nm = d[:64].split(b"\0")[0]
            if len(d) != len(s) or d != new_objd(s, nm.decode("latin1"), guid_of(d), _words(d)[W_PRICE]):
                raise MeasuredError("its object record changes more than its name, GUID and price")
            if not 1 <= len(nm) <= 40 or d[:64] != nm + bytes(64 - len(nm)) or not all(32 <= c for c in nm):
                raise MeasuredError("its object record's name isn't one the tracker writes")
            guid, price = guid_of(d), _words(d)[W_PRICE]
            if guid in world.object_guids or guid in world.covering_guids or guid in (0, 0xFFFFFFFF) or guid == guid_of(s) or guid in seen:
                raise MeasuredError("its GUID is one the game or Downloads already uses")
            seen.add(guid)
            if not PRICE[0] <= price <= PRICE[1] if i == obj["objd"][2] else price != _words(s)[W_PRICE]:
                raise MeasuredError("its price isn't one the tracker sets")
        elif t == T_CTSS:
            title, lines = text_list(d)
            if title != text_list(s)[0] or len(lines) != 2 or any(lang != 1 or note or not 1 <= len(tx) <= 200 or game_text(tx) != tx for lang, tx, note in lines):
                raise MeasuredError("its catalogue text isn't one the tracker writes")
        elif t == T_NREF:
            if d != new_model.encode("latin1"):
                raise MeasuredError("its object's name isn't its own")
        elif t == T_STR and i == MODEL_LIST:
            if d != model_list(s, model, w.PREFIX + new_model):
                raise MeasuredError("its model list doesn't name its own model where the game table's named its own")
        elif d != s:
            raise MeasuredError("its object files aren't the game table's, byte for byte")
    return None


# ---------------------------------------------------------------- the game's files, for the server
def objects_file(install):
    import os
    return os.path.join(install, "Base", "TSData", "Res", "Objects", "objects.package")


class GameSource:
    """The game's tables to copy: object files from the base game's objects package, models from 3D faces' furniture
    index (face3d.Planner._objects). `objects` and `scene` are what make() and check() take."""

    def __init__(self, planner, install):
        self.planner = planner
        self.path = objects_file(install)
        self._parts = None

    def objects(self):
        """The objects package's parts of the kinds a made table copies (read once; about 9 MB of the 140)."""
        if self._parts is None:
            import dbpf
            try:
                pk = dbpf.Package(self.path)
                self._parts = [(e[0], e[1], e[2], e[3], pk.data(e)) for e in pk.entries if e[0] in OBJECT_TYPES]
            except (OSError, ValueError) as e:
                raise MeasuredError("the game's objects couldn't be read (%s)" % why(e)) from None
        return self._parts

    def scene(self, kind, name):
        if kind == "names_txmt":   # (only whether it's there, without reading it)
            return name.lower() in self.planner._objects()["txmt"]
        if kind == "names":
            return sorted(n for n in self.planner._objects()["shpe"] if n.startswith(name.lower()))
        return self.planner._obj_res(kind, name.lower())

    def bedding(self):
        """{key: what the page calls it} of the game's bedding a made bed can wear, those this game has."""
        return {b: word for b, word in madebeds.BEDDING.items() if self.scene("names_txmt", madebeds.BEDDING_NAME % b + "_txmt")}

    def heights(self):
        """{kind: its top's height in metres} for the kinds whose game table and model are here."""
        out = {}
        for key, k in KINDS.items():
            d = self.scene("cres", k["model"] + "_cres")
            if k.get("family") == "bed":
                if d and self.bedding():
                    out[key] = k["high"]
                continue
            h = _node_heights(d).get(k["slot"]) if d and k.get("slot") else madeshapes.SEAT if d and k.get("seats") else 1.0 if d and k.get("shape") in ("bookcase", "wardrobe", "drawers") else None
            if h:
                out[key] = h
        return out
