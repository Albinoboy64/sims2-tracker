"""(8.44, OUTSTANDING 56) A made lot's distance model: the house as the neighbourhood view draws it.

The game keeps a low-detail model of each lot in its lot file (its "imposter"). Its lot templates have only a flat one,
and the game draws a new one only when something is built on the lot in Build mode, never for playing or saving (seen on
the Legacy copies: every made lot with stairs added in the game got one, none that was only played did). So a made
house showed as bare ground from the neighbourhood. This writes one as the game does, measured on its own lots:

- a mesh (GMDC): a rectangle for each side of each straight run of wall, by storey, facing out from that side; the
  roofs; and the ground, the template's own, a corner every 10 tiles. Lot tiles and metres, as the records have them.
- pictures (TXTR, 128 by 128, plain colour): the wall sides on pages of their own ("walls_0", ...), 8 pixels a tile and
  a metre with a pixel's gap; the ground and roofs from above at 2 pixels a tile (u = x / 64, v = 1 - y / 64); and a
  light map in the colours most of the game's own have (LIT, SHADOW), fading over 3 pixels at the lot's edge.
- light and shade, painted in as the game does, since it doesn't light the model itself: measured on the game's own
  model of a house the tracker had just drawn (22 Dec 2026; the same to a hundredth on every wall and on two roofs). The sun is
  on a lot's low x and low y sides whichever way it faces (51 of the game's own 60 bin lots), and shadows fall at 45 degrees.
- a flat top over each room and terrace no roof covers, as a piece of roof: the game doesn't draw a model with no roof piece or
  slice page at all, only the bare lot (sitting, 22 Dec 2026: the same house with one showed, without one didn't).
- a foundation's sides as walls their own height, and its floors as flat pieces among the walls', so a porch has a top.
- the shape (SHPE), its materials (the game's ImposterWallMaterial, ImposterRoofMaterial and ImposterTerrainMaterial),
  the mesh node and a model (CRES).

Each made lot's names start with a tag of its own. Not drawn: things on the lot, and the street, which the neighbourhood
draws. Once the player builds on the lot, the game draws its own over this.

The mesh is worked out from the lot's own records, so check() works it out again and wants the same bytes."""
import hashlib
import math
import re
import struct

from studio import lotfoundation, lots, lotwalls

