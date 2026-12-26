"""(Phase 6, Lot maker stage 2b) Walls and floors on a lot made from the game's lot template (studio/lots.py).

What it writes, all read from the game's own lots (Phase 6 notes; research r14 B and C):

- **Levels.** A template's nine tile arrays (c3DArray 0x2A51171B) have one level; a lot with walls has a second, the
  ceiling (Tiny House, one storey, has two). Growing one: heights +3 m (array 1), the street strip copied up (3), no
  floor, rooms or objects (0, 9, 0xA, 0xB, 0xC), buildable everywhere (0x15), and the first level of 0x14, which has
  one level fewer than the rest, all 0xFF.
- **Walls**, type 1 (the ordinary wall of walls.txt), on level 0, whole tiles only: the same nodes and walls in wall
  graphs 5 (placement), 6 (load-bearing) and 7 (light) with their rooms, 0x18 (every wall) and 0x16 (graph 7's) with
  room 0, as the game's own lots have them. A wall from node A to node B has the room on its right (side (dy, -dx))
  first and the one on its left second; layer 4's first pattern goes on the first room's side.
- **Rooms.** The game never numbers rooms when a lot loads (r14 B5), so they're worked out here: every tile is filled
  from its neighbours across any side with no wall, the area that reaches the lot's edge is room 0 (outside) and the
  rest are numbered from 1. One fill serves all three room maps (9, 0xA, 0xB), since an ordinary wall blocks
  placement, bears load and blocks light.
- **Coverings.** String maps 0xD (walls) and 0xE (floors) name each covering by its catalogue GUID in lower-case hex,
  with an id and how many wall sides or tile quarters use it; array 0 holds the floor id of each tile's four quarters.
- **The world record** (cWorldDB 0x49FF7D76) holds the levels the game loads: its sixth field, the top level, goes
  from 0 to 1 with the arrays, and so does the last field of each wall graph's head, the level count. The game never
  adds a level on load (research r15), so the record and every array must agree.
- **Roofs** (stage 3b, research r16): the ROOF record (0xAB9406AA) at version 3, a row a roof over a rectangle of
  whole tiles: its corners at the ceiling level (1, the walls' level + 1), the shape's style and the catalogue id the
  roof tool gives it (gable 4/3, hipped 5/4, tall gable 3/2), pitch 0.5, and one covering GUID for them all (the game
  keeps one a lot). No level above it and no array marks it. A lot with no roofs keeps the template's record as it is.
- **Upper storeys** (r16 Q4): a second storey is level 1 (no foundation yet), so the arrays grow by two levels (the
  ceiling over it is level 2, heights +6 m) and the world record's top level and the graphs' level count go up with
  them. Its walls are nodes on level 1 in the same graphs; its rooms use the same three maps at level index 1, and
  room ids run on from the ground floor's (one numbering a lot, room 0 outside on every level). Array 0x14 stays 0xFF
  everywhere, as the game grows it (the room pass refills it, r16 S9). Load doesn't check that anything holds an
  upper floor up, so the Lot maker's page does.
- **The lot definition** gets the "has a house" flag 0x02.

Everything else stays the template's, byte for byte. Switched off with the rest of the Lot maker until its sitting."""
import struct

from studio import lotfoundation, lots

T_ARRAY = 0x2A51171B
T_GRAPH = 0x0A284D0B
T_LAYER = 0x8A84D7B0
T_SMAP = 0xCAC4FC40
T_WORLD = 0x49FF7D76
T_ROOF = 0xAB9406AA
GRAPHS_ROOMS = (5, 6, 7)          # placement, load-bearing, light: each with its room map
ROOM_MAP = {5: 9, 6: 0xA, 7: 0xB}
GRAPHS_PLAIN = (0x18, 0x16)       # every wall; graph 7's walls (the game rebuilds it from 7 if it's missing)
GRAPHS_EMPTY = (8, 0x13, 0x17, 0x19, 0x1A, 0x1C, 0x1F)
# (17 Dec, Sitting 3: a gable's two ends were open) the game fills a gable's ends with roof walls: type 3, "blank" on
# both sides, on the roof's level, in graphs 5, 7 and 0x18 after the ordinary walls and in graph 0x17 on their own,
# numbered from 0 (its own roof tool, and 115 gables in the played Legacy neighbourhoods)
ROOF_WALL_TYPE = 3
ROOF_WALL_PATTERN = "blank"
GRAPHS_ROOF = (5, 7, 0x18)
ROOF_WALLS = 0x17   # the template's other graphs, those it has: kept empty, but
# saying the lot's levels as the rest do (17 Dec: every game lot and template has one count in all its graphs, r52)
LAYER = 4
WALLS_MAP, FLOORS_MAP = 0xD, 0xE
ARRAYS = (0, 1, 3, 9, 0xA, 0xB, 0xC, 0x14, 0x15)
WALL_TYPE = 1
STOREY = 3.0                      # metres between levels (array 1)
STEEP = 0.9375                    # (r68: the game's maxTerrainGrade, 5 of its 0.1875 m steps; ground that rises more
                                  # than this under one piece of building is too steep to level)
# Tiles kept clear of walls and floors (r25: in the game's own 192 lots with walls, no wall comes closer than 2 tiles
# to a side or the back, or than 11 to the street edge, which is the 10-tile street and one more). The street is the
# lot's x 0 to 9 (Sitting 1 showed it is where the tracker put it).
EDGE = 2
FRONT = lots.STREET + 1
EDGE_WORDS = "2 tiles from the lot's sides and back and a tile back from the street"
NO_PATTERN = 0xFFFF
STOREYS = (0, 1, 2, 3)            # (the ground and up to three storeys above it: r16 Q4, each level as the one below)
STOREYS_MOST = (1, 2, 3, 4)             # (storeys a written lot has; on a foundation, one level more)
CHANGED = {(T_ARRAY, i) for i in ARRAYS} | {(T_GRAPH, i) for i in GRAPHS_ROOMS + GRAPHS_PLAIN + GRAPHS_EMPTY} \
    | {(T_LAYER, LAYER), (T_SMAP, WALLS_MAP), (T_SMAP, FLOORS_MAP), (T_WORLD, 0), (lots.T_LOTDEF, 0), (T_ROOF, 0)}


class Bad(lots.LotError):
    pass


# ---------------------------------------------------------------- roofs (stage 3b; research r16 Q1-Q3)
# A lot's roofs are one record (ROOF 0xAB9406AA, instance 0): the 64-byte name block, then type, version and count,
# then a row a roof. Templates carry version 1 with none; the roof tool writes version 3, a row of 44 bytes: id,
# corner A (x, y, level), corner B (x, y, level), style, covering GUID, pitch, and the catalogue id it was picked
# from. Only the style draws (r16 Q1, exact); the corners are the wall outline in whole tiles, at the level the roof
# stands on (the walls' level + 1, the ceiling); no level above it is needed and no array marks it (Q2, exact).
ROOF_VERSION = 3
ROOF_PITCH = 0.5                  # (every shape's default, r16 Q1)
ROOF_SHAPES = {"gable": (4, 3), "hipped": (5, 4), "tall": (3, 2),   # (style, catalogue id): what the tool writes
               "shed": (1, 0), "shed2": (1, 0), "hipshed": (2, 1), "hipshed2": (2, 1), "mansard": (6, 5)}
