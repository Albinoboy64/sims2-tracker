"""(8.45, OUTSTANDING 56) A made lot's distance model: the house as the neighbourhood view draws it.

The game keeps a low-detail model of each lot in its lot file (its "imposter"). Its lot templates have only a flat one,
and the game draws a new one only when something is built on the lot in Build mode, never for playing or saving (seen on
the Legacy copies: every made lot with stairs added in the game got one, none that was only played did). So a made
house showed as bare ground from the neighbourhood. This writes one as the game does, measured on its own lots:

- a mesh (GMDC): a rectangle for each side of each straight run of wall, by storey, facing out from that side; the
  roofs; and the ground, the template's own, a corner every 10 tiles. Lot tiles and metres, as the records have them.
- pictures (TXTR, 128 by 128, plain colour): the wall sides on pages of their own ("walls_0", ...), 8 pixels a tile and
  a metre with a pixel's gap; the ground and roofs from above at 2 pixels a tile (u = x / 64, v = 1 - y / 64); and a
  light map in the colours most of the game's own have (LIT, SHADE), fading over 3 pixels at the lot's edge.
- the shape (SHPE), its materials (the game's ImposterWallMaterial, ImposterRoofMaterial and ImposterTerrainMaterial),
  the mesh node and a model (CRES).

Each made lot's names start with a tag of its own. Not drawn: things on the lot, and the street, which the neighbourhood
draws. Once the player builds on the lot, the game draws its own over this.

The mesh is worked out from the lot's own records, so check() works it out again and wants the same bytes."""
import hashlib
import math
import re
import struct

from studio import lots, lotwalls

SIDE = 128                  # pixels a page, both ways
PER = 8                     # wall picture pixels a tile, and a metre
RUN_MOST = 15               # tiles of wall one picture holds
PAGES_MOST = 29             # (the game's own most: walls_0 to walls_28)
EAVE, SLOPE, DROP = 0.5, 1.0, 0.225     # (as the Lot maker's 3D view draws a roof, r33)
LIT, SHADE = (255, 247, 231), (193, 183, 165)
GLASS, FRAME, WOOD = (120, 142, 156), (232, 230, 222), (112, 74, 48)
ENDS = (221, 214, 199)      # a gable's end: the game leaves it "blank"
SIDES = {"wall": b"ImposterWallMaterial", "roof": b"ImposterRoofMaterial", "terrain": b"ImposterTerrainMaterial"}
E_POS, E_NORMAL, E_UV, E_BONE = 0x5B830781, 0x3B83078B, 0xBB8307AB, 0xDB830795


class Bad(lots.LotError):
    pass


def _types():
    from studio import cc_check
    return cc_check.T


