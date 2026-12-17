"""(Phase 6, Lot maker stage 2) Lots for the game's lot bin, made from the game's own empty lots.

The game makes every new lot in the neighbourhood from one of its lot templates (`<pack>\\TSData\\Res\\LotTemplates\\
LotTemplate<W>x<D>.package`, and CommunityLotTemplate... for community lots): a lot with nothing on it but the mailbox,
the trash can and the six street portals. The base game has ten sizes and Nightlife adds six; the copies the later packs
carry are byte for byte the same. A bin lot (`LotCatalog\\cx_<n>.package`, research r12) is such a lot plus three
things the templates don't have, read from the 64 lots in the Legacy copy's bin:

- its name and description in its lot definition (0x6C589723). The flags stay the template's: 0x02, which every bin lot
  has and no template does, means "has a house" (r14), so an empty lot leaves it off, as the game does for its own
  empty lots, until walls are built on it;
- the name list STR# 0xA46, the name twice for each of the game's 22 languages and no descriptions (the form 33 of
  the 64 have; r14: the bin's own save writes it);
- the bin's token list 0x8DC0278D, empty here (version 0x6F, no tokens, as 9 of the 64 shipped lots have it);
- 0xCD8B6498, six bytes the same in all 64 (01 00 01 00 00 00);
- its pictures 0x856DDBAC, 300 by 300 JPEGs, the lot floor by floor: 0x35CA0000 (walls down), 0x35CA0004 (walls up),
  0x35CA0002 (with the roof), 0x35CA0001 and 0x35CA0005, in all 64; higher floors only on lots that have them. The
  game draws its own when a lot is saved in the bin; a made lot has a plan of its own instead (blocks_jpeg).

Everything else is the template's own record, copied byte for byte; the template's compressed-parts list (0xE86B1EEF)
is left out, since the tracker writes every part uncompressed. Research: r12, r13, r14 (TS2Anthropometry\\notes) and
the Phase 6 notes. Whether the bin lists it, places it and the lot loads is Phase 6's first sitting (S1)."""
import os
import re
import struct

T_LOTDEF = 0x6C589723
T_TOKENS = 0x8DC0278D
T_BINMARK = 0xCD8B6498
T_PICTURE = 0x856DDBAC
T_STRINGS = 0x53545223
NAME_LIST = 0xA46              # the STR# instance of a bin lot's name, in every language
LANGUAGES = (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 14, 15, 16, 17, 18, 19, 20, 26, 28, 35)
T_CLST = 0xE86B1EEF            # the compressed parts' list: not written (nothing is compressed)
GROUP = 0xFFFFFFFF             # every lot part's group (r12)
TOKENS = struct.pack("<3I", 0x6F, 0, 0)
BINMARK = bytes([1, 0, 1, 0, 0, 0])
PICTURES = (0x35CA0000, 0x35CA0001, 0x35CA0002, 0x35CA0004, 0x35CA0005)
PICTURE_SIDE = 300
FLAG_HOUSE = 0x02              # "has a house": on every bin lot, on no template; not on an empty lot
KINDS = {"home": "LotTemplate", "community": "CommunityLotTemplate"}
TEMPLATE = re.compile(r"(Community)?LotTemplate([1-6])0x([1-6])0\.package")
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9 ',.&()!?\-]{0,39}")      # (plain letters until the sitting has tried more)
MAX_DESCRIPTION = 300
DEF_VERSION = 6                # what the templates and 41 of the 64 bin lots have


class LotError(ValueError):
    """A lot that can't be made, said for the player."""


def templates(install):
    """{(kind, width, depth): path} of the install's lot templates, width and depth in tiles (30 for "3 blocks"), the
    last pack's copy where several have one."""
    out = {}
    for pack in sorted(os.listdir(install)) if os.path.isdir(install) else ():
        folder = os.path.join(install, pack, "TSData", "Res", "LotTemplates")
        for name in sorted(os.listdir(folder)) if os.path.isdir(folder) else ():
            m = TEMPLATE.fullmatch(name)
            if m:
                out[("community" if m.group(1) else "home", int(m.group(2)) * 10, int(m.group(3)) * 10)] = os.path.join(folder, name)
    return out


def _s7(b, o):
    n = sh = 0
    while True:
        if o >= len(b) or sh > 28:
            raise LotError("its lot definition is cut short")
        c = b[o]
        o += 1
        n |= (c & 0x7F) << sh
        sh += 7
        if not c & 0x80:
            break
    if o + n > len(b):
        raise LotError("its lot definition is cut short")
    return b[o:o + n], o + n


def _w7(s):
    n, out = len(s), bytearray()
    while True:
        out.append((n & 0x7F) | (0x80 if n > 0x7F else 0))
        n >>= 7
        if not n:
            return bytes(out) + s


