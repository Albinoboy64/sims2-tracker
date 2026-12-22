"""(8.47, OUTSTANDING 8) Stairs built step by step from one storey to the next, copied from the game's own bin lots.

The game's full flights are the porch steps' (lotsteps) grown to a storey: one tile wide, twenty-two objects, measured on the 22 whole
flights in the shipped lots (22 Dec 2026; every one that hasn't lost a piece is the same). The top step, fourteen steps and the end, a
quarter tile apart and 0.1875 m each; then the landing on the storey above, an opening over each of the four tiles of steps, and the
landing at the foot, turned round. The steps are chained by data fields 80 (the next down) and 81 (the next up) and the twenty-two
listed together in ObjM 2. The storey above is open over the steps and floored at the top.

Only flights with a rail each side are offered (STYLES): one on its own is whole. Like lotsteps, nothing is made up; strip() reads what a
made lot has on its own terms. Tiles are lotstairs' "built" kind: a flight's own direction is the way down, lotstairs' the way up."""
import struct

from studio import lots, lotstairs, lotwalls
from studio import lotsteps as ls
from studio import lotthings as lt

STEPS, RISE, HIGH = 16, 0.1875, 3.0
MOST = 20   # (flights a lot takes)
# {the model of its steps: (its name, its top step, steps and end, its landings and its openings)}
STYLES = {
    "staircasemodularloftglassrailing": ("loft glass", 0x2D2121D6, 0xCD2121D8, 0xAD2121D7, 0xAC400DE1, 0x0C400DDD),
    "staircasemodularbalustraderailing": ("balustrade", 0xCCDB97AA, 0x8CDB97AC, 0xACDB97AB, 0xAC400DE1, 0x0C400DDD),
    "staircasemodularglassblackrailing": ("black glass", 0xB2F08881, 0x72F0887C, 0xF2F0887D, 0x72F0887F, 0xB2F0887E),
}
COUNT = STEPS + 2 + STEPS // 4
Bad = lt.Bad


