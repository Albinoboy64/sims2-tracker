# Sims 2 Tracker Studio's server: Lot check, Lot history and the records of a lot's objects.
# One of the files studio/studio_server.py runs into its own namespace, in the order of SERVER_PARTS, so every
# name here is still studio_server.<name>, as it was before the server was split into parts (8.30).

# ---------------------------------------------------------------- the things on a lot (0.83, the plan's 13c)
# Each placed object has a record (0xFA1C39F7, "cObject": OpenTS2 and the step 13 notes) with its model's name, the
# materials it's dressed in (its recolour: material, then the mesh group it's for), and where it stands on the lot
# (x, y, z in metres from the lot's corner, the same space as the lot's own model, then a quaternion x, y, z, w).
# The model is the game's own piece by that name (the Objects packages' index, as furniture is drawn), its shadows
# and lower-detail copies left out. Custom objects aren't in that index yet, so they're counted and left out.
LOT_TRIS = 250000       # (at most this many triangles of objects on one lot: a big community lot stays drawable)
LOT_OBJ_SKIP = re.compile(r"^(|null|nomodel|nullmodel|.*marker|.*controller|.*portal.*|.*emitter.*|.*effectsholder|stepoverobject|groupconversation.*)$")   # (the game's invisible helpers)


def _s7(d, o):
    """A 7-bit-length string at o (WDB style): (text, the offset after it). ValueError past the end."""
    n = sh = 0
    while True:
        if o >= len(d) or sh > 28:
            raise ValueError("cut short")
        b = d[o]
        o += 1
        n |= (b & 0x7F) << sh
        sh += 7
        if b < 0x80:
            break
    if o + n > len(d):
        raise ValueError("cut short")
    return d[o:o + n].decode("latin1"), o + n


# (Phase 6 extra) Lot check: each lot in a neighbourhood, for things the player would want to know before playing it.
# - Custom content it needs that's missing: placed things whose model is in neither the game nor Downloads (the game
#   leaves them out, or shows an error box when the lot loads).
# - How busy it is: its placed things, and the busiest of the neighbourhood (three times the middle lot's count, and at
#   least LOT_BUSY), since every placed thing's model and textures stay in memory while the lot is open.
# - Crashes on it, from the game's own crash reports (stability.py), and which of those were near its memory limit.
# - Rooms Sims can't reach (lot_reach), with the things in them.
LOT_CHECK_GAME_MADE = re.compile(r"staircasemodular|(?:a[fmu]|c[fmu]|e[fmu]|p[fmu]|t[fmu]|y[fmu])?accessory")
LOT_BUSY = 800   # (16 Dec: at 400 and twice the middle, 6 to 11 lots of each shipped neighbourhood were called busy;
# 17 Dec, leftover records left out (lot_leftovers): the busiest shipped lot has 698 things, so none is called busy)
LOT_CHECK_CRASHES = 200   # (newest crash reports read)


# (Phase 6 extra) Can Sims reach every room? Research r21's recipe, on the lot's own records (nothing is saved per lot:
# the game links rooms as it loads them). Areas are (level, room) from the room map (c3DArray instance 9, four u16 room
# numbers a tile, one per quarter, laid as the floor tiles are); room 0 is outside on each level. Joined by:
# - doors, archways, gates and secret bookcases (models door*, arch*, *gate*, bookcasesecret*): the tile they stand on
#   and the ones before and behind it along their yaw (0: -y, 90: +x, 180: +y, 270: -x; 1,915 doors on the Legacy copy
#   face the room they open into; a secret bookcase faces its own);
# - "Connected Arch" markers: their tile and the four round it;
# - modular stairs: from each "Portal - A" piece (a step below the floor it reaches) down its line of steps, a quarter
#   tile and 0.1875 m apart, to the lowest (an End stands on the floor below), joining the tiles past each end;
# - straight object stairs (staircasestraight*, r66): the room under the Lo Pad to the room under the Hi Pad a storey up;
# - other one-piece stairs (spiral and the like; most parts without a record): the base's rooms to every room a storey
#   up within 5 tiles, which errs towards reachable.
# "Route - Step Over" helpers are left out: the engine puts one on a thing Sims may walk over (a garden spotlight),
# within its own tile, and it joins no rooms (r21, settled 16 Dec).
# The walk starts at the arrival point ("Portal - Pedestrian") and the ground floor's room 0. Elevators (no shipped
# lot has one) and a live portal with no step under it aren't followed, so a lot with them and a shut room isn't
# judged; with none shut it is, since a crossing not followed can only make rooms look shut. A pool's water is its own
# room on level -1 (r65), and level -1 is only ever a pool's: its rooms aren't said (a pool with no ladder traps Sims,
# which isn't this check's business), so ladders and diving boards needn't be followed. A lot file with no records at
# all is an empty lot (r65: F001 Lot 1, N002 Lot 32's "188 Road to Nowhere"): nothing shut. Only rooms with a floor laid
# in most of their tiles count (planters and fenced beds have none), and only things Sims use (LOT_REACH_NO_USE
# leaves out decor, plants, lights, chimneys, windows and doors, and sectional sofas and booths, which r21 leaves
# out), nor rooms under 2 tiles. On the Legacy copy's 142 shipped lots (16 Dec 2026), as written: none has a shut room
# said; 4 aren't judged (2 with pools, 1 with stairs this doesn't follow, 1 whose room map doesn't read). On all 278
# lots of its 8 neighbourhoods: 2 said, both in Belladonna Cove and both worth a look in the game (Lot 22's upstairs
# kitchen has no door or arch at its height; Lot 42's playground is fenced with no gate), so the page says "may not".
# In the game (17 Dec) Lot 22 had no upstairs kitchen: its fridge and counter were leftover records (lot_leftovers),
# now left out. Lot 42's sandpit is edged with Flowerbed "Malabar" Natural Bamboo Fence, which the catalogue says Sims
# may walk over (walk_over_fences): with those joined, none of the 276 lots has a shut room said.
# With pools judged and empty lots read as empty (r65), and E001 Lot 130's leftover stair top and wall masks left
# out, all 276 are judged and 2 have a room said, both true: no stairs reach the second floor of N001 Lot 82 (a tower
# room with one dining chair) or N002 Lot 31 (a trash can).
LOT_REACH_NO_USE = re.compile(r"staircase|stair|window|door|arch|chimney|plant|shrub|flower|tree|bush|hedge|lighting|lamp|light|"
                              r"fence|column|painting|picture|poster|mirror|sculpture|statue|rug|curtain|blind|deco|vase|clock|"
                              r"wall|roof|counterisland|sofasectional|booth|chinamask")