SIDE = 128                  # pixels a page, both ways
PER = 8                     # wall picture pixels a tile, and a metre
RUN_MOST = 15               # tiles of wall one picture holds
PAGES_MOST = 29             # (the game's own most: walls_0 to walls_28)
PAGES_TRIED = 8             # (1291: at half the size, the pages of the one house tried in the game: four storeys of 16 rooms, 960 tiles of wall)
EAVE, SLOPE, DROP = 0.5, 1.0, 0.225     # (as the Lot maker's 3D view draws a roof, r33)
LIT, SHADOW, PLAIN = (255, 247, 231), (163, 169, 177), (193, 183, 165)
# (a covering's own colour times these)
SUN, SHADE, INSIDE = (0.96, 0.88, 0.78), (0.5, 0.53, 0.57), (0.28, 0.28, 0.28)
ROOF_SUN, ROOF_SHADE, FLOOR = (0.47, 0.41, 0.35), (0.25, 0.25, 0.26), (0.83, 0.78, 0.73)
GLASS, FRAME, WOOD = (120, 142, 156), (232, 230, 222), (112, 74, 48)
ENDS = (161, 158, 161)      # a gable's end, and a wall nothing covers: the game's "blank"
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
    tiles), "z0", "z1" (heights at a and b), "level", "right", "left" (a covering a tile), "in right", "in left" (whether that side is in a room)}], "roofs": [(x0, x1, y0, y1,
    height, shape, covering)], "floors": {(x, y): covering}, "size": (w, d), "tops": [[x, y0, y1, height, covering]] (a foundation's floors), "flat": the same of rooms and terraces with no roof over them (covering None: a room's ceiling)}. A run's "h"
    is its walls' height."""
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
    inside = {w[0]: (w[2] > 0, w[4] > 0) for w in lotwalls.read_graph(at(lotwalls.T_GRAPH, 7))["walls"]}
    for wid, a, _, b, _ in graph["walls"]:
        (xa, ya, lev), (xb, yb, _) = nodes[a], nodes[b]
        t, right, left = kind[wid]
        if t not in (lotwalls.WALL_TYPE, lotfoundation.WALL_TYPE):
            continue
        in_right, in_left = inside.get(wid, (False, False))
        if (xb, yb) < (xa, ya):
            (xa, ya), (xb, yb), right, left, in_right, in_left = (xb, yb), (xa, ya), left, right, in_left, in_right
        unit[(lev, xb == xa, xa, ya)] = (names[right], names[left], in_right, in_left)
    runs = []
    for lev, up, x, y in sorted(unit, key=lambda u: (u[0], u[1], u[2] if u[1] else u[3], u[3] if u[1] else u[2])):
        step = (0, 1) if up else (1, 0)
        last = runs[-1] if runs else None
        if last and last["level"] == lev and last["up"] == up and last["b"] == (x, y) and len(last["right"]) < RUN_MOST:
            last["b"] = (x + step[0], y + step[1])
        else:
            last = {"a": (x, y), "b": (x + step[0], y + step[1]), "level": lev, "up": up, "right": [], "left": [], "in right": [], "in left": []}
            runs.append(last)
        for k, v in zip(("right", "left", "in right", "in left"), unit[(lev, up, x, y)]):
            last[k].append(v)
    runs.sort(key=lambda r: (r["level"], r["up"], r["a"]))
    for r in runs:
        r["z0"], r["z1"] = z(*r["a"], r["level"]), z(*r["b"], r["level"])
        r["h"] = lotwalls.STOREY
    between = lotwalls.read_array(at(lotwalls.T_ARRAY, lotfoundation.T_BETWEEN))
    raised = {divmod(k, d) for k, c in enumerate(between["cells"][:w * d]) if c == lotfoundation.UNDER} if between["levels"] else set()
    if raised:
        for r in runs:
            if not r["level"] and lotfoundation.sides_raised(r["a"], (r["a"][0] + (not r["up"]), r["a"][1] + r["up"]), raised):
                r["h"] = z(*r["a"], 1) - r["z0"]
    roofs = []
    record = lotwalls.read_roofs(at(lotwalls.T_ROOF, 0))
    for row in record["rows"]:
        ((xa, ya), (xb, yb)), la, shape, guid, _ = lotwalls.roof_of(row)
        roofs.append((int(xa), int(xb), int(ya), int(yb), z(int(xa), int(ya), la), shape, guid))
    names = {i: g for g, i, _ in lotwalls.read_smap(at(lotwalls.T_SMAP, lotwalls.FLOORS_MAP))["rows"]}
    floors, tops = {}, []
    for x, y in sorted(raised):   # (each strip of one covering along y, at its own height)
        g = names.get(struct.unpack("<4H", floor["cells"][w * d + x * d + y])[0])
        if tops and tops[-1][0] == x and tops[-1][2] == y and tops[-1][4] == g and y - tops[-1][1] < RUN_MOST:
            tops[-1][2] = y + 1
        else:
            tops.append([x, y, y + 1, z(x, y, 1), g])
    for x in range(lots.STREET, w):
        for y in range(d):
            f = struct.unpack("<4H", floor["cells"][x * d + y])[0]
            if f and f in names:
                floors[(x, y)] = names[f]
    return {"runs": runs, "roofs": roofs, "floors": floors, "size": (w, d), "tops": tops,
            "flat": _flat(lotwalls.read_array(at(lotwalls.T_ARRAY, 9)), floor, z, names, roofs, raised)}


def _flat(rooms, floor, z, names, roofs, raised):
    """read's "flat": over each tile no roof covers, the top of the highest room or upstairs floor there, in strips along y."""
    w, d = floor["w"], floor["h"]
    out = []
    for x in range(lots.STREET, w):
        for y in range(d):
            if any(x0 <= x < x1 and y0 <= y < y1 for x0, x1, y0, y1, *_ in roofs):
                continue
            for lev in range(min(rooms["levels"], floor["levels"]) - 1, -1, -1):
                k = lev * w * d + x * d + y
                laid = struct.unpack("<4H", floor["cells"][k])[0]
                if struct.unpack_from("<H", rooms["cells"][k])[0] and lev < floor["levels"] - 1 and not (lev == 0 and (x, y) in raised):   # (inside a foundation isn't a room to top)
                    top, g = z(x, y, lev) + lotwalls.STOREY, None
                elif laid and lev and not (lev == 1 and (x, y) in raised):   # (a foundation's own floor is in "tops")
                    top, g = z(x, y, lev), names.get(laid)
                else:
                    continue
                last = out[-1] if out else None
                if last and last[0] == x and last[2] == y and last[3:] == [top, g]:
                    last[2] = y + 1
                else:
                    out.append([x, y, y + 1, top, g])
                break
    return out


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
    if shape not in ("gable", "tall", "hipped"):
        out = _other_faces(x0, x1, y0, y1, base, shape)
        return out if along_x else [(c, [(y, x, z) for x, y, z in reversed(f)]) for c, f in out]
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