# ---------------------------------------------------------------- what's on the lot, from its own records
def read(res):
    """What the model shows, from a lot's records {(type, group, instance, instance2): bytes}: {"runs": [{"a", "b" (corner
    tiles), "z0", "z1" (heights at a and b), "level", "right", "left" (a covering a tile)}], "roofs": [(x0, x1, y0, y1,
    height, shape, covering)], "floors": {(x, y): covering}, "size": (w, d)}."""
    one = {k[:3]: v for k, v in res.items()}
    at = lambda t, i: one[(t, lots.GROUP, i)]
    heights, floor = lotwalls.read_array(at(lotwalls.T_ARRAY, 1)), lotwalls.read_array(at(lotwalls.T_ARRAY, 0))
    w, d = floor["w"], floor["h"]
    z = lambda x, y, lev: struct.unpack("<f", heights["cells"][lev * (w + 1) * (d + 1) + x * (d + 1) + y])[0]
    graph = lotwalls.read_graph(at(lotwalls.T_GRAPH, 0x18))
    nodes = {n[0]: (int(n[1]), int(n[2]), n[3]) for n in graph["nodes"]}
    kind = {r[0]: r[1:] for r in lotwalls.read_layer(at(lotwalls.T_LAYER, lotwalls.LAYER))["rows"]}
    names = {i: g for g, i, _ in lotwalls.read_smap(at(lotwalls.T_SMAP, lotwalls.WALLS_MAP))["rows"]}
    unit = {}
    for wid, a, _, b, _ in graph["walls"]:
        (xa, ya, lev), (xb, yb, _) = nodes[a], nodes[b]
        t, right, left = kind[wid]
        if t != lotwalls.WALL_TYPE:
            continue
        if (xb, yb) < (xa, ya):
            (xa, ya), (xb, yb), right, left = (xb, yb), (xa, ya), left, right
        unit[(lev, xb == xa, xa, ya)] = (names[right], names[left])
    runs = []
    for lev, up, x, y in sorted(unit, key=lambda u: (u[0], u[1], u[2] if u[1] else u[3], u[3] if u[1] else u[2])):
        step = (0, 1) if up else (1, 0)
        last = runs[-1] if runs else None
        if last and last["level"] == lev and last["up"] == up and last["b"] == (x, y) and len(last["right"]) < RUN_MOST:
            last["b"] = (x + step[0], y + step[1])
        else:
            last = {"a": (x, y), "b": (x + step[0], y + step[1]), "level": lev, "up": up, "right": [], "left": []}
            runs.append(last)
        right, left = unit[(lev, up, x, y)]
        last["right"].append(right)
        last["left"].append(left)
    runs.sort(key=lambda r: (r["level"], r["up"], r["a"]))
    for r in runs:
        r["z0"], r["z1"] = z(*r["a"], r["level"]), z(*r["b"], r["level"])
    shape = {s: k for k, (s, _) in lotwalls.ROOF_SHAPES.items()}
    roofs = []
    record = lotwalls.read_roofs(at(lotwalls.T_ROOF, 0))
    for row in record["rows"]:
        _, xa, ya, la, xb, yb, _, style, guid, _, _ = struct.unpack("<iffiffiiIfi", row)
        roofs.append((int(xa), int(xb), int(ya), int(yb), z(int(xa), int(ya), la), shape[style], guid))
    names = {i: g for g, i, _ in lotwalls.read_smap(at(lotwalls.T_SMAP, lotwalls.FLOORS_MAP))["rows"]}
    floors = {}
    for x in range(lots.STREET, w):
        for y in range(d):
            f = struct.unpack("<4H", floor["cells"][x * d + y])[0]
            if f and f in names:
                floors[(x, y)] = names[f]
    return {"runs": runs, "roofs": roofs, "floors": floors, "size": (w, d)}


def roof_faces(x0, x1, y0, y1, base, shape):
    """A roof's faces, [(True for tiles or False for a gable's end, [(x, y, z), ...] anticlockwise seen from outside)]:
    the Lot maker's 3D view's own (studio_server.roof_faces), which a test compares."""
    w, d = x1 - x0, y1 - y0
    along_x = w <= d if shape == "tall" else w >= d
    if not along_x:
        x0, x1, y0, y1 = y0, y1, x0, x1
    d, low = y1 - y0, base - DROP
    ym, top, over = (y0 + y1) / 2, low + SLOPE * (d / 2 + EAVE), low + SLOPE * EAVE
    a0, a1, b0, b1 = x0 - EAVE, x1 + EAVE, y0 - EAVE, y1 + EAVE
    if shape == "hipped":
        r0, r1 = x0 + d / 2, x1 - d / 2
        out = [(True, [(a0, b0, low), (a1, b0, low), (r1, ym, top), (r0, ym, top)]),
               (True, [(a1, b1, low), (a0, b1, low), (r0, ym, top), (r1, ym, top)]),
               (True, [(a0, b1, low), (a0, b0, low), (r0, ym, top)]), (True, [(a1, b0, low), (a1, b1, low), (r1, ym, top)])]
    else:
        out = [(True, [(a0, b0, low), (a1, b0, low), (a1, ym, top), (a0, ym, top)]),
               (True, [(a1, b1, low), (a0, b1, low), (a0, ym, top), (a1, ym, top)]),
               (False, [(x0, y1, base), (x0, y0, base), (x0, y0, over), (x0, ym, top), (x0, y1, over)]),
               (False, [(x1, y0, base), (x1, y1, base), (x1, y1, over), (x1, ym, top), (x1, y0, over)])]
    return out if along_x else [(c, [(y, x, z) for x, y, z in reversed(f)]) for c, f in out]