LOT_REACH_UNSURE = re.compile(r".*elevator")
LOT_OBJT_NAME = re.compile(rb"([ -~]{3,80})_objt")
LOT_STEP, LOT_RISE = 0.25, 0.1875


def _lot_rooms(pkg):
    """(w, h, levels, room numbers: four a tile) of a lot's room map, first level -1 as lot_tiles; None if unread."""
    for e in pkg.of_type(0x2A51171B):
        if e[2] != 9:
            continue
        d = pkg.data(e)
        k = d.find(b"\x08c3DArray")
        if k < 0:
            return None
        try:
            w, h, dep = struct.unpack_from("<3I", d, k + 9)
            if not (1 <= w <= 300 and 1 <= h <= 300 and 1 <= dep <= LOT_LEVELS_MAX):
                return None
            return _from_level_minus_one(pkg, w, h, dep, struct.unpack_from("<%dH" % (w * h * dep * 4), d, k + 21), 4, True)
        except struct.error:
            return None
    return None


def _floor_word(z):
    """Where a height is, as the page says it: "on the ground floor", "in the basement"."""
    n = round(z / 3.0)   # (a foundation's 0.75 m is still the ground floor)
    names = ("ground", "first", "second", "third", "fourth", "fifth")
    return "in the basement" if n < 0 else "on the %s floor" % names[n] if n < len(names) else "%d floors up" % n


def lot_leftovers(pkg, ids):
    """The object ids (an object record's instance, low 16 bits) among `ids` whose object records the game doesn't
    use: an id not in the lot's object list (ObjM), or one the list gives to a part of a set whose lead's record is
    another model. (17 Dec sitting, S14: Desprit Deals' Lot 22 keeps records of a fridge, a counter and a TV at
    upstairs height, but their ids now belong to parts of a breakdance mat at the back of the lot, and the game shows
    none of them.) lot_health leaves these out of its count, the missing custom content and the things named in shut
    rooms (research r60 found the same records), but doors and stairs still use every record: on the 276 Legacy lots
    (17 Dec) leaving leftovers out of the crossings too changed 9 other lots' answers. r60's own test (an id in the
    object list, within a tile of a tile the tile lists give it) keeps a few parts this drops, such as N002 Lot 59's
    "dining table" that is a curtain's part; with both, the answers are this one's."""
    from studio import lotthings
    by = {}
    for e in pkg.entries:
        if e[0] in lotthings.STATES:
            by.setdefault((e[0], e[2] & 0xFFFF), pkg.data(e))
    try:
        objm = next((pkg.data(e) for e in pkg.of_type(lotthings.T_OBJM) if e[2] == 1), None)
        if objm is None:
            return set()
        om = lotthings.read_objm(objm)
    except lotthings.Bad:
        return set()
    live = dict(om["pairs"])
    out = set()
    for i, m in ids.items():
        if i not in live:
            out.add(i)
            continue
        got = lotthings._state_of(by, i)
        if not got:
            continue
        t, d = got
        try:
            st = lotthings.read_state(d, om["version"])
        except lotthings.Bad:
            continue
        lead = (lotthings._h(d, len(d) - 2) if t == lotthings.T_XMTO else lotthings.field(d, st, lotthings.F_LEAD)) or i
        if lead != i and lead in ids and ids[lead] != m:
            out.add(i)
    return out


def _walk_over_edges(pkg, kinds):
    """[(level as lot_tiles counts them, (x0, y0), (x1, y1))] of the lot's fence pieces Sims step over: walls of the
    placement graph (instance 5, the one the room map is made from) whose kind in the wall layer is a GUID in kinds."""
    if not kinds:
        return []
    from studio import lotwalls
    try:
        g = next((lotwalls.read_graph(pkg.data(e)) for e in pkg.of_type(lotwalls.T_GRAPH) if e[2] == 5), None)
        lay = next((lotwalls.read_layer(pkg.data(e)) for e in pkg.of_type(lotwalls.T_LAYER) if e[2] == lotwalls.LAYER), None)
    except lotwalls.Bad:
        return []
    if not g or not lay:
        return []
    kind = {r[0]: r[1] for r in lay["rows"]}
    nodes = {n[0]: n for n in g["nodes"]}
    out = []
    for w in g["walls"]:
        a, b = nodes.get(w[1]), nodes.get(w[3])
        if a and b and kind.get(w[0]) in kinds:
            out.append((a[3] + 1, (a[1], a[2]), (b[1], b[2])))
    return out