# (22 Dec 2026, from 23 sheds, 15 hipped sheds and 32 mansards on the game's own lots) A shed slopes up across its shorter
# side to a high edge on corner B's side, so "shed" is high at the larger x or y and "shed2", its corners swapped, at the
# smaller. A mansard goes 3 tiles in and is flat from there, and the game makes one only 7 tiles or more each way.
ROOF_LOW_B = ("shed2", "hipshed2")
MANSARD_LEAST = 7
ROOF_MOST = 64


def read_roofs(raw):
    """{"head": the 64-byte name block and type, "version", "rows": [bytes]} of a ROOF record."""
    if len(raw) < 76 or struct.unpack_from("<I", raw, 64)[0] != T_ROOF:
        raise Bad("the game's lot template isn't one the tracker knows")
    ver, n = struct.unpack_from("<2I", raw, 68)
    size = {1: 36, 2: 40, 3: 44}.get(ver)
    if not size or len(raw) != 76 + size * n:
        raise Bad("the game's lot template isn't one the tracker knows")
    return {"head": raw[:68], "version": ver, "rows": [raw[76 + size * i:76 + size * (i + 1)] for i in range(n)]}


def roof_of(row):
    """(((xa, ya), (xb, yb)) low corner first, level, shape, covering GUID, whether the row is one the tracker writes) of a version 3 row."""
    _, xa, ya, la, xb, yb, lb, style, guid, pitch, cat = struct.unpack("<iffiffiiIfi", row)
    swapped = xa > xb and ya > yb
    shape = next((k for k, v in ROOF_SHAPES.items() if v[0] == style and (k in ROOF_LOW_B) == (swapped and style in (1, 2))), None)
    ok = shape is not None and la == lb and pitch == ROOF_PITCH and ROOF_SHAPES[shape][1] == cat and all(v == int(v) for v in (xa, ya, xb, yb)) \
        and (xa < xb and ya < yb or shape in ROOF_LOW_B and swapped)
    if shape == "mansard" and min(abs(xb - xa), abs(yb - ya)) < MANSARD_LEAST:
        ok = False
    return ((min(xa, xb), min(ya, yb)), (max(xa, xb), max(ya, yb))), la, shape, guid, ok


def gable_ends(roofs):
    """The unit walls ((x, y), (x, y), level) along the two ends of each gable in roofs [((xa, ya), (xb, yb), shape,
    storey)], on the roof's level (storey + 1), lower corner first, each once. Which two sides are its ends, as the
    game's roofs have them (115 gables in the played Legacy neighbourhoods, and r16 Q2's ridges): a gable's ridge runs
    along its longer side, along x when square, so its ends are the x sides unless it's deeper in y; a tall gable's
    ridge runs across its longer side, so its ends are the y sides unless it's deeper in y. Hipped roofs and
    mansards have none. A shed has its two short sides and its high side, a hipped shed its high side."""
    out = []
    for (xa, ya), (xb, yb), shape, lev in roofs:
        if shape in ("hipped", "mansard"):
            continue
        x0, x1, y0, y1 = min(xa, xb), max(xa, xb), min(ya, yb), max(ya, yb)
        deeper = y1 - y0 > x1 - x0
        if shape not in ("gable", "tall"):
            low = shape in ROOF_LOW_B
            high = [((x0 if low else x1, y), (x0 if low else x1, y + 1)) for y in range(y0, y1)] if deeper \
                else [((x, y0 if low else y1), (x + 1, y0 if low else y1)) for x in range(x0, x1)]
            short = [] if shape.startswith("hip") else [((x, y), (x + 1, y)) for y in (y0, y1) for x in range(x0, x1)] if deeper \
                else [((x, y), (x, y + 1)) for x in (x0, x1) for y in range(y0, y1)]
            out += [(a, b, lev + 1) for a, b in short + high if (a, b, lev + 1) not in out]
            continue
        if (shape == "gable") != deeper:     # (the x sides: a gable not deeper in y, a tall gable deeper in y)
            segs = [((x, y), (x, y + 1)) for x in (x0, x1) for y in range(y0, y1)]
        else:
            segs = [((x, y), (x + 1, y)) for y in (y0, y1) for x in range(x0, x1)]
        out += [(a, b, lev + 1) for a, b in segs if (a, b, lev + 1) not in out]
    return out


def roofs_bytes(head, roofs, guid):
    """A version 3 ROOF record of roofs [((xa, ya), (xb, yb), shape, storey)] on the ceiling over their storey (level
    storey + 1), all in covering guid (one a lot: the game keeps only one, r14), A the low corner and B the high one
    as the game's own mostly are, the other way round for the sheds high at their low corner."""
    rows = []
    for k, ((xa, ya), (xb, yb), shape, lev) in enumerate(roofs, 1):
        style, cat = ROOF_SHAPES[shape]
        a, b = (min(xa, xb), min(ya, yb)), (max(xa, xb), max(ya, yb))
        if shape in ROOF_LOW_B:
            a, b = b, a
        rows.append(struct.pack("<iffiffiiIfi", k, float(a[0]), float(a[1]), lev + 1, float(b[0]), float(b[1]), lev + 1, style, guid, ROOF_PITCH, cat))
    return head + struct.pack("<2I", ROOF_VERSION, len(rows)) + b"".join(rows)


# ---------------------------------------------------------------- the records

def frame(raw, cls):
    """(the bytes before a record's own fields: name, type, version and class string, offset after them). Bad when the
    record isn't that class at version 1 or 2."""
    if len(raw) < 73 or raw[73:73 + raw[72]] != cls or len(raw) < 73 + raw[72]:
        raise Bad("the game's lot template isn't one the tracker knows")
    o = 73 + raw[72]
    return raw[:o], o


def read_world(raw):
    """{"frame", "fields": [x start, y start, lowest level, x end, y end, top level], "rest"} of the world record."""
    fr, o = frame(raw, b"cWorldDB")
    if len(raw) < o + 24:
        raise Bad("the game's lot template isn't one the tracker knows")
    return {"frame": fr, "fields": list(struct.unpack_from("<6i", raw, o)), "rest": raw[o + 24:]}


def world_bytes(wd):
    return wd["frame"] + struct.pack("<6i", *wd["fields"]) + wd["rest"]


def raise_world(raw, w, h, storeys=1):
    """The template's world record with its storeys' levels and the ceiling over them added (top level 0 to 1, or 2
    with an upper storey, one more on a foundation). Bad unless it's one level, 0 to 0, the lot's size."""
    wd = read_world(raw)
    if wd["fields"] != [0, 0, 0, w - 1, h - 1, 0] or storeys not in (1, 2, 3, 4, 5):
        raise Bad("the game's lot template isn't one the tracker knows")
    wd["fields"][5] = storeys
    return world_bytes(wd)