# ---------------------------------------------------------------- the pictures' places, and the mesh
def layout(sight):
    """[{"page", "x", "y", "w", "h" (pixels), "corners": [(x, y, z, u, v in pixels)], and "run", "side" for a wall side
    or "end": True for a gable's end}]: every wall picture, each with a pixel round it."""
    cells = []
    for r in sight["runs"]:
        n, (xa, ya), (xb, yb), h = len(r["right"]), r["a"], r["b"], lotwalls.STOREY
        a, b = (xa, ya, r["z0"]), (xb, yb, r["z1"])
        for side, p, q in (("right", a, b), ("left", b, a)):   # (p to q: left to right as seen from that side)
            cells.append({"run": r, "side": side, "w": n * PER, "h": int(h * PER),
                          "at": [p + (0, h * PER), q + (n * PER, h * PER), (p[0], p[1], p[2] + h, 0, 0), (q[0], q[1], q[2] + h, n * PER, 0)]})
    for x0, x1, y0, y1, base, shape, _ in sight["roofs"]:
        for covered, f in roof_faces(x0, x1, y0, y1, base, shape):
            if covered:
                continue
            p, q, top = f[0], f[1], max(c[2] for c in f)
            length = math.hypot(q[0] - p[0], q[1] - p[1])
            k = min(PER, (SIDE - 2) / length, (SIDE - 2) / (top - base))    # (a big gable's picture is drawn smaller)
            cells.append({"end": True, "w": max(1, round(length * k)), "h": max(1, round((top - base) * k)),
                          "at": [c + (math.hypot(c[0] - p[0], c[1] - p[1]) * k, (top - c[2]) * k) for c in f]})
    rows, tops = [], []                                            # (rows: [page, y, height, next free x]; tops: a page's next free y)
    for c in sorted(cells, key=lambda c: (-c["h"], -c["w"])):      # (tallest first, each into the first row with room)
        at = next((r for r in rows if r[3] + c["w"] + 1 <= SIDE and c["h"] <= r[2]), None)
        if at is None:
            page = next((n for n, t in enumerate(tops) if t + c["h"] + 1 <= SIDE), len(tops))
            if page == len(tops):
                tops.append(1)
            at = [page, tops[page], c["h"], 1]
            rows.append(at)
            tops[page] += c["h"] + 2
        c.update(page=at[0], y=at[1], x=at[3])
        at[3] += c["w"] + 2
    if len(tops) > PAGES_MOST:
        raise lots.LotError("it has too many walls for the game's picture of it from the neighbourhood")
    return cells


def _normal(a, b, c):
    u, v = [q - p for p, q in zip(a, b)], [q - p for p, q in zip(a, c)]
    n = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
    size = math.sqrt(sum(x * x for x in n)) or 1.0
    return tuple(x / size for x in n)


def mesh(sight, cells, corners):
    """[(group's name, its material's name, [(place, normal or None, (u, v) or None)], [corner numbers])]: walls by page,
    the roofs, then the ground on corners, the lot definition's heights a corner every 10 tiles."""
    out = []
    pages = max((c["page"] for c in cells), default=-1) + 1
    for page in range(pages):
        V, T = [], []
        for c in cells:
            if c["page"] != page:
                continue
            k = len(V)
            V += [((x, y, z), None, ((c["x"] + u) / SIDE, (c["y"] + v) / SIDE)) for x, y, z, u, v in c["at"]]
            T += [k, k + 1, k + 3, k, k + 3, k + 2] if "run" in c else [k + j for i in range(1, len(c["at"]) - 1) for j in (0, i, i + 1)]
        out.append(("walls_%d" % page, "wall%dmaterial" % page, V, T))
    V, T = [], []
    for x0, x1, y0, y1, base, shape, _ in sight["roofs"]:
        for covered, f in roof_faces(x0, x1, y0, y1, base, shape):
            if covered:
                k, n = len(V), _normal(*f[:3])
                V += [(p, n, None) for p in f]
                T += [k + j for i in range(1, len(f) - 1) for j in (0, i, i + 1)]
    if V:
        out.append(("rooves_0", "roofmaterial", V, T))
    w, d = sight["size"]
    across, deep = w // 10 + 1, d // 10 + 1
    if len(corners) != across * deep:
        raise Bad("its corner heights don't match its size")
    first = lots.STREET // 10                                  # (the street's strip is the neighbourhood's own)
    V, T = [], []
    for j in range(deep):
        for i in range(first, across):
            x, y = 10.0 * i, 10.0 * j
            V.append(((x, y, corners[i + j * across]), (0.0, 0.0, 1.0), (x / 64, 1 - y / 64)))
    n = across - first
    for j in range(deep - 1):
        for i in range(n - 1):
            k = j * n + i
            T += [k, k + 1, k + n + 1, k, k + n + 1, k + n]
    out.append(("terrain", "terrainmaterial", V, T))
    return out


