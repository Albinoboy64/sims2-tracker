"""(8.45, OUTSTANDING 9) Porch steps from the ground up to a house's foundation, copied from the game's own bin lots (research
r35; measured again here on the base game's 35 one-tile flights, 22 Dec 2026).

The game's steps are flights one tile wide, seven objects each, the same seven every time (PIECES): the top step, two steps, the
bottom step, a landing above, the opening over the steps, and a landing below. Each is an object on its own (its own lead),
the steps chained by data fields 80 (the next down) and 81 (the next up), and the seven listed together as a group in ObjM 2.
A flight's rails are in its models' names, so WIDE steps are the game's left-railed flight beside its right-railed one.

Going down along s from the edge the flight hangs on, piece k stands k quarter tiles out and 0.1875 lower. The step tile has no
floor on either level and no object of its own; the foundation's side stays behind it and there's no wall over that edge. Like
lotthings, nothing is made up: each record is the game's, with only its ids, place, turn, room, definition and chain changed, and
strip() reads what a made lot has on its own terms, worked out again from where each flight stands."""
import struct

from studio import lotfoundation, lots, lotwalls
from studio import lotthings as lt

T_GROUPS = (lt.T_OBJM, 2)
GUID_TOP, GUID_STEP, GUID_END, GUID_LANDING, GUID_OPENING = 0x0C400DDF, 0x0C400DE0, 0xCC7CB8C5, 0xAC400DE1, 0x0C400DDD
# (guid, quarter tiles out from the edge, or the tile whose middle it's on, how high above the ground, level, quarter-turns
# from the flight's own)
PIECES = ((GUID_TOP, 0.25, 0.5625, 1, 0), (GUID_STEP, 0.5, 0.375, 0, 0), (GUID_STEP, 0.75, 0.1875, 0, 0), (GUID_END, 1.0, 0.0, 0, 0),
          (GUID_LANDING, -0.5, 0.75, 1, 0), (GUID_OPENING, 0.75, 0.75, 1, 0), (GUID_LANDING, 1.5, 0.0, 0, 4))
FLATS = 4                 # (PIECES from here on are flat: the landings and the opening)
DOWN = {2: (0, 1), 6: (0, -1), 0: (-1, 0), 4: (1, 0)}
RAILS = {"left": "staircasemodulardeckleftrailing", "right": "staircasemodulardeckrightrailing"}
MOST = 20                 # (sets of steps a lot takes)
HEIGHT_AT, GROUP_AT = 94, 98   # (in a state record: a step's own height on the lot, 0 for the landings and the opening, and its flight's number in ObjM 2)
ENDS, LATER = (0, 3), 4   # (the top and end steps run a script of their own: they wake 4 ticks after the rest)
WAKE_KIND, WAKE_MOST = 3, 20000
Bad = lt.Bad


def _wakes_ok(times):
    """Whether a flight's entries in ObjM's table are the game's: when each piece's script next runs, one time for all but the
    top and end, which are 4 ticks later (22 Dec 2026: every one of the shipped lots' flights; "never", as other copied things
    have, makes the game start their scripts again on load)."""
    at = times[1] & 0xFFFF
    return at < WAKE_MOST and all(v == (WAKE_KIND << 16 | at + (LATER if k in ENDS else 0)) for k, v in enumerate(times))


def lane_spots(x, y, direction):
    """A flight's tiles from its step tile (x, y), going down along DOWN[direction]: (the raised tile at its top, the step
    tile, the ground tile at its foot)."""
    dx, dy = DOWN[direction]
    return (x - dx, y - dy), (x, y), (x + dx, y + dy)


def beside(x, y, direction):
    """The step tile of the second flight of a set whose left-railed one is on (x, y): on its right, going down."""
    dx, dy = DOWN[direction]
    return x - dy, y + dx


def set_tiles(x, y, direction):
    """[(top, step, foot)] of a set of steps' two flights."""
    return [lane_spots(x, y, direction), lane_spots(*beside(x, y, direction), direction)]


def _place(x, y, direction, piece, ground):
    """(x, y, z) of a piece of the flight whose step tile is (x, y)."""
    (dx, dy), out = DOWN[direction], PIECES[piece][1]
    ex, ey = x + 0.5 - dx * 0.5, y + 0.5 - dy * 0.5       # (the middle of the edge it hangs on)
    return ex + dx * out, ey + dy * out, ground + PIECES[piece][2]


