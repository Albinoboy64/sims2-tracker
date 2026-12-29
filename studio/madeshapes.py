"""(8.47, OUTSTANDING 18) The shapes of furniture made from its sizes, beside measured.py's end tables: dining tables, a desk, chairs, sofas and a
bookcase. Each is a copy of one of the game's own, so Sims use it as that one; only its shape and finishes are new. So a shape keeps to what
the game's own has where Sims touch it (measured on their models, 22 Dec 2026):

- the tops of tables and desks at the height things are put on them (their slot), over all their tiles;
- seats at 46 cm (47 on the sofas), their backs on the low y side and Sims facing +y, each seat's middle where the game sits a Sim, with
  room for one between the arms;
- a bookcase against the low y side, open to +y, where a Sim stands for it;
- a wardrobe's two doors and a chest of drawers' top drawer (28 Dec 2026) each move with the game's own bone for them, which its animations turn
  90 degrees or slide 56 cm: so the hinges, the drawer's height, and the handles where the game puts a Sim's hand stay the game's, and the size
  changes round them.

Not made: counters (six models that swap for corners and ends). Beds, whose bedding moves as a Sim gets in, are in madebeds.py.

KINDS adds to measured.KINDS; groups() gives the mesh for dbpf_write.mesh, and check() is the checker's own look at one."""
from studio import cc_check

TOP, FRAME, SHADOW = "top", "frame", "groundshadow"
SEAT = 0.46
_table = lambda lo, hi, start: {"width": ("Width", lo, hi, start), "depth": ("Depth", 60, 98, 80), "top": ("Top thickness", 2, 8, 4), "leg": ("Leg width", 3, 12, 7)}
_sofa = lambda lo, hi, start: {"width": ("Width", lo, hi, start), "depth": ("Depth", 70, 90, 80), "top": ("Back height", 75, 110, 90), "leg": ("Arm width", 8, 25, 14)}
_SEATS = {"finishes": ("Cushions", "Frame"), "bases": {"arms": "With arms", "plain": "Without arms"}}
_TOPS = {"finishes": ("Top finish", "Frame finish"), "slot": "slot_table_std_0", "shape": "table",
         "bases": {"four": "Four legs", "pedestal": "Pedestal", "solid": "Solid base"}}
