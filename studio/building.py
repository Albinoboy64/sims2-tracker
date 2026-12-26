"""Sims 2 Tracker Studio: a real building as a lot (Phase 6 stage 7, "From a real building").

proposal() takes one building from studio/osm_outline.py (its outline and courtyards in metres, x east and y north,
its levels and roof shape) and proposes it on the game's grid for the Lot maker, which the player then changes:

- turned so most of its walls run along the grid (the length-weighted mean of the edges' directions, folded into a
  quarter turn), then by the quarter turns the player picks, so a chosen side faces the street;
- laid on 1 m tiles: the offset (in quarter metres) whose tiles best match the outline, each tile taken when most
  of it is inside, courtyards left open;
- the smallest of the player's game's lot sizes that takes it with the Lot maker's clear margin (2 tiles from the
  sides and back, 11 from the street edge, the street being the front 10) on flat ground, set back from the street
  by up to 2 tiles and centred along it, or as near there as the template's flat ground allows (walls and floors
  go only on flat ground for now);
- one storey, or two when OpenStreetMap gives 2 or more levels (or a height of 5 m or more), the builder's most;
- roofs over rectangles of its tiles, the biggest first, in the game's shape nearest the building's roof:shape.

On the plan x runs along the street and y away from it toward the back, as the Lot maker draws it: y grows downward
and the street is at the bottom, so with no turn north is up. Standard library only; nothing here touches the game
or the network."""
import math

TILE = 1.0              # a tile, in the units the outline has once scaled (proposal's scale: tiles a metre)
SCALES = (1.0, 1.2, 1.5, 2.0)   # tiles a metre the Lot maker offers: life size, and r26's snug, like the game, roomy
EDGE, FRONT = 2, 11     # tiles clear of the sides and back, and of the street edge (lotwalls.EDGE and FRONT; the
                        # street is the front 10)
SET_BACK = 2            # tiles of front garden, where the lot has room
MOST_POINTS = 2000      # (osm_outline.MAX_RING_POINTS)
MOST_HOLES = 50
SPREAD = 3000.0         # metres from the centre (osm_outline.MAX_SPREAD_M)
SMALLEST = 4.0          # square metres
ROOFS_MOST = 8          # rectangles proposed (the builder takes up to 64)
SUB = 4                 # samples a tile side when matching the outline
ROOF_SHAPES = {"gabled": "gable", "gable": "gable", "skillion": "gable", "saltbox": "gable", "gambrel": "gable",
               "hipped": "hipped", "half-hipped": "hipped", "half_hipped": "hipped", "pyramidal": "hipped",
               "mansard": "hipped", "side_hipped": "hipped", "hip": "hipped", "flat": ""}
HOUSES = {"house", "detached", "semidetached_house", "semi", "terrace", "residential", "bungalow", "cabin", "farm",
          "garage", "hut", "shed", "static_caravan", "villa", "cottage", "barn", "farm_auxiliary", "chapel", "church"}


class Bad(ValueError):
    """A building or request that can't be proposed, with a plain message."""


def _ring(pts, what):
    if not isinstance(pts, (list, tuple)) or not 3 <= len(pts) <= MOST_POINTS + 1:
        raise Bad(f"the {what} isn't one the Lot maker can use")
    out = []
    for p in pts:
        if (not isinstance(p, (list, tuple)) or len(p) != 2
                or not all(isinstance(v, (int, float)) and not isinstance(v, bool) and abs(v) <= SPREAD and math.isfinite(v) for v in p)):
            raise Bad(f"the {what} isn't one the Lot maker can use")
        q = (float(p[0]), float(p[1]))
        if not out or q != out[-1]:
            out.append(q)
    if len(out) > 1 and out[0] == out[-1]:
        out.pop()
    if len(out) < 3:
        raise Bad(f"the {what} isn't one the Lot maker can use")
    return out


def _area(ring):
    return sum(ring[i - 1][0] * ring[i][1] - ring[i][0] * ring[i - 1][1] for i in range(len(ring))) / 2


