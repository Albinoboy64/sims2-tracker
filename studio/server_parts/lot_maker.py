# Sims 2 Tracker Studio's server: the Lot maker's routes: plans, building, checks, Sims2Pack and real buildings.
# One of the files studio/studio_server.py runs into its own namespace, in the order of SERVER_PARTS, so every
# name here is still studio_server.<name>, as it was before the server was split into parts (8.30).

def lots_things(h, sc, qs):
    """(Phase 6 stage 4) The things the Lot maker can copy into a lot of this kind and size: {"things": [{"key",
    "kind", "name"}], "tested"}, one a kind of thing, those a lot of this size can take (lotthings.fits, _lot_top_version)."""
    from studio import lotflights, lotthings, lottotals
    one = lambda k: qs.get(k, [""])[0]
    try:
        w, d = int(one("width")), int(one("depth"))
    except ValueError:
        raise Bad("bad request") from None
    _lot_ask({"kind": one("kind"), "width": w, "depth": d})
    try:
        _, install, made, temps = _lot_place(h, sc, one("hood"))
    except Bad as e:
        return {"error": "Couldn't list the things: %s." % e}
    path = temps.get((one("kind"), w, d))
    if not path:
        return {"things": [], "tested": THINGS_IN_GAME}
    try:
        temp = _lot_parts(path)
        version, own = _lot_top_version(temp), _lot_version(temp)
    except (OSError, ValueError, lotthings.Bad) as e:
        return {"error": "Couldn't list the things: the game's lot template couldn't be read (%s)." % why(e)}
    seen, rows = set(), []
    offered = _lot_things_offered(install, made)
    known = _lot_things_known(install, offered, offered)
    for key, o in sorted(offered.items(), key=lambda r: (not lotthings.fits(r[1]["version"], own), r[0])):   # (one that needs no newer lot first)
        if lotthings.fits(o["version"], version) and (o["kind"], o["guid"]) not in seen:
            seen.add((o["kind"], o["guid"]))
            rows.append({"key": key, "kind": o["kind"], "name": _stairs_name(o) if o["stairs"] else _words(o["model"]), "parts": o["parts"], "dir": o["direction"],
                         **({"storeys": o["storeys"], "stairs": o["stairs"]} if o["kind"] == "stairs" else {})})
            k = known.get(o["guid"])
            if o["stairs"] == "built":
                rows[-1]["cost"] = lotflights.STEPS * lottotals.STEP
            elif k:   # (8.45, item 13: as Buy and Build mode name it; "what" keeps the plain words, for telling a bath from a bed)
                rows[-1].update(what=rows[-1]["name"], name=k["name"] or rows[-1]["name"], cost=k["cost"], **({"group": k["group"]} if o["kind"] == "thing" and k["group"] else {}))
    if _lot_steps(install, version):   # (8.45: one kind of porch steps, for a house on a foundation: lotsteps)
        rows.append({"key": "steps", "kind": "steps", "name": "Porch steps", **({"cost": 8 * lottotals.STEP} if known else {})})
    rows.sort(key=lambda r: (("stairs", "steps", "door", "window", "thing").index(r["kind"]), r["name"].lower(), r["key"]))
    said = {}   # (plan 267: a few pieces share the game's name, five of them mansard roofing: numbered, to tell them apart)
    for r in rows:
        said.setdefault((r["kind"], r["name"]), []).append(r)
    for same in said.values():
        for n, r in enumerate(same, 1):
            if len(same) > 1:
                r["name"] = "%s (%d of %d)" % (r["name"], n, len(same))
    return {"things": rows, "tested": THINGS_IN_GAME}


def _stairs_name(o):
    from studio import lotflights, lotstairs
    if o["stairs"] == "built":
        return "%s, %s" % (lotstairs.WORDS["built"], lotflights.STYLES[o["model"]][0])
    return "%s, %s" % (lotstairs.WORDS[o["stairs"]], lotstairs.KINDS[o["stairs"]]["model"].sub("", o["model"]))


def _lot_ask(body):
    """(kind, width, depth, name, description, room) from a request, room None, {"width", "depth", "wall", "floor"}
    (stage 2b) or {"plan": {"walls", "floors"}, and (3b) "roofs" and "roof"} (stage 3, the builder); Bad for anything
    the page never sends."""
    kind, w, d = body.get("kind"), body.get("width"), body.get("depth")
    name, desc, room, plan = body.get("name", ""), body.get("description", ""), body.get("room"), body.get("plan")
    if kind not in ("home", "community") or type(w) is not int or type(d) is not int or not (20 <= w <= 60 and 20 <= d <= 60) \
            or not isinstance(name, str) or not isinstance(desc, str) or len(name) > 200 or len(desc) > 2000:
        raise Bad("bad request")
    if room is not None:
        if not isinstance(room, dict) or set(room) != {"width", "depth", "wall", "floor"} \
                or any(type(room[k]) is not int or not 2 <= room[k] <= 40 for k in ("width", "depth")) \
                or any(not isinstance(room[k], str) or not re.fullmatch(r"[0-9a-f]{8}", room[k]) for k in ("wall", "floor")):
            raise Bad("bad request")
    if plan is not None:   # (stage 3: the builder's walls and floors, in the template's tiles)
        hexg = lambda g: isinstance(g, str) and re.fullmatch(r"[0-9a-f]{8}", g)
        tile = lambda v: type(v) is int and 0 <= v <= 60
        storey = lambda rest: len(rest) < 2 and all(type(v) is int and 0 <= v <= 3 for v in rest)   # (none, or 0 to 3: r16 Q4)
        roofs = plan.get("roofs", []) if isinstance(plan, dict) else None
        things = plan.get("things", []) if isinstance(plan, dict) else None   # (stage 4: [key, x, y, direction, storey])
        if not isinstance(things, list) or len(things) > PLAN_MOST["things"] \
                or any(not isinstance(x, list) or len(x) != 5 or not isinstance(x[0], str) or not LOT_THING_KEY.fullmatch(x[0])
                       or not tile(x[1]) or not tile(x[2]) or x[3] not in (0, 2, 4, 6) or type(x[3]) is not int or x[4] not in (0, 1, 2, 3)
                       or type(x[4]) is not int for x in things):
            raise Bad("bad request")
        base, steps = (plan.get("foundation"), plan.get("steps", [])) if isinstance(plan, dict) else (None, [])
        if base is not None and base != "brick" and not hexg(base) or steps and base is None or not isinstance(steps, list) or len(steps) > PLAN_MOST["steps"] \
                or any(not isinstance(x, list) or len(x) != 3 or not tile(x[0]) or not tile(x[1]) or type(x[2]) is not int or x[2] not in (0, 2, 4, 6) for x in steps):
            raise Bad("bad request")   # (8.45: "foundation": "brick" or its sides' covering; "steps": [x, y, way down] of each set's left flight)
        if room is not None or not isinstance(plan, dict) or set(plan) - {"things", "foundation", "steps"} not in ({"walls", "floors"}, {"walls", "floors", "roofs", "roof"}) \
                or not isinstance(roofs, list) or len(roofs) > LOT_MOST_ROOFS or plan.get("roof", "") != "" and not hexg(plan.get("roof")) \
                or any(not isinstance(x, list) or len(x) not in (5, 6) or not all(tile(v) for v in x[:4]) or x[4] not in LOT_ROOF_SHAPES
                       or not storey(x[5:]) for x in roofs) \
                or not isinstance(plan["walls"], list) or not isinstance(plan["floors"], list) \
                or len(plan["walls"]) > PLAN_MOST["walls"] or len(plan["floors"]) > PLAN_MOST["floors"] \
                or any(not isinstance(x, list) or len(x) not in (6, 7) or not all(tile(v) for v in x[:4]) or not hexg(x[4]) or not hexg(x[5])
                       or not storey(x[6:]) for x in plan["walls"]) \
                or any(not isinstance(x, list) or len(x) not in (3, 4) or not tile(x[0]) or not tile(x[1]) or not hexg(x[2])
                       or not storey(x[3:]) for x in plan["floors"]):
            raise Bad("bad request")
        room = {"plan": plan}
    return kind, w, d, name, desc, room


def _lot_too_big(plan):
    """(1311) Why a plan is more than one lot is made with, in words, or "". It's kept all the same, so nothing drawn is lost."""
    for part, most, what, some in (("walls", LOT_MOST_WALLS, "tiles of wall", "walls"), ("floors", LOT_MOST_FLOORS, "tiles of floor", "floor"),
                                   ("things", LOT_MOST_THINGS, "doors, windows and things", "of them"), ("steps", LOT_MOST_STEPS, "sets of porch steps", "of them")):
        n = len(plan.get(part, ()))
        if n > most:
            return "it has %s %s in all, and the Lot maker can make a lot with up to %s. Take some %s out, then try again" % (f"{n:,}", what, f"{most:,}", some)
    return ""


def _lot_pick(rows, want):
    """want's GUID if the catalogue rows hold it, else the first row's, or None for an empty catalogue."""
    return want if any(r["guid"] == want for r in rows) else (rows[0]["guid"] if rows else None)


_LOT_COVERINGS = {}
LOT_ROOF_ENTRY = 0xACA8EA06   # (a roof covering's catalogue entry, XROF)