def read_def(raw):
    """The lot definition 0x6C589723 (r14 D, FUN_008c9fd0) as a dict: "head" (its 64-byte name block), "version",
    "width" and "depth" (in 10-tile blocks), "type" (0 home, 1 community), "roads", "rotation", "flags", "name",
    "description" (bytes), "corners" (the corner heights, floats) and "tail" (the later versions' fields, kept as
    bytes). Versions 6 to 11 only, as every bin lot and template is. LotError when it isn't one."""
    if len(raw) < 64 + 2 + 8 + 3 + 4:
        raise LotError("its lot definition is cut short")
    o = 64
    version, = struct.unpack_from("<H", raw, o)
    if not 6 <= version <= 11:
        raise LotError("its lot definition is a version the tracker doesn't read")
    width, depth = struct.unpack_from("<II", raw, o + 2)
    kind, roads, rotation = raw[o + 10:o + 13]
    flags, = struct.unpack_from("<I", raw, o + 13)
    o += 17
    name, o = _s7(raw, o)
    desc, o = _s7(raw, o)
    if o + 4 > len(raw):
        raise LotError("its lot definition is cut short")
    n, = struct.unpack_from("<I", raw, o)
    if n != (width + 1) * (depth + 1) or o + 4 + 4 * n > len(raw):
        raise LotError("its lot definition's corner heights don't match its size")
    corners = list(struct.unpack_from("<%df" % n, raw, o + 4))
    return {"head": raw[:64], "version": version, "width": width, "depth": depth, "type": kind, "roads": roads,
            "rotation": rotation, "flags": flags, "name": name, "description": desc, "corners": corners,
            "tail": raw[o + 4 + 4 * n:]}


def def_bytes(d):
    """The record read_def read (read_def(def_bytes(d)) == d, and the same bytes back for every lot)."""
    return (d["head"] + struct.pack("<HII", d["version"], d["width"], d["depth"])
            + bytes([d["type"], d["roads"], d["rotation"]]) + struct.pack("<I", d["flags"])
            + _w7(d["name"]) + _w7(d["description"]) + struct.pack("<I", len(d["corners"]))
            + struct.pack("<%df" % len(d["corners"]), *d["corners"]) + d["tail"])


def check_words(name, description):
    """(name, description) as the game stores them (bytes), or LotError for the player."""
    if not isinstance(name, str) or not NAME.fullmatch(name) or name.endswith(" "):
        raise LotError("its name can have up to 40 plain letters, digits, spaces and simple punctuation")
    if not isinstance(description, str) or len(description) > MAX_DESCRIPTION or \
            not re.fullmatch(r"[ -~\n]*", description):
        raise LotError("its description can have up to %d plain letters, digits and punctuation" % MAX_DESCRIPTION)
    return name.encode("ascii"), description.replace("\n", " ").encode("ascii")


STREET = 10    # (tiles of street and pavement inside every lot, along the side that faces the road: c3DArray 3)


def street_colour(k):
    """The colour of the street strip's line k, counted from the lot's outer edge: pavement, verge, six of road and
    the same back (the game's templates: sidewalk, nothing, road_sidelines, asphalt and whitelines)."""
    if k in (0, STREET - 1):
        return (196, 190, 176)
    if k in (1, STREET - 2):
        return (120, 150, 92)
    return (72, 74, 78)