# objds: how many object records the game's has (one a tile and one for the whole); tiles: how many it stands on, along x; seats: where along
# x the game sits each Sim; hang: the node its shape hangs from, when that isn't on the floor; drop: old picture kinds left out
KINDS = {
    "diningsmall": dict(_TOPS, label="Small dining table", source="Table - Dining - Formica", model="tablediningformica1x1", objds=2, tiles=1, sizes=_table(60, 98, 85)),
    "dininglong": dict(_TOPS, label="Long dining table", source="Table - Dining - Quaint", model="tablediningquaint", objds=3, tiles=2, sizes=_table(120, 198, 180)),
    "desk": dict(_TOPS, label="Desk", source="Desk - Value", model="deskvalue", objds=3, tiles=2, slot="slot_desk_std_0", sizes=dict(_table(120, 198, 170), depth=("Depth", 50, 90, 70)),
                 bases={"four": "Four legs", "panel": "Side panels"}),
    "diningchair": dict(_SEATS, label="Dining chair", source="Chair - Dining - Value1", model="chairdiningvalue1", shape="chair", seats=(0.0,), hang="chairdining_rot",
                        bases={"plain": "Without arms", "arms": "With arms"},   # (without first: at its starting width there's no room for arms)
                        sizes={"width": ("Width", 40, 60, 46), "depth": ("Seat depth", 38, 48, 44), "top": ("Back height", 75, 120, 95), "leg": ("Leg width", 3, 7, 4)}),
    "armchair": dict(_SEATS, label="Armchair", source="Chair - Living - Quaint", model="chairlivingquaint", shape="sofa", seats=(0.0,), sizes=_sofa(70, 98, 85)),
    "loveseat": dict(_SEATS, label="Loveseat", source="Sofa - Loveseat - Value", model="loveseatvalue", objds=3, tiles=2, shape="sofa", seats=(0.09, 0.9), sizes=_sofa(155, 198, 175)),
    "sofa": dict(_SEATS, label="Sofa", source="Sofa - Value1", model="sofavalue1", objds=4, tiles=3, shape="sofa", seats=(0.2, 1.0, 1.8), sizes=_sofa(235, 296, 260)),
    "bookcase": {"label": "Bookcase", "source": "Bookcase - Cheap", "model": "bookcasecheap", "shape": "bookcase", "finishes": ("Shelf finish", "Case finish"),
                 "bases": {"back": "With a back", "open": "Open at the back"}, "drop": (0x44475250, 0x53505232, 0x50414C54, 0x424D505F),
                 "sizes": {"width": ("Width", 50, 98, 80), "depth": ("Depth", 25, 45, 32), "top": ("Height", 90, 215, 190), "leg": ("Shelves", 2, 8, 5)}},
    # bones: the bones of the game's mesh its parts move with, the still one first; material: the game's own that its two are copies of
    "wardrobe": {"label": "Wardrobe", "source": "Armoire - Art Nouveau", "model": "armoireartnouveau", "objds": 5, "tiles": 2, "shape": "wardrobe", "finishes": ("Doors", "Case"),
                 "material": "armoireartnouveau_wood", "bones": (2, 3, 4), "bases": {"rail": "Hanging rail inside", "shelves": "Shelves inside"},
                 "sizes": {"width": ("Width", 135, 198, 140), "depth": ("Depth", 75, 90, 84), "top": ("Height", 170, 240, 210), "leg": ("Base height", 4, 20, 8)}},
    "drawers": {"label": "Chest of drawers", "source": "Dresser - Colonial", "model": "dressercolonial", "objds": 5, "tiles": 2, "shape": "drawers", "finishes": ("Drawers", "Case"),
                "material": "dressercolonial_wood_wood", "bones": (2, 3), "bases": {"bars": "Long handles", "knobs": "Knobs"},
                "sizes": {"width": ("Width", 125, 198, 160), "depth": ("Depth", 70, 90, 84), "top": ("Height", 122, 150, 130), "leg": ("Rows of drawers", 3, 6, 4)}},
}
COUNTS = ("Shelves", "Rows of drawers")   # (a size that's a number of things, not centimetres)
MOVING = tuple(k for k, v in KINDS.items() if v.get("bones"))
HINGES = (-0.1474, 1.1476)   # (where along x the game's doors turn)
DOOR_FRONT, DRAWER_FRONT = 0.415, 0.424
DRAWER = (0.95, 1.168)       # (the moving drawer's bottom and top)
HIP = 0.25          # (half the room a Sim needs between the arms)
BACK = -0.24        # (the front of a sofa's back)
CHAIR_BACK = -0.22


def _boxes(boxes):
    from studio import measured
    P, N, U, F = measured._join([measured._box(*b) for b in boxes])
    return {"pos": P, "norm": N, "uv": U, "faces": F}


def _tables(w, d, top, leg, base, height, tiles):
    cx, hw, hd, under, i = (tiles - 1) / 2, w / 2, d / 2, height - top, 0.02
    tops = [(cx - hw, -hd, under, cx + hw, hd, height)]
    if base == "four":
        legs = [(x, y, 0, x + leg, y + leg, under) for x in (cx - hw + i, cx + hw - i - leg) for y in (-hd + i, hd - i - leg)]
    elif base == "panel":   # (open where a Sim sits, on the high y side)
        legs = [(x, -hd + i, 0, x + leg, hd - i, under) for x in (cx - hw + i, cx + hw - i - leg)] + [(cx - hw + i + leg, -hd + i, under * 0.4, cx + hw - i - leg, -hd + i + 0.03, under)]
    elif base == "pedestal":
        ends = [cx] if tiles == 1 else [cx - hw * 0.55, cx + hw * 0.55]
        legs = [b for x in ends for b in ((x - leg / 2, -leg / 2, 0.03, x + leg / 2, leg / 2, under), (x - min(0.3, hw * 0.6), -hd * 0.6, 0, x + min(0.3, hw * 0.6), hd * 0.6, 0.03))]
    else:
        legs = [(cx - hw + i, -hd + i, 0, cx + hw - i, hd - i, under)]
    return tops, legs