def _lot_coverings(install):
    """{"walls": [{"guid", "name", "cost"}], "floors": [...], "roofs": [{"guid", "name"}]} the game's catalogue shows
    (coverings.entry_props; roofs from their own entries, XROF 0xACA8EA06, research r16 Q3), by name, kept for the
    install's catalogue files as they are. A wall or floor's cost is its catalogue entry's, as build mode charges it
    (research r17 Q2: per wall side, per floor tile); roofs cost nothing (r17 Q3)."""
    from studio import cc_check, coverings
    import dbpf
    files = coverings.catalogue_files(install)
    key = tuple((f, os.path.getsize(f), os.path.getmtime(f)) for f in files if os.path.isfile(f))
    with _lock:
        if _LOT_COVERINGS.get("key") == key:
            return _LOT_COVERINGS["got"]
    out = {"wall": {}, "floor": {}, "roof": {}}
    for f in files:
        try:
            pk = dbpf.Package(f)
            for e in pk.of_type(coverings.COVER):
                props = coverings.entry_props(pk.data(e))
                if props and props.get("showincatalog", 1) and not props.get("deprecated", 0):
                    cost, sub = props.get("cost", 0), str(props.get("subsort") or "").strip().lower()
                    kind = coverings.kind_of(props)
                    out[kind].setdefault("%08x" % props["guid"], (str(props.get("name") or "").strip() or "%08x" % props["guid"],
                                                                 cost if isinstance(cost, int) and 0 <= cost <= 100000 else 0,
                                                                 sub if sub in coverings.SUBSORTS.get(kind, ()) else "other"))
            for e in pk.of_type(LOT_ROOF_ENTRY):
                try:
                    props = {k.lower(): v for k, v in cc_check.read_cpf(pk.data(e), "catalogue entry").items()}
                except cc_check.Bad:
                    continue
                if str(props.get("type", "")).lower() == "roof" and isinstance(props.get("guid"), int) and 0 < props["guid"] <= 0xFFFFFFFF \
                        and props.get("showincatalog", 1) and not props.get("deprecated", 0):
                    out["roof"].setdefault("%08x" % props["guid"], (str(props.get("name") or "").strip() or "%08x" % props["guid"], None, None))
        except (OSError, ValueError, struct.error, dbpf.Damaged):
            continue
    got = {}
    for k, v in out.items():
        rows = sorted(({"guid": g, "name": n, **({} if c is None else {"cost": c}), **({} if sub is None else {"group": sub})}   # (8.37, item 42: the game's own groups)
                       for g, (n, c, sub) in v.items()), key=lambda r: (r["name"].lower(), r["guid"]))
        seen = {}
        for r in rows:   # (one name for several colours: numbered, so the list tells them apart)
            seen[r["name"]] = seen.get(r["name"], 0) + 1
            if seen[r["name"]] > 1:
                r["name"] = "%s %d" % (r["name"], seen[r["name"]])
        got[k + "s"] = rows
    with _lock:
        _LOT_COVERINGS.clear()
        _LOT_COVERINGS.update(key=key, got=got)
    return got


def _lot_made(made, hood_key):
    """The lots this game's record lists in the lot bin and not undone, newest first."""
    rows = [r for r in made.manifest()["made"] if r.get("place") == "lotcatalog" and not r.get("undone")
            and (r.get("state") != "pending" or os.path.isfile(os.path.join(made.lot_bin, r["file"])))]
    return [{"file": r["file"], "what": r.get("what") or r["file"], "made": r.get("made"), "state": r.get("state"),
             **({"open": True} if _lot_doors_open(os.path.join(made.lot_bin, r["file"])) else {})} for r in reversed(rows)]


_DOORS_OPEN = {}   # {a made lot's file: (its size and time, whether a door of its stays open)}


def _lot_doors_open(path):
    """(2274) lotthings.doors_open for a lot's file, kept until the file changes: by the lot itself, as an older copy of the tracker can still put one
    in. False where it can't be read."""
    import dbpf
    from studio import lotthings
    try:
        st = os.stat(path)
        sign = (st.st_mtime_ns, st.st_size)
        if _DOORS_OPEN.get(path, (None,))[0] != sign:
            pk = dbpf.Package(path)
            _DOORS_OPEN[path] = sign, lotthings.doors_open([(*e[:4], pk.data(e)) for e in pk.entries if e[0] in (lotthings.T_OBJM, *lotthings.STATES, lotthings.T_OBJECT)])
        return _DOORS_OPEN[path][1]
    except Exception as e:  # noqa: BLE001 - a hint only
        log.info("The Lot maker couldn't read the doors of %s: %s", os.path.basename(path), e)
        return False


LOT_PLAN_KEYS = ("kind", "width", "depth", "name", "description", "plan")
MAX_LOT_PLANS = 200


class LotPlans:
    """(Phase 6) The Lot maker's lots, kept as they're made so the player can carry on later or share one:
    <data>/studio/lotplans/<id>.json, {"saved", "lot": the request the page sends for Check (kind, width, depth, name,
    description, plan)}, checked with _lot_ask on the way in and out. Deleted ones go to studio/removed, for Undo."""

    def __init__(self, data_dir):
        self.root = os.path.join(data_dir, "studio")
        self.dir = os.path.join(self.root, "lotplans")

    def _path(self, pid):
        if not isinstance(pid, str) or not re.fullmatch(r"[0-9a-f]{16}", pid):
            raise Bad("that lot can't be found")
        return os.path.join(self.dir, pid + ".json")

    def _gone(self, pid):
        return os.path.join(self.root, "removed", "lot_" + pid + ".json")

    @staticmethod
    def check(lot):
        if not isinstance(lot, dict) or set(lot) - set(LOT_PLAN_KEYS) or "plan" not in lot:
            raise Bad("that lot is damaged")
        try:
            _lot_ask(lot)
        except Bad:
            raise Bad("that lot is damaged") from None
        return {k: lot[k] for k in LOT_PLAN_KEYS if k in lot}

    def list(self):
        out = []
        if not os.path.isdir(self.dir):
            return out
        for fn in os.listdir(self.dir):
            if not re.fullmatch(r"[0-9a-f]{16}\.json", fn):
                continue
            path = os.path.join(self.dir, fn)
            try:
                doc = Scenes._read(path) or {}
                lot = self.check(doc.get("lot"))
                out.append({"id": fn[:16], "name": lot["name"] or "My lot", "kind": lot["kind"], "width": lot["width"], "depth": lot["depth"],
                            "saved": _num(doc.get("saved", os.path.getmtime(path)), 0, 1e11), "walls": len(lot["plan"]["walls"])})
            except (Bad, OSError, OverflowError, TypeError, ValueError) as e:   # (one damaged file is listed as such)
                out.append({"id": fn[:16], "name": "", "error": f"Couldn't read this lot: {e if isinstance(e, Bad) else 'its file may be damaged'}."})
        out.sort(key=lambda r: -r.get("saved", 0))
        return out

    def get(self, pid):
        doc = Scenes._read(self._path(pid))
        if doc is None:
            raise Bad("that lot isn't there any more")
        return {"id": pid, "saved": _num(doc.get("saved", 0), 0, 1e11), "lot": self.check(doc.get("lot"))}

    def keep(self, lot, pid=None):
        lot = self.check(lot)
        with _lock:
            os.makedirs(self.dir, exist_ok=True)
            if pid:
                if not os.path.isfile(self._path(pid)):   # (kept again: only a lot that's there)
                    raise Bad("that lot isn't there any more")
            else:
                if len([f for f in os.listdir(self.dir) if f.endswith(".json")]) >= MAX_LOT_PLANS:
                    raise Bad(f"there are already {MAX_LOT_PLANS} lots kept; delete some first")
                pid = secrets.token_hex(8)
            now = time.time()
            safefile.write_json(self._path(pid), {"saved": now, "lot": lot}, ensure_ascii=False, separators=(",", ":"))
        return {"id": pid, "saved": now}

    def forget(self, pid):
        path = self._path(pid)
        with _lock:
            if not os.path.isfile(path):
                raise Bad("that lot isn't there any more")
            os.makedirs(os.path.dirname(self._gone(pid)), exist_ok=True)
            os.replace(path, self._gone(pid))
        return {"ok": True}

    def unforget(self, pid):
        path = self._path(pid)
        with _lock:
            if not os.path.isfile(self._gone(pid)) or os.path.exists(path):
                raise Bad("that lot can't be put back")
            os.makedirs(self.dir, exist_ok=True)
            os.replace(self._gone(pid), path)
        upkeep.back_in_studio(self.root, "lot_" + pid + ".json")
        return {"ok": True}


def _lot_plans(h):
    return LotPlans(os.path.dirname(os.path.abspath(h.store.path)))


def lots_start(h, sc, qs):
    """The Lot maker's start: {"sizes": [{"kind", "width", "depth"}], "tested", "made": [...], "next"} or {"error"}."""
    from studio import dbpf_write
    hood = qs.get("hood", [""])[0]
    try:
        game, install, made, temps = _lot_place(h, sc, hood)
    except Bad as e:
        return {"error": "Couldn't open the Lot maker: %s." % e}
    try:
        rows = _lot_made(made, hood)
    except dbpf_write.Refused as e:
        rows, err = [], str(e)
    else:
        err = ""
    sizes = _lot_sizes(temps)
    cov = _lot_choices(install, made)
    return {"sizes": sizes, "tested": LOTS_IN_GAME, "rooms_tested": ROOMS_IN_GAME, "roofs_tested": ROOFS_IN_GAME, "sheds_tested": SHEDS_IN_GAME, "mansards_tested": MANSARDS_IN_GAME, "totals_tested": TOTALS_IN_GAME, "upstairs_tested": UPSTAIRS_IN_GAME, "tall_tested": TALL_IN_GAME, "level_tested": LEVEL_GROUND_IN_GAME, "things_tested": THINGS_IN_GAME, "stairs_tested": STAIRS_IN_GAME, "built_stairs_tested": BUILT_STAIRS_IN_GAME, "foundations_tested": FOUNDATIONS_IN_GAME, "made": rows, "next": made.next_lot(), "plans": _lot_plans(h).list(),
            "bin": os.path.isdir(made.lot_bin), "walls": cov["walls"], "floors": cov["floors"], "roofs": cov["roofs"],
            "wall": _lot_pick(cov["walls"], ROOM_WALL), "floor": _lot_pick(cov["floors"], ROOM_FLOOR), "roof": _lot_pick(cov["roofs"], ROOF_COVERING),
            **({"made_error": err} if err else {})}


