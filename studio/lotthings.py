"""(Phase 6 stage 4) Doors, windows and one-tile things copied from the game's own bin lots into a lot the Lot maker
makes. Nothing is made up: each thing is a placed object from a shipped bin lot (TSData\\Res\\UserData\\LotCatalog),
its records copied byte for byte with only what ties it to its old lot changed (research r16 Q5 and r18, and what
the shipped lots show):

- **Its records.** OBJT 0xFA1C39F7 (cObject: model, materials, then its place x, y, z and its turn as a quaternion,
  and for animated things a second copy of the place after the node list) and its state record, XOBJ 0x584F424A or
  XMTO 0x584D544F (kept as it was), each with the object's id as its instance.
- **The state record** (r18 Q1): the 64-byte name, 16 zero bytes, f32 y, f32 x, i32 level + 1, i16 1, f32, i32, i16
  (and one more f32 in lots above version 214), two counted lists of attributes, 8 temps, the data fields (88 to
  114 shorts by the lot's version, VERSION_FIELDS), 8 shorts, the thread (a header, a frame count and three shorts,
  the frames, then u32 3, u32 k and k u32s: k is 0 on idle things, and the k values are object ids), the marker -101
  and the rest as it was. XMTO records end with six i32 and the lead's id.
- **What changes in the copy:** the place in both records; data field 1 (direction: 2 faces +y with no turn, 0 a
  quarter turn anticlockwise, 4 clockwise, 6 a half turn), 11 (its id), 19 and an XMTO's last i16 (its lead's id),
  29 (its room); 2, 3, 12, 80 and 81 (container, slot, target, links) kept only inside the thing's own set, else
  cleared; in every thread frame the stack object and the two ids, and the definition index, and the ids after the
  frames. Only things whose thread names nothing outside their own set, and runs only their own definitions, are
  offered.
- **Multi-tile things** (a Base door is two objects, one each side of its wall: r18 Q2; r36 for all of them): the
  parts are the objects whose XMTO's last i16 (else field 19) names the lead; only the lead has an OBJT record (a
  part's is a dead object's leftover, never copied). Each step of 2 in direction turns a part's offset from its lead
  by (x, y) -> (y, -x), and an XMTO's first three of its six i32 are that offset on the lot as (dy, dx, dlevel).
  Behind MULTI_PART_THINGS_IN_GAME in the server: off, only one-part sets are offered.
- **A door or window's wall** (every one in the shipped lots): on its own level, on the edge of its tile that its
  direction gives: 2 the low-y edge, 6 the high-y edge, 4 the low-x edge, 0 the high-x edge.
- **A bath's wall** (r97, and the 19 Dec sitting): every two-tile bathtub the game has placed, 28 in the shipped
  lots over six models, has a wall across one of its two short ends; a bath copied in with neither end on a wall
  hung the game after moving in, and the same bath with its end on a wall loaded, was used and saved. So a bath
  (END_WALL, by its model) needs a wall across one end, in place_things and in strip_things.
- **Straight stairs** (8.44; r35, r66 and the game's own: seven in the shipped lots and one the game placed on a made
  lot, 20 Dec): one multi-tile object of nine parts in a line. Five stand on the lower storey: the bottom step's tile
  (k -1 along the way up), the lead (0) and 1 to 3; four are one storey up: 1 to 3, over the steps, and the top (4).
  Facing 4 they climb towards +x, and turn as everything does. An XMTO's third i32 is the part's storey from its lead.
  The upper storey has no floor over 1 to 3, a floor at 4, and keeps its rooms; no wall crosses the line on either.
  Behind STAIRS_IN_GAME in the server. Modular stairs (many objects a step, r35) aren't copied.
- **The lot's lists:** ObjM 1 (a pair (id, objt index) per object; then the per-id table, a u32 count and a u32 a
  slot, slot id - 1 for object id: a kind << 16 with when its script next runs, or 0x0000FFFF, never, for a new object
  as the game sets it; a door keeps its own (wakes); then the live count, which is the number of pairs), objt (the definitions: an entry copied from the source lot, with the next free index, unless
  the made lot already has that GUID), and array 0xC (each tile's object ids, level by level, x-major).
- **Versions** (r18): a record goes into a lot whose version lays it out the same (the same number of data fields,
  both at most 214 or both above), or a newer one, padded with zero fields (and the f32 above 214) as the game pads
  them. Never into an older one with fewer fields.

Switched off with the rest of the Lot maker until its sitting (S10: a copied door and window cut their walls, Sims
walk through, nothing in the object error log)."""
import math
import re
import struct

from studio import lots, lotstairs

T_OBJM = 0x4F626A4D
T_OBJT = 0x6F626A74
T_OBJECT = 0xFA1C39F7
T_XOBJ = 0x584F424A
T_XMTO = 0x584D544F
T_ARRAY = 0x2A51171B
STATES = (T_XOBJ, T_XMTO)
NEW_SLOT = 0x0000FFFF
DOOR_KIND, DOOR_MOST = 1, 30000   # (a door part's entry in ObjM's table: this kind, then when its script next runs)
MARK = struct.pack("<h", -101)
VERSION_FIELDS = ((177, 88), (178, 98), (181, 99), (186, 101), (187, 102), (190, 103), (191, 104), (197, 108),
                  (199, 111), (200, 112), (213, 113))
F_DIRECTION, F_CONTAINER, F_SLOT, F_ID, F_TARGET, F_WALLS, F_LEAD, F_ROOM, F_NEXT, F_BACK = 1, 2, 3, 11, 12, 13, 19, 29, 80, 81
F_VALUE = 41
DIRECTIONS = (0, 2, 4, 6)
WALL_EDGE = {2: (0, 0, 1, 0), 6: (0, 1, 1, 1), 4: (0, 0, 0, 1), 0: (1, 0, 1, 1)}   # (the wall's ends from the tile's corner)
MAX_THINGS = 200
END_WALL = re.compile(r"bathtub")   # (models that need a wall across one short end, r97: the game's two-tile baths)


STAIRS = re.compile(r"^(staircasestraight|stairradial|sweepingstaircase)")   # (lotstairs: straight, spiral and sweeping)
STAIR_LINE = tuple((k, 0) for k in (-1, 0, 1, 2, 3)) + tuple((k, 1) for k in (1, 2, 3, 4))   # (steps up from the lead, storey)


class Bad(ValueError):
    """A lot or a thing that can't be copied, in words for the player."""


def fields_of(version):
    for top, n in VERSION_FIELDS:
        if version <= top:
            return n
    return 114


# (17 Dec: S13, the first lot in the game on a later template, crashed it as it loaded) the thread's head grows by
# version as well as the fields: zero bytes 4 in, after its first i32, measured on the played Legacy lots' and the
# shipped bin lots' 300,000 state records (where that i32 is set, the bytes after it sit at 6, 12, 14, 16 and 20 at
# 173, 4 further on at 190 and 8 at 210). Up to each top version, the bytes added; a version between two measured
# steps isn't guessed (None)
THREAD_PADS = ((177, 0), (186, None), (190, 4), (196, None), (202, 6), (216, 8))
THREAD_AT = 4


def thread_pad(version):
    for top, n in THREAD_PADS:
        if version <= top:
            return n
    return None