def lot_reach(pkg, recs, named=None, walk_over=()):
    """{"judged": True, "shut": [[where ("on the first floor"), [up to 8 thing labels], how many]]} for the rooms with things Sims use that they can't walk
    to; {"judged": False, "why"} where the lot has crossings this doesn't follow or its maps don't read. recs: the
    lot's placed things as (model, objt name, (x, y, z), (qx, qy, qz, qw)); named: those of them a shut room's things
    are taken from (all of recs if None: lot_health leaves out lot_leftovers), and only their stair tops leave a lot
    unjudged; walk_over: the GUIDs of fences Sims step over (walk_over_fences), whose pieces join the rooms either side."""
    if not pkg.entries:   # (an empty lot: its file holds nothing, as the game's own empty templates)
        return {"judged": True, "shut": []}
    live = set(recs if named is None else named)
    R, L, T = _lot_rooms(pkg), lot_levels(pkg), lot_tiles(pkg)
    if not R or not L or not T:
        return {"judged": False, "why": "its room map doesn't read"}
    w, h, dep, rooms = R
    lw, lh, ldep, heights = L
    tw, th, tdep, tiles = T

    def tile_rooms(lv, x, y):
        if not (0 <= lv < dep and 0 <= x < w and 0 <= y < h):
            return set()
        i = (lv * w * h + x * h + y) * 4
        return set(rooms[i:i + 4])

    def level_at(x, y, z):   # (the highest level whose floor there is at or below z: a level added under the ground
        x, y = min(max(int(x), 0), lw - 2), min(max(int(y), 0), lh - 2)   # has the ground's own heights)
        best = 0
        for lv in range(min(dep, ldep)):
            b = lv * lw * lh
            if sum(heights[b + (x + a) * lh + y + c] for a in (0, 1) for c in (0, 1)) / 4 <= z + 0.1:
                best = lv
        return best
    link, starts, unsure = {}, {(1, 0)}, []   # (level 1 is the ground floor: the tables start at -1)

    def join(lv_a, ra, lv_b, rb):
        for a in ra:
            for b in rb:
                link.setdefault((lv_a, a), set()).add((lv_b, b))
                link.setdefault((lv_b, b), set()).add((lv_a, a))
    face = {0: (0, -1), 90: (1, 0), 180: (0, 1), 270: (-1, 0)}
    tile = lambda v: int(math.floor(v))
    for lv, (x0, y0), (x1, y1) in _walk_over_edges(pkg, walk_over):   # (a fence Sims step over joins its two sides)
        n = max(1, int(round(max(abs(x1 - x0), abs(y1 - y0)))))
        for k in range(n):
            mx, my = x0 + (x1 - x0) * (k + 0.5) / n, y0 + (y1 - y0) * (k + 0.5) / n
            if x0 == x1:
                sides = [(int(round(mx)) - 1, tile(my)), (int(round(mx)), tile(my))]
            elif y0 == y1:
                sides = [(tile(mx), int(round(my)) - 1), (tile(mx), int(round(my)))]
            else:   # (a diagonal piece runs through one tile, across its quarters)
                sides = [(tile(mx), tile(my))] * 2
            both = tile_rooms(lv, *sides[0]) | tile_rooms(lv, *sides[1])
            join(lv, both, lv, both)
    for model, objt, (x, y, z), q in recs:
        lv = level_at(x, y, z)
        tx, ty = tile(x), tile(y)
        if model.startswith(("door", "arch", "bookcasesecret")) or "gate" in model:   # (a secret bookcase is a door too)
            qx, qy, qz, qw = q
            yaw = int(round(math.degrees(math.atan2(2 * (qw * qz + qx * qy), 1 - 2 * (qy * qy + qz * qz))) / 90.0)) * 90 % 360
            dx, dy = face[yaw]
            for k in (1, -1):   # (both ways: a secret bookcase faces into its own room, with the way through behind it)
                join(lv, tile_rooms(lv, tx, ty), lv, tile_rooms(lv, tx + k * dx, ty + k * dy))
        elif "Connected Arch" in objt or "Connect Arch" in objt:
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                join(lv, tile_rooms(lv, tx, ty), lv, tile_rooms(lv, tx + dx, ty + dy))
        elif objt.endswith("Portal - Pedestrian"):
            starts |= {(lv, r) for r in tile_rooms(lv, tx, ty)}
        elif model.startswith("staircasestraight") and "Lo 0,4" in objt:
            # (research r66) a straight object stair is 1 x 6, its "Lo" parts on this level and "Hi" parts one up, a
            # Pad at each end; only its lead, "Lo 0,4", has a place. Up the stairs is the way a door faces, reversed
            # (N003 Lot 45, yaw 0: lead (11.5, 21.5), Lo 0,5 Pad (11.5, 20.5) on the ground, Hi 0,0 Pad (11.5, 25.5)
            # a storey up), so the Lo Pad is a tile back and the Hi Pad four on.
            qx, qy, qz, qw = q
            yaw = int(round(math.degrees(math.atan2(2 * (qw * qz + qx * qy), 1 - 2 * (qy * qy + qz * qz))) / 90.0)) * 90 % 360
            ux, uy = -face[yaw][0], -face[yaw][1]
            join(lv, tile_rooms(lv, tile(x - ux), tile(y - uy)), lv + 1, tile_rooms(lv + 1, tile(x + 4 * ux), tile(y + 4 * uy)))
        elif model.startswith("stair") and not model.startswith("staircasemodular"):
            near = set().union(*(tile_rooms(lv, tx + a, ty + b) for a in (-1, 0, 1) for b in (-1, 0, 1)))
            up = set().union(*(tile_rooms(lv + 1, tx + a, ty + b) for a in range(-5, 6) for b in range(-5, 6)))
            join(lv, near, lv + 1, up)   # (room 0 too: stacked spiral stairs pass through an open floor, E001's Lot 147)
        elif LOT_REACH_UNSURE.match(model) and (model, objt, (x, y, z), q) in live:
            unsure.append(model)
    pieces = [(x, y, z, objt, r in live) for r in recs for model, objt, (x, y, z), q in [r] if model.startswith("staircasemodular")]
    steps = [(x, y, z, o.endswith("End")) for x, y, z, o, _ in pieces if not o.endswith("Portal - A") and "Stub" not in o and "Cutout" not in o]
    at = lambda s, x, y, z: abs(s[0] - x) < 0.05 and abs(s[1] - y) < 0.05 and abs(s[2] - z) < 0.05
    for x, y, z, o, used in pieces:
        if not o.endswith("Portal - A"):
            continue
        below = [s for s in steps if abs(s[2] - (z - LOT_RISE)) < 0.05 and abs(math.hypot(s[0] - x, s[1] - y) - LOT_STEP) < 0.05]
        if not below:   # (a leftover top with no steps, E001 Lot 130's, isn't stairs at all: r65)
            if used:
                unsure.append("stairs")
            continue
        cur = below[0]
        dx, dy = round((x - cur[0]) / LOT_STEP), round((y - cur[1]) / LOT_STEP)
        for _ in range(64):
            nxt = [s for s in steps if at(s, cur[0] - dx * LOT_STEP, cur[1] - dy * LOT_STEP, cur[2] - LOT_RISE)]
            if not nxt:
                break
            cur = nxt[0]
        top = (x + dx * 0.5, y + dy * 0.5, z + LOT_RISE)   # (Portal A: a step below the floor it reaches)
        bot = (cur[0] - dx * 0.5, cur[1] - dy * 0.5, cur[2] if cur[3] else cur[2] - LOT_RISE)   # (an End stands on the floor)
        lt, lb = level_at(*top), level_at(*bot)
        join(lt, tile_rooms(lt, tile(top[0]), tile(top[1])), lb, tile_rooms(lb, tile(bot[0]), tile(bot[1])))
    seen, todo = set(starts), list(starts)
    while todo:
        for b in link.get(todo.pop(), ()):
            if b not in seen:
                seen.add(b)
                todo.append(b)
    size, floored = {}, {}
    for lv in range(min(dep, tdep)):
        for x in range(min(w, tw)):
            for y in range(min(h, th)):
                i, j = (lv * w * h + x * h + y) * 4, (lv * tw * th + x * th + y) * 4
                for qn in range(4):
                    k = (lv, rooms[i + qn])
                    size[k] = size.get(k, 0) + 1
                    if tiles[j + qn]:
                        floored[k] = floored.get(k, 0) + 1
    shut = {}
    for model, objt, (x, y, z), q in recs if named is None else named:
        if LOT_OBJ_SKIP.match(model) or LOT_REACH_NO_USE.match(model) or x == 0 and y == 0:   # (0, 0: held, not placed)
            continue
        lv = level_at(x, y, z)
        if lv == 0:   # (level -1: a pool's water, r65)
            continue
        for r in tile_rooms(lv, tile(x), tile(y)):
            k = (lv, r)
            if r and k not in seen and floored.get(k, 0) * 2 > size.get(k, 1) and size.get(k, 0) >= 8:   # (2 tiles: a nook
                # walled in by diagonal windows holds a podium used from beside it, N002's Lot 61)
                shut.setdefault(k, [z, []])[1].append(_words(model)[:40] or model[:40])
    if shut and unsure:   # (a crossing not followed can only leave rooms looking shut: with none shut, it's still judged)
        return {"judged": False, "why": "it has %s the check doesn't follow yet" % ("a lift" if any(u != "stairs" for u in unsure) else "stairs")}
    out = {}
    for k, (z, names) in sorted(shut.items()):
        out.setdefault(_floor_word(z), []).extend(names)
    return {"judged": True, "shut": [[f, sorted(set(n))[:8], len(n)] for f, n in out.items()]}


