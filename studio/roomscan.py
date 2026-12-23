"""Sims 2 Tracker Studio: a phone's room scan for the Lot maker (Phase 6 stage 7, "From references").

read() takes the JSON an iPhone or iPad with LiDAR exports from Apple's RoomPlan (a CapturedRoom, or a
CapturedStructure's "rooms" from iOS 17, encoded with Swift's JSONEncoder: arrays "walls", "doors", "windows",
"openings" and "objects", each surface or object with "dimensions" [x, y, z] in metres and "transform", a 4 by 4
matrix, column by column, either as 4 arrays of 4 or as 16 numbers; y is up). Walls run along their own x axis,
dimensions[0] long; doors, windows and openings sit in them the same way; objects carry a "category" such as
{"refrigerator": {}}. Every field is checked and anything else refused with a plain message. Checked against 13
real scans (16 Dec 2026; three kept in tests/data/roomplan): version 2 scans from iOS 17 carry more fields
("coreModel", "floors", "sections", "referenceOriginTransform", "confidence", "completedEdges"), which are left
alone, and Apple's rooms of one house share one frame, so a {"rooms": [...]} of them is one plan.

plan() lays it on the Lot maker's grid as building.py lays an outline: turned so most walls run along the grid
(building.lined_up), each wall's ends rounded to whole metres and straightened along the grid, in whole tiles from 0;
doors and windows as the tile edges of their walls nearest their middles; openings leave out the edges they span
(those under OPENING_LEAST wide aren't openings: a real scan had one of 3 cm, which took a wall tile); objects at
their middles' tiles, with a plain word for each. The storeys above the lowest are laid the same way, over it (8.47), up to MOST_UP of them.
Standard library only."""
import json
import math

from studio import building

MAX_BYTES = 10_000_000
MOST = 500                   # surfaces and objects of each kind
SPREAD = 100.0               # metres from the scan's start
MOST_UP = 3                  # storeys above the lowest: as many as the Lot maker builds
OPENING_LEAST = 0.5          # metres: narrower "openings" are left as wall
CATEGORIES = {               # (RoomPlan's object categories, as words for the player and for finding the game's things)
    "bathtub": "bath", "bed": "bed", "chair": "chair", "dishwasher": "dishwasher", "fireplace": "fireplace",
    "oven": "oven", "refrigerator": "fridge", "sink": "sink", "sofa": "sofa", "stairs": "stairs", "storage": "storage",
    "stove": "stove", "table": "table", "television": "television", "toilet": "toilet", "washerDryer": "washer"}


class Bad(ValueError):
    """A scan the Lot maker can't read, with a plain message."""


def _num(v):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or abs(v) > 1e15 or not math.isfinite(v):   # (isfinite can't take a number hundreds of digits long)
        raise Bad("the scan's numbers aren't ones the Lot maker can read")
    return float(v)


def _matrix(t):
    """The 4 x 4 transform's columns, from 4 arrays of 4 or 16 numbers (column by column)."""
    if isinstance(t, list) and len(t) == 4 and all(isinstance(c, list) and len(c) == 4 for c in t):
        cols = [[_num(v) for v in c] for c in t]
    elif isinstance(t, list) and len(t) == 16:
        flat = [_num(v) for v in t]
        cols = [flat[i:i + 4] for i in range(0, 16, 4)]
    else:
        raise Bad("a part of the scan has no position the Lot maker can read")
    return cols


def _part(d, what):
    if not isinstance(d, dict):
        raise Bad(f"one of the scan's {what} isn't one the Lot maker can read")
    dims = d.get("dimensions")
    if not isinstance(dims, list) or len(dims) != 3:
        raise Bad(f"one of the scan's {what} has no size")
    dims = [_num(v) for v in dims]
    cols = _matrix(d.get("transform"))
    at = cols[3][:3]
    if any(abs(v) > SPREAD for v in at) or any(not 0 <= v <= SPREAD for v in dims):
        raise Bad(f"one of the scan's {what} is further away or bigger than a room")
    along = (cols[0][0], cols[0][2])   # (its own x axis on the floor: x and z)
    n = math.hypot(*along)
    along = (along[0] / n, along[1] / n) if n > 1e-6 else (1.0, 0.0)
    story = d.get("story", 0)
    return {"at": (at[0], at[2]), "y": at[1], "along": along, "size": dims, "story": story if type(story) is int else 0,
            "category": d.get("category")}