def plan_picture(width, depth, floors=(), walls=()):
    """The bin's picture of a width x depth lot (tiles, as its template is named: the lot's arrays' two axes): a plan
    of the lot's grass with the street, which takes the front 10 tiles of the lot, along the bottom, as 8-pixel blocks
    (jpegflat.blocks_jpeg). floors: tiles (x, y) with a floor, drawn light; walls: unit walls ((xa, ya), (xb, yb)),
    drawn dark on the blocks either side, both in the lot's own tiles. The game draws its own when the lot is saved.
    A lot runs back from the street along its first axis (every template's tiles x 0 to 9 are its street), so the
    picture is the lot from above with the street at the foot, as the Lot maker's plan is: depth tiles across, width
    down, lot tile (x, y) at the picture's (depth - 1 - y, width - 1 - x)."""
    from studio import jpegflat
    floors = {(depth - 1 - y, width - 1 - x) for x, y in floors}
    walls = [((depth - a[1], width - a[0]), (depth - b[1], width - b[0])) for a, b in walls]
    width, depth = depth, width
    n = PICTURE_SIDE // 8 + 1                    # blocks a side (38)
    scale = (n - 2) / max(width, depth)          # blocks a tile, with a 1-block edge each side
    w, d = max(2, round(width * scale)), max(2, round(depth * scale))
    x0, y0 = (n - w) // 2, (n - d) // 2
    edges = {(min(a[0], b[0]), min(a[1], b[1]), a[0] == b[0]) for a, b in walls}   # (corner, upright)

    def colour(bx, by):
        if not (x0 <= bx < x0 + w and y0 <= by < y0 + d):
            return (152, 146, 134)
        at = lambda b, o: int((b - o) / scale)
        tx, ty = at(bx, x0), at(by, y0)
        k = depth - 1 - ty                       # (lines from the front edge)
        if k < STREET:
            if k == STREET // 2 and bx % 3 == 2:
                return (200, 196, 180)           # (the white line down the middle)
            return street_colour(k)
        px, py, ex, ey = at(bx - 1, x0), at(by - 1, y0), at(bx + 1, x0), at(by + 1, y0)
        if (px != tx and (tx, ty, True) in edges or ex != tx and (tx + 1, ty, True) in edges
                or py != ty and (tx, ty, False) in edges or ey != ty and (tx, ty + 1, False) in edges):
            return (59, 58, 55)
        if (tx, ty) in floors:
            return (226, 220, 205)
        if scale * 10 >= 2 and (bx > x0 and px // 10 != tx // 10 or by > y0 and py // 10 != ty // 10):
            return (88, 128, 64)
        return (104, 150, 76)
    return jpegflat.blocks_jpeg(PICTURE_SIDE, PICTURE_SIDE, colour)


def template_parts(path):
    """[(type, group, instance, instance2, bytes)] of a lot template, unpacked, without the compressed-parts list."""
    import dbpf
    pkg = dbpf.Package(path)
    return [(t, g, i, i2, bytes(pkg.data((t, g, i, i2, off, size)))) for t, g, i, i2, off, size in pkg.entries if t != T_CLST]


T_CRES, T_TXMT, T_TXTR = 0xE519C933, 0x49596978, 0x1C4A276C
LEFTOVER_NAME = re.compile(rb"[A-Za-z][0-9]{3}_Lot[0-9]+![A-Za-z0-9_]+", re.I)   # (N004_Lot4!imposter_cres)


def _leftover(p):
    """A part the played lot a template was saved from left in it (r25): its bin mark, its pictures, or its imposter
    (a CRES, TXMT or TXTR named after that lot)."""
    if p[0] in (T_BINMARK, T_PICTURE):
        return True
    return p[0] in (T_CRES, T_TXMT, T_TXTR) and bool(LEFTOVER_NAME.search(p[4][:400]))


def without_leftovers(parts):
    """A template's parts without what a played lot left in it (_leftover): the four community templates (4 x 5,
    5 x 4, 5 x 5 and 6 x 3) University and the later packs ship were saved from one, and are plain without those
    parts (r25). Only when the template's street strip (array 3) is its own size: the base game's copies of those four
    have the wrong one (the game remakes it), so they come back as they are, for plain_def to refuse."""
    keep = [p for p in parts if not _leftover(p)]
    if len(keep) == len(parts):
        return parts
    from studio import lotwalls
    try:
        d = read_def(next(p for p in keep if p[0] == T_LOTDEF)[4])
        a = lotwalls.read_array(next(p for p in keep if p[0] == lotwalls.T_ARRAY and p[2] == 3)[4])
    except (StopIteration, LotError, ValueError, struct.error):
        return parts
    return keep if (a["w"], a["h"]) == (d["width"] * 10, d["depth"] * 10) else parts


def plain_def(parts):
    """The lot definition part of a plain template (one with nothing a bin lot adds: no bin flag, token list,
    0xCD8B6498 or pictures; all but four community templates, which were saved from a played lot: without_leftovers
    makes those plain) and its fields. LotError for any other."""
    defs = [p for p in parts if p[0] == T_LOTDEF]
    if len(defs) != 1 or any(p[1] != GROUP for p in parts):
        raise LotError("the game's lot template isn't one the tracker knows")
    if any(p[0] in (T_TOKENS, T_BINMARK, T_PICTURE) or p[:3] == (T_STRINGS, GROUP, NAME_LIST) for p in parts):
        raise LotError("the game's lot template isn't one the tracker knows")
    d = read_def(defs[0][4])
    if d["version"] != DEF_VERSION or d["flags"] & FLAG_HOUSE:
        raise LotError("the game's lot template isn't one the tracker knows")
    return defs[0], d


def name_list(name):
    """The bin lot's name list (STR# 0xA46) for a name (bytes, check_words): format 0xFFFD, the name twice for each
    language, no descriptions."""
    out = [bytes(64), struct.pack("<HH", 0xFFFD, 2 * len(LANGUAGES))]
    for lang in LANGUAGES:
        out += [bytes([lang]) + name + b"\0\0"] * 2
    return b"".join(out)


def empty_lot(parts, name, description=""):
    """An empty bin lot from a plain template's parts (template_parts, plain_def): {"resources": [...], "width",
    "depth" (tiles), "type", "name"}. Raises LotError."""
    name_b, desc_b = check_words(name, description)
    part, d = plain_def(parts)
    defs = [part]
    d = {**d, "name": name_b, "description": desc_b}
    t, g, i, i2, _ = defs[0]
    out = [p for p in parts if p[0] != T_LOTDEF] + [(t, g, i, i2, def_bytes(d))]
    out.append((T_TOKENS, GROUP, 1, 0, TOKENS))
    out.append((T_BINMARK, GROUP, 0, 0, BINMARK))
    out.append((T_STRINGS, GROUP, NAME_LIST, 0, name_list(name_b)))
    pic = plan_picture(d["width"] * 10, d["depth"] * 10)
    out += [(T_PICTURE, GROUP, k, 0, pic) for k in PICTURES]
    return {"resources": out, "width": d["width"] * 10, "depth": d["depth"] * 10, "type": d["type"], "name": name}