def _chair(w, d, back, leg, base):
    from studio.measured import MeasuredError
    hw, y0, y1, arm = w / 2, CHAIR_BACK, CHAIR_BACK + d, 0.03
    if base == "arms" and hw - arm < 0.22:
        raise MeasuredError("a chair with arms must be at least 50 cm wide")
    tops = [(-hw, y0, SEAT - 0.05, hw, y1, SEAT), (-hw, y0 - 0.04, SEAT - 0.05, hw, y0, back)]
    legs = [(x, y, 0, x + leg, y + leg, SEAT - 0.05) for x in (-hw, hw - leg) for y in (y0, y1 - leg)]
    if base == "arms":
        legs += [b for x in (-hw, hw - arm) for b in ((x, y0, 0.64, x + arm, y1 - 0.04, 0.67), (x, y1 - 0.08, SEAT, x + arm, y1 - 0.04, 0.64))]
    return tops, legs


def _sofas(w, d, back, arm, base, seats, tiles):
    from studio.measured import MeasuredError
    cx, hw, y0 = (tiles - 1) / 2, w / 2, -0.42
    y1 = y0 + d
    a = arm if base == "arms" else 0.0
    left, right = cx - hw + a, cx + hw - a
    if left > min(seats) - HIP or right < max(seats) + HIP:
        raise MeasuredError("its arms leave too little room for %s to sit: make it wider or the arms narrower" % ("a Sim" if len(seats) == 1 else "%d Sims" % len(seats)))
    cut = [left] + [(p + q) / 2 for p, q in zip(seats, seats[1:])] + [right]
    gap = 0.008
    tops = [b for p, q in zip(cut, cut[1:]) for b in ((p + gap, BACK, 0.32, q - gap, y1 - 0.01, SEAT), (p + gap, BACK - 0.07, SEAT, q - gap, BACK, back - 0.03))]
    frame = [(left, BACK - 0.07, 0.06, right, y1 - 0.03, 0.32), (left, y0, 0.06, right, BACK - 0.07, back)]
    if a:
        frame += [(cx - hw, y0, 0.06, left, y1, 0.62), (right, y0, 0.06, cx + hw, y1, 0.62)]
    foot = 0.05
    frame += [(x, y, 0, x + foot, y + foot, 0.06) for x in (cx - hw + 0.03, cx + hw - 0.03 - foot) for y in (y0 + 0.03, y1 - 0.06 - foot)]
    return tops, frame


def _bookcase(w, d, high, shelves, base):
    hw, y0, t = w / 2, -0.45, 0.025
    y1, n = y0 + d, int(round(shelves * 100))
    case = [(-hw, y0, 0, -hw + t, y1, high), (hw - t, y0, 0, hw, y1, high), (-hw + t, y0, high - t, hw - t, y1, high), (-hw + t, y0, 0, hw - t, y1, 0.06)]
    if base == "back":
        case.append((-hw + t, y0, 0.06, hw - t, y0 + 0.01, high - t))
    step = (high - t - 0.06) / (n + 1)
    return [(-hw + t, y0 + 0.01, 0.06 + step * k - t / 2, hw - t, y1 - 0.01, 0.06 + step * k + t / 2) for k in range(1, n + 1)], case