def _tile(p):
    return int(p[0] // 1), int(p[1] // 1)


def read_groups(raw):
    """{"head", "groups": [(number, [ids])]} of ObjM 2."""
    if len(raw) < 72 or raw[64:68] != struct.pack("<I", 2):
        raise Bad("its object groups aren't ones the tracker knows")
    n, o, out = struct.unpack_from("<I", raw, 68)[0], 72, []
    try:
        for _ in range(n):
            i, k = struct.unpack_from("<II", raw, o)
            out.append((i, list(struct.unpack_from("<%dH" % k, raw, o + 8))))
            o += 8 + 2 * k
    except struct.error:
        raise Bad("its object groups are cut short") from None
    if o != len(raw):
        raise Bad("its object groups aren't ones the tracker knows")
    return {"head": raw[:68], "groups": out}


def groups_bytes(g):
    return g["head"] + struct.pack("<I", len(g["groups"])) + b"".join(struct.pack("<II%dH" % len(ids), i, len(ids), *ids) for i, ids in g["groups"])


def _places(d, at):
    """Every offset where an object record keeps the place `at` (x, y, z and turn, its 28 bytes), or Bad when it keeps none or
    another place on the same lot too."""
    out, o = [], d.find(at)
    while o >= 0:
        out.append(o)
        o = d.find(at, o + 28)
    rest = d
    for o in out:
        rest = rest[:o] + bytes(28) + rest[o + 28:]
    if not out or lt._place_runs(rest):
        raise Bad("its object record doesn't keep one place")
    return out


def _first_place(d, x, y):
    """The 28 bytes of the place an object record keeps, found by where its state says it stands."""
    want = struct.pack("<2f", x, y)
    o = d.find(want)
    if o < 0 or o + 28 > len(d) or abs(sum(v * v for v in struct.unpack_from("<4f", d, o + 12)) - 1) > 1e-3:
        raise Bad("its object record doesn't keep one place")
    return d[o:o + 28]


def _chain_ok(d, st, k, ids):
    want = {0: (ids[1], -1), 1: (ids[2], ids[0]), 2: (ids[3], ids[1]), 3: (-1, ids[2])}.get(k, (0, 0))
    return (lt.field(d, st, lt.F_NEXT), lt.field(d, st, lt.F_BACK)) == want


def find(parts, tiles):
    """{"left" and "right": a whole flight of the game's deck steps with that rail} a shipped bin lot has, each {"ids", "version",
    "direction"}: seven live objects in ObjM 2, each PIECES's own kind in its own place, naming only itself and its flight.
    tiles: lotthings' multi-tile table (r101: which of an id's two records is live)."""
    by = lt._lot_records(parts)
    try:
        om, groups = lt.read_objm(by[(lt.T_OBJM, 1)]), read_groups(by[T_GROUPS])["groups"]
        ot = lt.read_objt(next(d for (t, _), d in by.items() if t == lt.T_OBJT))
    except (KeyError, StopIteration, Bad):
        return {}
    live, defs, out = dict(om["pairs"]), {i: g for g, i, _ in ot["entries"]}, {}
    for _, ids in groups:
        if len(ids) != len(PIECES) or any(defs.get(live.get(i)) != p[0] for i, p in zip(ids, PIECES)):
            continue
        try:
            got = [lt._state_of(by, i, tiles.get(defs[live[i]])) for i in ids]
            sts = [lt.read_states(d, om["version"]) for _, d in got]
            if any(len(s) != 1 for s in sts):
                continue
            direction = lt.field(got[0][1], sts[0][0], lt.F_DIRECTION)
            top = struct.unpack_from("<ff", got[0][1], 80)
            dx, dy = DOWN[direction]
            x, y = _tile((top[1] + dx * 0.25, top[0] + dy * 0.25))
            for k, (i, (t, d), (st,)) in enumerate(zip(ids, got, sts)):
                f = lambda n, d=d, st=st: lt.field(d, st, n)
                px, py, _ = _place(x, y, direction, k, 0)
                if struct.unpack_from("<ffi", d, 80) != (py, px, PIECES[k][3] + 1) or f(lt.F_ID) != i or f(lt.F_LEAD) != i \
                        or f(lt.F_CONTAINER) or f(lt.F_TARGET) or f(lt.F_DIRECTION) != (direction + PIECES[k][4]) % 8 \
                        or (t == lt.T_XMTO) != (k == 0) or not _chain_ok(d, st, k, ids) or lt._ends(d, st) \
                        or any(v not in (0, i) for fr in st["frames"] for v in (fr["lead"],) + lt._frame_ids(d, fr)) \
                        or any(lt._h(d, fr["defi_at"]) != live[i] for fr in st["frames"]):
                    raise Bad("it isn't a whole flight")
                o = by[(lt.T_OBJECT, i)]
                _places(o, _first_place(o, px, py))
            if not _wakes_ok([om["table"][i - 1] for i in ids]):
                raise Bad("it isn't a whole flight")
            models = [lt._model(by[(lt.T_OBJECT, i)]) for i in ids]
        except (Bad, KeyError, TypeError, struct.error):
            continue
        for rail, m in RAILS.items():
            if models == [m + "top", m, m, m + "end", "", "", ""]:
                out.setdefault(rail, {"ids": list(ids), "version": om["version"], "direction": direction})
    return out


def why_not(top, step, foot, raised, floors, walls, taken):
    """Why a flight can't stand on these tiles, in words, or "". floors: array 0; walls: lotthings._wall_edges; taken: (level,
    x, y) of tiles with something on them."""
    has = lambda lv, p: floors["cells"][lt._cell(floors, lv, *p)] != bytes(8)
    if top not in raised:
        return "they need the edge of the raised house or its porch behind them"
    if step in raised or foot in raised:
        return "there's no room for them to come down"
    if foot[0] < lots.STREET or not (0 <= foot[0] < floors["w"] and 0 <= foot[1] < floors["h"]):
        return "they come down on the street or off the lot"
    if has(0, step) or has(1, step):
        return "there's a floor where they stand"

    def shut(lv, a, b):
        (x, y), (x2, y2) = min(a, b), max(a, b)
        return (lv, (x2, y2), (x2 + (x2 == x), y2 + (y2 == y))) in walls
    if shut(1, top, step) or shut(0, step, foot):
        return "a wall stands across them"
    if taken & {(1,) + top, (0,) + step, (1,) + step, (0,) + foot}:
        return "something else is there"
    return ""


def place_steps(parts, sets, raised, value=None):
    """The lot's parts (after lotthings.place_things) with sets of steps copied in: [{"left", "right": (a shipped lot's parts,
    find's row for it), "x", "y": the left flight's step tile, "direction": the way down}]. value: what each step
    is worth, or None for what the shipped lot's was. Bad, in words, when one can't."""
    if not sets:
        return list(parts)
    if len(sets) > MOST:
        raise Bad("a lot can have at most %d sets of steps" % MOST)
    out, at = list(parts), {(p[0], p[2]): n for n, p in enumerate(parts)}
    try:
        om, groups = lt.read_objm(out[at[(lt.T_OBJM, 1)]][4]), read_groups(out[at[T_GROUPS]][4])
        ot_n = next(n for n, p in enumerate(out) if p[0] == lt.T_OBJT)
        floors, heights, rooms, cells = (lotwalls.read_array(out[at[(lt.T_ARRAY, i)]][4]) for i in (0, 1, 9, 0xC))
    except (KeyError, StopIteration, lotwalls.Bad):
        raise Bad("the game's lot template isn't one the tracker knows") from None
    ot, walls = lt.read_objt(out[ot_n][4]), lt._wall_edges(out)
    by_guid = {g: i for g, i, _ in ot["entries"]}
    # (past every number the lot's groups name too: most templates keep four dead flights' groups, 137 to 162, and a new
    # object with one of those numbers would be taken for part of one)
    next_id = max([p[0] for p in om["pairs"]] + [p[2] & 0xFFFF for p in out if p[0] in lt.STATES + (lt.T_OBJECT,)]
                  + [i for _, g in groups["groups"] for i in g] + [0]) + 1
    next_def = max([i for _, i, _ in ot["entries"]] + [-1]) + 1
    W, H = cells["w"], cells["h"]
    taken = {(k // (W * H), k % (W * H) // H, k % H) for k, c in enumerate(cells["cells"]) if struct.unpack_from("<I", c)[0]}
    for n, s in enumerate(sets):
        direction = s["direction"]
        if direction not in DOWN:
            raise Bad("steps %d face a way the game doesn't" % (n + 1))
        for rail, (x, y) in (("left", (s["x"], s["y"])), ("right", beside(s["x"], s["y"], direction))):
            top, step, foot = lane_spots(x, y, direction)
            why = why_not(top, step, foot, raised, floors, walls, taken)
            if why:
                raise Bad("the porch steps can't go there: %s" % why)
            ground = struct.unpack("<f", heights["cells"][lt._cell(heights, 0, *step)])[0]
            src, row = s[rail]
            by = lt._lot_records(src)
            theirs = lt.read_objm(by[(lt.T_OBJM, 1)])
            live, defs = dict(theirs["pairs"]), {}
            entries = {i: (g, raw) for g, i, raw in lt.read_objt(next(d for (t, _), d in by.items() if t == lt.T_OBJT))["entries"]}
            ids = {old: next_id + k for k, old in enumerate(row["ids"])}
            next_id += len(ids)
            if next_id > 32767:
                raise Bad("the lot has too many things")
            for old in row["ids"]:
                g, raw = entries[live[old]]
                if g not in by_guid:
                    e = bytearray(raw)
                    struct.pack_into("<H", e, 24, next_def)
                    ot["entries"].append((g, next_def, bytes(e)))
                    by_guid[g] = next_def
                    next_def += 1
                defs[live[old]] = by_guid[g]
            new = [ids[old] for old in row["ids"]]
            for k, old in enumerate(row["ids"]):
                _, _, _, level, turned = PIECES[k]
                p, facing = _place(x, y, direction, k, ground), (direction + turned) % 8
                t = lt.T_XMTO if k == 0 else lt.T_XOBJ
                tx, ty = _tile(p)
                c = lt._cell(cells, level, tx, ty)
                room = struct.unpack_from("<H", rooms["cells"][lt._cell(rooms, level, tx, ty)])[0]
                d = bytearray(lt.copy_state(by[(t, old)], row["version"], om["version"], ids, defs, (p[0], p[1], level), facing, room, ids[old], k == 0))
                st = lt.read_state(bytes(d), om["version"])
                chain = {0: (new[1], -1), 1: (new[2], new[0]), 2: (new[3], new[1]), 3: (-1, new[2])}.get(k, (0, 0))
                struct.pack_into("<hh", d, st["data"] + 2 * lt.F_NEXT, *chain)
                if value is not None:
                    struct.pack_into("<h", d, st["data"] + 2 * lt.F_VALUE, value if k < FLATS else 0)
                struct.pack_into("<fi", d, HEIGHT_AT, p[2] if k < FLATS else 0.0, len(groups["groups"]))
                o = by[(lt.T_OBJECT, old)]
                sy, sx = struct.unpack_from("<ff", by[(t, old)], 80)
                was = _first_place(o, sx, sy)
                now, b = struct.pack("<7f", *p, *lt.turn_quat(facing)), bytearray(o)
                for q in _places(o, was):
                    b[q:q + 28] = now
                out += [(t, 0xFFFFFFFF, ids[old], 0, bytes(d)), (lt.T_OBJECT, 0xFFFFFFFF, ids[old], 0, bytes(b))]
                om["table"] += [0] * (ids[old] - len(om["table"]))
                om["table"][ids[old] - 1] = theirs["table"][old - 1]
                on = struct.unpack_from("<I", cells["cells"][c])[0]
                cells["cells"][c] = struct.pack("<I", on + 1) + cells["cells"][c][4:] + struct.pack("<I", ids[old])
            om["pairs"].extend((i, defs[live[old]]) for old, i in sorted(ids.items(), key=lambda v: -v[1]))
            groups["groups"].append((len(groups["groups"]), new))
            taken |= {(1,) + top, (0,) + step, (1,) + step, (0,) + foot}
    for key, raw in (((lt.T_OBJM, 1), lt.objm_bytes(om)), (T_GROUPS, groups_bytes(groups)), ((lt.T_ARRAY, 0xC), lotwalls.array_bytes(cells))):
        out[at[key]] = out[at[key]][:4] + (raw,)
    out[ot_n] = out[ot_n][:4] + (lt.objt_bytes(ot),)
    return out


def strip(got, src):
    """(got without its porch steps, their record keys) for the lot checker, or Bad. Read on its own terms: every group ObjM 2 has
    after the template's is one flight in PIECES's order, each piece where the flight's top step puts it, in its tile's list, naming itself, its own
    definition and its flight's chain; the flight hangs on a raised edge with nothing in its way."""
    G = 0xFFFFFFFF
    k_g, k_om, k_c = (lt.T_OBJM, G, 2, 0), (lt.T_OBJM, G, 1, 0), (lt.T_ARRAY, G, 0xC, 0)
    k_ot = next((k for k in src if k[0] == lt.T_OBJT), None)
    if k_g not in src or got.get(k_g) == src[k_g]:
        return dict(got), []
    bad = lambda why: Bad("the porch steps aren't as the Lot maker copies them: " + why)
    if any(k not in got for k in (k_g, k_om, k_c, k_ot)):
        raise bad("a list they need is missing")
    groups, base = read_groups(got[k_g]), read_groups(src[k_g])
    n0 = len(base["groups"])
    new = groups["groups"][n0:]
    if groups["groups"][:n0] != base["groups"] or groups["head"] != base["head"] or [i for i, _ in new] != list(range(n0, n0 + len(new))) \
            or not new or len(new) % 2 or len(new) > 2 * MOST:
        raise bad("their groups aren't numbered one by one")
    om, theirs, ot = lt.read_objm(got[k_om]), lt.read_objm(src[k_om]), lt.read_objt(got[k_ot])
    ids = [i for _, g in new for i in g]
    if any(len(g) != len(PIECES) for _, g in new) or len(set(ids)) != len(ids) or sorted(ids) != list(range(min(ids), min(ids) + len(ids))):
        raise bad("a flight isn't seven pieces of its own")
    n = len(om["pairs"]) - len(ids)
    if [p[0] for p in om["pairs"][n:]] != [i for _, g in new for i in sorted(g, reverse=True)] or any(p[0] >= min(ids) for p in om["pairs"][:n]) \
            or min(ids) <= max([i for _, g in base["groups"] for i in g], default=0) \
            or len(om["table"]) != max(max(ids), len(theirs["table"])) or not all(_wakes_ok([om["table"][i - 1] for i in g]) for _, g in new):
        raise bad("they aren't last in the object list")
    guid, live = {i: g for g, i, _ in ot["entries"]}, dict(om["pairs"])
    floors, heights, rooms, cells = (lotwalls.read_array(got[(lt.T_ARRAY, G, i, 0)]) for i in (0, 1, 9, 0xC))
    try:
        raised = lotfoundation.read_raised(lotwalls.read_array(got[(lt.T_ARRAY, G, lotfoundation.T_BETWEEN, 0)]))
    except ValueError as e:
        raise bad(str(e)) from None
    walls = lt._wall_edges([k + (v,) for k, v in got.items()])
    want, keys, flights, taken = {}, [], [], set()
    for number, g in new:
        top_state = got.get((lt.T_XMTO, G, g[0], 0))
        if top_state is None:
            raise bad("a top step has no record")
        direction = lt.field(top_state, lt.read_state(top_state, om["version"]), lt.F_DIRECTION)
        ty, tx = struct.unpack_from("<ff", top_state, 80)
        if direction not in DOWN:
            raise bad("a flight faces a way the game doesn't")
        (dx, dy) = DOWN[direction]
        x, y = _tile((tx + dx * 0.25, ty + dy * 0.25))
        spots = lane_spots(x, y, direction)
        if not all(0 <= p[0] < cells["w"] and 0 <= p[1] < cells["h"] for p in spots):
            raise bad("a flight is off the lot")
        why = why_not(*spots, raised, floors, walls, taken)
        if why:
            raise bad(why)
        taken |= {(1,) + spots[0], (0,) + spots[1], (1,) + spots[1], (0,) + spots[2]}
        ground = struct.unpack("<f", heights["cells"][lt._cell(heights, 0, x, y)])[0]
        models = []
        for k, i in enumerate(g):
            what, _, _, level, turned = PIECES[k]
            t, p, facing = lt.T_XMTO if k == 0 else lt.T_XOBJ, _place(x, y, direction, k, ground), (direction + turned) % 8
            d, o = got.get((t, G, i, 0)), got.get((lt.T_OBJECT, G, i, 0))
            if d is None or o is None or (lt.T_XOBJ if k == 0 else lt.T_XMTO, G, i, 0) in got or guid.get(live[i]) != what:
                raise bad("a piece isn't the one its place calls for")
            tile = _tile(p)
            room = struct.unpack_from("<H", rooms["cells"][lt._cell(rooms, level, *tile)])[0]
            f = lambda n, d=d, st=lt.read_state(d, om["version"]): lt.field(d, st, n)
            if struct.unpack_from("<ffi", d, 80) != (p[1], p[0], level + 1) or (f(lt.F_ID), f(lt.F_LEAD), f(lt.F_DIRECTION), f(lt.F_ROOM)) != (i, i, facing, room) \
                    or f(lt.F_CONTAINER) or f(lt.F_TARGET) or k == 0 and lt._h(d, len(d) - 2) != i \
                    or struct.unpack_from("<fi", d, HEIGHT_AT) != struct.unpack("<fi", struct.pack("<fi", p[2] if k < FLATS else 0.0, number)):
                raise bad("a piece doesn't stand where its flight does")
            if not any(_chain_ok(d, st, k, g) and not lt._ends(d, st)
                       and all(v in (0, i) for fr in st["frames"] for v in (fr["lead"],) + lt._frame_ids(d, fr))
                       and all(lt._h(d, fr["defi_at"]) == live[i] for fr in st["frames"]) for st in lt.read_states(d, om["version"])):
                raise bad("a piece names something outside its flight")
            _places(o, struct.pack("<7f", *p, *lt.turn_quat(facing)))
            models.append(lt._model(o))
            want.setdefault(lt._cell(cells, level, *tile), []).append(i)
            keys += [(t, G, i, 0), (lt.T_OBJECT, G, i, 0)]
        rail = next((r for r, m in RAILS.items() if models == [m + "top", m, m, m + "end", "", "", ""]), None)
        flights.append((rail, x, y, direction))
    for a, b in zip(flights[::2], flights[1::2]):
        if a[0] != "left" or b[0] != "right" or a[3] != b[3] or beside(*a[1:]) != b[1:3]:
            raise bad("a set isn't a left flight beside a right one")
    if any(k[0] in lt.STATES + (lt.T_OBJECT,) and k[2] >= min(ids) and k not in keys for k in got):
        raise bad("there's a record that isn't one of theirs")
    out = {k: v for k, v in got.items() if k not in set(keys)}
    for c, on in want.items():
        raw = cells["cells"][c]
        k = struct.unpack_from("<I", raw)[0]
        have = list(struct.unpack_from("<%dI" % k, raw, 4))
        if have[len(have) - len(on):] != on:
            raise bad("a piece isn't in its tile's object list")
        cells["cells"][c] = struct.pack("<I", k - len(on)) + raw[4:4 + 4 * (k - len(on))]
    om["pairs"] = om["pairs"][:n]
    for i in ids:
        om["table"][i - 1] = theirs["table"][i - 1] if i <= len(theirs["table"]) else 0
    om["table"] = om["table"][:max([len(theirs["table"])] + [p[0] for p in om["pairs"]])]
    used = {d for _, d in om["pairs"]} | {i for _, i, _ in lt.read_objt(src[k_ot])["entries"]}
    while ot["entries"] and ot["entries"][-1][1] not in used:   # (the definitions only they use, added last)
        if ot["entries"].pop()[0] not in {p[0] for p in PIECES}:
            raise bad("they bring a definition that isn't theirs")
    out[k_g], out[k_om], out[k_ot], out[k_c] = src[k_g], lt.objm_bytes(om), lt.objt_bytes(ot), lotwalls.array_bytes(cells)
    return out, keys