def _h(d, o):
    return struct.unpack_from("<h", d, o)[0]


# ---------------------------------------------------------------- ObjM 1 and objt
def read_objm(raw):
    """{"head", "pairs": [(id, objt index)], "table": [slot], "rest"} of ObjM 1, checked whole."""
    try:
        version, n = struct.unpack_from("<I", raw, 68)[0], struct.unpack_from("<I", raw, 76)[0]
        if n > 20000:
            raise Bad("its object list is too long")
        pairs = [struct.unpack_from("<II", raw, 80 + 8 * i) for i in range(n)]
        o = 80 + 8 * n
        size, = struct.unpack_from("<I", raw, o)
        if size > 65536:
            raise Bad("its object list isn't one the tracker knows")
        table = list(struct.unpack_from("<%dI" % size, raw, o + 4))
        o += 4 + 4 * size
        live, = struct.unpack_from("<I", raw, o)
    except struct.error:
        raise Bad("its object list is cut short") from None
    if live != n:
        raise Bad("its object list isn't one the tracker knows")
    return {"head": raw[:76], "version": version, "pairs": pairs, "table": table, "rest": raw[o + 4:]}


def objm_bytes(m):
    return (m["head"] + struct.pack("<I", len(m["pairs"])) + b"".join(struct.pack("<II", *p) for p in m["pairs"])
            + struct.pack("<I", len(m["table"])) + struct.pack("<%dI" % len(m["table"]), *m["table"])
            + struct.pack("<I", len(m["pairs"])) + m["rest"])


def read_objt(raw):
    """{"head", "entries": [(guid, index, bytes)], "tail"} of the lot's definitions list."""
    if raw[64:68] != b"tjbo":
        raise Bad("its definitions list isn't one the tracker knows")
    o, out = 76, []
    try:
        while o < len(raw) - 4:
            st = o
            guid, = struct.unpack_from("<I", raw, o)
            idx, = struct.unpack_from("<H", raw, o + 24)
            o += 28
            n = sh = 0
            while True:
                c = raw[o]
                o += 1
                n |= (c & 0x7F) << sh
                sh += 7
                if not c & 0x80:
                    break
            o += n + 8
            if o > len(raw):
                raise IndexError
            out.append((guid, idx, raw[st:o]))
    except (struct.error, IndexError):
        raise Bad("its definitions list is cut short") from None
    if raw[o:] != bytes(4):
        raise Bad("its definitions list isn't one the tracker knows")
    return {"head": raw[:76], "entries": out, "tail": raw[o:]}


def objt_bytes(t):
    return t["head"] + b"".join(e[2] for e in t["entries"]) + t["tail"]


# ---------------------------------------------------------------- one placed object's records
def read_states(d, version):
    """Every way a state record reads (see the module's notes), first start first, or Bad: [{"data", "nf", "attrs":
    [(at, n)], "temps", "frames": [{"at", "lead", "ids_at", "defi_at"}], "marker"}]. The thread's start is found by
    trying each until the frames fit exactly, and more than one can: 152 of the shipped lots' 82,709 records read two
    ways (the first is theirs), and a copy's new ids can make a wrong one fit too (17 Dec). So a thing is offered only
    if its records read one way, and the checker takes a copy if any reading of it is right."""
    try:
        o = 104 + (4 if version > 214 else 0)
        attrs = []
        for _ in range(2):
            n = _h(d, o)
            if not 0 <= n <= 64:
                raise Bad("its state isn't one the tracker knows")
            attrs.append((o + 2, n))
            o += 2 + 2 * n
        temps, data, nf = o, o + 16, fields_of(version)
        thread = data + 2 * nf + 16
        m = thread
        while True:
            m = d.find(MARK, m)
            if m < 0:
                raise Bad("its state isn't one the tracker knows")
            if (m - thread) % 2 == 0:
                break
            m += 1
        found = []
        for head in range(64):
            q = thread + 2 * head
            if q + 8 > m:
                break
            count = _h(d, q)
            if not 0 <= count <= 16:
                continue
            r, frames = q + 8, []
            for _ in range(count):
                if r + 12 > m:
                    break
                lead, _, _, c = struct.unpack_from("<hhhH", d, r)
                na, nl = c & 0xFF, c >> 8
                end = r + 12 + 2 * (na + nl)
                if na > 16 or nl > 40 or end + 6 > m:
                    break
                frames.append({"at": r, "lead": lead, "ids_at": r + 8, "defi_at": end + 4})
                r = end + 6
            else:
                if r + 8 <= m and struct.unpack_from("<I", d, r)[0] == 3 and r + 8 + 4 * struct.unpack_from("<I", d, r + 4)[0] == m:
                    found.append({"data": data, "nf": nf, "attrs": attrs, "temps": temps, "frames": frames, "marker": m,
                                  "ends_at": r + 8, "ends": struct.unpack_from("<I", d, r + 4)[0]})
        if found:
            return found
    except struct.error:
        pass
    raise Bad("its state isn't one the tracker knows")


def read_state(d, version):
    """The first reading of a state record (read_states), as the shipped lots' records read: Bad if none."""
    return read_states(d, version)[0]


def _frame_ids(d, fr):
    return struct.unpack_from("<hh", d, fr["ids_at"])


def _ends(d, st):   # (the object ids after a thread's frames: r18, mostly another object the thing works with)
    return struct.unpack_from("<%dI" % st["ends"], d, st["ends_at"])


def field(d, st, k):
    return _h(d, st["data"] + 2 * k)


def _s7_skip(d, o):
    n = sh = 0
    while True:
        c = d[o]
        o += 1
        n |= (c & 0x7F) << sh
        sh += 7
        if not c & 0x80:
            return o + n


def object_places(d):
    """(offset of the place and turn, offset of the second copy or None) in an OBJT record, each 7 f32 (x, y, z, qx,
    qy, qz, qw), read as studio_server.lot_object_record and _lot_record_tail read them; Bad if it isn't one."""
    k = d.find(b"\x07cObject")
    if k < 8 or struct.unpack_from("<I", d, k - 8)[0] != T_OBJECT:
        raise Bad("its object record isn't one the tracker knows")
    try:
        ver = struct.unpack_from("<I", d, k - 4)[0]
        o = _s7_skip(d, k + 8)
        n, = struct.unpack_from("<I", d, o)
        o += 4
        if n > 64:
            raise Bad("its object record isn't one the tracker knows")
        if ver >= 17:
            for _ in range(n):
                o = _s7_skip(d, o)
            o += 4
            ns, = struct.unpack_from("<I", d, o)
            o += 4
            for _ in range(2 * min(ns, 257)):
                o = _s7_skip(d, o)
        else:
            for _ in range(n):
                o = _s7_skip(d, o)
                ns, = struct.unpack_from("<I", d, o)
                o += 4
                for _ in range(2 * min(ns, 257)):
                    o = _s7_skip(d, o)
        place = o
        struct.unpack_from("<7f", d, place)
        second = None
        try:
            p = place + 28
            nb, = struct.unpack_from("<I", d, p)
            p += 4
            if nb <= 2000:
                for _ in range(nb):
                    p = _s7_skip(d, p) + 28
                if struct.unpack_from("<I", d, p)[0] == 0 and struct.unpack_from("<I", d, p + 8)[0] == 1:
                    vals = struct.unpack_from("<7f", d, p + 40)
                    if all(math.isfinite(v) for v in vals) and 0.9 < math.sqrt(sum(c * c for c in vals[3:])) < 1.1:
                        second = p + 40
        except (struct.error, IndexError):
            second = None
    except (struct.error, IndexError):
        raise Bad("its object record isn't one the tracker knows") from None
    return place, second