def _wardrobe(w, d, high, plinth, base):
    """([still boxes of the doors' finish], [of the case's], [(which finish, bone, box) that moves])."""
    cx, y1, t = 0.5, DOOR_FRONT, 0.025
    back, x0, x1, (a, b) = y1 - 0.025, cx - w / 2, cx + w / 2, HINGES
    y0, foot, head, gap = y1 - d, plinth + t, high - t, 0.003
    wide = a - x0 > 0.06
    tops = [(p + gap, back, foot + gap, q - gap, y1, head - gap) for p, q in ((x0, a), (b, x1))] if wide else []   # (a wide one: a panel beside each door)
    side = back if wide else y1
    case = [(x0, y0, foot, a, side, head), (b, y0, foot, x1, side, head), (x0, y0, plinth, x1, y1, foot), (x0, y0, head, x1, y1, high),
            (x0 + 0.02, y0 + 0.02, 0, x1 - 0.02, y1 - 0.03, plinth), (a, y0, foot, b, y0 + 0.01, head)]
    if base == "rail":
        top = min(head - 0.3, 1.9)
        case += [(a, y0 + 0.01, top + 0.06, b, back - 0.03, top + 0.08), (a, y0 + d * 0.45, top - 0.03, b, y0 + d * 0.45 + 0.03, top)]
    else:
        step = (head - foot) / 5
        case += [(a, y0 + 0.01, foot + step * n - 0.01, b, back - 0.03, foot + step * n + 0.01) for n in range(1, 5)]
    move = []
    for bone, p, q, hx in ((3, a, cx, cx - 0.09), (4, cx, b, cx + 0.09)):
        p, q = p + gap, q - gap
        move += [(TOP, bone, (p, back, foot + gap, q, y1, head - gap)), (FRAME, bone, (hx - 0.01, y1, 1.28, hx + 0.01, y1 + 0.045, 1.5))]
        mid = foot + (head - foot) * 0.45
        move += [(TOP, bone, (p + 0.12, y1, lo, q - 0.12, y1 + 0.008, hi)) for lo, hi in ((foot + 0.1, mid - 0.04), (mid + 0.04, head - 0.1))]
    return tops, case, move


def _drawers(w, d, high, rows, base):
    cx, y1, t, gap = 0.5, DRAWER_FRONT, 0.025, 0.004
    back, x0, x1, y0, n = y1 - 0.024, cx - w / 2, cx + w / 2, y1 - d, int(round(rows * 100))
    p, q, (lo, hi), plinth = x0 + t + gap, x1 - t - gap, DRAWER, 0.06
    case = [(x0, y0, 0, x0 + t, y1, high - t), (x1 - t, y0, 0, x1, y1, high - t), (x0, y0, high - t, x1, y1, high), (x0 + t, y0, 0, x1 - t, back, plinth),
            (x0 + t, y0, plinth, x1 - t, y0 + 0.01, high - t), (x0 + t, y0 + 0.01, lo - 0.02, x1 - t, back, lo - 0.006)]
    pull = (lambda z, y=y1: [(x - 0.09, y, z - 0.01, x + 0.09, y + 0.036, z + 0.01) for x in (0.0, 1.0)]) if base == "bars" \
        else (lambda z, y=y1: [(x - 0.018, y, z - 0.018, x + 0.018, y + 0.036, z + 0.018) for x in (0.0, 1.0)])
    tops, over = [], high - t - hi
    if over > 0.1:   # (a tall one has a still row above the one that opens)
        tops.append((p, back, hi + 0.01, q, y1, high - t - gap))
        case += [(x0 + t, y0 + 0.01, hi + 0.003, x1 - t, back, hi + 0.009)] + pull((hi + high - t) / 2)
        n -= 1
    else:
        case.append((x0 + t, back, hi + 0.004, x1 - t, y1, high - t))
    step = (lo - 0.006 - plinth) / (n - 1)
    for k in range(n - 1):
        a, b = plinth + step * k, plinth + step * (k + 1)
        tops.append((p, back, a + gap, q, y1, b - gap))
        case += pull((a + b) / 2)
    deep = back - min(d - 0.08, 0.6)
    a, b = p + 0.01, q - 0.01
    inside = [(a, deep, lo + 0.01, b, back, lo + 0.02), (a, deep, lo + 0.02, a + 0.012, back, hi - 0.04), (b - 0.012, deep, lo + 0.02, b, back, hi - 0.04), (a + 0.012, deep, lo + 0.02, b - 0.012, deep + 0.012, hi - 0.04)]
    return tops, case, [(TOP, 3, (p, back, lo, q, y1, hi))] + [(FRAME, 3, x) for x in inside + pull((lo + hi) / 2)]