# ---------------------------------------------------------------- the records, as the game writes them
def _s(x):
    return lots._w7(x if isinstance(x, bytes) else x.encode("ascii"))


def _names(tag):
    """name -> (its full name, instance, second instance) for a part of the model. The IDs are worked out from the name
    after the "!" (every lot's model has the same ones, in its own file)."""
    import ccscan
    return lambda name, t: ("%s!%s" % (tag, name),) + tuple(ccscan.name_key(name, t)[1:])


def mesh_bytes(name, groups):
    """A GMDC (version 4) of groups: one list of places, one of normals and one of picture places (twice: the light map
    has its own), each kind of group with its own corners into them (the wall pages share one list, numbered from the
    start, as the game's do), then the plain copy the game keeps for clicks."""
    T = _types()["GMDC"]
    places, normals, uvs = [], [], []
    links, parts, every = [], [], []
    walls, sets = [g for g in groups if g[0].startswith("walls_")], []
    if walls:
        sets.append(([v for g in walls for v in g[2]], []))
        at = 0
        for label, _, V, tris in walls:
            sets[0][1].append((label, [at + t for t in tris]))
            at += len(V)
    # (then the ground and last the roofs, so a corner's place and picture place have one number)
    sets += [(g[2], [(g[0], g[3])]) for g in sorted((g for g in groups if g not in walls), key=lambda g: g[2][0][2] is None)]
    for k, (V, drawn_as) in enumerate(sets):
        base, nb = len(places), len(normals)
        places += [v[0] for v in V]
        lit, drawn = V[0][1] is not None, V[0][2] is not None
        if lit:
            normals += [v[1] for v in V]
        if drawn:
            uvs += [v[2] for v in V]
        el = [0] + ([1] if lit else []) + ([2, 3] if drawn and lit else [2] if drawn else [])
        n = len(V)
        links.append(struct.pack("<I%dH" % len(el), len(el), *el) + struct.pack("<2I", n, len(el))
                     + struct.pack("<I%dH" % n, n, *range(base, base + n))
                     + (struct.pack("<I%dH" % n, n, *range(nb, nb + n)) if lit else struct.pack("<I", 0))
                     + (struct.pack("<I%dH" % n, n, *range(base, base + n)) if drawn else struct.pack("<I", 0)))
        for label, tris in drawn_as:
            parts.append(struct.pack("<2I", 2, k) + _s(label) + struct.pack("<I%dH" % len(tris), len(tris), *tris) + struct.pack("<2I", 0xFFFFFFFF, 0))
            every += [base + t for t in tris]
    if len(places) > 0xFFFF:
        raise lots.LotError("it has too many walls for the game's picture of it from the neighbourhood")
    def element(ident, rep, fmt, group, rows):
        raw = b"".join(struct.pack("<%df" % len(r), *r) for r in rows)
        return struct.pack("<6I", len(rows), ident, rep, fmt, group, len(raw)) + raw + struct.pack("<I", 0)
    out = struct.pack("<4I", 0xFFFF0001, 0, 1, T) + _s("cGeometryDataContainer") + struct.pack("<2I", T, 4) + _s("cSGResource")
    out += struct.pack("<2I", 0, 2) + _s(name) + struct.pack("<I", 8)
    out += element(E_POS, 0, 2, 0, places) + element(E_NORMAL, 0, 2, 1, normals) + element(E_UV, 0, 1, 2, uvs) + element(E_UV, 1, 1, 2, uvs)
    out += element(E_UV, 2, 1, 2, []) + element(E_UV, 3, 1, 2, []) + element(E_BONE, 0, 4, 2, []) + element(E_BONE, 1, 4, 2, [])
    out += struct.pack("<I", len(links)) + b"".join(links) + struct.pack("<I", len(parts)) + b"".join(parts)
    return out + struct.pack("<5I", 0, 0, 0, len(places), len(every)) + b"".join(struct.pack("<3f", *p) for p in places) \
        + struct.pack("<%dH" % len(every), *every)