def read_array(raw):
    """{"frame", "w", "h", "levels", "cells": [bytes, x-major by level]} of a c3DArray: fixed-size cells, except 0xC's
    (a u32 count and that many u32 object ids)."""
    fr, o = frame(raw, b"c3DArray")
    if len(raw) < o + 12:
        raise Bad("the game's lot template isn't one the tracker knows")
    w, h, lv = struct.unpack_from("<3i", raw, o)
    o += 12
    n = w * h * lv
    if not (0 < w <= 80 and 0 < h <= 80 and 0 <= lv <= 8):
        raise Bad("the game's lot template isn't one the tracker knows")
    body = raw[o:]
    if n and len(body) % n == 0 and len(body) // n in (1, 4, 8, 16):
        size = len(body) // n
        cells = [body[size * i:size * (i + 1)] for i in range(n)]
        return {"frame": fr, "w": w, "h": h, "levels": lv, "cells": cells, "counted": False}
    cells, p = [], 0                       # (0xC: a count, then that many ids)
    for _ in range(n):
        if p + 4 > len(body):
            raise Bad("the game's lot template isn't one the tracker knows")
        k, = struct.unpack_from("<I", body, p)
        cells.append(body[p:p + 4 + 4 * k])
        p += 4 + 4 * k
    if p != len(body) or not n and body:
        raise Bad("the game's lot template isn't one the tracker knows")
    return {"frame": fr, "w": w, "h": h, "levels": lv, "cells": cells, "counted": True}


def array_bytes(a):
    return a["frame"] + struct.pack("<3i", a["w"], a["h"], a["levels"]) + b"".join(a["cells"])


def read_graph(raw):
    fr, o = frame(raw, b"cWallGraph")
    try:
        head = raw[o:o + 24]
        o += 24
        nn, nw, k = struct.unpack_from("<3i", raw, o)
        o += 12
        nodes = [struct.unpack_from("<iffi", raw, o + 16 * i) for i in range(k)]
        o += 16 * k
        k, = struct.unpack_from("<i", raw, o)
        rooms = list(struct.unpack_from("<%di" % k, raw, o + 4))
        o += 4 + 4 * k
        k, = struct.unpack_from("<i", raw, o)
        walls = [struct.unpack_from("<5i", raw, o + 4 + 20 * i) for i in range(k)]
        o += 4 + 20 * k
    except struct.error:
        raise Bad("the game's lot template isn't one the tracker knows")
    if o != len(raw) or len(head) != 24:
        raise Bad("the game's lot template isn't one the tracker knows")
    return {"frame": fr, "head": head, "next": (nn, nw), "nodes": nodes, "rooms": rooms, "walls": walls}


def graph_bytes(g):
    return (g["frame"] + g["head"] + struct.pack("<3i", g["next"][0], g["next"][1], len(g["nodes"]))
            + b"".join(struct.pack("<iffi", *n) for n in g["nodes"]) + struct.pack("<i", len(g["rooms"]))
            + struct.pack("<%di" % len(g["rooms"]), *g["rooms"]) + struct.pack("<i", len(g["walls"]))
            + b"".join(struct.pack("<5i", *w) for w in g["walls"]))


def read_layer(raw):
    fr, o = frame(raw, b"cWallLayer")
    if len(raw) < o + 4:
        raise Bad("the game's lot template isn't one the tracker knows")
    k, = struct.unpack_from("<i", raw, o)
    if k < 0 or len(raw) != o + 4 + 12 * k:
        raise Bad("the game's lot template isn't one the tracker knows")
    return {"frame": fr, "rows": [struct.unpack_from("<iIHH", raw, o + 4 + 12 * i) for i in range(k)]}


def roof_walls_graph(ends):
    """Graph 0x17's nodes, walls and next ids for these roof walls: only them, numbered from 0, no rooms (as the game
    writes it after its roof tool)."""
    corners = sorted({(lev, x, y) for a, b, lev in ends for x, y in (a, b)})
    nid = {p: k for k, p in enumerate(corners)}
    return {"nodes": [(nid[p], float(p[1]), float(p[2]), p[0]) for p in corners], "rooms": [0],
            "walls": [(k, nid[(lev,) + a], 0, nid[(lev,) + b], 0) for k, (a, b, lev) in enumerate(ends)],
            "next": (len(corners), len(ends))}


def layer_bytes(lay):
    return lay["frame"] + struct.pack("<i", len(lay["rows"])) + b"".join(struct.pack("<iIHH", *r) for r in lay["rows"])


def read_smap(raw):
    fr, o = frame(raw, b"cStringMap")
    try:
        k, = struct.unpack_from("<I", raw, o)
        o += 4
        rows = []
        for _ in range(k):
            n = raw[o]
            name = raw[o + 1:o + 1 + n]
            i, c = struct.unpack_from("<HI", raw, o + 1 + n)
            rows.append((name.decode("ascii"), i, c))
            o += 1 + n + 6
    except (struct.error, IndexError, UnicodeDecodeError):
        raise Bad("the game's lot template isn't one the tracker knows")
    if o != len(raw):
        raise Bad("the game's lot template isn't one the tracker knows")
    return {"frame": fr, "rows": rows}


def smap_bytes(m):
    out = [m["frame"], struct.pack("<I", len(m["rows"]))]
    for name, i, c in m["rows"]:
        b = name.encode("ascii")
        out.append(bytes([len(b)]) + b + struct.pack("<HI", i, c))
    return b"".join(out)


# ---------------------------------------------------------------- what the player asks for

def room_walls(x0, y0, x1, y1):
    """The unit walls round a room of tiles x0..x1-1 by y0..y1-1, each ((xa, ya), (xb, yb)), running clockwise in the
    lot's own axes so the room is on every wall's right."""
    out = []
    for x in range(x0, x1):
        out.append(((x + 1, y0), (x, y0)))     # (along y0, x falling: the room, +y, on the right)
        out.append(((x, y1), (x + 1, y1)))     # (along y1, x rising: the room, -y, on the right)
    for y in range(y0, y1):
        out.append(((x0, y), (x0, y + 1)))     # (along x0, y rising: +x on the right)
        out.append(((x1, y + 1), (x1, y)))
    return out


def safe_area(w, h):
    """(x0, y0, x1, y1), the tiles a room may take: FRONT clear of the street edge (x 0), EDGE of the others. None on
    lots too small for one."""
    if w - FRONT - EDGE < 2 or h - 2 * EDGE < 2:
        return None
    return FRONT, EDGE, w - EDGE, h - EDGE


def rooms_of(w, h, walls):
    """[[room id]] per tile (x-major: rooms[x][y]) from unit walls on whole-tile edges: 0 for the area that reaches the
    lot's edge, then 1, 2... in the order their first tile comes (x, then y)."""
    block = set()
    for (xa, ya), (xb, yb) in walls:
        block.add((min(xa, xb), min(ya, yb), xa == xb))   # (corner, upright: an edge on x = xa between y and y+1)
    room = [[None] * h for _ in range(w)]

    def fill(sx, sy, rid):
        todo = [(sx, sy)]
        room[sx][sy] = rid
        while todo:
            x, y = todo.pop()
            for nx, ny, edge in ((x + 1, y, (x + 1, y, True)), (x - 1, y, (x, y, True)),
                                 (x, y + 1, (x, y + 1, False)), (x, y - 1, (x, y, False))):
                if 0 <= nx < w and 0 <= ny < h and room[nx][ny] is None and edge not in block:
                    room[nx][ny] = rid
                    todo.append((nx, ny))
    for x in range(w):
        for y in range(h):
            if (x in (0, w - 1) or y in (0, h - 1)) and room[x][y] is None:
                fill(x, y, 0)
    rid = 0
    for x in range(w):
        for y in range(h):
            if room[x][y] is None:
                rid += 1
                fill(x, y, rid)
    return room