def moving(k, sizes, base):
    """(what doesn't move of the top's, of the frame's, [(which of the two, its bone, box)]) of a kind with moving parts."""
    return (_wardrobe if k["shape"] == "wardrobe" else _drawers)(*sizes, base)


def boxes(k, sizes, base, height):
    """([the top's or cushions' boxes], [the frame's]) of a kind, each (x0, y0, z0, x1, y1, z1) in metres."""
    w, d, top, leg = sizes
    if k.get("bones"):
        tops, frame, move = moving(k, sizes, base)
        return tuple(still + [b for part, _, b in move if part == name] for name, still in ((TOP, tops), (FRAME, frame)))
    if k["shape"] == "table":
        tops, frame = _tables(w, d, top, leg, base, height, k.get("tiles", 1))
    elif k["shape"] == "chair":
        tops, frame = _chair(w, d, top, leg, base)
    elif k["shape"] == "sofa":
        tops, frame = _sofas(w, d, top, leg, base, k["seats"], k.get("tiles", 1))
    else:
        tops, frame = _bookcase(w, d, top, leg, base)
    return tops, frame


def shut(k, tops, frame):
    """boxes()'s, for the page's drawing: one that opens without what's inside it, which can't be seen while it's shut."""
    if not k.get("bones"):
        return tops, frame
    front, back, x0, x1 = max(b[4] for b in tops) - 0.02, min(b[1] for b in frame), min(b[0] for b in tops + frame), max(b[3] for b in tops + frame)
    seen = lambda b: b[4] > front or b[1] <= back or b[2] < 0.05 or b[0] <= x0 or b[3] >= x1
    return [b for b in tops if seen(b)], [b for b in frame if seen(b)]


def groups(k, sizes, base, height, hang):
    """The mesh's groups for a kind (KINDS' row), its sizes in metres (measured.sizes_of), the height of its slot and of what its shape hangs from."""
    tops, frame = boxes(k, sizes, base, height)
    everything = tops + frame
    out = []
    for name, solids in ((TOP, tops), (FRAME, frame)):
        out.append(dict(_boxes([(x0, y0, z0 - hang, x1, y1, z1 - hang) for x0, y0, z0, x1, y1, z1 in solids]), name=name))
        if k.get("bones"):   # (each box moves with one bone; boxes() has the still ones first, then the moving ones in moving()'s order)
            bones = [b for part, b, _ in moving(k, sizes, base)[2] if part == name]
            each = [k["bones"][0]] * (len(solids) - len(bones)) + bones
            corners = len(out[-1]["pos"]) // len(solids)
            out[-1].update(bones=list(k["bones"]), assign=[(k["bones"].index(b), 0xFF, 0xFF, 0xFF) for b in each for _ in range(corners)], weights=[(1.0, 0.0, 0.0)] * len(out[-1]["pos"]))
    m = 0.08
    x0, y0, x1, y1 = min(b[0] for b in everything) - m, min(b[1] for b in everything) - m, max(b[3] for b in everything) + m, max(b[4] for b in everything) + m
    z = 0.002 - hang
    out.append({"name": SHADOW, "pos": [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], "norm": [(0, 0, 1)] * 4, "uv": [(0, 1), (1, 1), (1, 0), (0, 0)],
                "faces": [0, 1, 2, 0, 2, 3], "opacity": 3})
    return out


# ---------------------------------------------------------------- the checker's side
LIMITS = {   # (how many tiles along x; the highest it may be; where a Sim sits, as the game's own do; the level things stand on)
    "diningsmall": (1, None, (), 0.8), "dininglong": (2, None, (), 0.8), "desk": (2, None, (), 0.8), "diningchair": (1, 1.25, (0.0,), None), "armchair": (1, 1.15, (0.0,), None),
    "loveseat": (2, 1.15, (0.09, 0.9), None), "sofa": (3, 1.15, (0.2, 1.0, 1.8), None), "bookcase": (1, 2.2, (), None),
    "wardrobe": (2, 2.4, (), None), "drawers": (2, 1.5, (), None)}