def shape_bytes(name, node, groups, tag):
    T = _types()["SHPE"]
    out = struct.pack("<4I", 0xFFFF0001, 0, 1, T) + _s("cShape") + struct.pack("<2I", T, 8) + _s("cSGResource") + struct.pack("<2I", 0, 2) + _s(name)
    out += _s("cReferentNode") + struct.pack("<2I", 0, 1) + _s("cObjectGraphNode") + struct.pack("<3I", 0, 4, 0) + _s("")
    out += struct.pack("<3I", 0, 1, 0) + b"\x01" + _s(node) + struct.pack("<I", len(groups))
    for label, material, _, _ in groups:
        out += _s(label) + _s("%s!%s" % (tag.lower(), material)) + bytes(9)
    return out


def material_bytes(tag, name, kind):
    """A material in the game's own words for a lot's model: its name is all that says which picture it wears."""
    T = _types()["TXMT"]
    props = []
    if kind == "wall":
        props = [("page", name[4:-8])]
    elif kind == "terrain":
        props = [("includeCanvas", "0"), ("includeLightMap", "1"), ("lightMapTint", "(1.0, 1.0, 1.0)"), ("textureCoordSet", "1")]
    own = "%s!%s" % (tag.lower(), name)
    return struct.pack("<4I", 0xFFFF0001, 0, 1, T) + _s("cMaterialDefinition") + struct.pack("<2I", T, 11) + _s("cSGResource") \
        + struct.pack("<2I", 0, 2) + _s(own + "_txmt") + _s(own) + _s(SIDES[kind]) + struct.pack("<I", len(props)) \
        + b"".join(_s(k) + _s(v) for k, v in props) + struct.pack("<I", 0)


def texture_bytes(name, px):
    """A 128 by 128 picture of plain colour (px: SIDE rows of SIDE (r, g, b, a), colour already times alpha)."""
    T = _types()["TXTR"]
    raw = b"".join(bytes((b, g, r, a)) for row in px for r, g, b, a in row)
    return struct.pack("<4I", 0xFFFF0001, 0, 1, T) + _s("cImageData") + struct.pack("<2I", T, 9) + _s("cSGResource") + struct.pack("<2I", 0, 2) \
        + _s(name) + struct.pack("<4IfII", SIDE, SIDE, 1, 1, 1.0, 1, 0) + _s("") + struct.pack("<I", 1) + b"\x00" + struct.pack("<I", len(raw)) \
        + raw + struct.pack("<If", 0xFFFFFFFF, 10.0)


# ---------------------------------------------------------------- the pictures
def _faded(colour, x, y, w, d):
    """A colour at pixel (x, y) from a lot's own corner, fading out over its first and last 3 pixels as the game's do."""
    a = min(x, y, 2 * w - 1 - x, 2 * d - 1 - y, 4) / 4
    return tuple(int(c * a) for c in colour) + (int(255 * a),) if a > 0 else (0, 0, 0, 0)