def lined_up(outline):
    """The turn in degrees (-45 to 45) that lines most of the outline's walls up with the grid: each edge's direction
    folded into a quarter turn, weighted by its length (the mean of 4 x the angle)."""
    c = s = 0.0
    for i in range(len(outline)):
        (x0, y0), (x1, y1) = outline[i - 1], outline[i]
        n = math.hypot(x1 - x0, y1 - y0)
        a = 4 * math.atan2(y1 - y0, x1 - x0)
        c += n * math.cos(a)
        s += n * math.sin(a)
    if abs(c) + abs(s) < 1e-9:
        return 0.0
    return math.degrees(math.atan2(s, c)) / 4


def _turned(ring, degrees, quarter):
    """Turned by -degrees (to line up), then by `quarter` quarter turns clockwise as seen on the plan, and put in the
    plan's axes (x the same, y down: north up)."""
    a = math.radians(-degrees)
    ca, sa = math.cos(a), math.sin(a)
    out = []
    for x, y in ring:
        u, v = x * ca - y * sa, x * sa + y * ca
        u, v = u, -v                              # (the plan's y runs down)
        for _ in range(quarter % 4):
            u, v = -v, u                          # (a quarter turn clockwise on the plan)
        out.append((u, v))
    return out


def _filled(rings, x0, y0, nx, ny, step):
    """[[inside]] at the sample points (x0 + (i + 0.5) * step, y0 + (j + 0.5) * step): even-odd over every ring, so
    courtyards are outside. Scanline, row by row."""
    edges = []
    for r in rings:
        for i in range(len(r)):
            (ax, ay), (bx, by) = r[i - 1], r[i]
            if ay != by:
                edges.append((ax, ay, bx, by))
    rows = []
    for j in range(ny):
        y = y0 + (j + 0.5) * step
        xs = sorted(ax + (y - ay) * (bx - ax) / (by - ay) for ax, ay, bx, by in edges if (ay <= y) != (by <= y))
        row = [False] * nx
        for k in range(0, len(xs) - 1, 2):
            i0 = max(0, math.ceil((xs[k] - x0) / step - 0.5))
            i1 = min(nx - 1, math.floor((xs[k + 1] - x0) / step - 0.5))
            for i in range(i0, i1 + 1):
                row[i] = True
        rows.append(row)
    return rows