def _place_runs(d):
    """[(offset, 7 floats)] of every run in an OBJT record shaped like a place: x and y on a tile's middle on a lot,
    then z and a turn of length 1, at any byte (a node's name before it can be any length)."""
    out = []
    for r in range(4):
        n = (len(d) - r) // 4
        f = struct.unpack_from("<%df" % n, d, r)
        for j in range(n - 6):
            x, y = f[j], f[j + 1]
            if x % 1 == 0.5 and y % 1 == 0.5 and 0 < x < 70 and 0 < y < 70:
                q = f[j + 3:j + 7]
                if all(math.isfinite(v) for v in q) and abs(sum(v * v for v in q) - 1) < 1e-4:
                    out.append((r + 4 * j, f[j:j + 7]))
    return sorted(out)


def all_places(d):
    """Every offset where an OBJT record keeps its place (the first object_places reads, x, y, z and turn), or Bad.
    (17 Dec, Sitting 3: S10's fridge came back at its place in the game's bin lot: its record keeps the place under
    its nodes too, four copies in all, and the game takes one we hadn't moved. Of the bin lots' 3,379 things, 354 also
    hold place-shaped runs at another place, and aren't copied.)"""
    first, _ = object_places(d)
    here = struct.unpack_from("<7f", d, first)
    runs = _place_runs(d)
    if any(v != here for _, v in runs) or first not in [k for k, _ in runs]:
        raise Bad("its object record keeps more than one place")
    return [k for k, _ in runs]


def turn_quat(direction):
    """The quaternion (x, y, z, w) of a direction: a turn of (2 - direction) eighths about up."""
    a = math.radians((2 - direction) * 45)
    return (0.0, 0.0, math.sin(a / 2), math.cos(a / 2))


def turn_offset(dx, dy, steps):
    """A part's offset from its lead after the lead turns by `steps` steps of 2 in direction."""
    for _ in range(steps % 4):
        dx, dy = dy, -dx
    return dx, dy


def stair_spots(x, y, direction, kind="straight"):
    """The tiles stairs take with their lead on (x, y) (lotstairs.spots)."""
    return lotstairs.spots(kind, x, y, direction)


# ---------------------------------------------------------------- what a bin lot offers
def _lot_records(parts):
    by = {}
    for t, g, i, i2, data in parts:
        by.setdefault((t, i & 0xFFFF if t in STATES + (T_OBJECT,) else i), data)
    return by


KIND_DOOR, KIND_WINDOW = {1, 4}, {160, 161, 164}   # (field 13's low byte on the parts of a door (lead 4) or window
# (lead 164) in the shipped lots, r36 and counted here: a Base door's part is 1; 4 alone is also a thing hung on a
# wall, so a door or window also needs parts each side of its wall)
MOST_PARTS = 16


def multi_tile(objd):
    """(r101) Whether a game object definition (OBJD) is one tile of a multi-tile object: its u16 at byte 84 (the
    multi-tile group) set and its u16 at 86 (the tile) not 0xFFFF (the hidden master's). None if it's too short."""
    if len(objd) < 88:
        return None
    group, tile = struct.unpack_from("<HH", objd, 84)
    return group != 0 and tile != 0xFFFF


def _state_of(by, oid, tiled=None):
    """(type, bytes) of an object's state record, None if it has none. Where an id has both an XMTO and an XOBJ, one is
    a dead object's leftover: the game keeps a deleted object's record and gives its id to a later object, which
    writes its own kind (r101). tiled: whether the id's definition is a multi-tile tile (multi_tile), so the XMTO is
    the live one, or not, so the XOBJ is; None when that isn't known: the XMTO, as r36 first read the shipped lots."""
    x, o = by.get((T_XMTO, oid)), by.get((T_XOBJ, oid))
    if x is not None and (o is None or tiled is not False):
        return T_XMTO, x
    return (T_XOBJ, o) if o is not None else None


def _lead_of(t, d, version, oid):
    """The lead a state record names (an XMTO's last i16, else field 19; 0 is itself), or None if it doesn't read."""
    try:
        return (_h(d, len(d) - 2) if t == T_XMTO else field(d, read_state(d, version), F_LEAD)) or oid
    except (Bad, struct.error, IndexError):
        return None


def _most_parts(by, lead):
    return lotstairs.MOST_PARTS if STAIRS.search(_model(by[(T_OBJECT, lead)])) else MOST_PARTS