def side_room(room, w, h, a, b, right):
    """The room on a unit wall's right (or left) side, 0 past the lot's edge."""
    (xa, ya), (xb, yb) = a, b
    dx, dy = xb - xa, yb - ya
    nx, ny = (dy, -dx) if right else (-dy, dx)
    if dx == 0:                                   # (upright: on x = xa, tiles min(y) to the +x or -x side)
        tx, ty = (xa if nx > 0 else xa - 1), min(ya, yb)
    else:
        tx, ty = min(xa, xb), (ya if ny > 0 else ya - 1)
    return room[tx][ty] if 0 <= tx < w and 0 <= ty < h else 0


def flat_spot(heights, w, h, rw, rd):
    """(x0, y0, x1, y1) of a rw x rd room on flat ground (every corner under it the same height: what the sitting tries
    first), inside safe_area and nearest the lot's middle; None when there's none. heights: level 0 of array 1, x-major
    over the (w + 1) x (h + 1) corners."""
    area = safe_area(w, h)
    if not area or rw < 2 or rd < 2:
        return None
    best = None
    for x0 in range(area[0], area[2] - rw + 1):
        for y0 in range(area[1], area[3] - rd + 1):
            z = {heights[x * (h + 1) + y] for x in range(x0, x0 + rw + 1) for y in range(y0, y0 + rd + 1)}
            if len(z) == 1:
                d = abs(2 * x0 + rw - w) + abs(2 * y0 + rd - h)
                if best is None or d < best[0]:
                    best = (d, (x0, y0, x0 + rw, y0 + rd))
    return best and best[1]


# ---------------------------------------------------------------- the lot

def level_ground(cells, w, h, corners):
    """(r33, r68) The ground levelled under building, as Build mode does: corners is the set of (x, y) corners walls,
    floors and roofs stand on; each joined group of them is set to its highest corner (nothing buried), so every wall
    and floor sits on level ground and the tiles round it slope to meet it. cells: level 0 of array 1 as packed
    floats, x-major over the (w + 1) x (h + 1) corners (the lot's w x h tiles); returns the new list. Raises LotError
    where a group's ground rises more than STEEP, with what's out of step in every such group: steep, whole tiles, and
    steep_corners, for walls with no floor (1007, 1034)."""
    z = [struct.unpack("<f", c)[0] for c in cells[:(w + 1) * (h + 1)]]
    out, left = list(cells), {c for c in corners if 0 <= c[0] <= w and 0 <= c[1] <= h}
    steep, off = [], set()
    while left:
        group, todo = set(), [left.pop()]
        while todo:
            x, y = todo.pop()
            group.add((x, y))
            for n in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if n in left:
                    left.discard(n)
                    todo.append(n)
        hs = [z[x * (h + 1) + y] for x, y in group]
        if max(hs) - min(hs) > STEEP + 1e-6:
            # which of its corners are out of step: those outside the metre most of them are within
            low = max(sorted(set(hs)), key=lambda a: sum(a - 1e-6 <= v <= a + STEEP + 1e-6 for v in hs))
            bad = {(x, y) for x, y in group if not low - 1e-6 <= z[x * (h + 1) + y] <= low + STEEP + 1e-6}
            off |= bad
            steep += [(x, y) for x, y in group if (four := {(x, y), (x + 1, y), (x, y + 1), (x + 1, y + 1)}) <= group and four & bad]
            continue
        top = struct.pack("<f", max(hs))
        for x, y in group:
            out[x * (h + 1) + y] = top
    if off:
        e = lots.LotError("the ground under some of it rises more than about a metre, too steep to level. "
                          "Build on a flatter part of the lot")
        e.steep, e.steep_corners = sorted(steep), sorted(off)
        raise e
    return out


def grow(a, inst):
    """One more level of a template array (see the module's notes), over the levels it has: the template's one, or
    (an upper storey) the ceiling grown before."""
    n = a["w"] * a["h"]
    if inst == 0x14:
        if a["levels"] not in (0, 1, 2, 3, 4) or len(a["cells"]) != n * a["levels"]:
            raise Bad("the game's lot template isn't one the tracker knows")
        a["cells"] = a["cells"] + [b"\xff" * 16] * n
    else:
        if a["levels"] not in (1, 2, 3, 4, 5) or len(a["cells"]) != n * a["levels"]:
            raise Bad("the game's lot template isn't one the tracker knows")
        base, top = a["cells"][:n], a["cells"][-n:]
        if inst == 1:
            up = [struct.pack("<f", struct.unpack("<f", c)[0] + STOREY) for c in top]
        elif inst in (3, 0x15):
            up = list(base)
        elif inst == 0xC:
            up = [bytes(4)] * n
        else:
            up = [bytes(len(base[0]))] * n
        a["cells"] = a["cells"] + up
    a["levels"] += 1


def _guid(g):
    if not (isinstance(g, str) and len(g) == 8 and all(c in "0123456789abcdef" for c in g)) or g == "00000000":
        raise lots.LotError("a wall or floor covering isn't one the tracker knows")
    return g


def walled_lot(parts, name, description, room, wall, floor):
    """A bin lot with one room: walls round room (x0, y0, x1, y1, in the template's tiles, inside safe_area), wall (the
    covering's GUID) on both sides and floor (a GUID) on its tiles (built_lot). Raises LotError."""
    x0, y0, x1, y1 = room
    if x1 - x0 < 2 or y1 - y0 < 2:
        raise lots.LotError("a room has to be at least 2 by 2 tiles and " + EDGE_WORDS)
    walls = [(a, b, wall, wall) for a, b in room_walls(x0, y0, x1, y1)]
    floors = {(x, y): floor for x in range(x0, x1) for y in range(y0, y1)}
    lot = built_lot(parts, name, description, walls, floors)
    lot["room"] = (x0, y0, x1, y1)
    return lot