def tiles_of(rings):
    """(tiles {(x, y)} from 0, width, depth, share matched): the outline on whole tiles. Every offset in quarter
    tiles is tried; a tile is taken when most of its samples are inside; the offset with fewest samples wrong wins
    (the first, the least moved, on a tie). `share` is the samples that agree with the outline, 0 to 1."""
    xs = [p[0] for p in rings[0]]
    ys = [p[1] for p in rings[0]]
    step = TILE / SUB
    gx0, gy0 = math.floor(min(xs)) - 1, math.floor(min(ys)) - 1
    nx = (math.ceil(max(xs)) + 2 - gx0) * SUB
    ny = (math.ceil(max(ys)) + 2 - gy0) * SUB
    s = _filled(rings, gx0, gy0, nx, ny, step)
    total = sum(map(sum, s))
    best = None
    for oy in range(SUB):
        for ox in range(SUB):
            got, inside = set(), 0
            for ty in range((ny - oy) // SUB):
                rows = s[oy + ty * SUB:oy + ty * SUB + SUB]
                for tx in range((nx - ox) // SUB):
                    n = sum(sum(r[ox + tx * SUB:ox + tx * SUB + SUB]) for r in rows)
                    if 2 * n > SUB * SUB:
                        got.add((tx, ty))
                        inside += n
            wrong = (total - inside) + (len(got) * SUB * SUB - inside)   # (left out, and taken but outside)
            if best is None or wrong < best[0]:
                best = (wrong, got)
    wrong, got = best
    if not got:
        return set(), 0, 0, 0.0
    mx, my = min(x for x, _ in got), min(y for _, y in got)
    got = {(x - mx, y - my) for x, y in got}
    w = max(x for x, _ in got) + 1
    d = max(y for _, y in got) + 1
    return got, w, d, max(0.0, 1 - wrong / max(1, total))


def rectangles(tiles, most=ROOFS_MOST, smallest=2):
    """Rectangles (x0, y0, x1, y1), inclusive, that cover the tiles: the biggest first, each only over tiles not yet
    covered, until none of at least `smallest` by `smallest` is left or there are `most`."""
    left = set(tiles)
    out = []
    while left and len(out) < most:
        w = max(x for x, _ in left) + 1
        d = max(y for _, y in left) + 1
        height = [0] * w
        best = None
        for y in range(d):
            for x in range(w):
                height[x] = height[x] + 1 if (x, y) in left else 0
            stack = []   # (the largest rectangle under the histogram)
            for x in range(w + 1):
                hgt = height[x] if x < w else 0
                start = x
                while stack and stack[-1][1] >= hgt:
                    sx, sh = stack.pop()
                    if sh >= smallest and x - sx >= smallest:
                        a = sh * (x - sx)
                        if best is None or a > best[0]:
                            best = (a, (sx, y - sh + 1, x - 1, y))
                    start = sx
                stack.append((start, hgt))
        if best is None:
            break
        x0, y0, x1, y1 = best[1]
        out.append(best[1])
        left -= {(x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)}
    return out


def roof_shape(building):
    """The game's roof shape nearest the building's roof:shape ("gable", "hipped"), "" for a flat roof. With none
    given, houses and their like get a gable, other buildings none."""
    r = (building.get("roof") or "").strip().lower()
    if r in ROOF_SHAPES:
        return ROOF_SHAPES[r]
    if r:
        return "gable"
    return "gable" if str(building.get("kind") or "").strip().lower() in HOUSES else ""


def storeys(building):
    levels, height = building.get("levels"), building.get("height")
    if isinstance(levels, int) and not isinstance(levels, bool) and levels >= 1:
        return min(2, levels)
    if isinstance(height, (int, float)) and not isinstance(height, bool) and height >= 5:
        return 2
    return 1


def room_on(size):
    """(across, back) in tiles: the clear part of a lot size ({"width", "depth"}, the template's), as the plan has it."""
    return size["depth"] - 2 * EDGE, size["width"] - EDGE - FRONT


def proposal(building, sizes, kind="home", turn=None, ground=None, scale=1.0):
    """As _proposal, with turn None for the best: no turn or a quarter turn, whichever takes the smaller lot (no turn
    on a tie). A building that fits neither way gives no turn's message."""
    if turn is not None:
        return _proposal(building, sizes, kind, turn, ground=ground, scale=scale)
    first = _proposal(building, sizes, kind, 0, quiet=True, ground=ground, scale=scale)
    other = _proposal(building, sizes, kind, 1, quiet=True, ground=ground, scale=scale)
    if first is None and other is None:
        return _proposal(building, sizes, kind, 0, ground=ground, scale=scale)
    if first is None or (other is not None and other["template"][0] * other["template"][1] < first["template"][0] * first["template"][1]):
        return other
    return first


def _spot(tiles, w, d, pw, pd, sloping):
    """(x0, y0) for the building on a pw x pd plan: centred along the street and set back by up to SET_BACK, or the
    nearest place to that in the clear area where none of its tiles is on sloping ground; None when there's none."""
    best = (EDGE + (pw - 2 * EDGE - w) // 2, pd - FRONT - d - min(SET_BACK, pd - EDGE - FRONT - d))
    if not sloping:
        return best
    places = [(x, y) for x in range(EDGE, pw - EDGE - w + 1) for y in range(EDGE, pd - FRONT - d + 1)]
    for x0, y0 in sorted(places, key=lambda p: (abs(p[0] - best[0]) + abs(p[1] - best[1]), p != best)):
        if not any((x0 + x, y0 + y) in sloping for x, y in tiles):
            return x0, y0
    return None


def _proposal(building, sizes, kind, turn, quiet=False, ground=None, scale=1.0):
    """The building on the Lot maker's grid: {"template": [width, depth] (one of `sizes`, the game's lot templates as
    the Lot maker lists them: {"kind", "width", "depth"}; on the plan it's depth across by width back), "at": [x, y]
    its top left tile on the plan, "tiles": [[x, y]] on the plan, "storeys": 1 or 2, "roof": "gable", "hipped" or "",
    "roofs": [[x0, y0, x1, y1]] on the plan, inclusive, "across": [w, d] in tiles, "lined_up": degrees turned to the
    grid, "turn": quarter turns (0-3), "match": the share of the outline the tiles match (0-1), "levels": what
    OpenStreetMap gives, or None}. Raises Bad with a plain message."""
    if not isinstance(building, dict):
        raise Bad("that building isn't one the Lot maker can use")
    outline = _ring(building.get("outline"), "building's outline")
    holes = building.get("holes") or []
    if not isinstance(holes, list) or len(holes) > MOST_HOLES:
        raise Bad("the building's courtyards aren't ones the Lot maker can use")
    holes = [_ring(h, "building's courtyard") for h in holes]
    if abs(_area(outline)) < SMALLEST:
        raise Bad("that building is too small to build")
    if not isinstance(turn, int) or isinstance(turn, bool) or not 0 <= turn <= 3:
        raise Bad("the Lot maker can't turn it that way")
    a = lined_up(outline)
    if scale not in SCALES:
        raise Bad("the Lot maker doesn't have that room size")
    rings = [[(x * scale, y * scale) for x, y in _turned(r, a, turn)] for r in [outline] + holes]   # (r26: in tiles)
    # (a shopping centre: working out its tiles would take many seconds, only for it not to fit)
    w, d = (round(max(p[k] for p in rings[0]) - min(p[k] for p in rings[0])) for k in (0, 1))
    if any(n > 3 * max([room_on(s)[k] for s in sizes if s.get("kind") == kind] + [20]) for k, n in enumerate((w, d))):
        tiles, match = None, 0.0
    else:
        tiles, w, d, match = tiles_of(rings)
        if len(tiles) < 4:
            raise Bad("that building is too small to build")
    fits = tiles and [s for s in sizes if s.get("kind") == kind and room_on(s)[0] >= w and room_on(s)[1] >= d]
    if not fits:
        if quiet:
            return None
        big = [s for s in sizes if s.get("kind") == kind]
        most = (max(room_on(s)[0] for s in big), max(room_on(s)[1] for s in big)) if big else (0, 0)
        raise Bad(f"on the grid it's {w} by {d} tiles, and the biggest {kind if kind == 'home' else 'community'} lot in your game "
                  f"takes {max(0, most[0])} by {max(0, most[1])}. Try a smaller room size, another turn, or build part of it")
    fits.sort(key=lambda s: (s["width"] * s["depth"], s["depth"]))
    sloping = 0
    for size in fits:   # (the smallest lot with room on flat ground; ground(size) gives its sloping tiles on the plan)
        pw, pd = size["depth"], size["width"]   # (the plan: the template turned, as the Lot maker draws it)
        at = _spot(tiles, w, d, pw, pd, ground(size) if ground else set())
        if at:
            break
    else:
        size = fits[0]
        pw, pd = size["depth"], size["width"]
        at = _spot(tiles, w, d, pw, pd, set())
        bad = ground(size) if ground else set()
        sloping = sum((at[0] + x, at[1] + y) in bad for x, y in tiles)
    x0, y0 = at
    shape = roof_shape(building)
    roofs = [[x0 + r[0], y0 + r[1], x0 + r[2], y0 + r[3]] for r in rectangles(tiles)] if shape else []
    return {"template": [size["width"], size["depth"]], "at": [x0, y0],
            "tiles": sorted([x0 + x, y0 + y] for x, y in tiles), "storeys": storeys(building), "roof": shape,
            "roofs": roofs, "across": [w, d], "lined_up": round(a, 1), "turn": turn, "match": round(match, 3),
            "levels": building.get("levels") if isinstance(building.get("levels"), int) else None, "sloping": sloping}


def place_of(text):
    """(lat, lon) from what the player typed or pasted: "52.2022, 0.1334", or a map link that has them (such as
    openstreetmap.org's #map=19/52.2022/0.1334). None when there's no such pair."""
    import re
    if not isinstance(text, str) or len(text) > 2000:
        return None
    nums = [float(n) for n in re.findall(r"(?<![\d.])-?\d{1,3}\.\d+", text)]
    for i in range(len(nums) - 1):
        lat, lon = nums[i], nums[i + 1]
        if -90 <= lat <= 90 and -180 <= lon <= 180:
            return lat, lon
    return None