def pictures(sight, cells, paint, openings=()):
    """{"walls_0", ..., "terrain", "terrainLmap", "roofs": its pixels}. paint(kind, covering): a wall covering's picture
    (lotwalls.STOREY * PER rows of PER colours, top first), or a floor or roof covering's one colour; None if it can't be
    read. openings: [(x, y, along y, storey, "door" or "window")], the unit walls they're in."""
    kept = {}

    def paints(kind, g):
        if (kind, g) not in kept:
            kept[(kind, g)] = paint(kind, g)
        return kept[(kind, g)]
    blank = lambda: [[(0, 0, 0, 0)] * SIDE for _ in range(SIDE)]
    out = {"walls_%d" % n: blank() for n in range(max((c["page"] for c in cells), default=-1) + 1)}
    holes = {tuple(o[:4]): o[4] for o in openings}
    for c in cells:
        page = out["walls_%d" % c["page"]]
        if "run" in c:
            r = c["run"]
            sides, n = r[c["side"]], len(r["right"])
            pic = [[None] * c["w"] for _ in range(c["h"])]
            for t in range(n):
                k = t if c["side"] == "right" else n - 1 - t
                got = paints("wall", sides[k]) or [[ENDS] * PER] * c["h"]
                hole = holes.get((r["a"][0] + (0 if r["up"] else k), r["a"][1] + (k if r["up"] else 0), r["up"], r["level"]))
                for y in range(c["h"]):
                    for x in range(PER):
                        up, col = c["h"] - 1 - y, got[y][x]        # (up: pixels from the floor, 8 to a metre)
                        if hole == "door" and 1 <= x < PER - 1 and up < 17:
                            col = FRAME if x in (1, PER - 2) or up == 16 else WOOD
                        elif hole == "window" and 1 <= x < PER - 1 and 7 <= up < 18:
                            col = FRAME if x in (1, PER - 2) or up in (7, 17) else GLASS
                        pic[y][t * PER + x] = tuple(col) + (255,)
        else:
            pic = [[ENDS + (255,)] * c["w"]] * c["h"]
        for y in range(-1, c["h"] + 1):                            # (a pixel more all round, so its edge doesn't show)
            for x in range(-1, c["w"] + 1):
                page[c["y"] + y][c["x"] + x] = pic[min(max(y, 0), c["h"] - 1)][min(max(x, 0), c["w"] - 1)]
    w, d = sight["size"]
    ground, light = blank(), blank()
    for y in range(2 * d):                                         # (from above: 2 pixels a tile, y 0 at the foot)
        for x in range(2 * w):
            light[SIDE - 1 - y][x] = _faded(LIT, x, y, w, d)
    for (x, y), g in sight["floors"].items():
        col = paints("floor", g)
        if col:
            for i in (0, 1):
                for j in (0, 1):
                    ground[SIDE - 1 - 2 * y - j][2 * x + i] = _faded(col, 2 * x + i, 2 * y + j, w, d)
    out["terrain"], out["terrainLmap"] = ground, light
    if sight["roofs"]:
        top = blank()
        for x0, x1, y0, y1, _, _, g in sight["roofs"]:
            col = tuple(paints("roof", g) or SHADE) + (255,)
            for y in range(max(0, 2 * y0 - 2), min(SIDE, 2 * y1 + 2)):   # (a pixel past the eaves)
                for x in range(max(0, 2 * x0 - 2), min(SIDE, 2 * x1 + 2)):
                    top[SIDE - 1 - y][x] = col
        out["roofs"] = top
    return out


# ---------------------------------------------------------------- into the lot, and the check
TAG = re.compile(rb"S2T_[0-9a-f]{12}(?=!imposter_gmdc)")


def _tag(res):
    """A made lot's own name for its model, from everything on it."""
    h = hashlib.sha256()
    for k in sorted(res):
        h.update(struct.pack("<4I", *k) + res[k])
    return "S2T_%s" % h.hexdigest()[:12]