def offers(parts, multi=False, tiles=None):
    """The things a shipped bin lot can give, by its set's lead: {lead id: {"ids": [lead, parts...], "guid",
    "model", "kind": "door" | "window" | "thing", "version": the lot's (fits says where it can go), "parts":
    [(dx, dy) of each id from the lead on the lot], "direction": the lead's}}. Only whole sets that read, run only
    their own code and name only themselves, each part on one tile (array 0xC), the lead with a model, and not
    slotted on another thing (r36). A set is its lead and every object naming it (an XMTO's last i16, else field 19);
    only the lead needs an object (OBJT) record, and a part's leftover one is never read. multi False: one-part sets
    only, so Base doors and most windows, beds and sofas wait (MULTI_PART_THINGS_IN_GAME). tiles: {GUID: multi_tile}
    of the game's objects (r101), which says which of an id's two records is live; an id with both whose definition
    isn't in it (custom content) isn't sure, so nothing it could belong to is offered. None: the XMTO, as before. Each
    offer's "records" names the record type read for each id, for place_things."""
    by, tiled_defs = _lot_records(parts), tiles
    try:
        om = read_objm(by[(T_OBJM, 1)])
        ot = read_objt(by[(T_OBJT, 0)] if (T_OBJT, 0) in by else next(d for (t, _), d in by.items() if t == T_OBJT))
    except (KeyError, StopIteration):
        return {}
    from studio import lotwalls
    defs = {i: g for g, i, _ in ot["entries"]}
    live = dict(om["pairs"])
    tiles = {}   # (each object's tiles, from the per-tile lists: a one-tile thing is on exactly one)
    try:
        cells = lotwalls.read_array(by[(T_ARRAY, 0xC)])["cells"]
    except (KeyError, lotwalls.Bad):
        return {}
    for c in cells:
        k, = struct.unpack_from("<I", c)
        for oid in struct.unpack_from("<%dI" % k, c, 4):
            tiles[oid] = tiles.get(oid, 0) + 1
    sets, states, broken = {}, {}, set()
    for oid in live:
        tiled = None
        if tiled_defs is not None and (T_XMTO, oid) in by and (T_XOBJ, oid) in by:
            tiled = tiled_defs.get(defs.get(live[oid]))
            if tiled is None:   # (r101: not sure which is live, so neither set it might be part of is offered)
                broken |= {oid} | {_lead_of(t, by[(t, oid)], om["version"], oid) for t in (T_XMTO, T_XOBJ)}
                continue
        got = _state_of(by, oid, tiled)
        if got is None:
            continue
        t, d = got
        try:
            sts = read_states(d, om["version"])
        except Bad:
            broken.add(oid)
            continue
        if len(sts) > 1:   # (a record that reads two ways: which ids to change in a copy isn't sure, so not offered)
            broken.add(oid)
        st = sts[0]
        states[oid] = (d, st, t)
        lead = (_h(d, len(d) - 2) if t == T_XMTO else field(d, st, F_LEAD)) or oid
        sets.setdefault(lead, []).append(oid)
    out = {}
    for lead, ids in sets.items():
        if lead not in states or lead in broken or broken & set(ids) or (T_OBJECT, lead) not in by or len(ids) > (_most_parts(by, lead) if multi else 1):
            continue
        if states[lead][2] == T_XMTO and len(ids) == 1:   # (a multi-tile object's lead with no part read: not whole)
            continue
        try:
            all_places(by[(T_OBJECT, lead)])
        except Bad:
            continue
        ids = [lead] + sorted(i for i in ids if i != lead)
        own_defs = {live[i] for i in ids}
        ok = True
        for i in ids:
            d, st, _ = states[i]
            if field(d, st, F_CONTAINER) or any(fr["lead"] not in (0,) + tuple(ids) or _h(d, fr["defi_at"]) not in own_defs
                                                or any(v not in (0,) + tuple(ids) for v in _frame_ids(d, fr))
                                                for fr in st["frames"]) or any(v not in ids for v in _ends(d, st)):
                ok = False
        if not ok or any(live[i] not in defs or tiles.get(i) != 1 for i in ids):
            continue
        d, st, _ = states[lead]
        ly, lx = struct.unpack_from("<ff", d, 80)
        offs = []
        for i in ids:
            py_, px = struct.unpack_from("<ff", states[i][0], 80)
            offs.append((round(px - lx), round(py_ - ly)))
        storeys = [_level(states[i][0]) - _level(d) for i in ids]
        facing = field(d, st, F_DIRECTION)
        if facing not in DIRECTIONS:
            continue
        stairs = lotstairs.kind_of(_model(by[(T_OBJECT, lead)]))
        if stairs:   # (whole and in line, or not at all: a deleted staircase leaves parts behind)
            if sorted((a, b, up) for (a, b), up in zip(offs, storeys)) != lotstairs.parts_of(stairs, facing):
                continue
        elif any(storeys) or len(set(offs)) != len(offs) or any(abs(a) > 4 or abs(b) > 4 for a, b in offs):
            continue
        across, behind = (1, -1 if facing == 2 else 1) if facing in (2, 6) else (0, -1 if facing == 4 else 1)
        both_sides = {off[across] for off in offs} == {0, behind}   # (a door or window: parts each side of its wall)
        lows = {field(states[i][0], states[i][1], F_WALLS) & 0xFF for i in ids}
        first = field(d, st, F_WALLS) & 0xFF
        kind = "stairs" if stairs else "thing" if lows == {0} else "door" if both_sides and first == 4 and lows <= KIND_DOOR else \
            "window" if both_sides and first == 164 and lows <= KIND_WINDOW else None   # (one part on a wall: a sink, a lamp)
        if not kind:
            continue
        model = _model(by[(T_OBJECT, lead)])
        if model:   # (a thing with no model is one of the game's unseen helpers)
            out[lead] = {"ids": ids, "guid": defs[live[lead]], "model": model, "kind": kind, "version": om["version"],
                         "parts": offs, "storeys": storeys, "stairs": stairs, "direction": facing, "records": {i: states[i][2] for i in ids}}
    return out


def fits(src_version, dst_version):
    """Whether a record from a lot of src_version can go into one of dst_version (r18: never into fewer fields, never
    from above 214 to 214 or below)."""
    ps, pd = thread_pad(src_version), thread_pad(dst_version)
    return fields_of(src_version) <= fields_of(dst_version) and not src_version > 214 >= dst_version \
        and ps is not None and pd is not None and ps <= pd


def _level(d):
    """The storey a state record is on, counted from 1."""
    return struct.unpack_from("<i", d, 88)[0]


def _model(d):
    k = d.find(b"\x07cObject")
    try:
        o = k + 8
        n = sh = 0
        while True:
            c = d[o]
            o += 1
            n |= (c & 0x7F) << sh
            sh += 7
            if not c & 0x80:
                break
        return d[o:o + n].decode("latin-1").lower()
    except IndexError:
        return ""


# ---------------------------------------------------------------- the copy
def _remap(v, ids):
    return ids.get(v, 0)


def copy_state(d, src_version, dst_version, ids, defs, at, direction, room, lead_new, xmto, offset=None):
    """The state record of one object of a set in its new lot: `ids` old id -> new id for the set, `defs` old objt
    index -> new, at = (x, y, level); xmto: it's an XMTO record, which ends with six i32 and its lead's id: the first
    three its offset from the lead on the lot as (dy, dx, dlevel), set from offset = (dx, dy) when given (r36)."""
    st = read_state(d, src_version)
    nf_src, nf_dst = fields_of(src_version), fields_of(dst_version)
    if not fits(src_version, dst_version):
        raise Bad("it comes from a newer lot than this one")
    b = bytearray(d)
    x, y, level = at
    struct.pack_into("<ffi", b, 80, y, x, level + 1)
    put = lambda k, v: struct.pack_into("<h", b, st["data"] + 2 * k, v)
    old = {k: field(d, st, k) for k in (F_CONTAINER, F_TARGET, F_NEXT, F_BACK)}
    put(F_DIRECTION, direction)
    me = _h(d, st["data"] + 2 * F_ID)
    put(F_ID, ids[me])
    put(F_LEAD, lead_new)
    put(F_ROOM, room)
    if src_version < 177 <= dst_version:   # (as the game does on reading a lot older than 177: lotversion)
        put(57, 255)
    for k in (F_TARGET, F_NEXT, F_BACK):
        put(k, _remap(old[k], ids))
    if old[F_CONTAINER]:
        put(F_CONTAINER, 0)
        put(F_SLOT, -1)
    for at_, n in st["attrs"] + [(st["temps"], 8)]:   # (an attribute or temp that names one of the set: its new id)
        for j in range(n):
            v = _h(d, at_ + 2 * j)
            if v in ids and v:
                struct.pack_into("<h", b, at_ + 2 * j, ids[v])
    for fr in st["frames"]:
        if fr["lead"]:
            struct.pack_into("<h", b, fr["at"], ids[fr["lead"]])
        for j in (0, 2):
            v = _h(d, fr["ids_at"] + j)
            if v in ids:
                struct.pack_into("<h", b, fr["ids_at"] + j, ids[v])
        struct.pack_into("<h", b, fr["defi_at"], defs[_h(d, fr["defi_at"])])
    for j, v in enumerate(_ends(d, st)):   # (offers only takes things whose ids here are in their own set)
        struct.pack_into("<I", b, st["ends_at"] + 4 * j, ids[v])
    if xmto:
        struct.pack_into("<h", b, len(b) - 2, lead_new)   # (an XMTO's lead, at its end: r18, always field 19)
        if offset is not None:
            struct.pack_into("<ii", b, len(b) - 26, offset[1], offset[0])
    if nf_dst > nf_src:
        at_ = st["data"] + 2 * nf_src
        b[at_:at_] = bytes(2 * (nf_dst - nf_src))
    pad = thread_pad(dst_version) - thread_pad(src_version)
    if pad:   # (the head's zero bytes, as many more as the newer lot's have: everything after them moves on)
        t = st["data"] + 2 * nf_dst + 16 + THREAD_AT
        b[t:t] = bytes(pad)
    if src_version <= 214 < dst_version:
        b[104:104] = bytes(4)
    return bytes(b)