def read(data):
    """{"walls", "doors", "windows", "openings", "objects"}: each a list of parts {"at" (x, z), "y", "along" (unit
    x, z), "size" [x, y, z], "story", "category"}, from a scan's JSON (bytes or text). Raises Bad."""
    if isinstance(data, str):
        data = data.encode("utf-8")
    if not isinstance(data, (bytes, bytearray)) or len(data) > MAX_BYTES:
        raise Bad("the scan is too big")
    try:
        top = json.loads(bytes(data).decode("utf-8-sig"))
    except (ValueError, UnicodeDecodeError, RecursionError):   # (absurdly nested: readiness review)
        raise Bad("this isn't a room scan saved as JSON") from None
    if not isinstance(top, dict):
        raise Bad("this isn't a room scan the Lot maker can read")
    rooms = [top] if "walls" in top else top.get("rooms") if isinstance(top.get("rooms"), list) else None
    if not rooms or not all(isinstance(r, dict) for r in rooms):
        raise Bad("this isn't a room scan the Lot maker can read: it has no walls")
    out = {k: [] for k in ("walls", "doors", "windows", "openings", "objects")}
    for r in rooms:
        for k in out:
            parts = r.get(k, [])
            if not isinstance(parts, list):
                raise Bad("this isn't a room scan the Lot maker can read")
            out[k] += [_part(p, k) for p in parts]
            if len(out[k]) > MOST:
                raise Bad(f"the scan has more {k} than the Lot maker takes ({MOST})")
    if not out["walls"]:
        raise Bad("the scan has no walls")
    return out


def _word(category):
    key = next(iter(category), None) if isinstance(category, dict) else category if isinstance(category, str) else None
    return CATEGORIES.get(key, "")


def plan(scan, scale=1.0):
    """The lowest storey on whole tiles: {"walls": [[x, y, "h" | "v"]] unit tile edges from 0 (the Lot maker's
    keys: h from corner (x, y) to (x + 1, y), v from (x, y) to (x, y + 1)), "doors" and "windows": [[x, y, o, tiles]]
    the edge nearest each middle and how many tiles wide (at least 1), "objects": [[x, y, word]], "across": [w, d],
    "lined_up": degrees, "storeys": how many the scan has}. scale: tiles a metre (building.SCALES; r26: the game's
    rooms are about 1.5 times real ones). With more storeys (8.47), "up": [{"walls", "doors", "windows", "objects"}] for each above, lowest first,
    on the same grid, so the walls above stand where they do in the scan."""
    if scale not in building.SCALES:
        raise Bad("the Lot maker doesn't have that room size")
    stories = sorted({p["story"] for p in scan["walls"]})
    def ends_of(p):
        (x, z), (ax, az), half = p["at"], p["along"], p["size"][0] / 2
        return (x - ax * half, z - az * half), (x + ax * half, z + az * half)
    ends = [ends_of(p) for p in scan["walls"] if p["story"] == stories[0]]
    flat = lambda q: (q[0], -q[1])   # (_turned puts y down for a map's north up; a scan's z is already down the plan)
    a = building.lined_up([flat(e[k]) for e in ends for k in (0, 1)])
    turn = lambda q: building._turned([(q[0] * scale, q[1] * scale)], a, 0)[0]
    raw = [_storey({k: [p for p in scan[k] if p["story"] == st] for k in ("walls", "doors", "windows", "openings", "objects")},
                   ends_of, lambda q: turn(flat(q)), scale) for st in stories[:1 + MOST_UP]]
    if not raw[0]:
        raise Bad("the scan's walls are all shorter than half a metre")
    raw = [x for x in raw if x]
    xs = [v for x in raw for u in x["units"] for v in (u[0], u[0] + (u[2] == "h"))]
    ys = [v for x in raw for u in x["units"] for v in (u[1], u[1] + (u[2] == "v"))]
    x0, y0, w, d = min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)
    shift = lambda e: [e[0] - x0, e[1] - y0, *e[2:]]

    def once(parts):   # (rooms of one house list the door between them in each: one door an edge, the widest)
        got = {}
        for e in map(shift, parts):
            k = tuple(e[:3])
            if k not in got or e[3] > got[k][3]:
                got[k] = e
        return list(got.values())
    # (things kept inside: a sofa against a wall can round to the tile past it)
    laid = [{"walls": sorted(shift(u) for u in x["units"]), "doors": once(x["doors"]), "windows": once(x["windows"]),
             "objects": [[min(max(math.floor(a_) - x0, 0), max(w - 1, 0)), min(max(math.floor(b_) - y0, 0), max(d - 1, 0)), word] for a_, b_, word in x["objects"]]} for x in raw]
    return {**laid[0], "across": [w, d], "lined_up": round(a, 1), "storeys": len(stories), **({"up": laid[1:]} if laid[1:] else {})}