def _records(res, tag=None):
    """({key: bytes} of the model's records but its pictures, {picture's name: key}, sight, cells, tag)."""
    from studio import cc_check
    T = _types()
    plain = {k: v for k, v in res.items() if k[0] not in KINDS()}
    sight = read(plain)
    d = lots.read_def(next(v for k, v in plain.items() if k[0] == lots.T_LOTDEF))
    cells = layout(sight)
    groups = mesh(sight, cells, d["corners"])
    tag = tag or _tag(plain)
    of = _names(tag)
    out = {}

    def put(name, t, make):
        full, i, i2 = of(name, T[t])
        out[(T[t], lots.GROUP, i, i2)] = make(full)
    gmdc, node, shape = of("imposter_gmdc", T["GMDC"]), of("imposter_gmnd", T["GMND"]), of("imposter_shpe", T["SHPE"])
    put("imposter_gmdc", "GMDC", lambda n: mesh_bytes(n, groups))
    put("imposter_gmnd", "GMND", lambda n: cc_check.node_bytes(n, (lots.GROUP,) + gmdc[1:]))
    put("imposter_shpe", "SHPE", lambda n: shape_bytes(n, node[0], groups, tag))
    put("imposter_cres", "CRES", lambda n: cc_check.model_bytes(n, "", (lots.GROUP,) + shape[1:]))
    for _, material, _, _ in groups:
        kind = next(k for k in SIDES if material.startswith(k))
        put(material + "_txmt", "TXMT", lambda n, m=material, k=kind: material_bytes(tag, m, k))
    wanted = ["walls_%d" % n for n in range(sum(g[0].startswith("walls_") for g in groups))] + ["terrain", "terrainLmap"] \
        + (["roofs"] if sight["roofs"] else [])
    return out, {n: (T["TXTR"], lots.GROUP) + of(n + "_txtr", T["TXTR"])[1:] for n in wanted}, sight, cells, tag


def KINDS():
    T = _types()
    return {T[k] for k in ("GMDC", "GMND", "SHPE", "CRES", "TXMT", "TXTR")}


def add(resources, paint, openings=()):
    """A made lot's resources [(type, group, instance, instance2, bytes)] with a model of what's built on it in place of
    the template's flat one. A lot with nothing built, or bigger than a page, keeps the template's."""
    res = {tuple(r[:4]): r[4] for r in resources}
    own, wants, sight, cells, tag = _records(res)
    if not (sight["runs"] or sight["roofs"] or sight["floors"]) or max(sight["size"]) * 2 > SIDE:
        return list(resources)
    px = pictures(sight, cells, paint, openings)
    out = {k: v for k, v in res.items() if k[0] not in KINDS()}
    out.update(own)
    out.update({k: texture_bytes("%s!%s_txtr" % (tag, n), px[n]) for n, k in wants.items()})
    return [k + (v,) for k, v in out.items()]


def strip(got, src):
    """(the lot without its model and with the template's flat one back, the model's keys) for the checker; as it came if
    it has the template's. Raises Bad unless every record is what add() makes from the lot's own records, and each
    picture a plain 128 by 128 one."""
    kinds = KINDS()
    mine, theirs = {k: v for k, v in got.items() if k[0] in kinds}, {k: v for k, v in src.items() if k[0] in kinds}
    if mine == theirs:
        return got, set()
    rest = {k: v for k, v in got.items() if k[0] not in kinds}
    named = [m for k, v in mine.items() if k[0] == _types()["GMDC"] for m in TAG.findall(v[:120])]
    if len(named) != 1:
        raise Bad("the model of it isn't named as the tracker names one")
    own, wants, _, _, tag = _records(rest, named[0].decode("ascii"))
    if set(mine) != set(own) | set(wants.values()) or any(mine[k] != v for k, v in own.items()):
        raise Bad("the model of it isn't the one its walls and roofs make")
    empty = [[(0, 0, 0, 0)] * SIDE] * SIDE
    for n, k in wants.items():
        plain = texture_bytes("%s!%s_txtr" % (tag, n), empty)
        head = len(plain) - 4 * SIDE * SIDE - 8
        if len(mine[k]) != len(plain) or mine[k][:head] != plain[:head] or mine[k][-8:] != plain[-8:]:
            raise Bad("a picture on the model of it isn't as the game keeps them")
    return {**rest, **theirs}, set(mine)