def lot_health(planner, hood_dir, crash_paths=None, walk_over=None):
    """{"lots": [{"id", "name", "things", "missing": [[label, count]], "busy", "crashes", "near_limit", "reach"}],
    "middle"} (reach: lot_reach's answer) for a
    neighbourhood's lots (those with a lot file), as lot_list orders them. crash_paths: the crash reports to read
    (stability.crash_reports' paths, newest first); None reads the game's own. walk_over: the fences Sims step over;
    None reads the game's (walk_over_fences) where the planner has the game."""
    import stability
    from dbpf import Package
    prefix = os.path.basename(os.path.normpath(hood_dir))
    view = lot_planner(planner, _hood_downloads(hood_dir))
    if walk_over is None:
        walk_over = _walk_over_with_downloads(planner, view)
    known, mats_known = set(), set()   # (every model the game or Downloads has, by its resource names, and their materials)
    for kind in ("cres", "shpe"):
        for n in view._objects().get(kind, {}):
            n = n.lower()
            known |= {n, re.sub(r"_(?:cres|shpe)$", "", n), n.split("_", 1)[0]}
    for n in view._objects().get("txmt", {}):
        mats_known.add(re.sub(r"_txmt$", "", n.lower()))
    files = _lot_files(hood_dir)
    if crash_paths is None:
        crash_paths = [p for p, _ in stability.crash_reports(discovery.user_dir_of(os.path.abspath(hood_dir)))]
    crashes = {}
    for path in crash_paths[:LOT_CHECK_CRASHES]:
        r = stability.read_crash(path)
        if r and r.get("lot") and (r.get("prefix") or "").lower() == prefix.lower():
            near = stability.crash_words(r, None, None)["near_limit"]   # (judged as the stability check judges it)
            got = crashes.setdefault(r["lot"].strip().lower(), [0, 0])
            got[0] += 1
            got[1] += near
    rows = []
    for lot in lot_list(hood_dir):
        row = {"id": lot["id"], "name": lot["name"], "things": 0, "missing": [], "busy": False, "crashes": 0, "near_limit": 0}
        try:
            pkg = Package(files[lot["id"]])
            missing, recs, rec_ids, mats = {}, [], {}, []
            for e in pkg.of_type(0xFA1C39F7):
                d = pkg.data(e)
                rec = lot_object_record(d)
                if rec:
                    m = LOT_OBJT_NAME.search(d)
                    rec_ids.setdefault(e[2] & 0xFFFF, rec[0])
                    mats.append(rec[1])
                    recs.append((rec[0], m.group(1).decode("latin1").lstrip("".join(map(chr, range(0, 10))) + ":;<=>?@").strip() if m else "", rec[2], rec[3], e[2] & 0xFFFF))
            try:   # (records the game doesn't use: not counted, nor named as missing or in shut rooms; research r60)
                gone = lot_leftovers(pkg, rec_ids)
            except (ValueError, KeyError, IndexError, struct.error):
                gone = set()
            for (model, _, _, _, oid), mat in zip(recs, mats):
                if oid in gone or LOT_OBJ_SKIP.match(model):
                    continue
                row["things"] += 1
                # (a piece the game makes as it's placed, modular stairs, or a Sim's held accessory isn't a model of
                # its own; a piece wearing the game's own materials is one of its variants, as the tech windows are)
                if model not in known and not LOT_CHECK_GAME_MADE.match(model) and not any(
                        str(m).lower() in mats_known for m in mat.values()):
                    missing[model] = missing.get(model, 0) + 1
            row["missing"] = [[_words(m)[:60] or m[:60], n] for m, n in sorted(missing.items(), key=lambda x: (-x[1], x[0]))][:40]
            row["missing_kinds"] = len(missing)
            try:
                row["reach"] = lot_reach(pkg, [r[:4] for r in recs], [r[:4] for r in recs if r[4] not in gone], walk_over)
            except (ValueError, KeyError, IndexError, struct.error) as e:   # (one odd map: the rest of the check still said)
                log.info("Studio: a lot's rooms couldn't be followed: %s", e)
                row["reach"] = {"judged": False, "why": "its room map doesn't read"}
        except (OSError, ValueError, KeyError, struct.error) as e:
            row["error"] = "Couldn't read this lot's file: %s." % why(e)
        row["crashes"], row["near_limit"] = crashes.get(lot["name"].strip().lower(), (0, 0))
        rows.append(row)
    counts = sorted(r["things"] for r in rows if "error" not in r)
    middle = counts[len(counts) // 2] if counts else 0
    for r in rows:
        r["busy"] = r["things"] >= max(LOT_BUSY, 3 * middle)
    return {"lots": rows, "middle": middle}


# (Phase 6 extra) Lot history: a lot as it was in each of the neighbourhood's backups (savebackup.py), what changed
# from one to the next (its placed things, by kind), and the lot as it was drawn in Studio's 3D view. Backups are
# only read: the lot file and the neighbourhood file of the one asked for are copied out into the Studio's own
# folder (lothistory), the last LOT_HISTORY_KEEP of them kept.
LOT_HISTORY_MOST = 30
LOT_HISTORY_KEEP = 12
LOT_HISTORY_BIG = 200_000_000   # (bytes: a lot or neighbourhood file bigger than this in a backup isn't copied out)


def _lot_things(raw):
    """{model: count} of a lot file's placed things (the game's helpers left out)."""
    from dbpf import Package
    p = Package("", raw)
    out = {}
    for e in p.of_type(0xFA1C39F7):
        rec = lot_object_record(p.data(e))
        if rec and not LOT_OBJ_SKIP.match(rec[0]):
            out[rec[0]] = out.get(rec[0], 0) + 1
    return out


def _lot_member(names, prefix, lot_id):
    """The lot file's name in a backup zip (<prefix>/Lots/<prefix>_Lot<id>.package), or None."""
    want = ("%s/lots/%s_lot%d.package" % (prefix, prefix, lot_id)).lower()
    return next((n for n in names if n.lower() == want), None)


def lot_history(data_dir, hood_key, hood_dir, lot_id):
    """{"versions": [{"from": "now" or a backup's name, "at", "things", "added": [[label, n]], "removed": [...]}]},
    newest first, each against the one before it (the oldest has no changes); only versions where the lot file was
    there. At most LOT_HISTORY_MOST backups are read."""
    import savebackup
    import zipfile
    prefix = os.path.basename(os.path.normpath(hood_dir))
    rows = []
    now = _lot_files(hood_dir).get(lot_id)
    if now:
        try:
            rows.append({"from": "now", "at": os.path.getmtime(now), "_things": _lot_things(safefile.read_shared(now))})
        except (OSError, ValueError, struct.error):
            pass
    for b in savebackup.list_backups(data_dir, hood_key)[:LOT_HISTORY_MOST]:
        try:
            with zipfile.ZipFile(savebackup.backup_path(data_dir, hood_key, b["name"])) as z:
                n = _lot_member(z.namelist(), prefix, lot_id)
                if not n or z.getinfo(n).file_size > LOT_HISTORY_BIG:
                    continue
                rows.append({"from": b["name"], "at": b["order"], "_things": _lot_things(z.read(n))})
        except (OSError, ValueError, struct.error, zipfile.BadZipFile, KeyError):
            continue
    words = lambda m: _words(m)[:60] or m[:60]
    things = [r.pop("_things") for r in rows]
    for i, r in enumerate(rows):
        now_t, before = things[i], things[i + 1] if i + 1 < len(rows) else None
        r["things"] = sum(now_t.values())
        r["added"] = r["removed"] = []
        if before is not None:
            r["added"] = sorted([[words(m), n - before.get(m, 0)] for m, n in now_t.items() if n > before.get(m, 0)], key=lambda x: (-x[1], x[0]))[:20]
            r["removed"] = sorted([[words(m), n - now_t.get(m, 0)] for m, n in before.items() if n > now_t.get(m, 0)], key=lambda x: (-x[1], x[0]))[:20]
    return {"versions": rows}


def lot_from_backup(data_dir, studio_root, hood_key, hood_dir, lot_id, name):
    """A folder like the neighbourhood's own, holding only the lot file and the neighbourhood file as they were in the
    backup `name` (one of the neighbourhood's listed backups), for lot_stage; Bad if it isn't there."""
    import hashlib as hl
    import savebackup
    import zipfile
    if not any(b["name"] == name for b in savebackup.list_backups(data_dir, hood_key)):
        raise Bad("that backup isn't there any more")
    prefix = os.path.basename(os.path.normpath(hood_dir))
    root = os.path.join(studio_root, "lothistory")
    dest = os.path.join(root, hl.sha1(("%s|%s|%d" % (hood_key, name, lot_id)).encode()).hexdigest()[:16], prefix)
    lot_file = os.path.join(dest, "Lots", "%s_Lot%d.package" % (prefix, lot_id))
    with _LOT_HISTORY_LOCK:   # (one at a time: two requests for one lot shared its ".part" folder, audit 20 Dec)
        return _lot_from_backup(data_dir, hood_key, name, prefix, root, dest, lot_file, lot_id)


_LOT_HISTORY_LOCK = threading.Lock()


def _lot_from_backup(data_dir, hood_key, name, prefix, root, dest, lot_file, lot_id):
    import savebackup
    import zipfile
    if os.path.isfile(lot_file):
        try:
            os.utime(os.path.dirname(dest))   # (used now: not the oldest when the last few are kept)
        except OSError:
            pass
    else:
        try:
            with zipfile.ZipFile(savebackup.backup_path(data_dir, hood_key, name)) as z:
                names = z.namelist()
                lot_n = _lot_member(names, prefix, lot_id)
                hood_n = next((n for n in names if n.lower() == ("%s/%s_neighborhood.package" % (prefix, prefix)).lower()), None)
                if not lot_n or not hood_n:
                    raise Bad("that lot isn't in that backup")
                if any(z.getinfo(n).file_size > LOT_HISTORY_BIG for n in (lot_n, hood_n)):
                    raise Bad("that backup's lot is too big to draw")
                tmp = dest + ".part"
                shutil.rmtree(tmp, ignore_errors=True)
                os.makedirs(os.path.join(tmp, "Lots"))
                for n, out in ((lot_n, os.path.join(tmp, "Lots", os.path.basename(lot_file))), (hood_n, os.path.join(tmp, prefix + "_Neighborhood.package"))):
                    with open(out, "wb") as f:
                        f.write(z.read(n))
                    when = time.mktime(z.getinfo(n).date_time + (0, 0, -1))
                    os.utime(out, (when, when))   # (the file's own time: Studio names a lot's pictures by it)
                shutil.rmtree(dest, ignore_errors=True)
                os.replace(tmp, dest)
        except (OSError, zipfile.BadZipFile) as e:
            raise Bad("that backup couldn't be read (%s)" % why(e)) from None
        try:   # (only the last few kept)
            kept = sorted((os.path.getmtime(os.path.join(root, d)), d) for d in os.listdir(root) if re.fullmatch(r"[0-9a-f]{16}", d))
            for _, d in kept[:-LOT_HISTORY_KEEP]:
                shutil.rmtree(os.path.join(root, d), ignore_errors=True)
        except OSError:
            pass
    return dest


def lot_object_record(d):
    """One placed object's record: (model name, {mesh group: material}, (x, y, z), (qx, qy, qz, qw)), or None if it
    can't be read. The record starts with its block's 64-byte name and sometimes a cAnimatable block before it."""
    k = d.find(b"\x07cObject")
    if k < 8 or struct.unpack_from("<I", d, k - 8)[0] != 0xFA1C39F7:
        return None
    try:
        ver = struct.unpack_from("<I", d, k - 4)[0]
        o = k + 8
        model, o = _s7(d, o)
        n, = struct.unpack_from("<I", d, o)
        o += 4
        if n > 64:
            return None
        mats = {}

        def pairs(o):
            ns, = struct.unpack_from("<I", d, o)
            o += 4
            if ns > 256:
                raise ValueError("too many")
            for _ in range(ns):
                mat, o = _s7(d, o)
                group, o = _s7(d, o)
                mats.setdefault(group.lower(), mat.lower())
            return o
        if ver >= 17:   # (the names, then one list of (material, mesh group) after a number of its own)
            for _ in range(n):
                _, o = _s7(d, o)
            o = pairs(o + 4)
        else:   # (1.05: blocks of version 15 and 16, saved by the base game: each name followed by its own list)
            for _ in range(n):
                _, o = _s7(d, o)
                o = pairs(o)
        vals = struct.unpack_from("<7f", d, o)
    except (struct.error, ValueError, UnicodeDecodeError):
        return None
    if not all(math.isfinite(v) and abs(v) <= LOT_REACH for v in vals):
        return None
    q = vals[3:]
    ln = math.sqrt(sum(c * c for c in q))
    if not 0.9 < ln < 1.1:
        return None
    return model.lower(), mats, vals[:3], tuple(c / ln for c in q)


LOT_STATE_TYPES = (0x584F424A, 0x584D544F)   # (XOBJ, XMTO: each placed object's SimAntics state, same instance)


def lot_state_slot(d, iid):
    """(Phase 3.5, research E5) (container id, slot number) from a placed object's state record (XOBJ or XMTO), or
    None. Its int16 data list starts at an offset that varies (140-156 bytes seen), so it's found by field 11 (the
    object's own id, the record's instance) with field 19 (its lead tile's id) above 0; field 2 is the id of the thing
    it stands on (0: none) and field 3 the slot it's in (-1: none)."""
    iid &= 0xFFFF
    for j in range(22, len(d) - 40, 2):
        if struct.unpack_from("<H", d, j)[0] == iid and struct.unpack_from("<h", d, j + 16)[0] > 0:
            return struct.unpack_from("<hh", d, j - 18)
    return None


def _lot_record_tail(d):
    """(Phase 3.5, E5) The lot-space place (x, y, z, qx, qy, qz, qw) some records keep after their node list (those
    with a cAnimatable block and no blend list), or None. The game can leave it stale when furniture moves, so it's
    only a fallback for a slotted thing whose slot node can't be named."""
    k = d.find(b"\x07cObject")
    if k < 8:
        return None
    try:
        ver = struct.unpack_from("<I", d, k - 4)[0]
        o = k + 8
        _, o = _s7(d, o)
        n, = struct.unpack_from("<I", d, o)
        o += 4
        if n > 64:
            return None
        if ver >= 17:
            for _ in range(n):
                _, o = _s7(d, o)
            o += 4
            ns, = struct.unpack_from("<I", d, o)
            o += 4
            if ns > 256:
                return None
            for _ in range(2 * ns):
                _, o = _s7(d, o)
        else:
            for _ in range(n):
                _, o = _s7(d, o)
                ns, = struct.unpack_from("<I", d, o)
                o += 4
                if ns > 256:
                    return None
                for _ in range(2 * ns):
                    _, o = _s7(d, o)
        o += 28
        nb, = struct.unpack_from("<I", d, o)
        o += 4
        if nb > 2000:
            return None
        for _ in range(nb):
            _, o = _s7(d, o)
            o += 28
        if struct.unpack_from("<I", d, o)[0] != 0 or struct.unpack_from("<I", d, o + 8)[0] != 1:
            return None
        vals = struct.unpack_from("<7f", d, o + 40)
    except (struct.error, ValueError, UnicodeDecodeError):
        return None
    if not all(math.isfinite(v) and abs(v) <= LOT_REACH for v in vals):
        return None
    ln = math.sqrt(sum(c * c for c in vals[3:]))
    return vals[:3] + tuple(c / ln for c in vals[3:]) if 0.9 < ln < 1.1 else None


def _slot_node(planner, model, slot):
    """(Phase 3.5) A container's node a thing in its slot stands on: {"at", "turn"} in the container's own space, or
    None. From what saved lots show (E5: 118 of 119 container and slot pairs always on the same node): slot 5 of a
    counter or island (4 of one without drawers) is its root (dishwashers and compactors under it), and slot n is
    the one "slot_..._<n>" node, a "_prp_" one first, then "_std_". The game's own table is the container's SLOT
    resource, not read here."""
    if model.startswith(("counter", "island")) and (slot == 5 or (slot == 4 and "nodrawer" in model)):
        return {"at": (0.0, 0.0, 0.0), "turn": (0.0, 0.0, 0.0, 1.0)}
    nodes = planner.object_nodes(model) if hasattr(planner, "object_nodes") else {}
    end = "_%d" % slot
    names = sorted(n for n in nodes if n.startswith("slot_") and n.endswith(end) and "route" not in n)
    best = [n for n in names if "_prp_" in n] or [n for n in names if "_std_" in n] or names
    return nodes[best[0]] if len(best) == 1 else None


def lot_slotted(planner, pkg):
    """(Phase 3.5, research E5) {record number: ((x, y, z), (qx, qy, qz, qw))} for the things on a lot standing in
    another thing's slot (a lamp on an end table, a microwave on a counter). The game saves those at (0, 0, 0) with
    no turn and keeps the link in the state record (lot_state_slot), so each is placed from its container's place
    and the container's slot node, walking up when the container is in a slot itself. Without a node it takes the
    record's own lot-space place if that's within 1.5 m of the container, else it's None: left out, not drawn at the
    lot's corner."""
    recs = pkg.of_type(0xFA1C39F7)
    num = {}
    for n, e in enumerate(recs):
        num.setdefault(e[2] & 0xFFFF, n)
    links = {}
    for t in LOT_STATE_TYPES:
        for e in pkg.of_type(t):
            iid = e[2] & 0xFFFF
            if iid not in num or iid in links:
                continue
            try:
                got = lot_state_slot(pkg.data(e), iid)
            except (ValueError, IndexError, struct.error):
                continue
            if got and got[0] > 0 and got[1] >= 0 and got[0] != iid and got[0] in num:
                links[iid] = got
    if not links:
        return {}
    import face3d
    read, out, busy = {}, {}, set()

    def rec(i):
        if i not in read:
            try:
                d = pkg.data(recs[num[i]])
            except (ValueError, IndexError, struct.error):
                d = b""
            read[i] = (lot_object_record(d), d)
        return read[i]

    def where(i):
        r, d = rec(i)
        if not r:
            return None
        if i not in links or any(abs(v) > 1e-4 for v in r[2]):
            return r[2], r[3]
        if num[i] in out:
            return out[num[i]]
        if i in busy:
            return None   # (a loop of containers: a damaged lot)
        busy.add(i)
        cont, slot = links[i]
        cw, cr = where(cont), rec(cont)[0]
        busy.discard(i)
        if not cw or not cr:
            return None
        (cx, cy, cz), cq = cw
        node = _slot_node(planner, cr[0], slot)
        if node:
            at = _qturn(cq, node["at"])
            nq = node["turn"]
            yaw = math.atan2(2 * (nq[3] * nq[2] + nq[0] * nq[1]), 1 - 2 * (nq[1] * nq[1] + nq[2] * nq[2]))
            got = ((cx + at[0], cy + at[1], cz + at[2]), face3d._qmul(cq, (0.0, 0.0, math.sin(yaw / 2), math.cos(yaw / 2))))
        else:
            tail = _lot_record_tail(d)
            if not tail or math.hypot(tail[0] - cx, tail[1] - cy) > 1.5:
                return None
            got = (tail[:3], tail[3:])
        out[num[i]] = got
        return got

    for i in links:
        if where(i) is None and num[i] not in out:
            out[num[i]] = None
    return out


def _qturn(q, v):
    x, y, z, w = q
    tx, ty, tz = 2 * (y * v[2] - z * v[1]), 2 * (z * v[0] - x * v[2]), 2 * (x * v[1] - y * v[0])
    return (v[0] + w * tx + y * tz - z * ty, v[1] + w * ty + z * tx - x * tz, v[2] + w * tz + x * ty - y * tx)


def _object_pieces(planner, model, mats, lit=False):
    """A game piece's meshes in its own space, dressed in mats where given: [(tid, blended, alpha_test, V, uv, T, N)];
    cached per model and recolour. [] if the game hasn't got it. lit (1.05): lights switched on (_lit_material)."""
    import face3d
    cache = planner.__dict__.setdefault("_lotpieces", {})
    ck = (model, tuple(sorted(mats.items())), int(lit))
    pngs = getattr(planner, "pngs", None)
    if ck in cache and (pngs is None or all(p[0] in pngs for p in cache[ck])):   # (Part 9: a dropped texture: made again)
        return cache[ck]
    out = []
    nodes = planner.object_nodes(model) if hasattr(planner, "object_nodes") else {}
    for tid, blended, alpha, mesh, used, tris in _object_meshes(planner, model, mats, lit):
        # (1.05) a mesh with no joint list of its own drawn on its node, as the game does (a dining chair 0.30 m up,
        # where it was drawn into the floor); kept on the mesh, which each of its materials shares
        if getattr(mesh, "placed", None) is None:
            mesh.placed = face3d.on_joint(mesh, nodes, getattr(mesh, "joint", None))
        mv, mn = mesh.placed
        new = {j: i for i, j in enumerate(used)}
        N = [mn[j] for j in used] if len(mn) == len(mv) else [(0.0, 0.0, 1.0)] * len(used)
        out.append((tid, blended, alpha, [mv[j] for j in used], [mesh.uv[j] for j in used], [(new[a], new[b], new[c]) for a, b, c in tris], N))
    while len(cache) >= 400:
        cache.pop(next(iter(cache)))
    cache[ck] = out
    return out


def _shapes_of(planner, objs, model):
    """(1.05) A piece's own shapes ("<model>_..._shpe", but not its pictures, lower-detail copies or shadows),
    sorted, from an index of the shapes by the name before their first "_" kept with this index (every piece on a
    lot looked through all 9,800 names)."""
    cache = planner.__dict__.setdefault("_shapes_by", {})
    shpe = objs["shpe"]
    if cache.get("of") is not shpe:
        by = {}
        for n in shpe:
            if "_" in n:
                by.setdefault(n.split("_", 1)[0], []).append(n)
        cache.clear()
        cache.update(of=shpe, by=by)
    # (a model's own name may hold "_": then its shapes are under the part before it)
    near = cache["by"].get(model.split("_", 1)[0], ())
    return sorted(n for n in near if n.startswith(model + "_") and not re.search(r"thumbnail|lod\d|shadow", n))


# (1.05, C) Lights on a lot. A lamp's glowing parts have two materials, "<lamp>_<part>_unlit" and "_lit" (977 of the
# game's 982 unlit ones have a lit twin, and 698 of those a brighter picture of their own, as
# lightingfloorquaint-shade-yellow and -yellowlit), and the game swaps one for the other as the light goes on.
# With lit, a part drawn in its unlit material takes its lit one where the piece has it.
LIT_PART = re.compile(r"_unlit(?=_|$)")


def _lit_material(planner, mat):
    """mat's lit twin where it's an unlit one and the twin is there, else mat."""
    twin = LIT_PART.sub("_lit", mat)
    return twin if twin != mat and planner._obj_res("txmt", twin + "_txmt") else mat


# (8.47) Things in use, when the player switches them on for a scene: a television's dark screen takes the one channel the game keeps as a
# picture of its own (a strip of 400, 30 a second), a computer's its desktop, and a fireplace's logs their burning ones.
ON_PARTS = ((re.compile(r"(?:tv|television)\w*?_screen(?:_screen)?_?off"), "tvscreenanimations_screen_simscommercial"),
            (re.compile(r"(computer\w+_screen)_off"), r"\1_desktop"), (re.compile(r"(fireplace\w+_logs)_off"), r"\1_on"),
            (re.compile(r"(fireplace\w+_logs)_logs"), r"\1_logsred"), (re.compile(r"(fireplace\w+)_logswood"), r"\1_logsred"))


def _on_material(planner, mat):
    """The material mat's part takes while the thing's in use, where the game has it, else mat."""
    for rx, to in ON_PARTS:
        m = rx.fullmatch(mat)
        if m:
            on = m.expand(to)
            return on if planner._obj_res("txmt", on + "_txmt") else mat
    return mat


# (1.05, C) Textures that move, as the game's materials say (stdMatTextureCoordAnimMode; 172 of its materials): "tile",
# a strip of NumTiles pictures shown TileAnimSpeed a second (candle and lamp flames, screens, the mesh's points
# spanning the whole strip), and "transform", slid from TfAnimTransStart to TfAnimTransEnd TfAnimTransSpeed times a
# second (conveyors, scrolling text). Their turning and growing (TfAnimRot, TfAnimScale) aren't drawn.
UV_WAVES = ("sawtooth", "triangular", "sine")


def _uv_anim(md):
    """How a material's texture moves: {"tile": [nx, ny, pictures a second]}, {"move": [x0, y0, x1, y1, speed, wave]},
    or None for one that keeps still (or can't be read)."""
    import face3d
    if not md or b"AnimMode" not in md:
        return None
    pr = face3d._txmt_props(md)
    mode = pr.get("stdMatTextureCoordAnimMode", "none").lower()

    def nums(key, n):
        try:
            v = [float(x) for x in pr.get(key, "").split(",")]
        except ValueError:
            return None
        return v if len(v) == n and all(math.isfinite(x) for x in v) else None
    if mode == "tile":
        t, sp = nums("stdMatTextureCoordAnimNumTiles", 2), nums("stdMatTextureCoordTileAnimSpeed", 1)
        if t and sp and all(1 <= c <= 64 and c == int(c) for c in t) and t[0] * t[1] > 1 and 0 < sp[0] <= 60:
            return {"tile": [int(t[0]), int(t[1]), round(sp[0], 3)]}
    elif mode == "transform":
        a = nums("stdMatTextureCoordTfAnimTransStart", 2) or [0.0, 0.0]
        b = nums("stdMatTextureCoordTfAnimTransEnd", 2) or [0.0, 0.0]
        sp = nums("stdMatTextureCoordTfAnimTransSpeed", 1)
        wave = pr.get("stdMatTextureCoordTfAnimTransWaveform", "").lower()
        if sp and 0 < abs(sp[0]) <= 20 and a != b and all(abs(c) <= 16 for c in a + b):
            return {"move": [round(c, 4) for c in a + b] + [round(sp[0], 4), wave if wave in UV_WAVES else "sawtooth"]}
    return None


def _object_meshes(planner, model, mats, lit=False):
    """(0.91) _object_pieces' meshes as read: (tid, blended, alpha_test, the whole face3d.Mesh, the corners this
    material uses in order, its triangles in the mesh's own numbering), for what needs the mesh's bone weights.
    lit (1.05): lights switched on, each unlit part in its lit material; 2 (8.47), or 3 with the lights: things in use (_on_material)."""
    import face3d
    objs = planner._objects()
    for sname in _shapes_of(planner, objs, model):
        sd = planner._obj_res("shpe", sname)
        texts = face3d._sg_texts(sd or b"")
        node = next((x for x in texts if x.endswith("_gmnd") and "lod" not in x), None)
        md = planner._obj_res("gmdc", node.split("!")[-1][:-5] + "_gmdc") if node else None
        if not md:
            continue
        k = texts.index(node) + 1
        groups = {}
        while k + 1 < len(texts):
            groups[texts[k]] = texts[k + 1].split("!")[-1]
            k += 2
        try:
            mesh = face3d.Mesh(md)
        except (ValueError, struct.error, IndexError):
            continue
        if not mesh.v or not mesh.uv:
            continue
        mesh.joint = face3d.mesh_joint(model, node.split("!")[-1][:-5] + "_gmdc")   # (1.05: the node it hangs on, if any)
        at = 0
        for gname, n in zip(mesh.groups, mesh.group_sizes):
            tris = mesh.t[at:at + n]
            at += n
            g = gname.lower()
            mat = mats.get(g) or groups.get(g)
            if not mat or not tris or "shadow" in g or "shadow" in mat or "opacity" in mat:
                continue
            if lit & 2:
                mat = _on_material(planner, mat)
            glows = lit & 1 and _lit_material(planner, mat) != mat
            if glows:
                mat = _lit_material(planner, mat)
            md2 = planner._obj_res("txmt", mat + "_txmt")
            tex = face3d._txmt_texture(md2) if md2 else None
            if not tex:
                continue
            tid = planner._tid("ob", tex)
            if not planner._png(tid, lambda name=tex: planner.tex._load(name, face3d.TEXTURE_SIZE, decode=False, get=lambda key: planner._obj_res("txtr", key))):
                continue
            if glows:   # (8.47: what a lamp lights the room from, lot_objects)
                planner.__dict__.setdefault("_glowing", set()).add(tid)
            uva = _uv_anim(md2)
            if uva:   # (1.05: kept by texture for lot_objects, which merges by it)
                planner.__dict__.setdefault("_uvanim", {})[tid] = uva
            if face3d._txmt_clamped(md2):   # (2312: as _uvanim)
                planner.__dict__.setdefault("_clamped", set()).add(tid)
            if face3d._txmt_both(md2):   # (9.13: as _uvanim)
                planner.__dict__.setdefault("_both", set()).add(tid)
            used = sorted({j for t in tris for j in t})
            if used[-1] >= min(len(mesh.v), len(mesh.uv)):
                continue   # (a mesh in pieces whose corners this reader can't match up)
            yield tid, face3d._txmt_blended(md2), face3d._txmt_alpha_test(md2), mesh, used, tris