FLAT_FROM = 3             # (a mansard's slopes: this many tiles in from its walls, then flat)


def _other_faces(x0, x1, y0, y1, base, shape):
    """roof_faces for sheds, hipped sheds (high at y1, or y0 for the 2s; their high side has no eave) and mansards."""
    low = base - DROP
    a0, a1, b0, d, over = x0 - EAVE, x1 + EAVE, y0 - EAVE, y1 - y0, low + SLOPE * EAVE
    if shape == "mansard":
        i, b1, t = FLAT_FROM, y1 + EAVE, low + SLOPE * (FLAT_FROM + EAVE)
        A, B, C, D = (x0 + i, y0 + i, t), (x1 - i, y0 + i, t), (x1 - i, y1 - i, t), (x0 + i, y1 - i, t)
        return [(True, [(a0, b0, low), (a1, b0, low), B, A]), (True, [(a1, b0, low), (a1, b1, low), C, B]),
                (True, [(a1, b1, low), (a0, b1, low), D, C]), (True, [(a0, b1, low), (a0, b0, low), A, D]), (True, [A, B, C, D])]
    if shape.startswith("shed"):
        t = low + SLOPE * (d + EAVE)
        out = [(True, [(a0, b0, low), (a1, b0, low), (a1, y1, t), (a0, y1, t)]),
               (False, [(x0, y1, base), (x0, y0, base), (x0, y0, over), (x0, y1, t)]),
               (False, [(x1, y0, base), (x1, y1, base), (x1, y1, t), (x1, y0, over)]),
               (False, [(x1, y1, base), (x0, y1, base), (x0, y1, t), (x1, y1, t)])]
    else:
        up = min(d, (x1 - x0) / 2)
        l, r, t = x0 + up, x1 - up, low + SLOPE * (up + EAVE)
        wall = [(x1, y1, base), (x0, y1, base), (x0, y1, over), (l, y1, t)] + ([(r, y1, t)] if r > l else []) + [(x1, y1, over)]
        if up == d:       # (long: its ridge is the high edge)
            out = [(True, [(a0, b0, low), (a1, b0, low), (r, y1, t)] + ([(l, y1, t)] if r > l else [])), (True, [(a0, y1, low), (a0, b0, low), (l, y1, t)]),
                   (True, [(a1, b0, low), (a1, y1, low), (r, y1, t)]), (False, wall)]
        else:             # (short: its ends meet, along a ridge running back to the high edge)
            top = (l, y0 + up, t)
            out = [(True, [(a0, b0, low), (a1, b0, low), top]), (True, [(a0, y1, low), (a0, b0, low), top, (l, y1, t)]),
                   (True, [(a1, b0, low), (a1, y1, low), (l, y1, t), top]), (False, wall)]
    if shape in lotwalls.ROOF_LOW_B:
        out = [(c, [(x, y0 + y1 - y, z) for x, y, z in reversed(f)]) for c, f in out]
    return out


# ---------------------------------------------------------------- the pictures' places, and the mesh
WALLS_TRIED = 960           # (1321) and its tiles of wall: with a little less on two storeys, more walls fitted in as many pages


class Untried(lots.LotError):
    """A house of a kind nobody has tried in the game yet: nothing is wrong with the lot itself. why: that on its own, for a lot that's
    made already, when what to change can't be done to it (1292)."""

    def __init__(self, why, todo):
        super().__init__(f"{why}. {todo}, then try again")
        self.why = why