# what each bone may move: the room its parts keep to while shut (low corner, high corner), and where the game puts a Sim's hand on it
MOVES = {"wardrobe": {3: ((-0.148, 0.36, 0.05), (0.5, 0.47, 2.4), (0.410, 0.462, 1.393)), 4: ((0.5, 0.36, 0.05), (1.148, 0.47, 2.4), (0.590, 0.462, 1.393))},
         "drawers": {3: ((-0.5, -0.25, 0.93), (1.5, 0.47, 1.19), (1.001, 0.460, 1.060))}}
FRONT = {"wardrobe": 0.42, "drawers": 0.47}   # (how far out anything still may come)


def check(kind, corners, hang):
    """Why this mesh can't be a made piece of that kind, or "". corners: {group: [three corners a triangle]}; hang: the height it hangs at. Read by the
    numbers above, not by groups(): inside its tiles, no higher than it may be, its top where things are put down, and each seat a flat
    place for a Sim, with nothing in the way over it."""
    tiles, high, seats, level = LIMITS[kind]
    high = level if high is None else high
    for name, tris in corners.items():
        more = 0.1 if name == SHADOW else 0
        for tri in tris:
            for x, y, z in tri:
                if not (-0.5 - more - 1e-4 <= x <= tiles - 0.5 + more + 1e-4 and abs(y) <= 0.5 + more + 1e-4 and -1e-4 <= z + hang <= high + 1e-4):
                    return "its shape goes outside its tiles or above its top"

    def over(px, py):   # (the heights of every level, upward face over a point)
        out = []
        for tri in corners[TOP] + corners[FRAME]:
            (ax, ay, az), (bx, by, bz), (cx, cy, cz) = tri
            if max(az, bz, cz) - min(az, bz, cz) > 1e-4:
                continue
            s = [(bx - ax) * (py - ay) - (by - ay) * (px - ax), (cx - bx) * (py - by) - (cy - by) * (px - bx), (ax - cx) * (py - cy) - (ay - cy) * (px - cx)]
            if min(s) >= -1e-9:
                out.append(az + hang)
        return max(out, default=0.0)
    for k in range(tiles) if level else ():
        if abs(over(k, 0.0) - level) > 1e-3:
            return "its top isn't at the height things are put on it"
    for s in seats:
        if any(abs(over(s + dx, dy) - 0.46) > 0.02 for dx in (-0.18, 0.0, 0.18) for dy in (-0.15, 0.0, 0.1)):
            return "it hasn't a clear seat where the game sits a Sim"
    return ""


def check_moving(kind, by_bone):
    """Why the moving parts of this mesh aren't a made piece's of that kind, or "". by_bone: {bone: [three corners a triangle]}, in the piece's space.
    Read by the numbers above: each part shut within its own room, something to hold where a Sim's hand goes, and nothing still in its way."""
    still, moves = KINDS[kind]["bones"][0], MOVES[kind]
    if set(by_bone) != {still, *moves}:
        return "its moving parts aren't the game's"
    if any(y > FRONT[kind] + 1e-4 for tri in by_bone[still] for _, y, _ in tri):
        return "part of it is in the way of what opens"
    for bone, (lo, hi, hand) in moves.items():
        if not all(a - 1e-4 <= c <= b + 1e-4 for tri in by_bone[bone] for p in tri for a, c, b in zip(lo, p, hi)):
            return "a part that moves goes outside its place"
        if not any(all(min(c) - 0.03 <= h <= max(c) + 0.03 for c, h in zip(zip(*tri), hand)) for tri in by_bone[bone]):
            return "it has nothing to hold where a Sim's hand goes"
    return ""


def triangles(mesh):
    """{group: [((x, y, z) * 3)]} of a face3d.Mesh."""
    out, at = {}, 0
    for g, n in zip(mesh.groups, mesh.group_sizes):
        out.setdefault(g, []).extend(tuple(tuple(mesh.v[j]) for j in tri) for tri in mesh.t[at:at + n])
        at += n
    return out


def dropped(k):
    """The old picture kinds (Sims 1's sprites, which The Sims 2 never draws) a copy leaves out."""
    return set(k.get("drop", ())) - set(cc_check.BEHAVIOUR)