def with_value(d, version, value):
    """A state record with the thing's own value (data field 41: what the game gives back for it) set."""
    b = bytearray(d)
    struct.pack_into("<h", b, read_state(d, version)["data"] + 2 * F_VALUE, value)
    return bytes(b)


def copy_object(d, x, y, z, direction):
    """The OBJT record moved to (x, y, z) facing `direction`, in every copy of its place (all_places)."""
    b = bytearray(d)
    q = turn_quat(direction)
    for o in all_places(d):
        struct.pack_into("<7f", b, o, x, y, z, *q)
    return bytes(b)


def _wall_edges(parts):
    """{(level, (x0, y0), (x1, y1))} of every wall on the lot, from wall graph 0x18 (every wall), ends sorted."""
    from studio import lotwalls
    raw = next((d for t, _, i, _, d in parts if t == lotwalls.T_GRAPH and i == 0x18), None)
    if raw is None:
        return set()
    g = lotwalls.read_graph(raw)
    nodes = {n[0]: n for n in g["nodes"]}
    out = set()
    for _, a, _, b, _ in g["walls"]:
        if a in nodes and b in nodes:
            pa, pb = (round(nodes[a][1]), round(nodes[a][2])), (round(nodes[b][1]), round(nodes[b][2]))
            out.add((nodes[a][3], min(pa, pb), max(pa, pb)))
    return out


def _end_edges(spots, level):
    """The two wall edges {(level, (x0, y0), (x1, y1))} across the ends of a straight run of tiles (a bath's short
    ends); none for any other shape."""
    xs, ys = sorted({x for x, _ in spots}), sorted({y for _, y in spots})
    if len(ys) == 1:
        y = ys[0]
        return {(level, (xs[0], y), (xs[0], y + 1)), (level, (xs[-1] + 1, y), (xs[-1] + 1, y + 1))}
    if len(xs) == 1:
        x = xs[0]
        return {(level, (x, ys[0]), (x + 1, ys[0])), (level, (x, ys[-1] + 1), (x + 1, ys[-1] + 1))}
    return set()


def _cell(a, level, x, y):
    if not (0 <= level < a["levels"] and 0 <= x < a["w"] and 0 <= y < a["h"]):
        raise Bad("a thing is off the lot")
    return level * a["w"] * a["h"] + x * a["h"] + y


def _raised(between):
    """The tiles a house on a foundation is raised over (array 0x14), none when the array says nothing the tracker writes."""
    from studio import lotfoundation
    try:
        return lotfoundation.read_raised(between)
    except ValueError:
        return set()


def _stands(floors, level, x, y, raised=()):
    """(audit 20 Dec) Whether a thing can stand on a tile: never on the street and pavement (the lot's first
    lots.STREET tiles), upstairs only on a floor (array 0's four quarters), as the game's own lots have it, and never
    under a foundation (raised: its tiles; its own floor is level 1)."""
    from studio import lots
    if level == 0 and (x, y) in raised:
        return False
    if x < lots.STREET or not 0 <= level < floors["levels"] - 1:
        return False
    return level == 0 or floors["cells"][_cell(floors, level, x, y)] != bytes(len(floors["cells"][0]))


def _wall_stands(floors, level, spots, raised=()):
    """(22 Dec 2026) Whether a door or window can stand with its parts on these tiles: a floor on either side of its wall is
    enough, as 665 window halves upstairs in the shipped lots have none under them."""
    from studio import lots
    return all(x >= lots.STREET and not (level == 0 and (x, y) in raised) for x, y in spots) and any(_stands(floors, level, x, y, raised) for x, y in spots)


def _floored(floors, level, x, y):
    return 0 <= x < floors["w"] and 0 <= y < floors["h"] and floors["cells"][_cell(floors, level, x, y)] != bytes(len(floors["cells"][0]))


def wakes(times):
    """Whether a door's entries in ObjM's table are the game's: kind 1 with a time, all its parts (28 Dec 2026: 1,218 of the 1,222
    door parts the shipped lots offer; the other four are one bookcase door). With "never", as other copied things have, a door opened
    for the first Sim through it and never shut, after a reload too; with its own it shut behind each (Legacy sitting, 28 Dec)."""
    return bool(times) and all(v >> 16 == DOOR_KIND and v & 0xFFFF < DOOR_MOST for v in times)


# a way through with no door in it: every door model of the game's named an arch but its two with leaves of their own (their meshes read, 30 Dec 2026)
ARCHWAY = re.compile(r"door(?!colonialtwotilearch|twotilewidefrencharch)\w*arch")


def doors_open(parts):
    """(2274) Whether a made lot has a door that stays open once a Sim goes through it: "never" in ObjM's table, as every copied thing had before
    9.01 (wakes). parts: its (type, group, instance, instance-high, bytes). Not the game's bookcase door, which has no time in its own lots,
    nor an archway (2292: ARCHWAY)."""
    by = {(t, i): d for t, _, i, _, d in parts}
    if (T_OBJM, 1) not in by:
        return False
    om = read_objm(by[T_OBJM, 1])
    for i, t in ((i, t) for i, _ in om["pairs"] for t in STATES if (t, i) in by):   # (2284: a door's lead is an XMTO in every one of the game's)
        d = by[t, i]
        if i <= len(om["table"]) and om["table"][i - 1] == NEW_SLOT and b"bookcase" not in by.get((T_OBJECT, i), b"").lower() and not ARCHWAY.search(_model(by.get((T_OBJECT, i), b""))):
            try:
                st = read_state(d, om["version"])
            except Bad:
                continue
            if (_lead_of(t, d, om["version"], i) if t == T_XMTO else field(d, st, F_LEAD)) == i and field(d, st, F_WALLS) & 0xFF == 4:
                return True
    return False