def _lot_build(h, sc, body, doing, for_game=False):
    """(the lot, its template's parts, MadeFolder) or {"error"}. for_game: it's going into a game, so a lot on ground
    that needed levelling is refused until LEVEL_GROUND_IN_GAME; otherwise the lot says so in "uneven"."""
    import dbpf
    from studio import lotflights, lotfoundation, lotmodel, lots, lotsteps, lotthings, lottotals, lotversion
    from studio import lotwalls
    kind, w, d, name, desc, room = _lot_ask(body)
    big = _lot_too_big(room["plan"]) if room and "plan" in room else ""
    if big:
        return {"error": "Couldn't %s: %s." % (doing, big), "refused": big}
    try:
        _, install, made, temps = _lot_place(h, sc, body.get("hood", ""))
    except Bad as e:
        return {"error": "Couldn't %s: %s." % (doing, e)}
    path = temps.get((kind, w, d))
    if not path:
        return {"error": "Couldn't %s: your game has no %s lot of %d by %d." % (doing, "home" if kind == "home" else "community", w // 10, d // 10)}
    try:
        parts = _lot_parts(path)
        if not room:
            return lots.empty_lot(parts, name, desc), parts, made
        cov = _lot_choices(install, made)
        raw = next((p[4] for p in parts if p[0] == lotwalls.T_ARRAY and p[2] == 1), None)
        if raw is None:
            raise lotwalls.Bad("the game's lot template isn't one the tracker knows")
        heights = lotwalls.read_array(raw)
        if "plan" in room:
            plan = room["plan"]
            walls_ok, floors_ok = {r["guid"] for r in cov["walls"]}, {r["guid"] for r in cov["floors"]}
            if any(x[4] not in walls_ok or x[5] not in walls_ok for x in plan["walls"]) or any(x[2] not in floors_ok for x in plan["floors"]):
                return {"error": "Couldn't %s: a wall or floor isn't in your game's catalogue." % doing}
            mine = _lot_made_files(cov, plan)
            if mine and for_game and not MADE_COVERINGS_ON_LOTS:
                return {"error": "Couldn't %s: lots with walls or floors you've made go in the game only after they've been tested in it." % doing}
            roofs, roof = plan.get("roofs", []), plan.get("roof", "")
            if roofs and roof and roof not in {r["guid"] for r in cov["roofs"]}:
                return {"error": "Couldn't %s: that roof isn't in your game's catalogue." % doing}
            if roofs and not roof:   # (none picked: a real covering, never 0, see ROOF_COVERING)
                roof = _lot_pick(cov["roofs"], ROOF_COVERING)
                if not roof:
                    return {"error": "Couldn't %s: your game's catalogue has no roofs." % doing}
            z = [struct.unpack("<f", c)[0] for c in heights["cells"]]
            used = {(x, y) for a in plan["walls"] for x, y in ((a[0], a[1]), (a[2], a[3]))} \
                | {(x[0] + i, x[1] + j) for x in plan["floors"] for i in (0, 1) for j in (0, 1)} \
                | {(x, y) for r in roofs for x in range(min(r[0], r[2]), max(r[0], r[2]) + 1)
                   for y in range(min(r[1], r[3]), max(r[1], r[3]) + 1)}   # (a roof's whole ceiling)
            # (levelled where it isn't flat; built_lot refuses ground too steep to level, as the game does past 0.9375,
            # r68. Into a game only once levelling has passed its sitting, LEVEL_GROUND_IN_GAME)
            uneven = len({z[x * (d + 1) + y] for x, y in used if x <= w and y <= d}) > 1
            if uneven and for_game and not LEVEL_GROUND_IN_GAME:
                return {"error": "Couldn't %s: walls or floors on sloping ground go in the game only after they've been "
                                 "tested in it. Build on the flat part of the lot for now." % doing}
            lev = lambda x, n: x[n] if len(x) > n else 0
            if len({(x[0], x[1], lev(x, 3)) for x in plan["floors"]}) != len(plan["floors"]):
                return {"error": "Couldn't %s: two floors are on one tile." % doing}
            walls = [((x[0], x[1]), (x[2], x[3]), x[4], x[5], lev(x, 6)) for x in plan["walls"]]
            floors = {(x[0], x[1], lev(x, 3)): x[2] for x in plan["floors"]}
            refused = _mansard_tops(roofs, floors, lev)
            if refused:
                return {"error": "Couldn't %s: %s." % (doing, refused)}
            offered = _lot_things_offered(install, made) if plan.get("things") else {}
            mine_too = sorted({offered[x[0]]["file"] for x in plan.get("things", []) if offered.get(x[0], {}).get("made")})
            if mine_too and for_game and not MADE_THINGS_ON_LOTS:
                return {"error": "Couldn't %s: lots with tables or decor you've made go in the game only after they've been tested in it." % doing}
            base_parts = parts   # (8.46: brought up to the newest version only when something on it needs that)
            if any(x[0] in offered and not lotthings.fits(offered[x[0]]["version"], _lot_version(parts)) for x in plan.get("things", [])):
                if for_game and not NEWEST_THINGS_IN_GAME:
                    return {"error": "Couldn't %s: lots with things from the game's newer lots go in the game only after they've been tested in it." % doing}
                try:
                    base_parts = lotversion.raised_parts(parts)
                except lotthings.Bad:
                    return {"error": "Couldn't %s: a thing on it is from a newer lot than the game has at this size. Try another size." % doing}
            stairs = [x for x in plan.get("things", []) if offered.get(x[0], {}).get("kind") == "stairs"]
            if stairs and for_game and not STAIRS_IN_GAME:
                return {"error": "Couldn't %s: lots with stairs go in the game only after they've been tested in it." % doing}
            if any(offered[x[0]]["stairs"] == "built" for x in stairs) and for_game and not BUILT_STAIRS_IN_GAME:
                return {"error": "Couldn't %s: lots with stairs built step by step go in the game only after they've been tested in it." % doing}
            for x in stairs:   # (8.44: the floor above is left open over the steps, as the game leaves it)
                for at in lotthings.stair_spots(x[1], x[2], x[3], offered[x[0]]["stairs"])["hole"]:
                    floors.pop(at + (x[4] + 1,), None)
            uses = {n for n, on in (("MADE_COVERINGS_ON_LOTS", mine), ("LEVEL_GROUND_IN_GAME", uneven), ("MADE_THINGS_ON_LOTS", mine_too),
                                    ("NEWEST_THINGS_IN_GAME", base_parts is not parts), ("STAIRS_IN_GAME", stairs),
                                    ("BUILT_STAIRS_IN_GAME", any(offered[x[0]]["stairs"] == "built" for x in stairs))) if on}
            base, steps, sets = plan.get("foundation"), plan.get("steps", []), []
            if base is not None and for_game and not FOUNDATIONS_IN_GAME:
                return {"error": "Couldn't %s: houses on a foundation go in the game only after they've been tested in it." % doing}
            if base not in (None, "brick") and base not in walls_ok:
                return {"error": "Couldn't %s: a wall or floor isn't in your game's catalogue." % doing}
            if steps:
                rails = _lot_steps(install, _lot_version(base_parts))
                if not rails:
                    return {"error": "Couldn't %s: your game's own lots have no porch steps to copy for a lot this size." % doing}
                sets = [dict(rails, x=x[0], y=x[1], direction=x[2]) for x in steps]
            lot = lotwalls.built_lot(base_parts, name, desc, walls, floors, [((x[0], x[1]), (x[2], x[3]), x[4], lev(x, 5)) for x in roofs],
                                     int(roof, 16) if roofs and roof else 0, level=True,
                                     foundation=lotfoundation.BRICK if base == "brick" else base,
                                     flat=[p for s in sets for flight in lotsteps.set_tiles(s["x"], s["y"], s["direction"]) for p in flight[1:]])
            level_of = lambda x: x[4] + 1 if lot["raised"] and (x[4] or (x[1], x[2]) in lot["raised"]) else x[4]
            lot["uneven"], lot["made_files"] = uneven, mine + mine_too
            known = _lot_things_known(install, offered, {x[0] for x in plan.get("things", [])}) if TOTALS_IN_GAME or not for_game else {}
            sums = {False: 0, True: 0}   # (8.45: furnishings, and what stays with the house)
            if plan.get("things"):   # (stage 4: copied from the game's own bin lots, lotthings.place_things)
                sources, want, flights = {}, [], []
                for x in plan["things"]:
                    o = offered.get(x[0])
                    if not o:
                        return {"error": "Couldn't %s: a thing on it isn't in your game's own lots." % doing}
                    src = x[0] if o.get("made") else o["path"]
                    if src not in sources:
                        sources[src] = _lot_thing_parts(o)
                    if o["stairs"] == "built":
                        flights.append({"src": sources[src], "row": o["flight"], "x": x[1], "y": x[2], "direction": x[3], "level": level_of(x)})
                        continue
                    want.append({"src": sources[src], "lead": o["lead"], "x": x[1], "y": x[2], "direction": x[3], "level": level_of(x)})
                    if TOTALS_IN_GAME or not for_game:
                        k = known.get(o["guid"], {"cost": 0, "fixture": False})   # (one the catalogue doesn't have is worth nothing)
                        want[-1]["value"] = lottotals.value(k["cost"])
                        sums[k["fixture"]] += want[-1]["value"]
                try:
                    lot["resources"] = lotthings.place_things([tuple(r) for r in lot["resources"]], want, MULTI_PART_THINGS_IN_GAME,
                                                              _lot_thing_tiles(install, offered, plan["things"]))
                except lotthings.Bad as e:
                    return {"error": "Couldn't %s: %s." % (doing, e)}
            if sets:
                try:
                    lot["resources"] = lotsteps.place_steps([tuple(r) for r in lot["resources"]], sets, lot["raised"], lottotals.STEP if TOTALS_IN_GAME or not for_game else None)
                    sums[True] += len(sets) * 8 * lottotals.STEP
                except lotthings.Bad as e:
                    return {"error": "Couldn't %s: %s." % (doing, e)}
            if plan.get("things") and flights:   # (8.47: last of all, as the checker takes them off first)
                try:
                    lot["resources"] = lotflights.place([tuple(r) for r in lot["resources"]], flights, lottotals.STEP if TOTALS_IN_GAME or not for_game else None)
                    sums[True] += len(flights) * lotflights.STEPS * lottotals.STEP
                except lotthings.Bad as e:
                    return {"error": "Couldn't %s: %s." % (doing, e)}
            if TOTALS_IN_GAME or not for_game:
                _lot_worth(lot, cov, walls, floors, base, sums)
            if MODEL_IN_GAME or not for_game:
                lot = _lot_with_model(h, lot, [x[:4] + [level_of(x)] for x in plan.get("things", [])], offered)
            lot["uses"] = uses
            return lot, parts, made
        if not any(r["guid"] == room["wall"] for r in cov["walls"]) or not any(r["guid"] == room["floor"] for r in cov["floors"]):
            return {"error": "Couldn't %s: that wall or floor isn't in your game's catalogue." % doing}
        spot = lotwalls.flat_spot([struct.unpack("<f", c)[0] for c in heights["cells"]], w, d, room["width"], room["depth"])
        if not spot:
            return {"error": "Couldn't %s: there's no flat ground for a %d × %d room on this lot, clear of its "
                             "edges. Try a smaller room or a bigger lot." % (doing, room["width"], room["depth"])}
        lot = lotwalls.walled_lot(parts, name, desc, spot, room["wall"], room["floor"])
        return _lot_with_model(h, lot) if MODEL_IN_GAME or not for_game else lot, parts, made
    except lots.LotError as e:   # (975: with the ground that's too steep, so the plan can still show where it is)
        return {"error": "Couldn't %s: %s." % (doing, e), "ground": _lot_ground(parts, w, d), **({"refused": str(e)} if isinstance(e, lotmodel.Untried) else {}),
                # (1007, 1034: no one tile may be too steep by itself, and walls with no floor have no tile at all)
                **{k: [list(t) for t in getattr(e, k)] for k in ("steep", "steep_corners") if getattr(e, k, None)}}
    except (OSError, dbpf.Damaged) as e:
        return {"error": "Couldn't %s: the game's lot template couldn't be read (%s). Try again." % (doing, why(e))}


def _mansard_tops(roofs, floors, lev):
    """Lays the flat top of each mansard: the game draws only its steep sides, and its own lots close it with a floor two storeys over
    the walls it stands on (8 of 10 looked at). In the plan's most used floor. Why it can't, in words, or ""."""
    from studio import lotmodel
    for x in roofs:
        if x[4] != "mansard":
            continue
        at, i = lev(x, 5) + 2, lotmodel.FLAT_FROM
        if at > 3:
            return "a mansard roof goes on the ground floor or the storey over it"
        used = list(floors.values())
        if not used:
            return "a mansard roof's top is laid in one of the lot's floors, so lay a floor first"
        best = max(sorted(set(used)), key=used.count)
        for a in range(min(x[0], x[2]) + i, max(x[0], x[2]) - i):
            for b in range(min(x[1], x[3]) + i, max(x[1], x[3]) - i):
                floors.setdefault((a, b, at), best)
    return ""


def _lot_worth(lot, cov, walls, floors, base, sums):
    """Writes what the lot is worth into it (lottotals) and says it in lot["worth"]: {"land", "building", "things", "move_in"}."""
    from studio import lotfoundation, lottotals
    cost = {r["guid"]: r.get("cost", 0) for k in ("walls", "floors") for r in cov[k]}
    raised = lot["raised"] or set()
    built = lottotals.building([(w[2], w[3]) for w in walls], list(floors.values()), cost, len(raised),
                               len(lotfoundation.edge_walls(raised)) if raised else 0, cost.get(base, 0) if base and base != "brick" else 0)
    for n, r in enumerate(lot["resources"]):
        if tuple(r[:4]) == lottotals.KEY:
            new = lottotals.written(r[4], sums[False], sums[True], built)
            lot["resources"][n] = tuple(r[:4]) + (new,)
            lot["worth"] = {"land": lottotals.read(new)["land"], "building": built, "things": sums[False] + sums[True], "move_in": lottotals.worth(new)}


def lots_preview(h, sc, body):
    """The bin's picture of the lot, as a data URL, and its size in tiles."""
    import base64
    from studio import lots
    got = _lot_build(h, sc, body, "show it")
    if isinstance(got, dict):
        return got
    lot = got[0]
    pic = next(r[4] for r in lot["resources"] if r[0] == lots.T_PICTURE)
    return {"picture": "data:image/jpeg;base64," + base64.b64encode(pic).decode(), "tiles": [lot["width"], lot["depth"]],
            "room": list(lot.get("room") or []), "ground": _lot_ground(got[1], lot["width"], lot["depth"]),
            "rooms": lot.get("rooms", 0), "uneven": bool(lot.get("uneven")), "worth": lot.get("worth")}


def _lot_heights(parts, w, d):
    """The template's ground corner heights, x-major over (w + 1) x (d + 1), or None."""
    from studio import lotwalls
    raw = next((p[4] for p in parts if p[0] == lotwalls.T_ARRAY and p[2] == 1), None)
    try:
        heights = lotwalls.read_array(raw) if raw else None
    except lotwalls.Bad:
        heights = None
    if not heights or len(heights["cells"]) < (w + 1) * (d + 1):
        return None
    return [struct.unpack("<f", c)[0] for c in heights["cells"][:(w + 1) * (d + 1)]]


def _lot_ground(parts, w, d):
    """[[x, y]] of the tiles walls and floors can't go on, shown dark on the builder's plan: those whose own corners rise
    more than lotwalls.STEEP, too steep to level (18 Dec; before, every tile that wasn't quite flat)."""
    from studio import lotwalls
    z = _lot_heights(parts, w, d)
    if z is None:
        return []
    return [[x, y] for x in range(w) for y in range(d)
            if (lambda c: max(c) - min(c))([z[(x + i) * (d + 1) + y + j] for i in (0, 1) for j in (0, 1)]) > lotwalls.STEEP + 1e-6]


def _lot_uneven(parts, w, d):
    """[[x, y]] of the tiles whose corners aren't all at the lot's usual ground height (the ones building levels)."""
    z = _lot_heights(parts, w, d)
    if z is None:
        return []
    usual = max(set(z), key=z.count)
    return [[x, y] for x in range(w) for y in range(d)
            if any(z[(x + i) * (d + 1) + y + j] != usual for i in (0, 1) for j in (0, 1))]


LOT_VIEW_EAVE = 0.5       # (metres a made roof's eaves reach past its walls, every side: r33, from 600 of the game's own roofs)
LOT_VIEW_SLOPE = 1.0      # (rise a metre across: twice the pitch, so the Lot maker's 0.5 is 45 degrees, r33)
LOT_VIEW_EAVE_DROP = 0.225   # (the eaves' edge sits this far below the walls' top, so the roof clears the walls by 0.275 m, r33)


def _ridge_x_faces(x0, x1, y0, y1, base, hipped):
    """A roof's faces with its ridge along x (see roof_faces)."""
    e, k = LOT_VIEW_EAVE, LOT_VIEW_SLOPE
    d = y1 - y0
    low = base - LOT_VIEW_EAVE_DROP                            # (r33: the eaves' edge, under the walls' top)
    ym, top, over = (y0 + y1) / 2, low + k * (d / 2 + e), low + k * e   # (the ridge; the roof where it passes over the walls)
    ex0, ex1, ey0, ey1 = x0 - e, x1 + e, y0 - e, y1 + e
    if hipped:
        r0, r1 = x0 + d / 2, x1 - d / 2                       # (the ridge's ends: a square roof comes to a point)
        if r1 < r0:
            r0 = r1 = (x0 + x1) / 2
        return [(True, [(ex0, ey0, low), (ex1, ey0, low), (r1, ym, top), (r0, ym, top)]),
                (True, [(ex1, ey1, low), (ex0, ey1, low), (r0, ym, top), (r1, ym, top)]),
                (True, [(ex0, ey1, low), (ex0, ey0, low), (r0, ym, top)]),
                (True, [(ex1, ey0, low), (ex1, ey1, low), (r1, ym, top)])]
    return [(True, [(ex0, ey0, low), (ex1, ey0, low), (ex1, ym, top), (ex0, ym, top)]),
            (True, [(ex1, ey1, low), (ex0, ey1, low), (ex0, ym, top), (ex1, ym, top)]),
            (False, [(x0, y0, base), (x0, y1, base), (x0, y1, over), (x0, ym, top), (x0, y0, over)]),   # (the gable ends, walls up to the roof)
            (False, [(x1, y1, base), (x1, y0, base), (x1, y0, over), (x1, ym, top), (x1, y1, over)])]


def roof_faces(x0, x1, y0, y1, base, shape):
    """The faces of a made roof over tiles x0-x1, y0-y1 (the lot's own metres), its eaves at the walls' top (base):
    [(covered, [(x, y, z), ...])], covered False for a gable's end. As r16 Q2 has the game build them: a gable's
    ridge along the longer side, a tall gable's along the shorter (both along x when square), a hipped roof's ridge
    along the longer side with its ends sloped too. The eaves reach LOT_VIEW_EAVE past the walls on every side, their
    edge LOT_VIEW_EAVE_DROP below the walls' top, and the ridge is half the span plus the eave above that edge at
    LOT_VIEW_SLOPE (r33: exact for the game's own roofs). A shed's high side has no eave."""
    if shape not in ("gable", "tall", "hipped"):   # (sheds and mansards: the distance model's own, 22 Dec 2026)
        from studio import lotmodel
        return lotmodel.roof_faces(x0, x1, y0, y1, base, shape)
    w, d = x1 - x0, y1 - y0
    along_x = w <= d if shape == "tall" else w >= d   # (r16 S8: a 6 x 10 gable's ridge along the 10, a tall one's along the 6)
    if along_x:
        return _ridge_x_faces(x0, x1, y0, y1, base, shape == "hipped")
    return [(c, [(y, x, z) for x, y, z in f]) for c, f in _ridge_x_faces(y0, y1, x0, x1, base, shape == "hipped")]


def _within(f, x0, x1, y0, y1):
    """(2381) A flat face cut to the tiles x0-x1, y0-y1 seen from above, its heights kept: a roof without its eaves. They hang
    half a tile past the walls, so an upstairs wall beside a lower roof was taken for one under it, and left out."""
    for axis, edge, keep in ((0, min(x0, x1), 1), (0, max(x0, x1), -1), (1, min(y0, y1), 1), (1, max(y0, y1), -1)):
        out = []
        for p, q in zip(f, [*f[1:], *f[:1]]):
            a, b = keep * (p[axis] - edge), keep * (q[axis] - edge)
            if a >= 0:
                out.append(p)
            if (a > 0) != (b > 0) and a and b:
                k = a / (a - b)
                out.append(tuple(edge if i == axis else u + (v - u) * k for i, (u, v) in enumerate(zip(p, q))))
        f = out
        if len(f) < 3:
            return []
    return f


def lot_view_roofs(planner, pkg, lv, place, tris=None):
    """(stage 3b) A made lot's roofs for the Lot maker's view, from its ROOF record: each roof_faces' covered faces in
    the covering's top texture (laid as lot_stage lays the game's, a tile a cell, its rows along the eave) and its
    gable ends in a plain pale wall, at the ceiling's height. tris (a list): the covered faces' triangles in the lot's
    own space are added to it, for lot_wall_parts to cut the walls under them, and the gable ends are left to those
    walls (the attic walls the writer puts under each gable, lotwalls.gable_ends), as Scene draws a placed lot's."""
    import face3d
    from studio import lotwalls
    raw = next((pkg.data(e) for e in pkg.of_type(lotwalls.T_ROOF) if e[2] == 0), None)
    rows = lotwalls.read_roofs(raw)["rows"] if raw else []
    groups = {}
    for row in rows:
        ((xa, ya), (xb, yb)), la, shape, guid, _ = lotwalls.roof_of(row)
        if shape is None:
            continue
        name = roof_patterns(planner).get(guid) or _catalog_scripts(planner)["roofs"].get(guid) or _catalog_scripts(planner)["roofs"].get(0)
        tid = _roof_tex(planner, name) if name else None
        base = _level_at(lv, la + 1, (xa + xb) / 2, (ya + yb) / 2)   # (lot_levels counts from level -1)
        if base is None:
            continue
        for covered, f in roof_faces(xa, xb, ya, yb, base, shape):
            if tris is not None:
                if not covered:
                    continue
                g = _within(f, xa, xb, ya, yb)
                tris += [(g[0], g[i], g[i + 1]) for i in range(1, len(g) - 1)]
            key = (tid if covered and tid else "lm-gable", covered)
            V, uv, T, N = groups.setdefault(key, ([], [], [], []))
            (x0, y0, z0), (x1, y1, z1), (x2, y2, z2) = f[0], f[1], f[2]
            ux, uy, uz, vx, vy, vz = x1 - x0, y1 - y0, z1 - z0, x2 - x0, y2 - y0, z2 - z0
            nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
            ln = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
            if covered and nz < 0 or not covered and (nx * (x0 - (xa + xb) / 2) + ny * (y0 - (ya + yb) / 2)) < 0:
                nx, ny, nz = -nx, -ny, -nz   # (up for the covered faces, out for a gable's end)
            hx, hy = nx / ln, ny / ln
            down = math.hypot(hx, hy)
            k = len(V)
            for X, Y, Z in f:
                V.append(place(X, Y, Z))
                if covered and down > 0.05:   # (one cell a tile seen from above, its rows along the eave)
                    uv.append((X * -hy / down + Y * hx / down, (X * hx + Y * hy) / down))
                else:
                    uv.append((X + Y, Z) if not covered else (X, Y))
                N.append((-nx / ln, -ny / ln, nz / ln))
            T += [(k, k + i, k + i + 1) for i in range(1, len(f) - 1)]
    if any(k[0] == "lm-gable" for k in groups):
        planner._png("lm-gable", lambda: (4, 4, 0, bytes(LOT_VIEW_GABLE + (255,)) * 16))
    return [{"mesh": dict(face3d.mesh_json(V, uv, T, N), **({"roof": 1, "repeat": 1} if covered else {"wall": 1, "repeat": 1})), "tex": tid}
            for (tid, covered), (V, uv, T, N) in groups.items()]


LOT_VIEW_GABLE = (226, 221, 208)   # (a made gable's end in the view: the game fills it with the walls below, to be seen in the sitting)
LOT_VIEW_LAWN = (104, 150, 76)   # (the lot's ground in the Lot maker's view: its template has no model of its own)


def lots_view(h, sc, body):
    """(stage 3) The lot being made, in 3D for the Lot maker's small view: its floors and walls in the game's own
    coverings, read from the made lot's records exactly as Scene reads a placed lot's (lot_floor_parts,
    lot_wall_parts), the template's own street among its floors, on a flat lawn, as a stage S3View draws (lot_stage's form)."""
    import dbpf
    import face3d
    from studio import dbpf_write
    from studio import lots
    _lot_ask(body)   # (a request its page didn't send is refused before anything is read)
    where = body.get("where", "middle")   # (Scene's set: where the scene stands, as for a placed lot; the view: the middle)
    if where not in LOT_WHERE:
        raise Bad("bad request")
    planner = h._get_planner()
    if not h._planner_ready(planner):
        return {"error": "The game's 3D files aren't read yet. Try again in a minute."}
    got = _lot_build(h, sc, body, "draw it")
    if isinstance(got, dict):
        return got
    lot = got[0]
    if lot.get("made_files"):   # (drawn from Downloads, as a placed lot's custom coverings are)
        planner = lot_planner(planner, os.path.dirname(got[2].folder))
    p = dbpf.Package("made lot", dbpf_write.package_bytes(lot["resources"]))
    w, d = lot["width"], lot["depth"]
    lv = lot_levels(p)
    if not lv:
        return {"error": "Couldn't draw it: the lot's heights couldn't be read."}
    sx, sy = (w + lots.STREET) / 2, d / 2            # (the middle of the part that can be built on: its street is x 0 to 9)
    ground_walls = [x for x in (body.get("plan") or {}).get("walls") or [] if len(x) < 7 or x[6] == 0]
    if where != "middle" and ground_walls:   # (on a tile's middle, never on a wall line)
        xs, ys = [v for x in ground_walls for v in (x[0], x[2])], [v for x in ground_walls for v in (x[1], x[3])]
        sy = math.floor((min(ys) + max(ys)) / 2) + 0.5
        sx = math.floor((min(xs) + max(xs)) / 2) + 0.5 if where == "inside" else max(lots.STREET + 1.5, min(xs) - 2.5)   # (front: off the street)
    # (8.45: inside a house on a foundation the scene stands on its raised floor, a level up)
    on = 2 if where == "inside" and (int(sx), int(sy)) in (lot.get("raised") or ()) else 1
    ground, lawn = _level_at(lv, on, sx, sy) or 0.0, _level_at(lv, 1, sx, sy) or 0.0
    place = lambda X, Y, Z: (sx - X, sy - Y, Z - ground)
    turn = lambda nx, ny, nz: (-nx, -ny, nz)
    out = []
    planner._png("lm-lawn", lambda: (4, 4, 0, bytes(LOT_VIEW_LAWN + (255,)) * 16))
    V = [place(X, Y, lawn - 0.01) for X, Y in ((0, 0), (w, 0), (w, d), (0, d))]   # (1 cm under the floors, so they never fight)
    out.append({"mesh": dict(face3d.mesh_json(V, [(0, 0), (1, 0), (1, 1), (0, 1)], [(0, 1, 2), (0, 2, 3)], [(0, 0, 1)] * 4), ground=1, **({"light": 0.6} if where == "middle" else {})), "tex": "lm-lawn"})   # (the view's light comes from the sides, for its walls)
    try:
        out += lot_floor_parts(planner, p, lv, (0, w, 0, d), place)
        tris = []   # (18 Dec: the roofs first, so the attic walls under a gable stop at the roof, not 3 m up through it)
        roofs = lot_view_roofs(planner, p, lv, place, tris)
        out += lot_wall_parts(planner, p, lv, place, turn, roofs=tris)[0]
        if where == "middle":   # (2392: a slope catches the light of two sides and the sky; as light as the walls, a grey roof looked white)
            roofs = [dict(r, mesh=dict(r["mesh"], light=0.3)) for r in roofs]
        out += roofs
    except Exception as e:  # noqa: BLE001 - one odd covering shouldn't stop the view
        log.info("Studio: the Lot maker's view couldn't draw a covering: %s", e)
        return {"error": "Couldn't draw it: a wall or floor couldn't be read from your game's files."}
    info = {"w": w, "d": d, "spot": [round(sx, 3), round(sy, 3)], "level": on, "floors": [[on, 0.0]]}
    return {"body": {"parts": out}, "room": True, "noshadow": True, "noframe": True, "label": "Lot", "slots": [], "use": "", "lot": info}

def lots_check(h, sc, body):
    """The Check button: the lot made and checked as Put in the lot bin would check it, not saved."""
    from studio import cc_check, dbpf_write
    got = _lot_build(h, sc, body, "check it")
    if isinstance(got, dict):   # (1314: a lot it checked and won't take is an answer, not a check that failed)
        return {"ok": False, "problems": [got["refused"] + "."], "size": 0, "resources": 0, "kinds": {}, "next": ""} if got.get("refused") else got
    lot, parts, made = got
    raw = dbpf_write.package_bytes(lot["resources"])
    rep = cc_check.check_lot(raw, parts)
    kinds = {}
    for r in rep.resources:
        kinds[r["kind"]] = kinds.get(r["kind"], 0) + 1
    return {"ok": rep.ok, "problems": rep.problems[:5], "size": len(raw), "resources": len(lot["resources"]), "kinds": kinds,
            "next": made.next_lot()}


def lots_put(h, sc, body):
    """Put in the lot bin: the player's click, the game closed, checked twice, the lowest free cx_ number, recorded with
    Undo. Refused for anything still waiting for its sitting (_lot_held)."""
    from studio import dbpf_write
    room = _lot_ask(body)[5]
    held = _lot_held(room)
    if held:
        return {"error": "Couldn't put it in the lot bin: %s go in the game only after they've been tested in it."
                         % held}
    got = _lot_build(h, sc, body, "put it in the lot bin", for_game=True)
    if isinstance(got, dict):
        return got
    lot, parts, made = got
    try:
        rec = made.save(None, dbpf_write.package_bytes(lot["resources"]), parts, what=lot["name"], place="lotcatalog", kind="lot", uses=_lot_uses(room, lot))
    except dbpf_write.Refused as e:
        return {"error": str(e)}
    return {"ok": True, "file": rec["file"]}


FAMILY_MOST = 8   # (the game's households hold at most 8 Sims)


def lots_family(h, sc, body):
    """(Phase 6 extra) A family and their home: the lot into the lot bin and the photo Sims body["sims"] ([{"id",
    "age"}], 1 to FAMILY_MOST) into SavedSims together, each as Put in the lot bin and Put in the game do it (the gate,
    the made record, Undo). All or nothing: if one can't go in, the ones already in come out again. The player then
    places the lot, makes the family from the Sim Bin and moves them in, with the game's own tools. Switched off with
    Put in the lot bin."""
    from studio import dbpf_write, savedsim
    sims = body.get("sims")
    if not isinstance(sims, list) or not 1 <= len(sims) <= FAMILY_MOST or any(
            not isinstance(s, dict) or set(s) - {"id", "age"} or not isinstance(s.get("id"), str) or not re.fullmatch(r"[0-9a-f]{16}", s["id"])
            or s.get("age") is not None and s.get("age") not in savedsim.AGES for s in sims):
        raise Bad("bad request")
    room = _lot_ask(body)[5]
    held = _lot_held(room)
    if held:
        return {"error": "Couldn't put them in the game: %s go in the game only after they've been tested in it."
                         % held}
    known = {x["id"]: x for x in sc.photo_sims()["sims"]}
    if any(s["id"] not in known for s in sims):
        raise Bad("that photo Sim can't be found")
    got = _lot_build(h, sc, body, "put them in the game", for_game=True)   # (built and checked before anything goes in)
    if isinstance(got, dict):
        return got
    lot, parts, made = got
    off = []
    put = []   # [(saved Sim's file, the files made for it: its face details, its facial hair)]

    def back(why):
        """The ones already in come out again, newest first, face details too; any that can't are named (audit
        20 Dec: "Nothing was put in" was said even when a Sim stayed)."""
        stayed = []
        for f, details in reversed(put):
            try:
                made.undo(f, "savedsims")
            except dbpf_write.Refused as e:
                log.warning("Studio: a family's Sim couldn't be taken out again: %s", e)
                stayed.append(f)
                continue
            for file in details:
                try:
                    made.undo(file, "downloads")
                except dbpf_write.Refused as e:   # (still recorded: the made list's Undo can take it out)
                    log.warning("Studio: a family's face details couldn't be taken out again: %s", e)
        if not stayed:
            return {"error": "%s Nothing was put in." % why}
        names = ", ".join(os.path.splitext(f)[0] for f in reversed(stayed))
        return {"error": "%s %s stayed in the Sim Bin: open %s in Studio and press Undo under In the game." % (why, names, "them" if len(stayed) == 1 else "each")}
    try:
        for s in sims:
            r = photo_sim_into_game(h, sc, {"id": s["id"], "age": s.get("age"), "hood": body.get("hood", ""), "again": True})   # (a file of their own, so Undo takes out only the family's)
            if r.get("error"):
                return back("%s (%s)." % (r["error"].rstrip("."), known[s["id"]]["name"]))
            put.append((r["file"], r.get("details") or ()))
            if r.get("off"):   # (661: what they had here that the game's copy hasn't, said for each)
                off.append({"name": known[s["id"]]["name"], "off": r["off"]})
        rec = made.save(None, dbpf_write.package_bytes(lot["resources"]), parts, what=lot["name"], place="lotcatalog", kind="lot", uses=_lot_uses(room, lot))
    except dbpf_write.Refused as e:
        return back(str(e))
    except BaseException:   # (anything unexpected: nothing stays in half done)
        back("")
        raise
    return {"ok": True, "lot": rec["file"], "sims": [f for f, _ in put], "name": lot["name"], **({"off": off} if off else {})}


def lots_family_undo(h, sc, body):
    """Undo a family and their home: the lot out of the lot bin and each Sim out of SavedSims (never deleted)."""
    import sims2pack
    from studio import dbpf_write
    lot, sims = body.get("lot"), body.get("sims")
    if not isinstance(lot, str) or not isinstance(sims, list) or len(sims) > FAMILY_MOST or not all(isinstance(f, str) and sims2pack.plain_name(f) for f in sims):
        raise Bad("bad request")
    _, _, made = _ingame_place(h, sc, body.get("hood", ""))
    left = []
    for f, place in [(lot, "lotcatalog")] + [(f, "savedsims") for f in sims]:
        try:
            made.undo(f, place)
        except dbpf_write.Refused as e:
            left.append(str(e))
    return {"error": " ".join(dict.fromkeys(left))} if left else {"ok": True}


LOT_PACK_FILE = "lotSegmentForUpload.sims"   # (the name the game itself gives a lot in a Sims2Pack, research r10 §3)


def lots_sims2pack(h, sc, body):
    """(Phase 6 extra) The lot as a Sims2Pack for another player to install: the same package Put in the lot bin
    writes, packed as the game packs a lot (one file, LOT_PACK_FILE, type Lot; a made lot has no household or Sims),
    in the game's own layout (sims2pack.write, r10 §4), with the walls and floors made here that it uses, as the game packs custom content (r46). Made in the outgoing folder for the page to save, as shared
    files are; nothing goes in the game. Switched off with Put in the lot bin, since another player's game would take
    what this one hasn't been seen to."""
    import sims2pack
    from studio import cc_check, dbpf_write
    room = _lot_ask(body)[5]
    held = _lot_held(room)
    if held:
        return {"error": "Couldn't make the Sims2Pack: %s go to other players only after they've been tested in the game."
                         % held}
    got = _lot_build(h, sc, body, "make the Sims2Pack", for_game=True)
    if isinstance(got, dict):
        return got
    lot = got[0]
    # (audit of 8.47, item 30) held to what Put in the lot bin is: the lot check, then the gate. The player who installs it
    # has no tracker to check it or take it out again
    raw = dbpf_write.package_bytes(lot["resources"])
    rep = cc_check.check_lot(raw, got[1])
    wrong = rep.problems[:1] if not rep.ok else dbpf_write.gate_problems(raw, rep, lot=True)[:1]
    if wrong:
        return {"error": "Couldn't make the Sims2Pack: %s." % wrong[0].rstrip(".")}
    name = (re.sub(r'[\\/:*?"<>|\x00-\x1f\x7f]', "", lot["name"]).strip(" .")[:80] or "My lot") + ".Sims2Pack"
    out_dir, _ = _share_dirs(sc)
    _tidy_outgoing(out_dir)
    token = secrets.token_hex(16)
    folder = os.path.join(out_dir, token)
    os.makedirs(folder)
    try:
        pack = sims2pack.Pack("Lot", [sims2pack.PackedFile(LOT_PACK_FILE, "Lot", raw)]
                              + _lot_pack_files(got[2], lot.get("made_files") or ()))
        sims2pack.write(os.path.join(folder, name), pack)
    except (ValueError, OSError, Bad) as e:
        shutil.rmtree(folder, ignore_errors=True)
        return {"error": "Couldn't make the Sims2Pack: %s." % why(e)}
    except dbpf_write.Refused as e:   # (the record of what's been made couldn't be read)
        shutil.rmtree(folder, ignore_errors=True)
        return {"error": str(e)}
    return {"token": token, "name": name, "size": os.path.getsize(os.path.join(folder, name))}


# (Phase 6 extra) What the tracker made, as the game's own Sims2Pack for a friend without the tracker. The type text
# for each file is the packager's own (research r10 §3, r13 §1): "sim" for a saved Sim (exact, real files), "Object",
# "WallPattern" and "FloorPattern" (exact, a real pack); the Sim part names (Hairtone, Top, Bottom, Fullbody,
# Eyecolor, Skintone, FullFaceMakeup) are the game's table's, not yet seen in a real pack. The Clean Installer sorts
# by what's in each file (r12), so the text is a label.
MADE_PACK_TYPES = {"furniture": "Object", "table": "Object", "decor": "Object", "eyes": "Eyecolor", "skin": "Skintone",
                   "makeup": "FullFaceMakeup", "hairstyle": "Hairtone", "accessories": "Accesory"}   # ("Accesory": the game's own spelling, r13)
RECOLOUR_PACK_TYPES = {"hair": "Hairtone", "top": "Top", "bottom": "Bottom", "outfit": "Fullbody"}
MADE_PACK_MOST = 50


def _made_switched_on(rec, raw=None):
    """Whether a made record's kind is switched on for the player's own game, so Put it back may save it again, and it may
    go to another player's in a Sims2Pack too (a friend's game takes it with no tracker to check or undo it). Saved Sims
    and songs are always on; what a Sim wears that's still off is never written into them. raw: a saved Sim's own bytes, where they're to hand."""
    kind = rec.get("kind")
    if rec.get("place") in ("savedsims", "music"):   # (1134: but for a kind of wear switched off since)
        if raw and not WEAR_IN_GAME and rec["place"] == "savedsims":   # (1143: 8.80 and 8.81 kept no note of it, so the Sim is read)
            import dbpf
            from studio import savedsim
            try:
                if savedsim.wears(raw):
                    return False
            except (dbpf.Damaged, savedsim.Cannot, struct.error, StopIteration, KeyError, ValueError):
                pass   # (the check says what's wrong with it)
        return all(globals().get(n) is True for n in rec.get("uses") or ())
    if not all(globals().get(n) is True for n in (rec.get("uses") or (LOT_SWITCHES if rec.get("place") == "lotcatalog" else ()))):
        return False
    if rec.get("place") == "lotcatalog":
        return True
    if kind == "table" and not rec.get("uses") and not str(rec.get("what") or "").startswith("the table "):
        return MEASURED_IN_GAME and FURNITURE_SIZES_IN_GAME   # (furniture from sizes put in before its switch was kept with it: 8.61)
    if kind == "makeup" and str(rec.get("what") or "").startswith("the face details"):
        return DETAILS_IN_GAME and MAKEUP_IN_GAME
    if kind == "covering" and re.match(r"the (?:shared )?(?:%s) “" % "|".join(OUTDOORS.values()), str(rec.get("what") or "")):
        return OUTDOORS_IN_GAME
    return {"recolour": True, "furniture": FURNITURE_IN_GAME, "makeup": MAKEUP_IN_GAME, "eyes": EYES_IN_GAME,
            "skin": SKINS_IN_GAME, "hairstyle": HAIRSTYLES_IN_GAME, "covering": COVERINGS_IN_GAME,
            "table": MEASURED_IN_GAME, "decor": DECOR_IN_GAME, "accessories": ACCESSORIES_IN_GAME, "clothes": SHAPES_IN_GAME, "petcoat": PETS_IN_GAME}.get(kind, False)


def _made_pack_type(rec, raw):
    """The packager's type text for one made file."""
    import dbpf
    from studio import coverings
    if rec.get("place") == "savedsims":
        return "sim"
    kind = rec.get("kind")
    if kind == "covering":
        from studio import fences, outdoors
        try:
            p = dbpf.Package("", raw)
            for t, name in ((fences.FENCE, "Fence"), (outdoors.ROOF, "RoofPattern"), (outdoors.GROUND, "TerrainPaint")):   # (8.47; r13)
                if any(e[0] == t for e in p.entries):
                    return name
            props = next((coverings.entry_props(p.data(e)) for e in p.of_type(coverings.COVER)), None) or {}
        except (dbpf.Damaged, ValueError):
            props = {}
        return {"wall": "WallPattern", "floor": "FloorPattern"}.get(props.get("type"), "UnknownType")
    if kind == "recolour":
        m = re.match(r"the (?:shared )?(hair|top|bottom|outfit) recolour", str(rec.get("what") or ""))
        return RECOLOUR_PACK_TYPES[m.group(1)] if m else "UnknownType"
    if kind == "clothes":   # (8.47: a new shape)
        m = re.match(r"the (?:shared )?(top|bottom|outfit) “", str(rec.get("what") or ""))
        return RECOLOUR_PACK_TYPES[m.group(1)] if m else "UnknownType"
    return MADE_PACK_TYPES.get(kind, "UnknownType")


def made_sims2pack(h, sc, body):
    """(Phase 6 extra) Made items ("files": their names in Downloads' "Sims 2 Tracker made") and saved Sims ("sims":
    their names in SavedSims), as the tracker recorded and still has them, unchanged since, packed as one Sims2Pack
    (sims2pack.write) in the outgoing folder for the page to save, as shared files are. A tracker-made file one of them
    needs goes in too; other custom content from Downloads is only named (it's other people's to share). Nothing in
    the game changes."""
    import sims2pack
    from studio import cc_check, dbpf_write
    files, sims, hood = (body.get(k, d) for k, d in (("files", []), ("sims", []), ("hood", ""))) if isinstance(body, dict) else (None,) * 3
    names = lambda v: isinstance(v, list) and len(v) <= MADE_PACK_MOST and len(set(v)) == len(v) and all(
        isinstance(f, str) and sims2pack.plain_name(f) and f.lower().endswith(".package") for f in v)
    if not names(files) or not names(sims) or not files and not sims or len(files) + len(sims) > MADE_PACK_MOST or not isinstance(hood, str):
        raise Bad("bad request")
    doing = "make the Sims2Pack"
    try:
        _, _, made = _ingame_place(h, sc, hood)
        rows = made.manifest()["made"]
    except Bad as e:
        return {"error": "Couldn't %s: %s." % (doing, e)}
    except dbpf_write.Refused as e:
        return {"error": str(e)}
    live = {}
    for r in rows:
        place = r.get("place", "downloads")
        if not r.get("undone") and r.get("state") == "saved" and (place == "savedsims" or place == "downloads" and r.get("kind") in MADE_KINDS):
            live[(place, r["file"])] = r
    want = [("downloads", f) for f in files] + [("savedsims", f) for f in sims]
    packed, needs, done = [], [], set()
    while want:
        key = want.pop(0)
        if key in done:
            continue
        done.add(key)
        rec = live.get(key)
        if rec is None:
            return {"error": "Couldn't %s: “%s” isn't one the tracker made and still has in the game." % (doing, key[1])}
        if not _made_switched_on(rec):
            return {"error": "Couldn't %s: “%s” is a kind still waiting for its test in the game, so it can't go to "
                             "another player's game yet." % (doing, key[1])}
        path = os.path.join(made.saved_sims if key[0] == "savedsims" else made.folder, key[1])
        try:
            with open(path, "rb") as f:
                raw = f.read(cc_check.MAX_PACKAGE + 1)
        except OSError as e:
            return {"error": "Couldn't %s: “%s” couldn't be read (%s)." % (doing, key[1], why(e))}
        if hashlib.sha256(raw).hexdigest() != rec["sha256"]:
            return {"error": "Couldn't %s: “%s” has changed since the tracker made it, so it isn't packed." % (doing, key[1])}
        if key[0] == "savedsims" and not _made_switched_on(rec, raw):
            return {"error": "Couldn't %s: “%s” is a kind the tracker has stopped putting in the game for now." % (doing, key[1])}
        what = re.sub(r"^the (?:shared )?", "", str(rec.get("what") or ""))
        packed.append(sims2pack.PackedFile(key[1], _made_pack_type(rec, raw), raw, display_name=what[:200]))
        for n in rec.get("needs_downloads") or ():
            where = str(n[3]) if isinstance(n, list) and len(n) == 4 else ""
            head, _, tail = where.replace("/", "\\").partition("\\")
            if head == dbpf_write.FOLDER and ("downloads", tail) in live:
                want.append(("downloads", tail))
            elif where and where not in needs:
                needs.append(where)
    sims_in = [p for p in packed if p.type == "sim"]
    kind = "Sim" if sims_in else packed[0].type if len({p.type for p in packed}) == 1 else "Object"
    title = (packed[0].display_name or packed[0].name[:-8]) if len(files) + len(sims) == 1 else "%d made items" % (len(files) + len(sims))
    name = (re.sub(r'[\\/:*?"<>|\x00-\x1f\x7f“”]', "", title).strip(" .")[:80] or "Made items") + ".Sims2Pack"
    out_dir, _ = _share_dirs(sc)
    _tidy_outgoing(out_dir)
    token = secrets.token_hex(16)
    folder = os.path.join(out_dir, token)
    os.makedirs(folder)
    try:
        sims2pack.write(os.path.join(folder, name), sims2pack.Pack(kind, packed))
    except (ValueError, OSError) as e:
        shutil.rmtree(folder, ignore_errors=True)
        return {"error": "Couldn't %s: %s." % (doing, why(e))}
    return {"token": token, "name": name, "size": os.path.getsize(os.path.join(folder, name)), "files": [p.name for p in packed],
            "needs": needs[:40]}


def _lot_sizes(temps):
    """[{"kind", "width", "depth"}]: the templates the Lot maker can make a lot from, homes first, smallest first."""
    import dbpf
    from studio import lots
    sizes = []
    for k, w, d in sorted(temps, key=lambda x: (x[0] != "home", x[1] * x[2], x[1])):
        try:
            lots.plain_def(_lot_parts(temps[(k, w, d)]))
        except (lots.LotError, OSError, ValueError, dbpf.Damaged):
            continue
        sizes.append({"kind": k, "width": w, "depth": d})
    return sizes


# ---- (Phase 6 stage 7) From a real building: buildings near a place from OpenStreetMap (the public Overpass service,
# only when the player asks, or a map file they saved), and one of them proposed on the Lot maker's grid
# (studio/building.py) for the player to change. Nothing here reads or writes the game.
AREA_RADIUS = 80          # metres round the place
AREA_MOST = 200           # buildings listed, the nearest first


def _osm_cache(h):
    return os.path.join(_scenes(h).root, "osm")


def lots_area(h, body):
    """{"buildings": [{"id", "name", "kind", "levels", "height", "roof", "outline", "holes", "across"}], "left_out",
    "credit", "centre"} near the place the player gave, or from their map file; {"error"} otherwise."""
    from studio import building, osm_outline
    if not isinstance(body, dict) or not (isinstance(body.get("place"), str) ^ isinstance(body.get("file"), str)):
        raise Bad("bad request")
    centre = data = found = None
    told = {}
    if isinstance(body.get("file"), str):
        if len(body["file"]) > osm_outline.MAX_BYTES * 4 // 3 + 8:
            return {"error": "Couldn't read the map file: it's too big. Export a smaller area."}
        try:
            data = base64.b64decode(body["file"], validate=True)
        except ValueError:
            raise Bad("bad request") from None
    try:
        if data is None:
            centre = building.place_of(body["place"])
            if centre is None:   # (8.37, item 35) an address or postcode, through OpenStreetMap's search
                text = body["place"].strip()
                if not text or "://" in text or len(text) > osm_outline.SEARCH_MOST:
                    return {"error": "Couldn't find that place: type an address, a postcode or its position as 52.2022, 0.1334, or paste a map link that has it. Try again."}
                hit = osm_outline.find_place(text, cache_dir=_osm_cache(h))
                if hit is None:
                    return {"error": "Couldn't find that place: OpenStreetMap's search doesn't know it. Type the full address, or its position, then try again."}
                centre, found = (hit[0], hit[1]), hit[2]
            data = osm_outline.fetch_area(centre[0], centre[1], AREA_RADIUS, cache_dir=_osm_cache(h), told=told)
        got = osm_outline.read_area(data, centre)
    except ValueError as e:
        if isinstance(body.get("file"), str) and not str(e).startswith("Couldn't"):   # (8.35: a file the player saved; its fault is too technical to say)
            return {"error": "Couldn't read that map file. Try exporting it again from openstreetmap.org."}
        return {"error": str(e) if str(e).startswith("Couldn't") else "Couldn't read the map: %s" % e}
    near = lambda b: min(math.hypot(x, y) for x, y in b["outline"])
    rows = []
    for b in sorted(got["buildings"], key=near)[:AREA_MOST]:
        xs, ys = [p[0] for p in b["outline"]], [p[1] for p in b["outline"]]
        rows.append({"id": b["id"], "name": b["name"] or "", "kind": b["kind"], "levels": b["levels"], "height": b["height"],
                     "roof": b["roof"] or "", "outline": [[round(x, 2), round(y, 2)] for x, y in b["outline"]],
                     "holes": [[[round(x, 2), round(y, 2)] for x, y in r] for r in b["holes"]],
                     "across": [round(max(xs) - min(xs), 1), round(max(ys) - min(ys), 1)]})
    out = {"buildings": rows, "left_out": len(got["left_out"]), "credit": osm_outline.ATTRIBUTION,
           "centre": list(centre) if centre else None}
    if found:
        out["found"] = found
    if told:   # (722: the service didn't answer)
        out["kept"] = told["kept"]
    return out


def _lot_sloping(temps):
    """size -> the template's sloping tiles on the Lot maker's plan (its tileFromLot), for building.proposal."""
    def ground(size):
        w, d = size["width"], size["depth"]
        try:
            return {(d - 1 - y, w - 1 - x) for x, y in _lot_uneven(_lot_parts(temps[(size["kind"], w, d)]), w, d)}
        except (KeyError, OSError, ValueError):
            return set()
    return ground


def lots_planread(h, sc, body):
    """The room labels on a floor plan picture (planread.read_picture; base64 in "picture"): {"rooms", "area", "text"},
    with "none" when Windows has no text reading here; {"error"} when it can't be read."""
    from studio import planread
    if not isinstance(body, dict) or not isinstance(body.get("picture"), str):
        raise Bad("bad request")
    if len(body["picture"]) > planread.MAX_BYTES * 4 // 3 + 8:
        return {"error": "Couldn't read the plan: that picture is too big."}
    try:
        data = base64.b64decode(body["picture"], validate=True)
    except ValueError:
        raise Bad("bad request") from None
    try:
        return planread.read_picture(data, os.path.join(_scenes(h).root, "planread"))
    except planread.Unread as e:
        return {"error": "Couldn't read the plan: %s." % e}


def _lot_scale_ok(body):
    """A request's "scale" (tiles a metre, r26: the page's Room size) is left out or one building.SCALES has."""
    from studio import building
    s = body.get("scale", 1.0)
    return type(s) in (int, float) and not isinstance(s, bool) and s in building.SCALES


def lots_scan(h, sc, body):
    """A phone's room scan (RoomPlan JSON, base64) proposed on the grid (roomscan.proposal): on the lot size the
    player has chosen ("size": [width, depth]), or the smallest that takes it; {"error"} otherwise."""
    from studio import roomscan
    size = body.get("size") if isinstance(body, dict) else None
    if (not isinstance(body, dict) or not isinstance(body.get("file"), str) or body.get("kind") not in ("home", "community")
            or size is not None and not (isinstance(size, list) and len(size) == 2 and all(type(v) is int for v in size))
            or not isinstance(body.get("hood", ""), str) or not _lot_scale_ok(body)):
        raise Bad("bad request")
    if len(body["file"]) > roomscan.MAX_BYTES * 4 // 3 + 8:
        return {"error": "Couldn't read the room scan: it's too big."}
    try:
        data = base64.b64decode(body["file"], validate=True)
    except ValueError:
        raise Bad("bad request") from None
    try:
        _, _, _, temps = _lot_place(h, sc, body.get("hood", ""))
    except Bad as e:
        return {"error": "Couldn't open the Lot maker: %s." % e}
    sizes = _lot_sizes(temps)
    if size:
        sizes = [s for s in sizes if s["kind"] == body["kind"] and [s["width"], s["depth"]] == size]
    try:
        return roomscan.proposal(roomscan.read(data), sizes, body["kind"], _lot_sloping(temps), chosen=bool(size), scale=body.get("scale", 1.0))
    except roomscan.Bad as e:
        return {"error": "Couldn't use the room scan: %s." % e}


def lots_building(h, sc, body):
    """One building proposed on the grid for the player's game's lot sizes (building.proposal); {"error"}."""
    from studio import building
    if (not isinstance(body, dict) or not isinstance(body.get("building"), dict) or body.get("kind") not in ("home", "community")
            or body.get("turn") is not None and type(body.get("turn")) is not int or not isinstance(body.get("hood", ""), str)
            or not _lot_scale_ok(body)):
        raise Bad("bad request")
    b = body["building"]
    for k, kinds in (("levels", (int, type(None))), ("height", (int, float, type(None))), ("roof", (str, type(None))), ("kind", (str, type(None)))):
        if type(b.get(k)) not in kinds:
            raise Bad("bad request")
    try:
        _, _, _, temps = _lot_place(h, sc, body.get("hood", ""))
    except Bad as e:
        return {"error": "Couldn't open the Lot maker: %s." % e}
    try:
        return building.proposal(b, _lot_sizes(temps), body["kind"], body.get("turn"), _lot_sloping(temps), scale=body.get("scale", 1.0))
    except building.Bad as e:
        return {"error": "Couldn't build it: %s." % e}


def lots_colours(h, sc, body):
    """{"matches": [[{"guid", "name", "colour"}]]}: for each colour the player picked in a photo of a room (sRGB), the
    game's walls or floors nearest it, by their textures' mean colour (worked out once for the 3D files' index)."""
    from studio import coverings, recolour
    cols = body.get("colours") if isinstance(body, dict) else None
    if (body.get("kind") not in ("wall", "floor") or not isinstance(cols, list) or not 1 <= len(cols) <= 6
            or not all(isinstance(c, list) and len(c) == 3 and all(type(v) is int and 0 <= v <= 255 for v in c) for c in cols)
            or not isinstance(body.get("hood", ""), str)):
        raise Bad("bad request")
    got = _make_ready(h, sc, body.get("hood", ""), "match the colours")
    if isinstance(got, dict):
        return got
    planner, install, _ = got
    src = _covering_source(planner, install)
    cache = _cache(planner).setdefault("cover_labs", {})
    with _lock:
        labs = cache.get(install)
    if labs is None:
        labs = {}
        for k, props in src.items().items():
            lab = coverings.colour_of(src, k) if coverings.kind_of(props) in coverings.KINDS else None
            if lab is not None:
                labs[k] = (coverings.kind_of(props), str(props.get("name") or props.get("material")), lab)
        with _lock:
            cache[install] = labs
    mine = {k: v[2] for k, v in labs.items() if v[0] == body["kind"]}
    hexed = lambda lab: "#%02x%02x%02x" % tuple(max(0, min(255, round(c))) for c in recolour.rgb(lab))
    return {"matches": [[{"guid": k, "name": labs[k][1], "colour": hexed(labs[k][2])} for k in coverings.nearest(mine, c)] for c in cols]}


def lots_undo(h, sc, body):
    """Undo: the lot's file moved out of the lot bin into the tracker's data folder (never deleted). Lots already
    placed in a neighbourhood stay there."""
    from studio import dbpf_write
    _, _, made = _ingame_place(h, sc, body.get("hood", ""))
    try:
        made.undo(body.get("file"), "lotcatalog")
    except dbpf_write.Refused as e:
        return {"error": str(e)}
    return {"ok": True, "put_back": can_put_back(made, body.get("file"), "lotcatalog")}