def built_lot(parts, name, description, walls, floors, roofs=(), roof=0, level=False, foundation=None, flat=()):
    """A bin lot with walls and floors: lots.empty_lot's parts, then walls [((xa, ya), (xb, yb), the covering on its
    right, on its left[, storey])] (unit lengths on whole tiles, GUIDs) and floors {(x, y[, storey]): GUID}, all inside
    safe_area, and (stage 3b) roofs [((xa, ya), (xb, yb), shape[, storey])] over rectangles of whole tiles in it, on
    top of that storey, in covering roof (its catalogue GUID as a number, or 0 for the game's default). Storey 0 is
    the ground (the default), 1 the one above it. Rooms are filled in from the walls; the lot's "rooms" says how many.
    level: the ground under them levelled first (level_ground), for templates whose ground isn't flat. foundation: the
    covering of its sides (a GUID, or lotfoundation.BRICK) to stand the house on one; the lot's "raised" says which
    tiles are. flat: more tiles (x, y) to level with it (where its steps stand). Raises LotError."""
    lot = lots.empty_lot(parts, name, description)
    res = {r[:4]: r[4] for r in lot["resources"]}
    keys = {k[:3]: k for k in res}
    w_, h_ = lot["width"], lot["depth"]
    arrays = {}
    if {k[2] for k in keys if k[0] == T_ARRAY} != set(ARRAYS):    # (r15: every array must have the world's levels)
        raise Bad("the game's lot template isn't one the tracker knows")
    for i in ARRAYS:
        k = keys.get((T_ARRAY, lots.GROUP, i))
        if not k:
            raise Bad("the game's lot template isn't one the tracker knows")
        arrays[i] = read_array(res[k])
        if (arrays[i]["w"], arrays[i]["h"]) != ((w_ + 1, h_ + 1) if i == 1 else (w_, h_)):
            raise Bad("the game's lot template isn't one the tracker knows")
    area = safe_area(w_, h_)
    near = lots.LotError("walls and floors have to be at least " + EDGE_WORDS)
    if not walls and not floors and not roofs:
        raise lots.LotError("there's nothing to build")
    walls = [tuple(x) + (0,) if len(x) == 4 else tuple(x) for x in walls]
    floors = {(k + (0,) if len(k) == 2 else k): g for k, g in floors.items()}
    roofs = [tuple(x) + (0,) if len(x) == 3 else tuple(x) for x in roofs]
    if any(x[4] not in STOREYS for x in walls) or any(k[2] not in STOREYS for k in floors) or any(x[3] not in STOREYS for x in roofs):
        raise lots.LotError("a lot can have a ground floor and one storey above it")
    storeys = 1 + max([x[4] for x in walls] + [k[2] for k in floors] + [x[3] for x in roofs])
    if not area:
        raise near
    seen = set()
    for (xa, ya), (xb, yb), r, l, lev in walls:
        if any(type(v) is not int for v in (xa, ya, xb, yb)) or abs(xb - xa) + abs(yb - ya) != 1:
            raise lots.LotError("a wall has to run along whole tiles")
        if not all(area[0] <= x <= area[2] and area[1] <= y <= area[3] for x, y in ((xa, ya), (xb, yb))):
            raise near
        key = (min((xa, ya), (xb, yb)), max((xa, ya), (xb, yb)), lev)
        if key in seen:
            raise lots.LotError("two walls are in the same place")
        seen.add(key)
        _guid(r), _guid(l)
    for (x, y, _), g in floors.items():
        if type(x) is not int or type(y) is not int or not (area[0] <= x < area[2] and area[1] <= y < area[3]):
            raise near
        _guid(g)
    if len(roofs) > ROOF_MOST:
        raise lots.LotError("a lot can have up to %d roofs" % ROOF_MOST)
    for (xa, ya), (xb, yb), shape, _ in roofs:
        if any(type(v) is not int for v in (xa, ya, xb, yb)) or xa == xb or ya == yb:
            raise lots.LotError("a roof has to cover whole tiles")
        if not all(area[0] <= x <= area[2] and area[1] <= y <= area[3] for x, y in ((xa, ya), (xb, yb))):
            raise near
        if shape not in ROOF_SHAPES:
            raise lots.LotError("the tracker doesn't know that roof")
        if shape == "mansard" and min(abs(xb - xa), abs(yb - ya)) < MANSARD_LEAST:
            raise lots.LotError("a mansard roof has to be at least %d tiles each way" % MANSARD_LEAST)
    if type(roof) is not int or not 0 <= roof <= 0xFFFFFFFF:
        raise lots.LotError("the tracker doesn't know that roof covering")
    raised, sides_ = set(), []
    if foundation is not None:   # (8.45: from here on "storey" means the lot's own level, one more under a house)
        if foundation != lotfoundation.BRICK:
            _guid(foundation)
        ground = rooms_of(w_, h_, [(a, b) for a, b, _, _, lev in walls if not lev])
        raised = lotfoundation.raised_tiles(ground, {(x, y) for x, y, lev in floors if not lev})
        walls, floors, roofs = lotfoundation.lifted(raised, walls, floors, roofs)
        sides_ = [(a, b, lotfoundation.BRICK, foundation, 0) for a, b in lotfoundation.edge_walls(raised)]
        walls, storeys = sides_ + walls, storeys + 1
    if level:   # (before growing, so the levels above follow the levelled ground)
        used = {(x + i, y + j) for x, y in flat for i in (0, 1) for j in (0, 1)} | {c for (a, b, _, _, _) in walls for c in (a, b)} | {(x + i, y + j) for (x, y, _) in floors for i in (0, 1) for j in (0, 1)} \
            | {(x, y) for (a, b, _, _) in roofs for x in range(min(a[0], b[0]), max(a[0], b[0]) + 1) for y in range(min(a[1], b[1]), max(a[1], b[1]) + 1)}
        z = arrays[1]
        z["cells"] = level_ground(z["cells"], w_, h_, used) + z["cells"][(w_ + 1) * (h_ + 1):]
    for i, a in arrays.items():
        for n in range(storeys):
            grow(a, i)
            if raised and not n:
                lotfoundation.lift(a, i, raised)
    rooms, top = [], 0
    for lev in range(storeys):   # (one numbering for the lot: a storey's rooms run on from the one below's, r16 Q4)
        rm = rooms_of(w_, h_, [(a, b) for a, b, _, _, l in walls if l == lev])
        rm = [[r + top if r else 0 for r in col] for col in rm]
        top = max([top] + [r for col in rm for r in col])
        rooms.append(rm)
    corners = sorted({(lev, x, y) for a, b, _, _, lev in walls for x, y in (a, b)})
    node_id = {p: k + 1 for k, p in enumerate(corners)}
    nodes = [(node_id[p], float(p[1]), float(p[2]), p[0]) for p in corners]
    ids = list(range(1, len(walls) + 1))
    sides = [(side_room(rooms[lev], w_, h_, a, b, True), side_room(rooms[lev], w_, h_, a, b, False)) for a, b, _, _, lev in walls]
    ordinary = {(min(a, b), max(a, b), lev) for a, b, _, _, lev in walls}
    ends = [e for e in gable_ends(roofs) if e not in ordinary]   # (where a wall stands already, it's the end)
    extra = sorted({(lev, x, y) for a, b, lev in ends for x, y in (a, b)} - set(corners))
    node_id.update({p: len(corners) + k + 1 for k, p in enumerate(extra)})
    end_nodes = [(node_id[p], float(p[1]), float(p[2]), p[0]) for p in extra]
    end_ids = list(range(len(walls) + 1, len(walls) + len(ends) + 1))
    end_sides = [(side_room(rooms[lev], w_, h_, a, b, True), side_room(rooms[lev], w_, h_, a, b, False)) if lev < storeys else (0, 0)
                 for a, b, lev in ends]
    room_ids = sorted({0} | {r for rm in rooms for col in rm for r in col})
    for gi in GRAPHS_ROOMS + GRAPHS_PLAIN:
        k = keys.get((T_GRAPH, lots.GROUP, gi))
        if not k:
            raise Bad("the game's lot template isn't one the tracker knows")
        g = read_graph(res[k])
        if g["nodes"] or g["walls"] or g["rooms"] != [0]:
            raise Bad("the game's lot template isn't one the tracker knows")
        own = gi in GRAPHS_ROOMS
        g["nodes"] = nodes
        g["rooms"] = room_ids if own else [0]
        g["walls"] = [(wid, node_id[(x[4],) + x[0]], s[0] if own else 0, node_id[(x[4],) + x[1]], s[1] if own else 0)
                      for wid, x, s in zip(ids, walls, sides)]
        if gi in GRAPHS_ROOF and ends:
            g["nodes"] = nodes + end_nodes
            g["walls"] += [(wid, node_id[(lev,) + a], s[0] if own else 0, node_id[(lev,) + b], s[1] if own else 0)
                           for wid, (a, b, lev), s in zip(end_ids, ends, end_sides)]
        g["next"] = (len(g["nodes"]) + 1, len(g["walls"]) + 1)
        head = list(struct.unpack("<6i", g["head"]))
        if head[2] != 0 or head[5] != 1:
            raise Bad("the game's lot template isn't one the tracker knows")
        head[5] = 1 + storeys                      # (levels: the storeys' and the ceiling's, as in the world record)
        g["head"] = struct.pack("<6i", *head)
        res[k] = graph_bytes(g)
    for gi in GRAPHS_EMPTY:
        k = keys.get((T_GRAPH, lots.GROUP, gi))
        if not k:
            continue
        g = read_graph(res[k])
        head = list(struct.unpack("<6i", g["head"]))
        if g["nodes"] or g["walls"] or g["rooms"] != [0] or head[2] != 0 or head[5] != 1:
            raise Bad("the game's lot template isn't one the tracker knows")
        head[5] = 1 + storeys
        g["head"] = struct.pack("<6i", *head)
        if gi == ROOF_WALLS and ends:
            g.update(roof_walls_graph(ends))
        res[k] = graph_bytes(g)
    if ends and not keys.get((T_GRAPH, lots.GROUP, ROOF_WALLS)):
        raise Bad("the game's lot template isn't one the tracker knows")
    for gi, ai in ROOM_MAP.items():
        a = arrays[ai]
        for lev, rm in enumerate(rooms):
            for x in range(w_):
                for y in range(h_):
                    a["cells"][lev * w_ * h_ + x * h_ + y] = struct.pack("<4H", *([rm[x][y]] * 4))
    k = keys.get((T_LAYER, lots.GROUP, LAYER))
    wk = keys.get((T_SMAP, lots.GROUP, WALLS_MAP))
    fk = keys.get((T_SMAP, lots.GROUP, FLOORS_MAP))
    if not (k and wk and fk):
        raise Bad("the game's lot template isn't one the tracker knows")
    lay, wmap, fmap = read_layer(res[k]), read_smap(res[wk]), read_smap(res[fk])
    if lay["rows"] or wmap["rows"]:
        raise Bad("the game's lot template isn't one the tracker knows")
    pat = {}
    for _, _, r, l, _ in walls:
        for g in (r, l):
            pat.setdefault(g, len(pat))
    if ends:
        pat[ROOF_WALL_PATTERN] = len(pat)
    lay["rows"] = [(wid, WALL_TYPE if n >= len(sides_) else lotfoundation.WALL_TYPE, pat[r], pat[l]) for n, (wid, (_, _, r, l, _)) in enumerate(zip(ids, walls))] \
        + [(wid, ROOF_WALL_TYPE, pat[ROOF_WALL_PATTERN], pat[ROOF_WALL_PATTERN]) for wid in end_ids]
    uses = {ROOF_WALL_PATTERN: 2 * len(ends)} if ends else {}
    for _, _, r, l, _ in walls:
        uses[r] = uses.get(r, 0) + 1
        uses[l] = uses.get(l, 0) + 1
    wmap["rows"] = [(g, i, uses[g]) for g, i in pat.items()]
    fid = max({i for _, i, _ in fmap["rows"]} | {0}) + 1
    fids = {}
    for g in floors.values():
        if g not in fids:
            fids[g] = fid
            fid += 1
    count = {}
    for (x, y, lev), g in floors.items():
        at = lev * w_ * h_ + x * h_ + y
        if arrays[0]["cells"][at] != bytes(8):
            raise Bad("the game's lot template isn't one the tracker knows")
        arrays[0]["cells"][at] = struct.pack("<4H", *([fids[g]] * 4))
        count[g] = count.get(g, 0) + 4
    fmap["rows"] = fmap["rows"] + [(g, i, count[g]) for g, i in fids.items()]
    res[k], res[wk], res[fk] = layer_bytes(lay), smap_bytes(wmap), smap_bytes(fmap)
    for i, a in arrays.items():
        res[keys[(T_ARRAY, lots.GROUP, i)]] = array_bytes(a)
    wk = keys.get((T_WORLD, lots.GROUP, 0))
    if not wk:
        raise Bad("the game's lot template isn't one the tracker knows")
    res[wk] = raise_world(res[wk], w_, h_, storeys)
    if roofs:
        rk = keys.get((T_ROOF, lots.GROUP, 0))
        rf = read_roofs(res[rk]) if rk else None
        if not rf or rf["rows"]:   # (empty: version 1 in the base game's templates, 2 in the 2 x 3 and 3 x 2 ones of
            # every later pack, 17 Dec; written as version 3 either way, roofs_bytes)
            raise Bad("the game's lot template isn't one the tracker knows")
        res[rk] = roofs_bytes(rf["head"], roofs, roof)
    dk = keys[(lots.T_LOTDEF, lots.GROUP, 0)]
    d = lots.read_def(res[dk])
    res[dk] = lots.def_bytes({**d, "flags": d["flags"] | lots.FLAG_HOUSE})
    home = 1 if raised else 0
    pic = lots.plan_picture(w_, h_, floors={(x, y) for x, y, lev in floors if lev <= home}, walls=[(a, b) for a, b, _, _, lev in walls if lev == home])
    for k in res:
        if k[0] == lots.T_PICTURE:
            res[k] = pic
    lot["resources"] = [k + (v,) for k, v in res.items()]
    lot["rooms"] = len(room_ids) - 1 - (len({r for col in rooms[0] for r in col} - {0}) if raised else 0)
    lot["raised"] = raised
    return lot