def place_things(parts, things, multi=False, tiles=None):
    """The lot's parts with things copied in. parts: the made lot's (type, group, instance, instance-high, bytes);
    things: [{"src": a shipped bin lot's parts, "lead": its set's lead id there, "x", "y" (the lead's tile), "level",
    "direction"}]. Each is checked: offered (offers, with multi), every part on the lot and on a tile no other thing
    takes, a door or window with a wall on the edge (WALL_EDGE) of each part on the lead's side of it, a thing with
    no wall between its parts, a bath (END_WALL) with a wall across one of its ends, at most MAX_THINGS. Each part goes to the lead's tile plus its offset turned with the
    lead (r36); only the lead's object (OBJT) record is copied, and of each id's state records only the live one
    (offers, with tiles). Bad, in words for the player, if any isn't."""
    from studio import lotwalls
    if not things:
        return list(parts)
    if len(things) > MAX_THINGS:
        raise Bad("a lot can have at most %d things from the Lot maker" % MAX_THINGS)
    out = list(parts)
    at = {(t, i): n for n, (t, _, i, _, _) in enumerate(out)}
    try:
        om = read_objm(out[at[(T_OBJM, 1)]][4])
        ot_n = next(n for n, p in enumerate(out) if p[0] == T_OBJT)
        arrays = {i: lotwalls.read_array(out[at[(T_ARRAY, i)]][4]) for i in (0, 1, 9, 0xC)}
        raised = _raised(lotwalls.read_array(out[at[(T_ARRAY, 0x14)]][4])) if (T_ARRAY, 0x14) in at else set()
    except (KeyError, StopIteration, lotwalls.Bad):
        raise Bad("the game's lot template isn't one the tracker knows") from None
    ot = read_objt(out[ot_n][4])
    version = om["version"]
    taken = {p[0] for p in om["pairs"]} | {i & 0xFFFF for t, _, i, _, _ in out if t in STATES + (T_OBJECT,)}
    next_id = max(taken | {0}) + 1
    by_guid = {g: i for g, i, _ in ot["entries"]}
    next_def = max([i for _, i, _ in ot["entries"]] + [-1]) + 1
    walls, used, offered = _wall_edges(out), set(), {}
    cells, heights, rooms = arrays[0xC], arrays[1], arrays[9]
    for n, th in enumerate(things):
        src = th["src"]
        key = id(src)
        if key not in offered:
            offered[key] = (offers(src, multi, tiles), _lot_records(src))
        offer, by = offered[key]
        o = offer.get(th["lead"])
        if not o:
            raise Bad("thing %d isn't one the Lot maker can copy" % (n + 1))
        direction, level, tx, ty = th["direction"], th["level"], th["x"], th["y"]
        if direction not in DIRECTIONS:
            raise Bad("thing %d faces a way the game doesn't" % (n + 1))
        if not 0 <= level < cells["levels"] - 1:   # (the last level is the ceiling: no storey stands there, audit 20 Dec)
            raise Bad("thing %d is on a storey the lot doesn't have" % (n + 1))
        src_om = read_objm(by[(T_OBJM, 1)])
        src_ot = read_objt(next(d for (t, _), d in by.items() if t == T_OBJT))
        src_live, src_defs = dict(src_om["pairs"]), {i: (g, raw) for g, i, raw in src_ot["entries"]}
        steps = (direction - o["direction"]) // 2
        spots = [(tx + dx, ty + dy) for dx, dy in (turn_offset(px, py_, steps) for px, py_ in o["parts"])]
        ups = o["storeys"]
        if o["kind"] == "stairs":
            if level < (1 if raised else 0) or cells["levels"] < level + 3:
                raise Bad("stairs need a storey above them")
            why = lotstairs.why_not(o["stairs"], tx, ty, direction, level, lambda lv, a, b: _floored(arrays[0], lv, a, b), walls, lots.STREET)
            if why:
                raise Bad("stairs %d can't go there: %s" % (n + 1, why))
        if o["kind"] in ("door", "window"):   # (each part on the lead's side of the wall has the wall on its edge)
            ex, across = WALL_EDGE[direction], (0 if direction in (0, 4) else 1)   # (the wall runs along x for 2 and 6)
            for x, y in spots:
                if (x, y)[across] == (tx, ty)[across] and (level, (x + ex[0], y + ex[1]), (x + ex[2], y + ex[3])) not in walls:
                    raise Bad("%s %d isn't on a wall" % ("door" if o["kind"] == "door" else "window", n + 1))
        elif o["kind"] != "stairs":
            for x, y in spots:
                for x2, y2 in ((x + 1, y), (x, y + 1)):
                    if (x2, y2) in spots and (level, (x2, y2), (x2 + (x2 == x), y2 + (y2 == y))) in walls:
                        raise Bad("thing %d has a wall through it" % (n + 1))
            if END_WALL.search(o["model"]) and not _end_edges(spots, level) & walls:
                raise Bad("thing %d is a bath: it needs a wall across one of its ends, as the game places them" % (n + 1))
        ids = {}
        for old in o["ids"]:
            ids[old] = next_id
            next_id += 1
        if next_id > 32767:
            raise Bad("the lot has too many things")
        defs = {}
        for old in o["ids"]:
            di = src_live[old]
            g, raw = src_defs[di]
            if g not in by_guid:
                e = bytearray(raw)
                struct.pack_into("<H", e, 24, next_def)
                ot["entries"].append((g, next_def, bytes(e)))
                by_guid[g] = next_def
                next_def += 1
            defs[di] = by_guid[g]
        mine = []
        own = [src_om["table"][i - 1] if i <= len(src_om["table"]) else NEW_SLOT for i in o["ids"]]
        times = dict(zip(o["ids"], own)) if o["kind"] == "door" and wakes(own) else {}
        for old, (x, y), up in zip(o["ids"], spots, ups):
            level = th["level"] + up
            t = o["records"][old]
            d = by[(t, old)]
            if (level, x, y) in used:
                raise Bad("thing %d is on a tile another thing takes" % (n + 1))
            if o["kind"] != "stairs" and not (_wall_stands(arrays[0], level, spots, raised) if o["kind"] in ("door", "window")
                                              else _stands(arrays[0], level, x, y, raised)):
                raise Bad("thing %d isn't on a tile it can stand on (the street, or upstairs without a floor)" % (n + 1))
            c = _cell(cells, level, x, y)
            if struct.unpack_from("<I", cells["cells"][c])[0]:
                raise Bad("thing %d is on a tile the lot already has something on" % (n + 1))
            used.add((level, x, y))
            room = struct.unpack_from("<H", rooms["cells"][_cell(rooms, level, x, y)])[0]
            z = struct.unpack_from("<f", heights["cells"][_cell(heights, level, x, y)])[0]
            new = ids[old]
            state = copy_state(d, src_om["version"], version, ids, defs, (x + 0.5, y + 0.5, level),
                               direction, room, ids[o["ids"][0]], t == T_XMTO, (x - tx, y - ty))
            if th.get("value") is not None:   # (8.45: as new, its catalogue price on its lead and none on its other tiles, r56)
                state = with_value(state, version, th["value"] if old == o["ids"][0] else 0)
            out.append((t, 0xFFFFFFFF, new, 0, state))
            if old == o["ids"][0]:   # (only the lead has an object record: a part's is a dead object's leftover, r36)
                out.append((T_OBJECT, 0xFFFFFFFF, new, 0, copy_object(by[(T_OBJECT, old)], x + 0.5, y + 0.5, z, direction)))
            mine.append((new, defs[src_live[old]]))
            if len(om["table"]) < new:
                om["table"] += [0] * (new - len(om["table"]))
            om["table"][new - 1] = times.get(old, NEW_SLOT)
            k = struct.unpack_from("<I", cells["cells"][c])[0]
            cells["cells"][c] = struct.pack("<I", k + 1) + cells["cells"][c][4:] + struct.pack("<I", new)
        # (r99, 20 Dec: the game lists a set's parts before its lead, highest id first, lead last, as 6,909 of the
        # 7,065 door parts in the Legacy copy's 276 lots are; 8.23 and 8.24 wrote the lead first, and a script that
        # walks a lot's doors in this order on saving (College - Dorm Room - Is Sim X's?) went round for ever on
        # B2's door with a Sim on the lot, so the game stopped answering)
        om["pairs"].extend(sorted(mine, reverse=True))
    p = out[at[(T_OBJM, 1)]]
    out[at[(T_OBJM, 1)]] = p[:4] + (objm_bytes(om),)
    out[ot_n] = out[ot_n][:4] + (objt_bytes(ot),)
    p = out[at[(T_ARRAY, 0xC)]]
    out[at[(T_ARRAY, 0xC)]] = p[:4] + (lotwalls.array_bytes(cells),)
    return out


