"""(8.45, OUTSTANDING 9) A made house on a foundation, as the game keeps one. Measured on the 28 shipped lots that have
one (22 Dec 2026; exact on all 2,119 foundation tiles and 794 edge walls of the 14 whose edges are all straight):

- A foundation is a level of its own. The ground stays level 0, its top is level 1, RISE above, the house stands on level 1
  (every number a storey has goes up by one) and an upstairs on level 2, STOREY above that as ever.
- Its edge is walls of type 23 on level 0 round the raised tiles, in the same graphs as ordinary walls, the game's
  "foundationbrick" on the inside and any wall covering (or the brick) outside. The space under it is a room of its own.
- Every raised tile has a floor on level 1 and none on level 0.
- Array 0x14 (between levels 0 and 1) is 0 on the raised tiles, 0xFFFFFFFF elsewhere.
- Heights: level 1 is RISE above the ground at the raised tiles' corners and one corner round them, and STOREY above it
  further out, where there's nothing on it.

What's raised: the rooms, and any floor that touches them (a porch). Other floors, and walls that are no part of the house,
stay on the ground. lotwalls.built_lot builds with this and check_built checks it."""
import struct

from studio import lots

RISE = 0.75
WALL_TYPE = 23
BRICK = "foundationbrick"
T_BETWEEN = 0x14          # (the array between levels)
UNDER, OPEN = bytes(16), b"\xff" * 16


def raised_tiles(rooms, floors):
    """The tiles a foundation goes under: every tile in a room (rooms[x][y] not 0) and every ground floor tile joined to
    them, side to side, by floors. floors: the ground floor's tiles (x, y)."""
    out = {(x, y) for x, col in enumerate(rooms) for y, r in enumerate(col) if r}
    todo = list(out)
    while todo:
        x, y = todo.pop()
        for p in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if p in floors and p not in out:
                out.add(p)
                todo.append(p)
    return out


def edge_walls(raised):
    """The unit walls ((xa, ya), (xb, yb)) round the raised tiles, each with the raised side on its right, in order."""
    out = []
    for x, y in sorted(raised):
        if (x, y - 1) not in raised:
            out.append(((x + 1, y), (x, y)))
        if (x, y + 1) not in raised:
            out.append(((x, y + 1), (x + 1, y + 1)))
        if (x - 1, y) not in raised:
            out.append(((x, y), (x, y + 1)))
        if (x + 1, y) not in raised:
            out.append(((x + 1, y + 1), (x + 1, y)))
    return out


def sides_raised(a, b, raised):
    """How many of the two tiles beside a unit wall are raised."""
    (x, y), (x2, y2) = min(a, b), max(a, b)
    return ((x, y) in raised) + (((x - 1, y) if x == x2 else (x, y - 1)) in raised)


def lift(a, inst, raised):
    """A tile array just grown by its first level (lotwalls.grow), as a foundation has it: the heights of level 1
    (array 1) and the numbers under it (array 0x14). Other arrays are as grown."""
    w, h = a["w"], a["h"]
    if inst == T_BETWEEN:
        a["cells"][:w * h] = [UNDER if divmod(k, h) in raised else OPEN for k in range(w * h)]
    elif inst == 1:
        n, top = w * h, {}
        z = lambda x, y: struct.unpack("<f", a["cells"][x * h + y])[0]
        for x, y in raised:
            for cx, cy in ((x, y), (x + 1, y), (x, y + 1), (x + 1, y + 1)):
                for i in range(max(0, cx - 1), min(w, cx + 2)):
                    for j in range(max(0, cy - 1), min(h, cy + 2)):
                        top[(i, j)] = max(top.get((i, j), -1e9), z(cx, cy))
        for (i, j), v in top.items():
            a["cells"][n + i * h + j] = struct.pack("<f", v + RISE)


def lifted(raised, walls, floors, roofs):
    """(walls, floors, roofs) of built_lot with their storeys turned into levels over a foundation. LotError, for the
    player, for a house that can't stand on one."""
    if not raised:
        raise lots.LotError("a foundation needs a room to stand under")
    missing = [p for p in raised if p + (0,) not in floors]
    if missing:
        raise lots.LotError("every room on a foundation needs a floor (%d tile%s without one)" % (len(missing), "" if len(missing) == 1 else "s"))
    over = {(x, y) for x, y, lev in floors if lev}
    if over - raised or any(lev and not sides_raised(a, b, raised) for a, b, _, _, lev in walls):
        raise lots.LotError("upstairs has to stand over the house when it's on a foundation")
    up = lambda lev, on: lev + 1 if on or lev else 0
    covers = lambda a, b: any((x, y) in raised for x in range(min(a[0], b[0]), max(a[0], b[0])) for y in range(min(a[1], b[1]), max(a[1], b[1])))
    return ([(a, b, r, l, up(lev, sides_raised(a, b, raised))) for a, b, r, l, lev in walls],
            {(x, y, up(lev, (x, y) in raised)): g for (x, y, lev), g in floors.items()},
            [(a, b, shape, up(lev, covers(a, b))) for a, b, shape, lev in roofs])


def read_raised(between):
    """The raised tiles a lot's array 0x14 (read) says, or a ValueError when it's not one built_lot writes."""
    n, h = between["w"] * between["h"], between["h"]
    if set(between["cells"][:n]) - {UNDER, OPEN} or set(between["cells"][n:]) - {OPEN}:
        raise ValueError("the numbers under a foundation aren't as the game's are")
    return {divmod(k, h) for k in range(n) if between["cells"][k] == UNDER}


def problem(raised, floor, walls, kinds, names, sides_of):
    """Why what's built round these raised tiles isn't a foundation as the game keeps one, or "". floor(x, y, level): whether
    there's one; walls: [(id, a, b, room on the right, on the left, level)]; kinds: id -> wall type; names: pattern id ->
    name; sides_of: id -> (pattern on the right, on the left)."""
    mine = {(a, b): wid for wid, a, b, _, _, _ in walls if kinds[wid] == WALL_TYPE}
    if any(lev for wid, _, _, _, _, lev in walls if kinds[wid] == WALL_TYPE) or sorted(mine) != sorted(edge_walls(raised)):
        return "its edge walls aren't the ones round it"
    if any(names.get(sides_of[wid][0]) != BRICK for wid in mine.values()):
        return "its edge walls aren't brick on the inside"
    if any(BRICK in (names.get(p) for p in sides_of[wid]) for wid, _, _, _, _, _ in walls if kinds[wid] != WALL_TYPE):
        return "a wall of the house wears the foundation's brick"
    if any(floor(x, y, 0) or not floor(x, y, 1) for x, y in raised):
        return "a tile on it has no floor, or one under it"
    for wid, a, b, _, _, lev in walls:
        if kinds[wid] != WALL_TYPE and bool(lev) != bool(sides_raised(a, b, raised)):
            return "a wall isn't on the level it stands on"
    return ""