def _storey(on, ends_of, turn, scale):
    """One storey's parts on the turned grid: {"units" (wall tile edges), "doors", "windows" ([x, y, o, tiles]), "objects" ([x, y, word], not
    yet whole tiles)}, or None where its walls are all too short."""
    segs = []
    for p, q in map(ends_of, on["walls"]):
        (x0, y0), (x1, y1) = turn(p), turn(q)
        if abs(x1 - x0) >= abs(y1 - y0):
            y = round((y0 + y1) / 2)
            segs.append(("h", round(min(x0, x1)), round(max(x0, x1)), y))
        else:
            x = round((x0 + x1) / 2)
            segs.append(("v", round(min(y0, y1)), round(max(y0, y1)), x))
    units = set()
    for o, s0, s1, c in segs:
        for k in range(s0, s1):
            units.add((k, c, "h") if o == "h" else (c, k, "v"))
    if len(units) * (len(on["openings"]) + len(on["doors"]) + len(on["windows"])) > 3_000_000:   # (audit of 8.47: 20 s of work)
        raise Bad("the scan has more walls and doors than a house has")
    if not units:
        return None

    def edge(p):   # (an opening's middle and width: its wall's tile edges, the one nearest its middle and how many)
        x, y = turn(p["at"])
        best = min(units, key=lambda u: math.hypot(u[0] + (u[2] == "h") * 0.5 - x, u[1] + (u[2] == "v") * 0.5 - y))
        return [best[0], best[1], best[2], max(1, round(p["size"][0] * scale))]
    for p in on["openings"]:
        if p["size"][0] < OPENING_LEAST:
            continue
        bx, by, o, n = edge(p)
        x, y = turn(p["at"])
        start = round((x if o == "h" else y) - n / 2)   # (the n edges along its wall centred on its middle)
        units -= {(k, by, "h") if o == "h" else (bx, k, "v") for k in range(start, start + n)}
    return {"units": units, "doors": [edge(p) for p in on["doors"]], "windows": [edge(p) for p in on["windows"]],
            "objects": [[*turn(p["at"]), _word(p["category"])] for p in on["objects"]]}


def proposal(scan, sizes, kind="home", ground=None, chosen=False, scale=1.0):
    """plan(), and the smallest lot that takes it on flat ground (as building.proposal places an outline): the same
    fields with "template" and "at", and every tile edge moved to the lot's plan."""
    got = plan(scan, scale)
    w, d = got["across"]
    tiles = {(x, y) for x in range(max(1, w)) for y in range(max(1, d))}
    fits = sorted([s for s in sizes if s.get("kind") == kind and building.room_on(s)[0] >= w and building.room_on(s)[1] >= d],
                  key=lambda s: (s["width"] * s["depth"], s["depth"]))
    if not fits:
        raise Bad(f"it's {w} by {d} tiles, more than {'this lot' if chosen else 'your game' + chr(39) + 's biggest lot'} takes with its edges kept clear")
    for size in fits:
        at = building._spot(tiles, w, d, size["depth"], size["width"], ground(size) if ground else set())
        if at:
            break
    else:
        size = fits[0]
        at = building._spot(tiles, w, d, size["depth"], size["width"], set())
    move = lambda e: [e[0] + at[0], e[1] + at[1], *e[2:]]
    for storey in (got, *got.get("up", ())):
        storey.update({k: [move(e) for e in storey[k]] for k in ("walls", "doors", "windows", "objects")})
    got.update({"template": [size["width"], size["depth"]], "at": list(at)})
    return got