def _stairs_right(parts, lead, direction, floors, edges, home=0):
    """(the checker's own reading of straight stairs, nothing here calls place_things or its helpers) Nine parts in a
    line from the ground floor to the storey above, that storey open over tiles 1 to 3 and floored at 4, with no wall
    crossing between two of them on either storey. home: the level they start on, 0 on the ground; above it every tile
    under them is floored."""
    from studio import lots
    if direction not in DIRECTIONS or _level(lead) != home + 1 or floors["levels"] < home + 3:
        return False
    way = {4: (1, 0), 2: (0, 1), 0: (-1, 0), 6: (0, -1)}[direction]
    ly, lx = (int(v) for v in struct.unpack_from("<ff", lead, 80))
    got = sorted((_level(p) - 1, int(struct.unpack_from("<f", p, 84)[0]), int(struct.unpack_from("<f", p, 80)[0])) for p in parts)
    tile = lambda k: (lx + k * way[0], ly + k * way[1])
    if got != sorted([(home,) + tile(k) for k in range(-1, 4)] + [(home + 1,) + tile(k) for k in range(1, 5)]):
        return False
    n = floors["w"] * floors["h"]
    empty = bytes(len(floors["cells"][0]))
    for k in range(-1, 5):
        x, y = tile(k)
        if not (lots.STREET <= x < floors["w"] and 0 <= y < floors["h"]):
            return False
        if k >= 1 and (floors["cells"][(home + 1) * n + x * floors["h"] + y] == empty) != (k < 4):
            return False
        if home and k < 4 and floors["cells"][home * n + x * floors["h"] + y] == empty:
            return False
    for lv, ks in ((home, range(-1, 3)), (home + 1, range(1, 4))):
        for k in ks:
            (x, y), (x2, y2) = sorted((tile(k), tile(k + 1)))
            if (lv, (x2, y2), (x2, y2 + 1) if x2 > x else (x2 + 1, y2)) in edges:
                return False
    return True