def _pieces(style):
    """[(guid, tiles out from the edge it hangs on, height above the foot, storeys up, quarter-turns, model)]."""
    _, top, step, end, landing, opening = STYLES[style]
    out = [(top if k == 0 else end if k == STEPS - 1 else step, (k + 1) / 4, HIGH - RISE * (k + 1), 1 if k == 0 else 0, 0,
            style + ("top" if k == 0 else "end" if k == STEPS - 1 else "")) for k in range(STEPS)]
    out.append((landing, -0.5, HIGH, 1, 0, ""))
    out += [(opening, 0.75 + j, HIGH, 1, 0, "") for j in range(STEPS // 4)]
    return out + [(landing, STEPS / 4 + 0.5, 0.0, 0, 4, "")]


def _chain(k, ids):
    return (ids[k + 1] if k < STEPS - 1 else -1, ids[k - 1] if k else -1) if k < STEPS else (0, 0)


def _wakes_ok(times):
    """As lotsteps._wakes_ok: one time for every piece, the top and the end 4 ticks later."""
    at = times[1] & 0xFFFF
    return at < ls.WAKE_MOST and all(v == (ls.WAKE_KIND << 16 | at + (ls.LATER if k in (0, STEPS - 1) else 0)) for k, v in enumerate(times))


def _edge(x, y, down):
    """The middle of the edge a flight hangs on, from its top step's place."""
    dx, dy = ls.DOWN[down]
    return x - dx * 0.25, y - dy * 0.25


def _place(edge, down, piece, foot):
    dx, dy = ls.DOWN[down]
    return edge[0] + dx * piece[1], edge[1] + dy * piece[1], foot + piece[2]


def find(parts, tiles):
    """{first id: {"style", "ids", "version", "down"}} of the whole flights in a shipped bin lot, each piece its style's own in its own place,
    naming only itself and its flight (as lotsteps.find)."""
    by = lt._lot_records(parts)
    try:
        om, groups = lt.read_objm(by[(lt.T_OBJM, 1)]), ls.read_groups(by[ls.T_GROUPS])["groups"]
        ot = lt.read_objt(next(d for (t, _), d in by.items() if t == lt.T_OBJT))
    except (KeyError, StopIteration, Bad):
        return {}
    live, defs, out = dict(om["pairs"]), {i: g for g, i, _ in ot["entries"]}, {}
    for _, ids in groups:
        if len(ids) != COUNT or len(set(ids)) != COUNT or any(i not in live for i in ids) or (lt.T_OBJECT, ids[1]) not in by:
            continue
        try:
            style = lt._model(by[(lt.T_OBJECT, ids[1])])
            if style not in STYLES:
                continue
            pieces = _pieces(style)
            if [defs.get(live[i]) for i in ids] != [p[0] for p in pieces] or not _wakes_ok([om["table"][i - 1] for i in ids]):
                continue
            t0, d0 = lt._state_of(by, ids[0], tiles.get(pieces[0][0]))
            down = lt.field(d0, lt.read_state(d0, om["version"]), lt.F_DIRECTION)
            y, x, top = struct.unpack_from("<ffi", d0, 80)
            edge = _edge(x, y, down)
            for k, (i, p) in enumerate(zip(ids, pieces)):
                t, d = lt._state_of(by, i, tiles.get(p[0]))
                sts = lt.read_states(d, om["version"])
                st, o = sts[0], by[(lt.T_OBJECT, i)]
                f = lambda n, d=d, st=st: lt.field(d, st, n)
                px, py, _ = _place(edge, down, p, 0.0)
                if len(sts) != 1 or struct.unpack_from("<ffi", d, 80) != (py, px, top - 1 + p[3]) or f(lt.F_ID) != i or f(lt.F_LEAD) != i \
                        or f(lt.F_CONTAINER) or f(lt.F_TARGET) or f(lt.F_DIRECTION) != (down + p[4]) % 8 or (t == lt.T_XMTO) != (k == 0) \
                        or (f(lt.F_NEXT), f(lt.F_BACK)) != _chain(k, ids) or lt._ends(d, st) or lt._model(o) != p[5] \
                        or any(v not in (0, i) for fr in st["frames"] for v in (fr["lead"],) + lt._frame_ids(d, fr)) \
                        or any(lt._h(d, fr["defi_at"]) != live[i] for fr in st["frames"]):
                    raise Bad("it isn't a whole flight")
                ls._places(o, ls._first_place(o, px, py))
        except (Bad, KeyError, TypeError, IndexError, struct.error):
            continue
        out[ids[0]] = {"style": style, "ids": list(ids), "version": om["version"], "down": down}
    return out


def offers(parts, tiles):
    """find's flights as lotthings.offers has a staircase, for the Lot maker's list."""
    out = {}
    for lead, row in find(parts, tiles).items():
        up = (row["down"] + 4) % 8
        rows = sorted(lotstairs.parts_of("built", up), key=lambda p: p != (0, 0, 0))   # (the lead first)
        out[lead] = {"kind": "stairs", "stairs": "built", "model": row["style"], "guid": STYLES[row["style"]][2], "version": row["version"], "lead": lead,
                     "parts": [p[:2] for p in rows], "storeys": [p[2] for p in rows], "direction": up, "flight": row}
    return out


def place(parts, flights, value=None):
    """The lot's parts (after lotthings.place_things and lotsteps.place_steps) with flights copied in: [{"src": a shipped lot's parts, "row":
    find's for it, "x", "y": the tile of its lowest steps, "direction": the way up, "level"}]. value: what each step is worth, or None for the
    shipped lot's. Bad, in words, when one can't stand there."""
    if not flights:
        return list(parts)
    if len(flights) > MOST:
        raise Bad("a lot can have at most %d flights of built stairs" % MOST)
    out, at = list(parts), {(p[0], p[2]): n for n, p in enumerate(parts)}
    try:
        om, groups = lt.read_objm(out[at[(lt.T_OBJM, 1)]][4]), ls.read_groups(out[at[ls.T_GROUPS]][4])
        ot_n = next(n for n, p in enumerate(out) if p[0] == lt.T_OBJT)
        floors, heights, rooms, cells = (lotwalls.read_array(out[at[(lt.T_ARRAY, i)]][4]) for i in (0, 1, 9, 0xC))
    except (KeyError, StopIteration, lotwalls.Bad):
        raise Bad("the game's lot template isn't one the tracker knows") from None
    ot, walls = lt.read_objt(out[ot_n][4]), lt._wall_edges(out)
    by_guid = {g: i for g, i, _ in ot["entries"]}
    next_id = max([p[0] for p in om["pairs"]] + [p[2] & 0xFFFF for p in out if p[0] in lt.STATES + (lt.T_OBJECT,)]
                  + [i for _, g in groups["groups"] for i in g] + [0]) + 1   # (past dead flights' numbers too: lotsteps.place_steps)
    next_def = max([i for _, i, _ in ot["entries"]] + [-1]) + 1
    z = lambda lv, p: struct.unpack("<f", heights["cells"][lt._cell(heights, lv, *p)])[0]
    for n, fl in enumerate(flights):
        x, y, up, level, row = fl["x"], fl["y"], fl["direction"], fl["level"], fl["row"]
        if up not in ls.DOWN or not 0 <= level <= cells["levels"] - 3:
            raise Bad("stairs %d can't go there: they need a storey above them" % (n + 1))
        spots = lotstairs.spots("built", x, y, up)
        if not all(0 <= a < cells["w"] and 0 <= b < cells["h"] for v in spots.values() for a, b in v):
            raise Bad("stairs %d can't go there: part of them is off the lot" % (n + 1))
        why = lotstairs.why_not("built", x, y, up, level, lambda lv, a, b: lt._floored(floors, lv, a, b), walls, lots.STREET)
        if not why and any(struct.unpack_from("<I", cells["cells"][lt._cell(cells, level + s, *p)])[0]
                           for s, ps in ((0, spots["low"]), (1, spots["hole"] + spots["floor"])) for p in ps):
            why = "something else is there"
        foot = z(level, (x, y))
        if not why and (any(abs(z(level, p) - foot) > 1e-3 for p in spots["low"]) or any(abs(z(level + 1, p) - foot - HIGH) > 1e-3 for p in spots["hole"] + spots["floor"])):
            why = "the storey above isn't 3 metres up there"
        if why:
            raise Bad("stairs %d can't go there: %s" % (n + 1, why))
        down, pieces = (up + 4) % 8, _pieces(row["style"])
        dx, dy = ls.DOWN[down]
        last = spots["hole"][-1]   # (the tile of the top steps)
        edge = (last[0] + 0.5 - dx * 0.5, last[1] + 0.5 - dy * 0.5)
        by = lt._lot_records(fl["src"])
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
        for k, (old, piece) in enumerate(zip(row["ids"], pieces)):
            p, facing, lev = _place(edge, down, piece, foot), (down + piece[4]) % 8, level + piece[3]
            t = lt.T_XMTO if k == 0 else lt.T_XOBJ
            tile = ls._tile(p)
            room = struct.unpack_from("<H", rooms["cells"][lt._cell(rooms, lev, *tile)])[0]
            d = bytearray(lt.copy_state(by[(t, old)], row["version"], om["version"], ids, defs, (p[0], p[1], lev), facing, room, ids[old], k == 0))
            st = lt.read_state(bytes(d), om["version"])
            struct.pack_into("<hh", d, st["data"] + 2 * lt.F_NEXT, *_chain(k, new))
            if value is not None:
                struct.pack_into("<h", d, st["data"] + 2 * lt.F_VALUE, value if k < STEPS else 0)
            struct.pack_into("<fi", d, ls.HEIGHT_AT, p[2] if k < STEPS else 0.0, len(groups["groups"]))
            o = by[(lt.T_OBJECT, old)]
            sy, sx = struct.unpack_from("<ff", by[(t, old)], 80)
            was, now, b = ls._first_place(o, sx, sy), struct.pack("<7f", *p, *lt.turn_quat(facing)), bytearray(o)
            for q in ls._places(o, was):
                b[q:q + 28] = now
            out += [(t, 0xFFFFFFFF, ids[old], 0, bytes(d)), (lt.T_OBJECT, 0xFFFFFFFF, ids[old], 0, bytes(b))]
            om["table"] += [0] * (ids[old] - len(om["table"]))
            om["table"][ids[old] - 1] = theirs["table"][old - 1]
            c = lt._cell(cells, lev, *tile)
            on = struct.unpack_from("<I", cells["cells"][c])[0]
            cells["cells"][c] = struct.pack("<I", on + 1) + cells["cells"][c][4:] + struct.pack("<I", ids[old])
        om["pairs"].extend((i, defs[live[old]]) for old, i in sorted(ids.items(), key=lambda v: -v[1]))
        groups["groups"].append((len(groups["groups"]), new))
    for key, raw in (((lt.T_OBJM, 1), lt.objm_bytes(om)), (ls.T_GROUPS, ls.groups_bytes(groups)), ((lt.T_ARRAY, 0xC), lotwalls.array_bytes(cells))):
        out[at[key]] = out[at[key]][:4] + (raw,)
    out[ot_n] = out[ot_n][:4] + (lt.objt_bytes(ot),)
    return out


# ---------------------------------------------------------------- the checker's side
def strip(got, src):
    """(got without its built stairs, their record keys) for the lot checker, or Bad: they're the last things put on, so got without them is
    the lot as it was before. Every group of twenty-two at the end of ObjM 2 is one flight of one style, each piece where its top step puts
    it, in its tile's list, naming itself and its flight's chain, from a storey clear of walls and floors to a floored tile above."""
    G = 0xFFFFFFFF
    k_g, k_om, k_c = (lt.T_OBJM, G, 2, 0), (lt.T_OBJM, G, 1, 0), (lt.T_ARRAY, G, 0xC, 0)
    k_ot = next((k for k in src if k[0] == lt.T_OBJT), None)
    if k_g not in src or got.get(k_g) == src[k_g]:
        return dict(got), []
    bad = lambda why: Bad("the built stairs aren't as the Lot maker copies them: " + why)
    if any(k not in got for k in (k_g, k_om, k_c, k_ot)):
        raise bad("a list they need is missing")
    groups, n0 = ls.read_groups(got[k_g]), len(ls.read_groups(src[k_g])["groups"])
    first = len(groups["groups"])
    while first > n0 and len(groups["groups"][first - 1][1]) == COUNT:
        first -= 1
    new = groups["groups"][first:]
    if not new:
        return dict(got), []
    om, theirs, ot = lt.read_objm(got[k_om]), lt.read_objm(src[k_om]), lt.read_objt(got[k_ot])
    ids = [i for _, g in new for i in g]
    lo, n = min(ids), len(om["pairs"]) - len(ids)
    if len(new) > MOST or [i for i, _ in new] != list(range(first, first + len(new))) or ids != list(range(lo, lo + len(ids))):
        raise bad("their pieces aren't numbered one by one")
    if [p[0] for p in om["pairs"][n:]] != [i for _, g in new for i in reversed(g)] or any(p[0] >= lo for p in om["pairs"][:n]) \
            or lo <= max([i for _, g in groups["groups"][:first] for i in g], default=0) \
            or len(om["table"]) != max(max(ids), len(theirs["table"])) or not all(_wakes_ok([om["table"][i - 1] for i in g]) for _, g in new):
        raise bad("they aren't last in the object list")
    guid, live = {i: g for g, i, _ in ot["entries"]}, dict(om["pairs"])
    floors, heights, rooms, cells = (lotwalls.read_array(got[(lt.T_ARRAY, G, i, 0)]) for i in (0, 1, 9, 0xC))
    edges = lt._wall_edges([k + (v,) for k, v in got.items()])
    on = lambda lv, p: floors["cells"][lt._cell(floors, lv, *p)] != bytes(len(floors["cells"][0]))
    z = lambda lv, p: struct.unpack("<f", heights["cells"][lt._cell(heights, lv, *p)])[0]
    want, keys, allowed, taken = {}, set(), set(), set()
    for number, g in new:
        d0, o1 = got.get((lt.T_XMTO, G, g[0], 0)), got.get((lt.T_OBJECT, G, g[1], 0))
        if d0 is None or o1 is None:
            raise bad("a step has no record")
        down, style = lt.field(d0, lt.read_state(d0, om["version"]), lt.F_DIRECTION), lt._model(o1)
        ty, tx, top = struct.unpack_from("<ffi", d0, 80)
        home = top - 2
        if style not in STYLES or down not in (0, 2, 4, 6) or not 0 <= home <= cells["levels"] - 3:
            raise bad("a flight isn't one of the game's")
        dx, dy = {0: (-1, 0), 2: (0, 1), 4: (1, 0), 6: (0, -1)}[down]
        ex, ey = tx - dx / 4, ty - dy / 4
        line = [(int((ex + dx * (s + 0.5)) // 1), int((ey + dy * (s + 0.5)) // 1)) for s in range(-1, 5)]   # (top tile, four of steps, foot)
        if not all(lots.STREET <= a < cells["w"] and 0 <= b < cells["h"] for a, b in line):
            raise bad("a flight is on the street or off the lot")
        if not on(home + 1, line[0]) or any(on(home + 1, p) for p in line[1:5]) or home and not all(on(home, p) for p in line[1:]):
            raise bad("the floors round a flight aren't as the game leaves them")
        for lv, ps in ((home + 1, line[:5]), (home, line[1:])):
            if any((lv, (max(a[0], b[0]), max(a[1], b[1])), (max(a[0], b[0]) + (a[0] == b[0]), max(a[1], b[1]) + (a[1] == b[1]))) in edges for a, b in zip(ps, ps[1:])):
                raise bad("a wall crosses a flight")
        spots = {(home + 1, p) for p in line[:5]} | {(home, p) for p in line[1:]}
        foot = z(home, line[4])
        if spots & taken or any(abs(z(lv, p) - foot - HIGH * (lv - home)) > 1e-3 for lv, p in spots):
            raise bad("a flight isn't clear, or the storey above isn't where it ends")
        taken |= spots
        for k, (i, (what, away, high, over, turned, model)) in enumerate(zip(g, _pieces(style))):
            t, facing, level = lt.T_XMTO if k == 0 else lt.T_XOBJ, (down + turned) % 8, home + over
            p = (ex + dx * away, ey + dy * away, foot + high)
            d, o = got.get((t, G, i, 0)), got.get((lt.T_OBJECT, G, i, 0))
            if d is None or o is None or (lt.T_XOBJ if k == 0 else lt.T_XMTO, G, i, 0) in got or guid.get(live[i]) != what or lt._model(o) != model:
                raise bad("a piece isn't the one its place calls for")
            tile = (int(p[0] // 1), int(p[1] // 1))
            room = struct.unpack_from("<H", rooms["cells"][lt._cell(rooms, level, *tile)])[0]
            f = lambda n, d=d, st=lt.read_state(d, om["version"]): lt.field(d, st, n)
            if struct.unpack_from("<ffi", d, 80) != (p[1], p[0], level + 1) or (f(lt.F_ID), f(lt.F_LEAD), f(lt.F_DIRECTION), f(lt.F_ROOM)) != (i, i, facing, room) \
                    or f(lt.F_CONTAINER) or f(lt.F_TARGET) or k == 0 and lt._h(d, len(d) - 2) != i \
                    or d[ls.HEIGHT_AT:ls.HEIGHT_AT + 8] != struct.pack("<fi", p[2] if k < STEPS else 0.0, number):
                raise bad("a piece doesn't stand where its flight does")
            if not any((lt.field(d, st, lt.F_NEXT), lt.field(d, st, lt.F_BACK)) == _chain(k, g) and not lt._ends(d, st)
                       and all(v in (0, i) for fr in st["frames"] for v in (fr["lead"],) + lt._frame_ids(d, fr))
                       and all(lt._h(d, fr["defi_at"]) == live[i] for fr in st["frames"]) for st in lt.read_states(d, om["version"])):
                raise bad("a piece names something outside its flight")
            ls._places(o, struct.pack("<7f", *p, *lt.turn_quat(facing)))
            want.setdefault(lt._cell(cells, level, *tile), []).append(i)
            keys |= {(t, G, i, 0), (lt.T_OBJECT, G, i, 0)}
            allowed.add(what)
    if any(k[0] in lt.STATES + (lt.T_OBJECT,) and k[2] >= lo and k not in keys for k in got):
        raise bad("there's a record that isn't one of theirs")
    out = {k: v for k, v in got.items() if k not in keys}
    for c, theirs_here in want.items():
        raw = cells["cells"][c]
        have = list(struct.unpack_from("<%dI" % struct.unpack_from("<I", raw)[0], raw, 4))
        if have != theirs_here:   # (nothing else stands on a flight's tiles)
            raise bad("a piece isn't alone in its tile's object list")
        cells["cells"][c] = struct.pack("<I", 0)
    om["pairs"] = om["pairs"][:n]
    for i in ids:
        om["table"][i - 1] = theirs["table"][i - 1] if i <= len(theirs["table"]) else 0
    om["table"] = om["table"][:max([len(theirs["table"])] + [p[0] for p in om["pairs"]])]
    used = {d for _, d in om["pairs"]} | {i for _, i, _ in lt.read_objt(src[k_ot])["entries"]}
    while ot["entries"] and ot["entries"][-1][1] not in used:   # (the definitions only they use, added last)
        if ot["entries"].pop()[0] not in allowed:
            raise bad("they bring a definition that isn't theirs")
    groups["groups"] = groups["groups"][:first]
    out[k_g], out[k_om], out[k_ot], out[k_c] = ls.groups_bytes(groups), lt.objm_bytes(om), lt.objt_bytes(ot), lotwalls.array_bytes(cells)
    return out, sorted(keys)