# ---------------------------------------------------------------- the check (cc_check.check_lot, for a lot with walls)

def _check_levelled(a, b, raised=()):
    """(level_ground) Raises Bad unless heights a differ from the template's grown heights b only by ground raised, by
    STEEP at most, inside the safe area (or, for a foundation's steps, up to the street), with every level above it
    grown from that ground again, over the raised tiles too."""
    W, H, n = a["w"], a["h"], a["w"] * a["h"]
    za = [struct.unpack("<f", c)[0] for c in a["cells"][:n]]
    zb = [struct.unpack("<f", c)[0] for c in b["cells"][:n]]
    area = safe_area(W - 1, H - 1)
    for k in range(n):
        x, y = divmod(k, H)
        if za[k] != zb[k] and (not area or not (area[0] - (1 if raised else 0) <= x <= area[2] and area[1] <= y <= area[3])
                               or not 0 < za[k] - zb[k] <= STEEP + 1e-6):
            raise Bad("the ground isn't levelled as the tracker levels it")
    again = {**a, "levels": 1, "cells": a["cells"][:n]}
    for lev in range(a["levels"] - 1):
        grow(again, 1)
        if raised and not lev:
            lotfoundation.lift(again, 1, raised)
    if again["cells"] != a["cells"]:
        raise Bad("the ground isn't levelled as the tracker levels it")