def strip_things(got, src):
    """(got without the things copied in, the things' record keys) for the lot checker (cc_check._check_lot), or
    Bad. got and src: {(type, group, instance, instance-high): bytes} of the made lot and its template. Read on its
    own terms, nothing here calls place_things: ObjM 1 and objt are the template's with pairs, slots and entries added
    as place_things adds them; every new id has one OBJT and one state record, which read whole, name their own id,
    a lead in their own set (field 19, and an XMTO's last i16), only their own set and definitions in their thread,
    stand on a tile's middle on a level the lot has, face as their quaternion turns, carry their tile's room, and are
    in that tile's object list (array 0xC) after the template's own; a door or window has its wall, and a bath
    (END_WALL) a wall across one of its ends."""
    from studio import lotwalls
    G = 0xFFFFFFFF
    k_om, k_ot = (T_OBJM, G, 1, 0), next((k for k in src if k[0] == T_OBJT), None)
    k_c = (T_ARRAY, G, 0xC, 0)
    if k_om not in src or k_ot is None or k_om not in got or k_ot not in got:
        return dict(got), []
    if got[k_om] == src[k_om] and got[k_ot] == src[k_ot] and not [k for k in got if k not in src and k[0] in STATES + (T_OBJECT,)]:
        return dict(got), []
    bad = lambda why: Bad("a thing copied in isn't as the Lot maker copies it: " + why)
    mine, theirs = read_objm(got[k_om]), read_objm(src[k_om])
    n0 = len(theirs["pairs"])
    new = mine["pairs"][n0:]
    if mine["head"] != theirs["head"] or mine["rest"] != theirs["rest"] or mine["pairs"][:n0] != theirs["pairs"] or not new:
        raise bad("the object list changes more than its new things")
    old_ids = {p[0] for p in theirs["pairs"]} | {k[2] & 0xFFFF for k in src if k[0] in STATES + (T_OBJECT,)}
    ids = [p[0] for p in new]
    if len(set(ids)) != len(ids) or min(ids) <= max(old_ids | {0}) or max(ids) > 32767:
        raise bad("their ids clash")
    table = list(theirs["table"]) + [0] * max(0, len(mine["table"]) - len(theirs["table"]))
    if len(table) < max(ids) or len(mine["table"]) != len(table):
        raise bad("the object table isn't the template's with a slot for each")
    timed = {i for i in ids if mine["table"][i - 1] != NEW_SLOT}   # (doors only, looked at once their leads are read)
    for i in ids:
        table[i - 1] = mine["table"][i - 1] if i in timed else NEW_SLOT
    if mine["table"] != table:
        raise bad("the object table isn't the template's with a slot for each")
    to, tt = read_objt(got[k_ot]), read_objt(src[k_ot])
    e0 = len(tt["entries"])
    if to["head"] != tt["head"] or to["tail"] != tt["tail"] or to["entries"][:e0] != tt["entries"]:
        raise bad("the definitions list changes more than its new definitions")
    first = max([i for _, i, _ in tt["entries"]] + [-1]) + 1
    added = to["entries"][e0:]
    if [i for _, i, _ in added] != list(range(first, first + len(added))) or \
            len({g for g, _, _ in to["entries"]}) != len(to["entries"]):
        raise bad("a definition is added twice or out of order")
    defs = {i for _, i, _ in to["entries"]}
    pair = dict(new)
    if any(d not in defs for d in pair.values()):
        raise bad("one names a definition the lot doesn't have")
    keys = [k for k in got if k not in src and k[0] in STATES + (T_OBJECT,)]   # (any other new part: the checker's own rules)
    states = {k[2]: (k, got[k]) for k in keys if k[0] in STATES}
    objects = {k[2]: got[k] for k in keys if k[0] == T_OBJECT}
    if sorted(states) != sorted(ids) or len(states) != len([k for k in keys if k[0] in STATES]):
        raise bad("each needs one state record")
    try:
        leads = {i: field(states[i][1], read_state(states[i][1], mine["version"]), F_LEAD) for i in ids}
    except Bad:
        raise bad("one's state doesn't read") from None
    for lead in {leads[i] for i in timed}:
        group = [i for i in ids if leads[i] == lead]
        if lead not in states or field(states[lead][1], read_state(states[lead][1], mine["version"]), F_WALLS) & 0xFF != 4 \
                or not wakes([mine["table"][i - 1] for i in group]):
            raise bad("a slot in the object table is timed as only a door's is")
    if sorted(objects) != sorted({i for i in ids if leads[i] == i}) or len(keys) != len(ids) + len(objects) \
            or any(k[1] != G or k[3] != 0 for k in keys):
        raise bad("each needs one state record, and only a lead an object record")
    pos = {i: n for n, i in enumerate(ids)}   # (r99: a set's parts before its lead, as the game lists most of them)
    if any(pos[i] > pos[leads[i]] for i in ids if leads[i] != i and leads[i] in pos):
        raise bad("a part is listed after its lead, which can stop the game answering when it saves")
    cells = lotwalls.read_array(got[k_c]) if k_c in got else None
    rooms = lotwalls.read_array(got[(T_ARRAY, G, 9, 0)]) if (T_ARRAY, G, 9, 0) in got else None
    floors = lotwalls.read_array(got[(T_ARRAY, G, 0, 0)]) if (T_ARRAY, G, 0, 0) in got else None
    if not cells or not rooms or not floors:
        raise bad("the lot's tile arrays are missing")
    raised = _raised(lotwalls.read_array(got[(T_ARRAY, G, 0x14, 0)])) if (T_ARRAY, G, 0x14, 0) in got else set()
    edges = _wall_edges([(k[0], k[1], k[2], k[3], v) for k, v in got.items()])
    want = {}
    for i in ids:
        (k, d), o = states[i], objects.get(i)
        st = read_state(d, mine["version"])
        lead = field(d, st, F_LEAD)
        if field(d, st, F_ID) != i or lead not in pair or field(states[lead][1], read_state(states[lead][1], mine["version"]), F_LEAD) != lead:
            raise bad("one doesn't name itself and its lead")
        if k[0] == T_XMTO and _h(d, len(d) - 2) != lead:
            raise bad("a part doesn't name its lead at its end")
        group = {j for j in ids if leads[j] == lead}
        if len(group) > (MOST_PARTS if not STAIRS.search(_model(objects[lead])) else 26):
            raise bad("one has too many parts")
        if k[0] == T_XMTO:   # (r36: the six i32 before the lead start with the part's offset from it, (dy, dx, dlevel))
            ly, lx = struct.unpack_from("<ff", states[lead][1], 80)
            py_, px = struct.unpack_from("<ff", d, 80)
            if struct.unpack_from("<iii", d, len(d) - 26) != (round(py_ - ly), round(px - lx), _level(d) - _level(states[lead][1])) \
                    or abs(px - lx) > 4 or abs(py_ - ly) > 4:
                raise bad("a part isn't where its record says")
        if lead != i and (k[0] != T_XMTO or field(d, st, F_DIRECTION) != field(states[lead][1], read_state(states[lead][1], mine["version"]), F_DIRECTION)):
            raise bad("a part isn't as its lead")
        own = {pair[j] for j in group}   # (any reading: a copy's new ids can make a wrong one fit as well, read_states)
        if not any(all(fr["lead"] in {0} | group and _h(d, fr["defi_at"]) in own and all(v in {0} | group for v in _frame_ids(d, fr))
                       for fr in r["frames"]) and all(v in group for v in _ends(d, r)) for r in read_states(d, mine["version"])):
            raise bad("one's thread names something outside it")
        t = st["data"] + 2 * st["nf"] + 16
        if thread_pad(mine["version"]) is None or any(d[t + THREAD_AT:t + THREAD_AT + thread_pad(mine["version"])]):
            raise bad("one's thread doesn't start as the lot's version lays it out")
        y, x, lv = struct.unpack_from("<ffi", d, 80)
        if x % 1 != 0.5 or y % 1 != 0.5 or not 1 <= lv < cells["levels"]:   # (lv is the level + 1: never the ceiling)
            raise bad("one isn't in the middle of a tile on the lot")
        direction = field(d, st, F_DIRECTION)
        if STAIRS.search(_model(objects[lead])):   # (looked at whole, at its lead)
            home, name = max(_level(d) - 1, 1 if raised else 0), _model(objects[lead])
            where = lambda s: (_level(s) - 1, int(struct.unpack_from("<f", s, 84)[0]), int(struct.unpack_from("<f", s, 80)[0]))
            if lead == i and not (_stairs_right([states[j][1] for j in sorted(group)], d, direction, floors, edges, home) if name.startswith("staircasestraight")
                                  else floors["levels"] >= home + 3 and lotstairs.right(
                                      name, [where(d)] + [where(states[j][1]) for j in sorted(group) if j != i], direction, home,
                                      lambda lv, a, b: _floored(floors, lv, a, b), edges, lots.STREET, (floors["w"], floors["h"]))):
                raise bad("stairs aren't whole, clear of floors and walls, and up to a floor")
        elif lv != _level(states[lead][1]):
            raise bad("a part is on another storey than the rest")
        elif not (_wall_stands(floors, lv - 1, [(int(struct.unpack_from("<f", states[j][1], 84)[0]), int(struct.unpack_from("<f", states[j][1], 80)[0]))
                                                for j in sorted(group)], raised)
                  if field(states[lead][1], read_state(states[lead][1], mine["version"]), F_WALLS) & 0xFF in (4, 164)
                  else _stands(floors, lv - 1, int(x), int(y), raised)):
            raise bad("one isn't on a tile it can stand on")
        if direction not in DIRECTIONS:
            raise bad("one doesn't face the way its turn says")
        if o is not None:
            place, second = object_places(o)
            p = struct.unpack_from("<7f", o, place)
            if (p[0], p[1]) != (x, y):
                raise bad("one isn't in the middle of a tile on the lot")
            if any(abs(a - b) > 1e-6 for a, b in zip(p[3:], turn_quat(direction))):
                raise bad("one doesn't face the way its turn says")
            if second is not None and struct.unpack_from("<7f", o, second) != p:
                raise bad("one's second place isn't its first")
            if any(v != p for _, v in _place_runs(o)):
                raise bad("one keeps another place as well as its own")
        tx, ty, level = int(x), int(y), lv - 1
        if field(d, st, F_ROOM) != struct.unpack_from("<H", rooms["cells"][_cell(rooms, level, tx, ty)])[0]:
            raise bad("one doesn't carry its tile's room")
        if field(d, st, F_WALLS) in (4, 164) and lead == i:
            ex = WALL_EDGE[direction]
            if (level, (tx + ex[0], ty + ex[1]), (tx + ex[2], ty + ex[3])) not in edges:
                raise bad("a door or window isn't on a wall")
        if o is not None and END_WALL.search(_model(o)):
            spots = [(int(struct.unpack_from("<f", states[j][1], 84)[0]), int(struct.unpack_from("<f", states[j][1], 80)[0]))
                     for j in group]
            if not _end_edges(spots, level) & edges:
                raise bad("a bath has no wall across either end")
        want.setdefault(_cell(cells, level, tx, ty), []).append(i)
    out = dict(got)
    for c, on in want.items():
        raw = cells["cells"][c]
        k, = struct.unpack_from("<I", raw)
        have = list(struct.unpack_from("<%dI" % k, raw, 4))
        if k < len(on) or have[k - len(on):] != on:
            raise bad("one isn't in its tile's object list")
        cells["cells"][c] = struct.pack("<I", k - len(on)) + raw[4:4 + 4 * (k - len(on))]
    out[k_c] = lotwalls.array_bytes(cells)
    out[k_om], out[k_ot] = src[k_om], src[k_ot]
    for k in keys:
        del out[k]
    return out, keys
