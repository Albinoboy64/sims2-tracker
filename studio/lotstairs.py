"""(8.46) The staircases the Lot maker can copy whole from the game's own bin lots (lotthings): straight (8.44), spiral and sweeping.

Each kind's tiles are given with the stairs facing the game's direction 2 and their lead on (0, 0), and turned with it. What they
are, from the shipped lots that have them (a spiral in Apartment Life's lots 1, 2 and 7, a sweeping one in Mansion & Garden's 1 and
3), the railings the game's builders put round them, and the height of the steps in each model (22 Dec 2026):

- **straight**: nine parts in a line. The three tiles over the steps are open and the next is where Sims arrive;
- **spiral**: eight parts, four on each storey, in a 2 x 2 square. Sims step on from the lead's own tile, go round, and arrive on the
  tile straight above it, the only one of the four floored upstairs;
- **sweeping**: twenty-six parts: two tiles wide, four at the foot, climbing five to a landing of four. The six over the steps are
  open, as the game's own Build mode cut them when one was put down in the 22 Dec 2026 sitting. (Both shipped lots with one have a
  floor there; a copy with it showed the steps coming up through the floor, though Sims still climbed them.)"""
import re

SPIRAL = [(0, 0), (1, 0), (1, 1), (0, 1)]
KINDS = {
    "straight": {"model": re.compile(r"^staircasestraight"), "low": [(0, k) for k in range(-1, 4)], "hole": [(0, 1), (0, 2), (0, 3)],
                 "floor": [(0, 4)], "foot": [(0, -1)], "top": [(0, 4)]},
    "spiral": {"model": re.compile(r"^stairradial"), "low": SPIRAL, "hole": SPIRAL[1:], "floor": SPIRAL[:1], "foot": SPIRAL[:1], "top": SPIRAL[:1]},
    "sweeping": {"model": re.compile(r"^sweepingstaircase"),
                 "low": [(x, y) for y in (-1, 0, 1) for x in (-1, 0, 1, 2)] + [(x, y) for y in (2, 3) for x in (0, 1)],
                 "hole": [(x, y) for y in (1, 2, 3) for x in (0, 1)], "floor": [(x, 4) for x in (-1, 0, 1, 2)],
                 "foot": [(0, -1), (1, -1)], "top": [(x, 4) for x in (-1, 0, 1, 2)]},
    # (8.47: built step by step, many objects rather than one: found, copied and checked by lotflights, so no model matches here)
    "built": {"model": re.compile(r"(?!)"), "low": [(0, k) for k in range(-1, 4)], "hole": [(0, k) for k in range(4)],
              "floor": [(0, 4)], "foot": [(0, -1)], "top": [(0, 4)]},
}
WORDS = {"straight": "Straight stairs", "spiral": "Spiral stairs", "sweeping": "Sweeping stairs", "built": "Stairs built step by step"}
MOST_PARTS = 26


def kind_of(model):
    """"straight", "spiral" or "sweeping" by an object's model, or None if it isn't one of these stairs."""
    return next((k for k, v in KINDS.items() if v["model"].search(model)), None)