def check_built(got, src):
    """Raises Bad unless the changed records (got, {key: bytes}) are a template's (src) records grown as grow() does,
    with whole-tile type-1 walls on level 0 in the safe area, rooms that agree with the walls in all three maps, and
    floors and patterns named in the string maps with the right counts. Read on its own terms: nothing here calls
    walled_lot."""
    def one(t, i):
        k = [x for x in got if x[0] == t and x[2] == i]
        s = [x for x in src if x[0] == t and x[2] == i]
        if len(k) != 1 or len(s) != 1 or k[0] != s[0]:
            raise Bad("a lot record is missing")
        return got[k[0]], src[s[0]]
    arr = {}
    storeys = read_array(one(T_ARRAY, 0)[0])["levels"] - 1
    try:   # (8.45: a house on a foundation says so under its tiles, and has a level more)
        raised = lotfoundation.read_raised(read_array(one(T_ARRAY, lotfoundation.T_BETWEEN)[0])) if storeys > 0 else set()
    except ValueError as e:
        raise Bad(str(e))
    if storeys - bool(raised) not in STOREYS_MOST:
        raise Bad("a tile array isn't the template's grown by a storey and its ceiling")
    for i in ARRAYS:
        mine, theirs = one(T_ARRAY, i)
        a, b = read_array(mine), read_array(theirs)
        for n in range(storeys):
            grow(b, i)
            if raised and not n:
                lotfoundation.lift(b, i, raised)
        if (a["w"], a["h"], a["levels"], a["frame"]) != (b["w"], b["h"], b["levels"], b["frame"]):
            raise Bad("a tile array isn't the template's grown by a storey and its ceiling")
        if i == 1 and a["cells"] != b["cells"]:
            _check_levelled(a, b, raised)
        elif i in (3, 0xC, 0x14, 0x15) and a["cells"] != b["cells"]:
            raise Bad("a tile array the tracker doesn't build on has changed")
        n = a["w"] * a["h"]
        if i in (0, 9, 0xA, 0xB) and (a["cells"][n * storeys:] != b["cells"][n * storeys:]):
            raise Bad("the level above has floors or rooms")
        arr[i] = (a, b)
    w, h = arr[0][0]["w"], arr[0][0]["h"]
    area = safe_area(w, h)
    mine, theirs = one(T_WORLD, 0)
    if mine != raise_world(theirs, w, h, storeys):
        raise Bad("the world record doesn't have the ceiling level")
    mine, theirs = one(T_ROOF, 0)
    roofs, roof_list = 0, []
    if mine != theirs:   # (stage 3b: none, or every row as roofs_bytes writes them over the template's empty record)
        rf, rt = read_roofs(mine), read_roofs(theirs)
        if rt["rows"] or rf["head"] != rt["head"] or rf["version"] != ROOF_VERSION \
                or not 0 < len(rf["rows"]) <= ROOF_MOST:
            raise Bad("the roofs aren't ones the tracker writes")
        covers = set()
        for k_, row in enumerate(rf["rows"], 1):
            ((xa, ya), (xb, yb)), la, shape, guid, fine = roof_of(row)
            if not fine or struct.unpack_from("<i", row)[0] != k_ or not 1 <= la <= storeys \
                    or not area or not (area[0] <= xa and xb <= area[2] and area[1] <= ya and yb <= area[3]):
                raise Bad("a roof isn't one the tracker writes")
            covers.add(guid)
            roof_list.append(((int(xa), int(ya)), (int(xb), int(yb)), shape, la - 1))
        if len(covers) != 1:
            raise Bad("the roofs have more than one covering")
        roofs = len(rf["rows"])
    graphs = {}
    for gi in GRAPHS_ROOMS + GRAPHS_PLAIN:
        mine, theirs = one(T_GRAPH, gi)
        g, t = read_graph(mine), read_graph(theirs)
        th = list(struct.unpack("<6i", t["head"]))
        th[5] += storeys
        if (g["frame"], g["head"]) != (t["frame"], struct.pack("<6i", *th)) or t["nodes"] or t["walls"]:
            raise Bad("a wall graph isn't the template's with the ceiling level")
        graphs[gi] = g
    empty = {}
    for gi in GRAPHS_EMPTY:
        if not any(x[0] == T_GRAPH and x[2] == gi for x in src):
            continue
        mine, theirs = one(T_GRAPH, gi)
        t = read_graph(theirs)
        if t["nodes"] or t["walls"]:
            raise Bad("a wall graph isn't the template's with the ceiling level")
        th = list(struct.unpack("<6i", t["head"]))
        th[5] += storeys
        empty[gi] = (mine, {**t, "head": struct.pack("<6i", *th)})
    mine, theirs = one(T_LAYER, LAYER)
    lay = read_layer(mine)
    if lay["frame"] != read_layer(theirs)["frame"] or read_layer(theirs)["rows"]:
        raise Bad("the wall layer isn't the template's")
    kinds = {r[0]: r[1] for r in lay["rows"]}
    if len(kinds) != len(lay["rows"]) or set(kinds.values()) - {WALL_TYPE, ROOF_WALL_TYPE} - ({lotfoundation.WALL_TYPE} if raised else set()):
        raise Bad("the wall layer doesn't list each wall once as an ordinary wall or a roof wall")
    base = graphs[5]
    nodes = {n[0]: n for n in base["nodes"]}
    if len(nodes) != len(base["nodes"]):
        raise Bad("two wall corners have one id")
    if set(nodes) - {n for x in base["walls"] for n in (x[1], x[3])}:
        raise Bad("a wall corner has no wall")
    edges, ends, seen = [], [], set()
    for wid, na, ra, nb, rb in base["walls"]:
        if na not in nodes or nb not in nodes:
            raise Bad("a wall ends at a corner that isn't there")
        (_, xa, ya, la), (_, xb, yb, lb) = nodes[na], nodes[nb]
        end = kinds.get(wid) == ROOF_WALL_TYPE
        if la != lb or not 0 <= la < storeys + end or any(v != int(v) for v in (xa, ya, xb, yb)) or abs(xb - xa) + abs(yb - ya) != 1:
            raise Bad("a wall isn't one whole tile long on one of the lot's storeys")
        a_, b_ = (int(xa), int(ya)), (int(xb), int(yb))
        if not area or not all(area[0] <= p[0] <= area[2] and area[1] <= p[1] <= area[3] for p in (a_, b_)):
            raise Bad("a wall is too near the lot's edge")
        key = (min(a_, b_), max(a_, b_), la)
        if key in seen or wid in {e[0] for e in edges + ends}:
            raise Bad("two walls share a place or an id")
        seen.add(key)
        (ends if end else edges).append((wid, a_, b_, ra, rb, la))
    ordinary = {(min(a, b), max(a, b), lev) for _, a, b, _, _, lev in edges}
    want = [e for e in gable_ends(roof_list) if e not in ordinary]
    if sorted((min(a, b), max(a, b), lev) for _, a, b, _, _, lev in ends) != sorted(want):
        raise Bad("the roof walls aren't the ends of the gables")
    if base["next"][0] <= max(nodes, default=0) or base["next"][1] <= max((e[0] for e in edges + ends), default=0):
        raise Bad("a wall graph's next ids are taken")
    end_ids = {e[0] for e in ends}
    plain_nodes = {e for x in base["walls"] if x[0] not in end_ids for e in (x[1], x[3])}
    block = {(min(a[0], b[0]), min(a[1], b[1]), a[0] == b[0], lev) for _, a, b, _, _, lev in edges}
    by_id = {e[0]: e for e in edges + ends}
    for gi, g in graphs.items():
        own = gi in GRAPHS_ROOMS
        if gi in GRAPHS_ROOF:
            same = g["nodes"] == base["nodes"] and g["next"] == base["next"] \
                and [(x[0], x[1], x[3]) for x in g["walls"]] == [(x[0], x[1], x[3]) for x in base["walls"]]
        else:   # (graphs 6 and 0x16 don't take the roof walls, nor the corners only they use)
            same = g["nodes"] == [n for n in base["nodes"] if n[0] in plain_nodes] \
                and [(x[0], x[1], x[3]) for x in g["walls"]] == [(x[0], x[1], x[3]) for x in base["walls"] if x[0] not in end_ids] \
                and g["next"][0] > max(plain_nodes, default=0) and g["next"][1] > max((e[0] for e in edges), default=0)
        if not same:
            raise Bad("the wall graphs don't hold the same walls")
        if not own and (g["rooms"] != [0] or any(x[2] or x[4] for x in g["walls"])):
            raise Bad("a wall graph without rooms has some")
        if own:
            cells = arr[ROOM_MAP[gi]][0]["cells"]
            rooms, ids = [], set()
            for lev in range(storeys):
                room = [[None] * h for _ in range(w)]
                for x in range(w):
                    for y in range(h):
                        q = struct.unpack("<4H", cells[lev * w * h + x * h + y])
                        if len(set(q)) != 1:
                            raise Bad("a tile is split between rooms")
                        room[x][y] = q[0]
                here = {v for col in room for v in col} - {0}
                if here & ids:
                    raise Bad("two storeys share a room")
                ids |= here
                for x in range(w):
                    for y in range(h):
                        if (x in (0, w - 1) or y in (0, h - 1)) and room[x][y]:
                            raise Bad("the lot's edge isn't outside")
                        if x + 1 < w and (x + 1, y, True, lev) not in block and room[x][y] != room[x + 1][y]:
                            raise Bad("two rooms meet with no wall between them")
                        if y + 1 < h and (x, y + 1, False, lev) not in block and room[x][y] != room[x][y + 1]:
                            raise Bad("two rooms meet with no wall between them")
                rooms.append(room)
            if sorted(ids | {0}) != sorted(g["rooms"]):
                raise Bad("a wall graph's rooms aren't the ones on the lot")
            for x in g["walls"]:
                _, a_, b_, _, _, lev = by_id[x[0]]
                sides = (side_room(rooms[lev], w, h, a_, b_, True), side_room(rooms[lev], w, h, a_, b_, False)) if lev < storeys else (0, 0)
                if (x[2], x[4]) != sides:
                    raise Bad("a wall's rooms aren't the ones either side of it")
    for gi, (mine, t) in empty.items():   # (0x17 holds the roof walls on their own, numbered from 0)
        if gi == ROOF_WALLS and ends:
            t = {**t, **roof_walls_graph([(min(a, b), max(a, b), lev) for _, a, b, _, _, lev in ends])}
        if mine != graph_bytes(t):
            raise Bad("a wall graph isn't the template's with the ceiling level")
    if sorted(kinds) != sorted(by_id) or any(kinds[e[0]] not in (WALL_TYPE, lotfoundation.WALL_TYPE) for e in edges):
        raise Bad("the wall layer doesn't list each wall once as an ordinary wall or a roof wall")
    hexname = lambda s: len(s) == 8 and all(c in "0123456789abcdef" for c in s) and s != "00000000"
    mine, theirs = one(T_SMAP, WALLS_MAP)
    wm, wt = read_smap(mine), read_smap(theirs)
    if wm["frame"] != wt["frame"] or wt["rows"]:
        raise Bad("the wall patterns aren't the template's")
    uses = {}
    for r in lay["rows"]:
        for p in r[2:]:
            if p != NO_PATTERN:
                uses[p] = uses.get(p, 0) + 1
    blank = {i for n, i, _ in wm["rows"] if n == ROOF_WALL_PATTERN}
    if sorted((i, c) for _, i, c in wm["rows"]) != sorted(uses.items()) \
            or not all(hexname(n) or n == ROOF_WALL_PATTERN and ends or n == lotfoundation.BRICK and raised for n, _, _ in wm["rows"]) \
            or len({n for n, _, _ in wm["rows"]}) != len(wm["rows"]) \
            or any((r[1] == ROOF_WALL_TYPE) != (r[2] in blank) or (r[1] == ROOF_WALL_TYPE) != (r[3] in blank) for r in lay["rows"]):
        raise Bad("the wall patterns aren't named as the game names them")
    mine, theirs = one(T_SMAP, FLOORS_MAP)
    fm, ft = read_smap(mine), read_smap(theirs)
    if fm["frame"] != ft["frame"] or fm["rows"][:len(ft["rows"])] != ft["rows"]:
        raise Bad("the floors the template has aren't kept")
    new = fm["rows"][len(ft["rows"]):]
    if not all(hexname(n) for n, _, _ in new) or len({i for _, i, _ in fm["rows"]}) != len(fm["rows"]) or 0 in {i for _, i, _ in new}:
        raise Bad("the floors aren't named as the game names them")
    floor, tmpl = arr[0]
    counts = {}
    for k_, (c, c0) in enumerate(zip(floor["cells"][:w * h * storeys], tmpl["cells"][:w * h * storeys])):
        if c == c0:
            continue
        x, y = divmod(k_ % (w * h), h)
        q = struct.unpack("<4H", c)
        if c0 != bytes(8) or len(set(q)) != 1 or not (area[0] <= x < area[2] and area[1] <= y < area[3]):
            raise Bad("a floor is where the tracker doesn't put them")
        counts[q[0]] = counts.get(q[0], 0) + 4
    if sorted(counts.items()) != sorted((i, c) for _, i, c in new):
        raise Bad("the floors' counts aren't the tiles they cover")
    if raised:
        why = lotfoundation.problem(raised, lambda x, y, lev: floor["cells"][lev * w * h + x * h + y] != bytes(8), edges, kinds,
                                    {i: n for n, i, _ in wm["rows"]}, {r[0]: r[2:] for r in lay["rows"]})
        if why:
            raise Bad("the foundation isn't one the tracker makes: " + why)
        if any(not lev and any((x, y) in raised for x in range(a[0], b[0]) for y in range(a[1], b[1])) for a, b, _, lev in roof_list):
            raise Bad("a roof isn't on the level its walls reach")
    return len(edges) + sum(counts.values()) // 4 + roofs