def layout(sight):
    """[{"page", "x", "y", "w", "h" (pixels), "at": [(x, y, z, u, v in pixels)], and "run", "side", "per" for a wall side
    or "end": True for a gable's end}]: every wall picture, each with a pixel round it. (128) A big house of three or four storeys fills more
    pages than the game ever has: its walls are drawn at half the size then, and nothing else in the model changes. (1253, 1291) At
    half the size, only what's been seen in the game: four storeys, no foundation, and no more pages, or tiles of wall, than the house tried there.
    (1452) Every storey has as much wall as the others, within a tenth, and no roof has an upright end: the house tried had four alike and a
    hipped roof. Any other is refused until one like it has been tried, as a fault in this model can crash the game."""
    cells, pages = _packed(sight, PER)
    if pages <= PAGES_MOST:
        return cells
    if sight.get("tops"):
        raise Untried("it has too many walls for a house on a foundation. One this big hasn't been tried in the game yet", "Take some walls out")
    tiles = [sum(len(r["right"]) for r in sight["runs"] if r["level"] == n) for n in range(4)]
    if sum(tiles) <= WALLS_TRIED:
        cells, pages = _packed(sight, PER // 2)
        bare = _packed({**sight, "roofs": []}, PER // 2)[1] <= PAGES_TRIED
        alike = min(tiles) * 10 >= max(tiles) * 9
        if bare and min(tiles) and not alike:
            raise Untried("its storeys have different amounts of wall, and only a house this big with four alike has been tried in the game",
                          "Make them alike, or take some walls out")
        if alike and pages <= PAGES_TRIED and not any(c.get("end") for c in cells):
            return cells
        if alike and bare:   # (1410: its walls are fine)
            raise Untried("its roofs have upright sides or ends, which haven't been tried in the game yet on a house with this much wall", "Choose Hipped for the roofs, or take some off")
    raise Untried("it has too many walls. A house like this hasn't been tried in the game yet", "Take some walls out")


def _packed(sight, per):
    """(layout's cells with `per` pixels a tile, how many pages they take)."""
    cells = []
    for r in sight["runs"]:
        n, (xa, ya), (xb, yb), h = len(r["right"]), r["a"], r["b"], r["h"]
        a, b = (xa, ya, r["z0"]), (xb, yb, r["z1"])
        for side, p, q in (("right", a, b), ("left", b, a)):   # (p to q: left to right as seen from that side)
            cells.append({"run": r, "side": side, "per": per, "w": n * per, "h": int(h * per),
                          "at": [p + (0, h * per), q + (n * per, h * per), (p[0], p[1], p[2] + h, 0, 0), (q[0], q[1], q[2] + h, n * per, 0)]})
    for x0, x1, y0, y1, base, shape, _ in sight["roofs"]:
        for covered, f in roof_faces(x0, x1, y0, y1, base, shape):
            if covered:
                continue
            p, top = f[0], max(c[2] for c in f)
            length = max(math.hypot(c[0] - p[0], c[1] - p[1]) for c in f)   # (f[0] is at one end; f[1] isn't always the other)
            k = min(per, (SIDE - 2) / length, (SIDE - 2) / (top - base))    # (a big gable's picture is drawn smaller)
            cells.append({"end": True, "sun": min(_normal(*f[:3])[:2]) < -0.5, "w": max(1, round(length * k)), "h": max(1, round((top - base) * k)),
                          "at": [c + (math.hypot(c[0] - p[0], c[1] - p[1]) * k, (top - c[2]) * k) for c in f]})
    for x, y0, y1, top, g in sight.get("tops", ()):
        cells.append({"top": g, "w": 4, "h": 4, "at": [(x, y0, top, 0, 0), (x + 1, y0, top, 4, 0), (x + 1, y1, top, 4, 4), (x, y1, top, 0, 4)]})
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
    return cells, len(tops)


def _normal(a, b, c):
    u, v = [q - p for p, q in zip(a, b)], [q - p for p, q in zip(a, c)]
    n = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
    size = math.sqrt(sum(x * x for x in n)) or 1.0
    return tuple(x / size for x in n)


def mesh(sight, cells, corners):
    """[(group's name, its material's name, [(place, normal or None, (u, v) or None)], [corner numbers])]: the roofs, walls
    by page, then the ground, as all but four of the game's 273 have them; the ground on corners, the lot definition's heights a corner every 10 tiles."""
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
    for x, y0, y1, top, _ in sight["flat"]:
        k = len(V)
        V += [(p, (0.0, 0.0, 1.0), None) for p in ((x, y0, top), (x + 1, y0, top), (x + 1, y1, top), (x, y1, top))]
        T += [k, k + 1, k + 2, k, k + 2, k + 3]
    if V:
        out.insert(0, ("rooves_0", "roofmaterial", V, T))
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
    """A GMDC (version 4) of groups: one list of places, one of normals and one of picture places (and one for the light
    map, the same for the ground and 0 for walls, which have none), each kind of group with its own corners into them (the wall pages share one list, numbered from the
    start, as the game's do), then the plain copy the game keeps for clicks."""
    T = _types()["GMDC"]
    places, normals, uvs, lights = [], [], [], []
    links, parts = {}, []
    walls, sets = [g for g in groups if g[0].startswith("walls_")], []
    if walls:
        sets.append(([v for g in walls for v in g[2]], []))
        at = 0
        for label, _, V, tris in walls:
            sets[0][1].append((label, [at + t for t in tris]))
            at += len(V)
    # (then the ground and last the roofs, so a corner's place and picture place have one number; the links and groups
    # themselves go in the groups' own order)
    sets += [(g[2], [(g[0], g[3])]) for g in sorted((g for g in groups if g not in walls), key=lambda g: g[2][0][2] is None)]
    first = list(dict.fromkeys("walls" if g[0].startswith("walls_") else g[0] for g in groups))
    corners_of = {}
    for V, drawn_as in sets:
        k = first.index("walls" if drawn_as[0][0].startswith("walls_") else drawn_as[0][0])
        base, nb = len(places), len(normals)
        places += [v[0] for v in V]
        lit, drawn = V[0][1] is not None, V[0][2] is not None
        if lit:
            normals += [v[1] for v in V]
        if drawn:
            uvs += [v[2] for v in V]
            lights += [v[2] if lit else (0.0, 0.0) for v in V]
        el = [0] + ([1] if lit else []) + ([2, 3] if drawn and lit else [2] if drawn else [])
        n = len(V)
        links[k] = (struct.pack("<I%dH" % len(el), len(el), *el) + struct.pack("<2I", n, len(el))
                     + struct.pack("<I%dH" % n, n, *range(base, base + n))
                     + (struct.pack("<I%dH" % n, n, *range(nb, nb + n)) if lit else struct.pack("<I", 0))
                     + (struct.pack("<I%dH" % n, n, *range(base, base + n)) if drawn else struct.pack("<I", 0)))
        for label, tris in drawn_as:
            corners_of[label] = (k, tris, base)
    every = []
    for label, _, _, _ in groups:
        k, tris, base = corners_of[label]
        parts.append(struct.pack("<2I", 2, k) + _s(label) + struct.pack("<I%dH" % len(tris), len(tris), *tris) + struct.pack("<2I", 0xFFFFFFFF, 0))
        every += [base + t for t in tris]
    if len(places) > 0xFFFF:
        raise lots.LotError("it has too many walls for the game's picture of it from the neighbourhood")
    def element(ident, rep, fmt, group, rows):
        raw = b"".join(struct.pack("<%df" % len(r), *r) for r in rows)
        return struct.pack("<6I", len(rows), ident, rep, fmt, group, len(raw)) + raw + struct.pack("<I", 0)
    out = struct.pack("<4I", 0xFFFF0001, 0, 1, T) + _s("cGeometryDataContainer") + struct.pack("<2I", T, 4) + _s("cSGResource")
    out += struct.pack("<2I", 0, 2) + _s(name) + struct.pack("<I", 8)
    out += element(E_POS, 0, 2, 0, places) + element(E_NORMAL, 0, 2, 1, normals) + element(E_UV, 0, 1, 2, uvs) + element(E_UV, 1, 1, 2, lights)
    out += element(E_UV, 2, 1, 2, []) + element(E_UV, 3, 1, 2, []) + element(E_BONE, 0, 4, 2, []) + element(E_BONE, 1, 4, 2, [])
    out += struct.pack("<I", len(links)) + b"".join(links[k] for k in sorted(links)) + struct.pack("<I", len(parts)) + b"".join(parts)
    # (no bones and no blends, then the plain copy, then no parts of it: two zeros before and one after. Three before,
    # the same length, crashed the game: sitting, 22 Dec 2026)
    return out + struct.pack("<4I", 0, 0, len(places), len(every)) + b"".join(struct.pack("<3f", *p) for p in places) \
        + struct.pack("<%dH" % len(every), *every) + struct.pack("<I", 0)


def node_bytes(name, mesh):
    """The mesh node (GMND) as the game writes a lot's: no name in its graph block, unlike a hairstyle's."""
    T = _types()
    return struct.pack("<2I4I2I", 0xFFFF0001, 1, *mesh, T["GMDC"], 1, T["GMND"]) + _s("cGeometryNode") + struct.pack("<2I", T["GMND"], 12) \
        + _s("cObjectGraphNode") + struct.pack("<3I", 0, 4, 0) + _s("") + _s("cSGResource") + struct.pack("<2I", 0, 2) + _s(name) \
        + bytes.fromhex("00010100000000")


def model_bytes(name, shape):
    """The model (CRES) as the game writes a lot's, with its one child the shape, standing at the lot's corner (the
    game's have the mailbox and the trash can beside it, which the tracker leaves out)."""
    from studio import cc_check
    T, ref = _types(), cc_check.MODEL_REF
    tree = _s("cCompositionTreeNode") + struct.pack("<2I", 0, 11) + _s("cObjectGraphNode") + struct.pack("<3I", 0, 4, 0) + _s("")
    return struct.pack("<2I4I3I", 0xFFFF0001, 1, *shape, T["SHPE"], 2, T["CRES"], ref) \
        + _s("cResourceNode") + struct.pack("<2I", T["CRES"], 7) + b"\x01" + _s("cSGResource") + struct.pack("<2I", 0, 2) + _s(name) \
        + tree + struct.pack("<I2BI", 1, 1, 0, 1) + b"\x00" + struct.pack("<I", 0) \
        + _s("cShapeRefNode") + struct.pack("<2I", ref, 0x15) + _s("cRenderableNode") + struct.pack("<2I", 0, 5) \
        + _s("cBoundedNode") + struct.pack("<2I", 0, 5) + _s("cTransformNode") + struct.pack("<2I", 0x65246462, 7) \
        + tree + struct.pack("<I7fI", 0, 0, 0, 0, 0, 0, 0, 1, 0x7FFFFFFF) + cc_check.MODEL_TAIL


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
def _times(colour, by):
    return tuple(min(255, round(c * k)) for c, k in zip(colour, by))


def _roof_tops(sight):
    """{(x, y) in half tiles: (height, whether it's in the sun (None: flat), covering)} of the roofs from above, the highest of any over
    one another, a half tile past the eaves too so an edge doesn't show."""
    out = {}
    for x0, x1, y0, y1, base, shape, g in sight["roofs"]:
        slopes = []
        for covered, f in roof_faces(x0, x1, y0, y1, base, shape):
            if covered:
                n = _normal(*f[:3])
                slopes.append((f[0], n, min(n[:2]) < -0.1))
        ends = {"x0": 2, "x1": 2, "y0": 2, "y1": 2}
        if "shed" in shape:   # (none past its high side, which has no eave)
            ends[("x" if y1 - y0 > x1 - x0 else "y") + ("0" if shape in lotwalls.ROOF_LOW_B else "1")] = 0
        for i in range(max(0, 2 * x0 - ends["x0"]), min(SIDE, 2 * x1 + ends["x1"])):
            for j in range(max(0, 2 * y0 - ends["y0"]), min(SIDE, 2 * y1 + ends["y1"])):
                x, y = (i + 0.5) / 2, (j + 0.5) / 2
                # (a roof is as high as the lowest of its slopes there)
                z, sun = min((p[2] - (n[0] * (x - p[0]) + n[1] * (y - p[1])) / n[2], sun) for p, n, sun in slopes)
                if (i, j) not in out or z > out[(i, j)][0]:
                    out[(i, j)] = (z, sun, g)
    for x, y0, y1, top, g in sight["flat"]:
        for i in range(2 * x, min(SIDE, 2 * x + 2)):
            for j in range(2 * y0, min(SIDE, 2 * y1)):
                if (i, j) not in out or top > out[(i, j)][0]:
                    out[(i, j)] = (top, None, g)
    return out


def _shadows(sight, tops):
    """The half tiles of ground in the shadow of the walls and roofs: the sun is over the low x and y corner, 45 degrees up
    along each."""
    ground = min([r["z0"] for r in sight["runs"] if not r["level"]] + [z for z, _, _ in tops.values()], default=0.0)
    high = {k: v[0] - ground for k, v in tops.items()}
    for r in sight["runs"]:
        for t in range(2 * len(r["right"])):
            k = (2 * r["a"][0], 2 * r["a"][1] + t) if r["up"] else (2 * r["a"][0] + t, 2 * r["a"][1])
            high[k] = max(high.get(k, 0.0), r["z0"] + r["h"] - ground)
    out = set()
    for (i, j), z in high.items():
        out.update((i + s, j + s) for s in range(1, int(2 * z) + 1))
    return out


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
            s = PER // c["per"]
            wide, high = n * PER, c["h"] * s
            pic = [[None] * wide for _ in range(high)]
            for t in range(n):
                k = t if c["side"] == "right" else n - 1 - t
                got = paints("wall", sides[k]) or [[ENDS] * PER] * high
                got = got[-high:]   # (a foundation's side: the bottom of its covering)
                light = INSIDE if r["in " + c["side"]][k] else SUN if (c["side"] == "right") != r["up"] else SHADE
                hole = holes.get((r["a"][0] + (0 if r["up"] else k), r["a"][1] + (k if r["up"] else 0), r["up"], r["level"]))
                for y in range(high):
                    for x in range(PER):
                        up, col = high - 1 - y, got[y][x]        # (up: pixels from the floor, 8 to a metre)
                        if hole == "door" and 1 <= x < PER - 1 and up < 17:
                            col = FRAME if x in (1, PER - 2) or up == 16 else WOOD
                        elif hole == "window" and 1 <= x < PER - 1 and 7 <= up < 18:
                            col = FRAME if x in (1, PER - 2) or up in (7, 17) else GLASS
                        pic[y][t * PER + x] = _times(col, light) + (255,)
            if s > 1:   # (128: a big house's, each pixel the middle colour of the ones it stands for)
                pic = [[tuple(sum(pic[y + j][x + i][k] for j in range(s) for i in range(s)) // (s * s) for k in range(4)) for x in range(0, wide, s)] for y in range(0, high, s)]
        elif "top" in c:
            pic = [[_times(paints("floor", c["top"]) or PLAIN, FLOOR) + (255,)] * c["w"]] * c["h"]
        else:
            pic = [[_times(ENDS, SUN if c["sun"] else SHADE) + (255,)] * c["w"]] * c["h"]
        for y in range(-1, c["h"] + 1):                            # (a pixel more all round, so its edge doesn't show)
            for x in range(-1, c["w"] + 1):
                page[c["y"] + y][c["x"] + x] = pic[min(max(y, 0), c["h"] - 1)][min(max(x, 0), c["w"] - 1)]
    w, d = sight["size"]
    ground, light, tops = blank(), blank(), _roof_tops(sight)
    dark = _shadows(sight, tops)
    for y in range(2 * d):                                         # (from above: 2 pixels a tile, y 0 at the foot)
        for x in range(2 * w):
            light[SIDE - 1 - y][x] = _faded(SHADOW if (x, y) in dark else LIT, x, y, w, d)
    for (x, y), g in sight["floors"].items():
        col = paints("floor", g)
        if col:
            for i in (0, 1):
                for j in (0, 1):
                    ground[SIDE - 1 - 2 * y - j][2 * x + i] = _faded(_times(col, FLOOR), 2 * x + i, 2 * y + j, w, d)
    out["terrain"], out["terrainLmap"] = ground, light
    if sight["roofs"] or sight["flat"]:
        top = blank()
        for (x, y), (_, sun, g) in tops.items():
            top[SIDE - 1 - y][x] = (_times(paints("floor", g) if g and paints("floor", g) else PLAIN, FLOOR) if sun is None
                                       else _times(paints("roof", g) or PLAIN, ROOF_SUN if sun else ROOF_SHADE)) + (255,)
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
    put("imposter_gmnd", "GMND", lambda n: node_bytes(n, (lots.GROUP,) + gmdc[1:]))
    put("imposter_shpe", "SHPE", lambda n: shape_bytes(n, node[0], groups, tag))
    put("imposter_cres", "CRES", lambda n: model_bytes(n, (lots.GROUP,) + shape[1:]))
    for _, material, _, _ in groups:
        kind = next(k for k in SIDES if material.startswith(k))
        put(material + "_txmt", "TXMT", lambda n, m=material, k=kind: material_bytes(tag, m, k))
    wanted = ["walls_%d" % n for n in range(sum(g[0].startswith("walls_") for g in groups))] + ["terrain", "terrainLmap"] \
        + (["roofs"] if sight["roofs"] or sight["flat"] else [])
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