def _turned(p, direction):
    dx, dy = p
    for _ in range(((direction - 2) // 2) % 4):
        dx, dy = dy, -dx
    return dx, dy


def parts_of(kind, direction):
    """Every part's place from the lead, sorted: [(dx, dy, storeys up)]."""
    k = KINDS[kind]
    return sorted([_turned(p, direction) + (0,) for p in k["low"]] + [_turned(p, direction) + (1,) for p in k["hole"] + k["floor"]])


def spots(kind, x, y, direction):
    """The tiles stairs take with their lead on (x, y): "low" on their own storey, "hole" (no floor there), "floor" (floored) and "top"
    (where Sims arrive) on the storey above, and "foot" (where they step on)."""
    at = lambda p: (x + _turned(p, direction)[0], y + _turned(p, direction)[1])
    return {k: [at(p) for p in KINDS[kind][k]] for k in ("low", "hole", "floor", "foot", "top")}


def _beside(p):
    x, y = p
    return [(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)]


def why_not(kind, x, y, direction, level, has, walls, street):
    """Why these stairs can't stand there, in words, or "". has(level, x, y): whether that tile is floored; walls: {(level, corner,
    corner)}; street: the lot's first tiles, which nothing stands on. Their tiles must be clear of the street, floored where the game
    needs it and open where it doesn't, with no wall across them on either storey and a way on and off."""
    at = spots(kind, x, y, direction)
    up = at["hole"] + at["floor"]
    if any(a < street for a, _ in at["low"] + up):
        return "part of them is on the street"
    if level and not all(has(level, *p) for p in at["low"]):
        return "part of them is off the house's floor"
    if any(has(level + 1, *p) for p in at["hole"]):
        return "there's a floor over their steps"
    if not all(has(level + 1, *p) for p in at["floor"]):
        return "there's no floor upstairs at the top of them"

    def shut(lv, a, b):
        (x1, y1), (x2, y2) = min(a, b), max(a, b)
        return (lv, (x2, y2), (x2 + (x2 == x1), y2 + (y2 == y1))) in walls
    for lv, own in ((level, at["low"]), (level + 1, up)):
        if any(shut(lv, a, b) for a in own for b in _beside(a) if b in own):
            return "a wall crosses them"
    for lv, ends, own, where in ((level, at["foot"], at["low"], "bottom"), (level + 1, at["top"], up, "top")):
        if not any(b not in own and not shut(lv, a, b) and (lv == 0 or has(lv, *b)) for a in ends for b in _beside(a)):
            return "there's no way off them at the %s" % where
    return ""


# ---------------------------------------------------------------- the checker's side
# (as they stand in the shipped lots facing direction 0, part by part: (dx, dy, storeys up, floored there: only told upstairs);
# a sweeping one's opening as Build mode cuts it)
SEEN = {
    "stairradial": [(-1, 0, 0, None), (-1, 1, 0, None), (0, 0, 0, None), (0, 1, 0, None),
                    (-1, 0, 1, False), (-1, 1, 1, False), (0, 0, 1, True), (0, 1, 1, False)],
    "sweepingstaircase": [(a, b, 0, None) for a in (-3, -2) for b in (0, 1)] + [(a, b, 0, None) for a in (-1, 0, 1) for b in (-1, 0, 1, 2)]
    + [(-4, b, 1, True) for b in (-1, 0, 1, 2)] + [(a, b, 1, False) for a in (-3, -2, -1) for b in (0, 1)],
}


def right(model, parts, direction, home, floored, edges, street, size):
    """(the checker's own reading: nothing here uses KINDS or the functions above) Whether a copied staircase of that model is whole
    and stands as the game's own do. parts: [(level, x, y)], its lead first; home: the level its foot stands on; floored(level, x, y);
    edges: the lot's walls; size: the lot's tiles each way."""
    rows = next((v for k, v in SEEN.items() if model.startswith(k)), None)
    if rows is None or direction not in (0, 2, 4, 6) or not parts or parts[0][0] != home:
        return False
    turn = {0: lambda a, b: (a, b), 2: lambda a, b: (b, -a), 4: lambda a, b: (-a, -b), 6: lambda a, b: (-b, a)}[direction]
    _, lx, ly = parts[0]
    want = {(home + up, lx + turn(a, b)[0], ly + turn(a, b)[1]): on for a, b, up, on in rows}
    if sorted(want) != sorted(parts) or len(parts) != len(rows):
        return False
    for (lv, x, y), on in want.items():
        if not (street <= x < size[0] and 0 <= y < size[1]):
            return False
        if on is not None and floored(lv, x, y) != on or on is None and home and not floored(lv, x, y):
            return False
        if (lv, x + 1, y) in want and (lv, (x + 1, y), (x + 1, y + 1)) in edges or \
                (lv, x, y + 1) in want and (lv, (x, y + 1), (x + 1, y + 1)) in edges:
            return False
    return True
