# Sims 2 Tracker Studio's server: lots into the lot bin, tables from sizes and decor from a photo.
# One of the files studio/studio_server.py runs into its own namespace, in the order of SERVER_PARTS, so every
# name here is still studio_server.<name>, as it was before the server was split into parts (8.30).

# ---------------------------------------------------------------- (Phase 6) the Lot maker
# Stage 2: an empty lot of any size the game has a template for, into the game's lot bin (studio/lots.py), through
# MadeFolder.save's place "lotcatalog": the game closed, checked twice against the template it was made from, the
# lowest free cx_ number, recorded, Undo, Tracker's changes. Shown and checked now; saved only after Phase 6's first
# sitting (S1) has shown the bin lists it, places it and the lot loads.
LOTS_IN_GAME = True   # (switched on in 8.05: Sitting 1 part C, 16 Dec, the bin listed six made lots, placed and loaded)
# Stage 2b: one room of ordinary walls with a floor (studio/lotwalls.py), on flat ground clear of the edges (lotwalls.safe_area). Its
# own switch: on only once the sitting has loaded such a lot, its rooms lit and scored. Stage 3's builder rides on it
# for ground-floor walls, floors and paint (Sitting 1 parts D and E); roofs and an upstairs keep their own switches.
ROOMS_IN_GAME = True
# Stage 3b roofs (Sitting 1 part F) and stage 3's second storey (part G): off until their part of the sitting.
ROOFS_IN_GAME = True   # (switched on in 8.23: the 19 Dec night sitting set the game's own gable beside ours; both show
# and hide alike in every view: drawn with the Roof tool or one floor up with walls up, hidden on the ground floor)
UPSTAIRS_IN_GAME = True   # (switched on in 8.26: on 20 Dec, B2 made in 8.25 took the game's stairs and a one-Sim family and
# saved with him outside, downstairs and upstairs; the earlier hangs were the part order fixed in 8.25, r99)
# (18 Dec 2026) Building on the gently uneven ground of the game's home templates: the lot is built on ground levelled
# under its walls, floors and roofs as Build mode levels it (lotwalls.level_ground, r33 and r68), up to lotwalls.STEEP,
# for the plan, its 3D view, Check and Scene alike. Off, a lot that needed levelling waits to go in the game (the lot
# bin, with a family, or as a Sims2Pack) and only perfectly flat lots go in. On once a sitting has placed a levelled lot
# from the bin and seen its walls stand on the ground, nothing floating or buried, and Build mode add to it.
LEVEL_GROUND_IN_GAME = True   # (switched on in 8.24: on 19 Dec late a levelled lot placed from the bin stood on the
# ground; Build mode added a wall and floor beside it, and all of it came back after saving and reopening)
# The four community sizes (4 x 5, 5 x 4, 5 x 5, 6 x 3) whose templates were saved from a played lot: offered once
# lots.without_leftovers takes out what that lot left (r25), after a sitting has placed and opened one of each.
LEFTOVER_SIZES_IN_GAME = True   # (switched on in 8.22: one of each placed from the bin in Strangetown and opened, 19 Dec)
ROOM_WALL, ROOM_FLOOR = "2cd905d3", "8d5b8978"
ROOF_COVERING = "2cdcc1f8"   # (Gray Slate, the covering "S3b roofs 2" passed with in the game, 17 Dec. Covering 0 drew
# only the gable ends on a made lot, 18 Dec; the cause isn't settled, as 105 of the game's own lot files store 0 on every
# roof row and the game writes 0 itself (r94). Neutral Slate, 0cdcc049, is the game's own default look if wanted.)
LOT_MOST_WALLS, LOT_MOST_FLOORS, LOT_MOST_ROOFS = 4000, 3600, 64   # (what one lot is made with; more is refused in words, _lot_too_big)
# (1311) what a plan can hold and still be kept: every tile and every wall of the biggest lot, 60 by 60, on all four storeys
PLAN_MOST = {"walls": 4 * 2 * 60 * 61, "floors": 4 * 60 * 60, "things": 4000, "steps": 400}
# Stage 4: doors, windows and one-tile things copied from the game's own bin lots (studio/lotthings.py). Its own switch:
# on only once the sitting's S10 has seen a copied door and window cut their walls and Sims walk through.
THINGS_IN_GAME = True   # (switched on in 8.23: on 19 Dec a copied Base door cut its wall, gave the game's own door menu
# and a Sim walked in and out through it)
# (r36) things of more than one object (Base doors, most windows, beds, sofas, desks) copied whole: every part, only
# the lead's object record. Its own switch, on only once a sitting has seen them work from both sides in the game;
# off, only one-part things are offered.
MULTI_PART_THINGS_IN_GAME = True   # (switched on in 8.23: the two-part door above, and a two-tile bath with a short end
# against a wall shown, used and kept through save and reload on 19 Dec; lotthings.END_WALL keeps baths that way)
# (8.44) straight stairs from the ground floor to the storey above (lotthings.STAIRS), copied whole like any other thing:
STAIRS_IN_GAME = True   # (switched on in 8.44: on 22 Dec, a Sim went up, down and up again after a reload, with saves
# upstairs, downstairs and outside, no hang and no object errors)
# (8.45) a house on a foundation (lotfoundation), with porch steps copied from the game's own (lotsteps): switched
# on after the 22 Dec 2026 sitting: Sims climbed the steps each of the four ways, saved on them, and one house reopened.
FOUNDATIONS_IN_GAME = True
LOT_MOST_STEPS = 20
LOT_MOST_THINGS = 200
LOT_THING_KEY = re.compile(r"([A-Za-z0-9]{1,12})/(\d{8})/(\d{1,5})|made/[0-9a-f]{8}")   # (pack folder / bin lot number / its set's lead; or one made here, by its GUID)
LOT_THING_SKIP = re.compile(r"(staircase|socialdistancemarker|newspaper|chimney|nullmodel|plumbob|mailbox|placeholder|fence|pool|column)")
# (22 Dec 2026) a lot's value from what's on it (lottotals): switched on after the 22 Dec 2026 sitting: three made
# houses cost to the § what the Lot maker said to move into, and a thing on one sold for its price.
TOTALS_IN_GAME = True
# (22 Dec 2026) a second and third storey above the ground floor, each written as the first is: switched on after the 22 Dec
# 2026 sitting: a Sim walked to the top of four storeys and back, saved on the stairs, reopened, and a wall built up there.
TALL_IN_GAME = True
LOT_ROOF_SHAPES = ("gable", "hipped", "tall", "shed", "shed2", "hipshed", "hipshed2", "mansard")   # (stage 3b: lotwalls.ROOF_SHAPES)
LOT_SHED_SHAPES = LOT_ROOF_SHAPES[3:7]
# (22 Dec 2026) sheds and sheds with sloping ends: switched on after that day's sitting saw each closed on every side.
SHEDS_IN_GAME = True
# A mansard's top is open in the game, and its own lots close it with a floor a storey up, which the Lot maker lays
# (_mansard_tops): switched on after the 22 Dec 2026 sitting saw two closed, on the lot and from the neighbourhood.
MANSARDS_IN_GAME = True
# (8.46) a lot brought up to the game's newest lot version (lotversion), so it can take the things only its newer lots have: ten
# times as many, spiral stairs among them. Switched on after the 22 Dec 2026 sitting: a house of 28 of them loaded, was used and
# saved, and Sims went up and down two spirals and two sweeping staircases, saved and reopened on the steps of each kind.
NEWEST_THINGS_IN_GAME = True
BUILT_STAIRS_IN_GAME = True   # (8.47: stairs built step by step, lotflights: on since the 22 Dec 2026 sitting: a Sim went up two flights and back,
                              # saved and reopened)
     # (stage 3: the builder's plan, at most a 6 x 6 lot's worth)   # ("Paste" Paint and "Snow-Blind White" Carpet, both base game)


def _plan_storeys(plan):
    """How many storeys a plan has, the ground floor's one included."""
    at = [x[n] for key, n in (("walls", 6), ("floors", 3), ("roofs", 5), ("things", 4)) for x in plan.get(key, []) if len(x) > n]
    return 1 + max(at, default=0)


# (audit of 8.47, item 29) every switch a made lot may need. _lot_uses names the ones a lot needs, kept in its record, so
# Put it back can ask them again; a lot recorded before that is held to all of them.
LOT_SWITCHES = ("LOTS_IN_GAME", "ROOMS_IN_GAME", "ROOFS_IN_GAME", "SHEDS_IN_GAME", "MANSARDS_IN_GAME", "UPSTAIRS_IN_GAME", "TALL_IN_GAME",
                "FOUNDATIONS_IN_GAME", "THINGS_IN_GAME", "MULTI_PART_THINGS_IN_GAME", "LEVEL_GROUND_IN_GAME", "NEWEST_THINGS_IN_GAME",
                "STAIRS_IN_GAME", "BUILT_STAIRS_IN_GAME", "TOTALS_IN_GAME", "MODEL_IN_GAME", "MADE_COVERINGS_ON_LOTS", "MADE_THINGS_ON_LOTS")


def _lot_uses(room, lot):
    """The LOT_SWITCHES a built lot needs: from its request (as _lot_held reads it) and what _lot_build noted on it."""
    uses = {"LOTS_IN_GAME"} | set(lot.get("uses") or ())
    if not room:
        return uses
    plan = room.get("plan") or {}
    shapes = {x[4] for x in plan.get("roofs", [])}
    need = (("ROOMS_IN_GAME", True), ("MODEL_IN_GAME", MODEL_IN_GAME), ("TOTALS_IN_GAME", TOTALS_IN_GAME and "plan" in room),
            ("ROOFS_IN_GAME", shapes), ("SHEDS_IN_GAME", shapes & set(LOT_SHED_SHAPES)), ("MANSARDS_IN_GAME", "mansard" in shapes),
            ("UPSTAIRS_IN_GAME", _plan_storeys(plan) > 1), ("TALL_IN_GAME", _plan_storeys(plan) > 2),
            ("FOUNDATIONS_IN_GAME", plan.get("foundation") is not None), ("THINGS_IN_GAME", plan.get("things")),
            ("MULTI_PART_THINGS_IN_GAME", plan.get("things")))
    return uses | {name for name, on in need if on}


def _lot_held(room):
    """What in a lot request still waits for its test in the game, as the words for "... go in the game only after
    they've been tested in it", or "" if nothing does. room is _lot_ask's: None, a stage 2b room or {"plan": ...}."""
    if not LOTS_IN_GAME:
        return "lots"
    if not room:
        return ""
    if not ROOMS_IN_GAME:
        return "lots with walls or floors"
    plan = room.get("plan") or {}
    if plan.get("roofs") and not ROOFS_IN_GAME:
        return "roofs"
    if any(x[4] in LOT_SHED_SHAPES for x in plan.get("roofs", [])) and not SHEDS_IN_GAME:
        return "shed roofs"
    if any(x[4] == "mansard" for x in plan.get("roofs", [])) and not MANSARDS_IN_GAME:
        return "mansard roofs"
    if not UPSTAIRS_IN_GAME and _plan_storeys(plan) > 1:
        return "upstairs rooms"
    if not TALL_IN_GAME and _plan_storeys(plan) > 2:
        return "houses with more than one storey upstairs"
    if plan.get("foundation") is not None and not FOUNDATIONS_IN_GAME:
        return "houses on a foundation"
    if plan.get("things") and not THINGS_IN_GAME:
        return "doors, windows and things"
    return ""


def _lot_place(h, sc, hood):
    """(game folder, install, MadeFolder, {(kind, width, depth): template path}); Bad when the game isn't found."""
    from studio import lots
    game, install, made = _ingame_place(h, sc, hood)
    return game, install, made, lots.templates(install)


def _lot_parts(path):
    """A template's parts (lots.template_parts), kept while the file is unchanged."""
    from studio import lots
    st = os.stat(path)
    key = (os.path.normcase(path), st.st_size, st.st_mtime_ns)
    with _lock:
        got = _LOT_PARTS.get(key)
    if got is None:
        got = lots.template_parts(path)
        with _lock:
            if len(_LOT_PARTS) >= 64:
                _LOT_PARTS.clear()
            _LOT_PARTS[key] = got
    return lots.without_leftovers(got) if LEFTOVER_SIZES_IN_GAME else got


_LOT_PARTS = {}


_LOT_OFFERS = {}


def _lot_bin_files(install):
    """{(pack, number): path} of the game's own bin lots, every pack's (TSData\\Res\\UserData\\LotCatalog)."""
    out = {}
    for pack in sorted(os.listdir(install)) if os.path.isdir(install) else ():
        folder = os.path.join(install, pack, "TSData", "Res", "UserData", "LotCatalog")
        for name in sorted(os.listdir(folder)) if re.fullmatch(r"[A-Za-z0-9]{1,12}", pack) and os.path.isdir(folder) else ():
            m = re.fullmatch(r"cx_(\d{8})\.package", name, re.I)
            if m:
                out[(pack, m.group(1))] = os.path.join(folder, name)
    return out


def _lot_bin_parts(path):
    """A shipped bin lot's parts (type, group, instance, instance-high, bytes), read whole."""
    import dbpf
    with open(path, "rb") as f:
        raw = f.read()
    p = dbpf.Package(path, raw)
    return [(e[0], e[1], e[2], e[3], p.data(e)) for e in p.entries]




_LOT_STEPS = {}


def _lot_offers(install):
    """{key: {"kind", "model", "guid", "version", "path", "lead"}} of the things the game's own bin lots can give
    (lotthings.offers; LOT_THING_SKIP's kinds left out: chimneys and the like need the
    game's own tools; stairs built step by step come from lotflights), kept for the files as they are. Reading all 69 takes a few seconds."""
    import dbpf
    from studio import lotflights, lotthings
    files = _lot_bin_files(install)
    key = (MULTI_PART_THINGS_IN_GAME,) + tuple(sorted((k, os.path.getsize(f), os.path.getmtime(f)) for k, f in files.items()))
    with _lock:
        if _LOT_OFFERS.get("key") == key:
            return _LOT_OFFERS["got"]
    got, tiles = {}, _objd_tiles(install)
    for (pack, num), f in sorted(files.items()):
        try:
            parts = _lot_bin_parts(f)
            offered, built = lotthings.offers(parts, MULTI_PART_THINGS_IN_GAME, tiles), lotflights.offers(parts, tiles)
        except (OSError, ValueError, struct.error, dbpf.Damaged, lotthings.Bad):
            continue
        for lead, o in offered.items():
            if o["kind"] == "stairs" or not LOT_THING_SKIP.search(o["model"]):
                got["%s/%s/%d" % (pack, num, lead)] = {"kind": o["kind"], "model": o["model"], "guid": o["guid"],
                                                       "version": o["version"], "path": f, "lead": lead,
                                                       "parts": o["parts"], "direction": o["direction"], "storeys": o["storeys"], "stairs": o["stairs"]}
        got.update(("%s/%s/%d" % (pack, num, lead), dict(o, path=f)) for lead, o in built.items())   # (8.47: stairs built step by step)
    with _lock:
        _LOT_OFFERS.clear()
        _LOT_OFFERS.update(key=key, got=got)
    return got


def _lot_steps(install, version):
    """{"left" and "right": (a shipped lot's parts, lotsteps.find's row)} of the porch steps a lot of this version takes, or None:
    the first of the game's own lots (the base game's first) that has a whole flight of each, kept for the files."""
    import dbpf
    from studio import lotsteps, lotthings
    files = _lot_bin_files(install)
    key = (version,) + tuple(sorted((k, os.path.getsize(f), os.path.getmtime(f)) for k, f in files.items()))
    with _lock:
        if key in _LOT_STEPS:
            return _LOT_STEPS[key]
    tiles, got = _objd_tiles(install), {}
    for (pack, num), f in sorted(files.items(), key=lambda v: (v[0][0].lower() != "base", v[0])):
        try:
            parts = _lot_bin_parts(f)
            found = lotsteps.find(parts, tiles)
        except (OSError, ValueError, struct.error, dbpf.Damaged):
            continue
        for rail, row in found.items():
            if rail not in got and lotthings.fits(row["version"], version):
                got[rail] = (parts, row)
        if len(got) == 2:
            break
    out = got if len(got) == 2 else None
    with _lock:
        _LOT_STEPS.clear()
        _LOT_STEPS[key] = out
    return out


def _lot_top_version(parts):
    """The version whose things a lot made from these template parts can take: its own, or the game's newest (lotversion)."""
    from studio import lotversion
    return lotversion.NEWEST if NEWEST_THINGS_IN_GAME and lotversion.can_raise(parts) else _lot_version(parts)


def _lot_version(parts):
    from studio import lotthings
    raw = next((p[4] for p in parts if p[0] == lotthings.T_OBJM and p[2] == 1), None)
    return lotthings.read_objm(raw)["version"] if raw else 0


# ---- (Phase 6 stage 5) tables from their sizes: a copy of one of the game's tables, its code byte for byte (the owner's
# narrow exception), a new GUID and group clash-checked, a shape of the player's sizes (studio/measured.py)
MEASURED_IN_GAME = True   # (switched on in 8.23: a made end table listed in Buy mode at its price, took a lamp on its
                          # top as the game's own end table does, and both came back after saving and reopening the lot, 19 Dec)
# (Phase 6 stage 6) decor from a photo: its own switch, on once a sitting had bought one and seen it saved and reloaded
DECOR_IN_GAME = True   # (switched on in 8.24: a made jug listed under Sculptures at its price, put down on a lot,
                       # and still there after saving and a full restart of the game, 19 Dec late)


def _table_source(planner, install):
    """measured.GameSource for this install, kept on the planner while its index and the install are the same."""
    from studio import measured
    with _lock:
        got = getattr(planner, "_s2t_tables", None)
        if got and got[0] is planner.install.idx and got[1] == install:
            return got[2]
    src = measured.GameSource(planner, install)
    with _lock:
        planner._s2t_tables = (planner.install.idx, install, src)
    return src


FURNITURE_SIZES_IN_GAME = True   # (8.47: dining tables, a desk, chairs, sofas and a bookcase from sizes, studio/madeshapes.py: on since the 22 Dec
                                 # 2026 sitting: a Sim sat on the sofa and used the bookcase; the desk and dining table were placed, not used)
MOVING_FURNITURE_IN_GAME = True   # (28 Dec 2026: a wardrobe whose doors open and a chest of drawers whose drawer slides: on since that day's
                                  # Legacy sitting: Sims changed clothes at both, and both came back after saving and reopening the lot)

BEDS_IN_GAME = True   # (29 Dec 2026: a single and a double bed, studio/madebeds.py: on since that day's Legacy sitting: Sims slept, sat up, woke and made
                      # four of them, two at once in a double)


def _sizes_uses(kind):
    """The switches a kind of furniture from sizes goes into the game by (none for the two end tables)."""
    from studio import madebeds, madeshapes
    if kind in madebeds.KINDS:
        return ("FURNITURE_SIZES_IN_GAME", "BEDS_IN_GAME")
    return () if kind not in madeshapes.KINDS else ("FURNITURE_SIZES_IN_GAME",) + (("MOVING_FURNITURE_IN_GAME",) if kind in madeshapes.MOVING else ())


def _table_asked(body):
    """A made table's request checked before anything is read: Bad (a 400) for anything its page never sends."""
    from studio import measured
    if not isinstance(body, dict) or body.get("kind") not in measured.KINDS or body.get("base") not in measured.KINDS[body["kind"]].get("bases", measured.BASES) \
            or measured.KINDS[body["kind"]].get("family") == "decor":
        raise Bad("bad request")
    if measured.KINDS[body["kind"]].get("family") == "bed" and (body.get("legs") not in measured.madebeds.LEGS or not measured.madebeds.named(body.get("bedding"))):
        raise Bad("bad request")
    if not isinstance(body.get("hood", ""), str) or any(not isinstance(body.get(k), str) for k in ("top_finish", "frame_finish")):
        raise Bad("bad request")
    for k in ("width", "depth", "top", "leg", "price"):
        if type(body.get(k)) not in (int, float):
            raise Bad("bad request")
    for k in ("name", "description", "top_picture", "frame_picture"):
        if body.get(k) is not None and not isinstance(body.get(k), str):
            raise Bad("bad request")


def _table_picture(body, part):
    """(256, 256, RGBA) of the player's picture for a finish of "photo" (a PNG data URL), measured.MeasuredError if
    it's missing or isn't one."""
    from studio import measured, paint
    url = body.get(part + "_picture") or ""
    if not url.startswith(DATA_PNG):
        raise measured.MeasuredError("pick the part of your photo to use as its finish")
    try:
        got = paint.png_read(base64.b64decode(url[len(DATA_PNG):], validate=True))
    except (ValueError, paint.PaintError):
        raise measured.MeasuredError("the picture for its finish couldn't be read") from None
    if got[:2] != (measured.PICTURE, measured.PICTURE):
        raise measured.MeasuredError("the picture for its finish isn't %d by %d" % (measured.PICTURE, measured.PICTURE))
    return got


def _table_body(planner, body):
    """The made table's choices from a request, the finishes as the game's floor textures; Bad for anything the page
    never sends, measured.MeasuredError for a choice it can't take."""
    from studio import measured
    if body.get("kind") not in measured.KINDS or body.get("base") not in measured.KINDS[body["kind"]].get("bases", measured.BASES):
        raise Bad("bad request")
    out = {k: body.get(k) for k in ("width", "depth", "top", "leg", "base", "price", "legs", "bedding")}
    floors = {n for n, _ in (room_materials(planner) or {}).get("floors", [])}
    for k in ("top_finish", "frame_finish"):
        f = body.get(k)
        if f == "photo":   # (stage 6: the player's own photo, a texture of its own)
            wide, high, px = _table_picture(body, k[:-len("_finish")])   # (2303: up a made side its finish's first row is at the foot, so the photo goes in bottom row first)
            out[k] = (wide, high, b"".join(px[4 * wide * y:4 * wide * (y + 1)] for y in range(high - 1, -1, -1)))
            continue
        tex = _cover_texture(planner, f) if isinstance(f, str) and f in floors else None
        if not tex:
            raise measured.MeasuredError("choose a finish for its top and its frame from the list")
        out[k] = tex
    for k in ("name", "description"):
        if body.get(k) is not None and not isinstance(body.get(k), str):
            raise Bad("bad request")
    return out


def tables_info(h, sc, qs):
    """(Phase 6 stage 5) What a table can be made from: {kinds: [{key, label, height (cm)}], finishes: [[key, label]],
    bases, sizes, price, tested}; {"error"} while the game's 3D files aren't read."""
    from studio import measured
    got = _make_ready(h, sc, qs.get("hood", [""])[0], "list the tables")
    if isinstance(got, dict):
        return got
    planner, install, _ = got
    heights = _table_source(planner, install).heights()
    mats = room_materials(planner) or {}
    beds = lambda v: {"deep": v["deep"], "legs": measured.madebeds.LEGS, "bedding": _table_source(planner, install).bedding()} if v.get("family") == "bed" else {}
    more = lambda k, v: {**beds(v), "fields": {f: list(x) for f, x in v["sizes"].items()}, "bases": v["bases"], "finishes": list(v["finishes"]), **({"opens": True} if v.get("bones") else {}), "tested": all(globals()[n] for n in _sizes_uses(k))} if v.get("sizes") else {}
    return {"kinds": [{"key": k, "label": v["label"], "height": round(heights[k] * 100), **more(k, v)} for k, v in measured.KINDS.items() if k in heights],
            "finishes": mats.get("floors", []), "bases": list(measured.BASES), "sizes": measured.SIZE, "price": list(measured.PRICE),
            "tested": MEASURED_IN_GAME}


def tables_shape(body, planner=None):
    """(8.47) {"boxes": [["top" or "frame", x0, y0, z0, x1, y1, z1]] (metres), "tiles", "middle": the piece's, where a photo's goes (2322)} for the page
    to draw as it's changed, or {"error"}. With the game's 3D files read, "looks" too (8.61, plan 277): {"top", "frame"} the picture each finish wears, by the 3D views' names."""
    from studio import madeshapes, measured
    _table_asked(body)
    k = measured.KINDS[body["kind"]]
    if k.get("family") == "bed":
        return _bed_shape(planner, body, k)
    if "shape" not in k:   # (the two end tables: the same shapes, at their own heights)
        k = dict(madeshapes.KINDS["diningsmall"], height={"lowtable": 0.5}.get(body["kind"], 0.8))
    try:
        tops, frame = madeshapes.boxes(k, measured.sizes_of(body, body["kind"]), body["base"], k.get("height", 0.8))
    except measured.MeasuredError as e:
        return {"error": "Couldn't draw it: %s." % e}
    middle, (tops, frame) = _piece_middle(tops + frame), madeshapes.shut(k, tops, frame)
    return {"boxes": [["top", *b] for b in tops] + [["frame", *b] for b in frame], "tiles": k.get("tiles", 1), "middle": middle,
            "looks": _finish_looks(planner, body)}


def _piece_middle(boxes):
    """measured.middle_of for boxes, (x0, y0, z0, x1, y1, z1) each."""
    from studio import measured
    return measured.middle_of([p for b in boxes for p in (b[:3], b[3:])])


def _bed_shape(planner, body, k):
    """tables_shape for a bed: its boxes with the game's own bedding's room ("bedding"), how many tiles deep it is, and its bedding's picture too."""
    from studio import madebeds, measured
    try:
        tops, frame = madebeds.boxes(k, measured.sizes_of(body, body["kind"]), body["base"], body["legs"])
    except measured.MeasuredError as e:
        return {"error": "Couldn't draw it: %s." % e}
    looks = _finish_looks(planner, body)
    looks["bedding"] = _material_tex(planner, madebeds.BEDDING_NAME % body["bedding"]) if planner is not None else None
    return {"boxes": [[part, *b] for part, bs in (("top", tops), ("frame", frame), ("bedding", madebeds.bedding(k))) for b in bs], "tiles": k["tiles"],
            "deep": k["deep"], "middle": _piece_middle(tops + frame), "looks": looks}


def _finish_looks(planner, body):
    """{"top", "frame"}: the picture of each finish picked from the list (None for the player's photo, which the page has)."""
    floors = {n for n, _ in (room_materials(planner) or {}).get("floors", [])} if planner is not None else set()
    return {part: _material_tex(planner, body[part + "_finish"]) if body[part + "_finish"] in floors else None for part in ("top", "frame")}


def _table_made(h, sc, body, doing):
    """(planner, install, made, world, resources from measured.make) or {"error"}."""
    from studio import measured
    got = _make_ready(h, sc, body.get("hood", ""), doing)
    if isinstance(got, dict):
        return got
    planner, install, made = got
    world = _saved_sim_world(install, made.downloads)
    src = _table_source(planner, install)
    try:
        choice = _table_body(planner, body)
        groups = set(world.game_groups) | {(k >> 64) & 0xFFFFFFFF for k in world._dl}
        for n in range(1, 9):   # (29 Dec 2026: about one name in 300 has the number of something of the game's, so the next is tried)
            res = measured.make(src.objects(), src.scene, body["kind"], dict(choice, again=n), _make_title(body, "tables"),
                                body.get("description") or "", world.object_guids | world.covering_guids, groups)
            # (2294: but not when what has the name is this very thing, already in Downloads: Put says so, rather than saving a second one)
            if not any(world.clash(t, i) and world.has(t, g, i, i2) in (None, "game") for t, g, i, i2, _ in res["resources"] if t in measured.NAMED):
                break
    except measured.MeasuredError as e:
        return {"error": "Couldn't %s: %s." % (doing, e)}
    world.allow_objects(src.objects(), src.scene)
    return planner, install, made, world, res


def tables_check(h, sc, body):
    """The made table, made and checked as Put in the game would check it, but not saved."""
    from studio import cc_check, dbpf_write
    _table_asked(body)
    got = _table_made(h, sc, body, "check it")
    if isinstance(got, dict):
        return got
    _, _, _, world, res = got
    raw = dbpf_write.package_bytes(res["resources"])
    rep = cc_check.check(raw, world)
    import gamegate
    facts = gamegate.inspect_bytes(raw)
    return {"ok": rep.ok, "problems": rep.problems[:5], "size": len(raw), "resources": len(res["resources"]),
            "height": round(res["height"] * 100), "cost": gamegate.cost([facts])["bytes"], "cost_medium": gamegate.cost([facts], 1)["bytes"], "tested": MEASURED_IN_GAME and all(globals()[n] for n in _sizes_uses(body["kind"])), **_plain_words(body, *[_make_title(body, "tables")] * 2)}


SAME_THERE = "Couldn't put it in the game: the same thing is already there. Change it a little, or Undo the one in the game first."
SAME_BUT_WORDS = "Couldn't put it in the game: only its price or description has changed. Undo the one in the game first, then put this one in."


def _same_there(made, res):
    """The file of something made and still in the game that has any of these resources, or "" (2237: only "a material has the same ID" said so)."""
    from studio import dbpf_write
    mine = {tuple(r[:4]) for r in res["resources"]}
    try:
        return next((r["file"] for r in made.manifest()["made"] if not r.get("undone") and mine & {tuple(x) for x in r.get("resources") or ()} and os.path.isfile(os.path.join(made.folder, r["file"]))), "")
    except dbpf_write.Refused:   # (its list can't be read: saving says so)
        return ""


def _same_said(made, file, res):
    """SAME_THERE, or that only its price or description is new (2296: its pictures and materials can't be in the game twice, so the first comes out)."""
    import dbpf
    from studio import measured
    words = lambda parts: sorted((d[64 + 2 * measured.W_PRICE:66 + 2 * measured.W_PRICE] if t == measured.T_OBJD else d) for t, d in parts if t in (measured.T_OBJD, measured.T_CTSS))   # noqa: E731
    try:
        pk = dbpf.Package(os.path.join(made.folder, file))
        there = words((e[0], pk.data(e)) for e in pk.entries)
    except Exception as e:  # noqa: BLE001 - said the plain way
        log.info("Studio: %s couldn't be read again: %s", file, e)
        return SAME_THERE
    return SAME_THERE if there == words((r[0], r[4]) for r in res["resources"]) else SAME_BUT_WORDS


def tables_put(h, sc, body):
    """Put the made table in Downloads, as make_into_game: the game closed, checked twice, recorded with Undo."""
    from studio import dbpf_write
    _table_asked(body)
    if not MEASURED_IN_GAME:
        return {"error": "Couldn't put it in the game: made tables wait for their test in the game first."}
    from studio import madebeds, madeshapes, measured
    if not all(globals()[n] for n in _sizes_uses(body["kind"])):
        return {"error": "Couldn't put it in the game: %s for its test in the game first." % ("furniture that opens waits" if body["kind"] in madeshapes.MOVING else "a made bed waits" if body["kind"] in madebeds.KINDS and FURNITURE_SIZES_IN_GAME else "furniture from sizes waits")}
    if _game_running():
        return {"error": "Couldn't put it in the game: The Sims 2 is open. Close the game, then try again."}
    got = _table_made(h, sc, body, "put it in the game")
    if isinstance(got, dict):
        return got
    _, _, made, world, res = got
    raw = dbpf_write.package_bytes(res["resources"])
    if there := _same_there(made, res):
        return {"error": _same_said(made, there, res)}
    title = _make_title(body, "tables")
    word = measured.KINDS[body["kind"]]["label"].lower() if body["kind"] in madeshapes.KINDS or body["kind"] in madebeds.KINDS else "table"
    first = stem = _file_stem(title, word)
    n = 2
    while os.path.lexists(os.path.join(made.folder, stem + ".package")):
        stem, n = "%s %d" % (first, n), n + 1
    try:
        rec = made.save(stem, raw, world, "the %s “%s”" % (word, title), kind="table",
                        uses=_sizes_uses(body["kind"]))
    except dbpf_write.Refused as e:
        return {"error": str(e)}
    return {"file": rec["file"], "kind": "table", "size": len(raw), **_plain_words(body, title, title)}


# ---- Phase 6 stage 6: decor from a photo (studio/photoshape.py makes the shape, measured.py the game object). The
# optional photo-to-3D model (TripoSR, MIT; cgb/triposr-onnx-webgpu's export, its picture half with 8-bit weights) runs
# in the page on the graphics card with ONNX Runtime Web's WebGPU build (MIT, 1.31.1 as vendor/onnx), fetched with it
# rather than shipped (its .wasm, the asyncify build its WebGPU part loads, is 29 MB). Trial 16 Dec on this PC's RTX 4070: loaded in 2.6 s, a photo read in 1.0 s,
# its 64-point grid in 1.1 s. Kept in <data>/studio/models/triposr, fetched on the player's click (the panel names the
# model, its size, where it comes from and the licences first) from the tracker's own GitHub pre-release models-2
# (the owner's choice, 16 Dec; published by the plan chat with the three licence files and credits), each file's size
# and SHA-256 checked as online.fetch_model checks Find online's model.
SHAPE_MODEL = [{"name": "triplane_q8.onnx", "size": 885712, "sha256": "7721f5a45e79e02de8c6e909c21fb8e922fd0b594038a8fc1cfefa42c79ad6d5"},
               {"name": "triplane_q8.onnx.data", "size": 483785728, "sha256": "50bf9b1c1218dc2c7fb6051d0d2cb7a48a1c5f75cc86e67a9d0e09a931298e35"},
               {"name": "decoder.onnx", "size": 173796, "sha256": "6ff43581f1d2b46aa61764c2729a8d33985b51cb6c8088cf36ffee3fd70355eb"},
               {"name": "ort.webgpu.min.mjs", "size": 70742, "sha256": "329cd956772397a1aedd668e911195d39afefb182f6fc14aafa4f08ac8d8f379"},
               {"name": "ort-wasm-simd-threaded.asyncify.mjs", "size": 53457, "sha256": "59cf781530e1a16df2a291d78798e3ec1152467edaec402d6f9599d85047c302"},
               {"name": "ort-wasm-simd-threaded.asyncify.wasm", "size": 28747738, "sha256": "ca319e9539cd0f1e291cf56074760121eaf39650f5dbf84b6e52c07f4b2944ec"}]
SHAPE_MODEL_URL = "https://github.com/Albinoboy64/sims2-tracker/releases/download/models-2/"
_shape_model_seen = {}   # path -> (size, mtime) of a file whose hash matched
_shape_job = {"state": "idle"}


def _shape_model_path(h, name):
    return os.path.join(_scenes(h).root, "models", "triposr", name)


def _shape_file_ok(path, m):
    """One of the model's files here and matching (hashed once while its size and time stay)."""
    try:
        st = os.stat(path)
    except OSError:
        return False
    if st.st_size != m["size"]:
        return False
    if _shape_model_seen.get(path) == (st.st_size, st.st_mtime_ns):
        return True
    sha = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 22), b""):
            sha.update(b)
    if sha.hexdigest() != m["sha256"]:
        return False
    _shape_model_seen[path] = (st.st_size, st.st_mtime_ns)
    return True


def shape_model_here(h):
    """Every file of the photo-to-3D model here and matching."""
    return all(_shape_file_ok(_shape_model_path(h, m["name"]), m) for m in SHAPE_MODEL)


def decor_model_get(h):
    """(the player's click, after the panel's words on it) Fetches the photo-to-3D model's files that aren't here and
    matching, in the background, from SHAPE_MODEL_URL; the panel follows "job"."""
    from studio import online
    import savebackup
    if not SHAPE_MODEL_URL:
        return {"error": "The photo-to-3D model isn't offered yet."}
    with _lock:
        if _shape_job.get("state") == "running":
            return {"job": dict(_shape_job)}
        if shape_model_here(h):
            return {"job": {"state": "done"}}
        want = [m for m in SHAPE_MODEL if not _shape_file_ok(_shape_model_path(h, m["name"]), m)]
        try:
            savebackup.check_space(os.path.dirname(os.path.dirname(_shape_model_path(h, "x"))), sum(m["size"] for m in want), "the photo-to-3D model")
        except ValueError as e:
            return {"error": str(e)}
        _shape_job.clear()
        _shape_job.update(state="running", progress=0.0, error="")
    total, done = sum(m["size"] for m in want), [0]

    def run():
        try:
            for m in want:
                online.fetch_model(dict(m, url=SHAPE_MODEL_URL + m["name"]), _shape_model_path(h, m["name"]),
                                   progress=lambda p, m=m: _shape_job.update(progress=round((done[0] + p * m["size"]) / total, 3)))
                done[0] += m["size"]
            _shape_job.update(state="done", progress=1.0)
        except ValueError as e:
            _shape_job.update(state="error", error=str(e).replace("picture-matching", "photo-to-3D"))
        except OSError:
            _shape_job.update(state="error", error="GitHub couldn't be reached. Check the internet connection and try again.")
        except Exception:  # noqa: BLE001
            log.exception("Studio: getting the photo-to-3D model failed")
            _shape_job.update(state="error", error="Couldn't make the shape: something unexpected stopped it (the details are in the tracker's log). Try again.")
    threading.Thread(target=run, name="shape-model", daemon=True).start()
    return {"job": dict(_shape_job)}


def _decor_asked(body, saving):
    """A decor request checked before anything is read: Bad (a 400) for anything its page never sends."""
    if not isinstance(body, dict) or body.get("way") not in ("turned", "model"):
        raise Bad("bad request")
    for k in ("height", "turn") + (("width",) if body["way"] == "turned" else ()):
        if type(body.get(k)) not in (int, float):
            raise Bad("bad request")
    if type(body.get("detail")) is not int or type(body.get("smooth")) is not int:
        raise Bad("bad request")
    if body["way"] == "turned" and not isinstance(body.get("profile"), list):
        raise Bad("bad request")
    if body["way"] == "model" and (not isinstance(body.get("grid"), str) or type(body.get("n")) is not int or len(body["grid"]) > 2_000_000):
        raise Bad("bad request")
    if saving:
        if type(body.get("price")) is not int or not isinstance(body.get("picture"), str) or not isinstance(body.get("hood", ""), str):
            raise Bad("bad request")
        for k in ("name", "description"):
            if body.get(k) is not None and not isinstance(body.get(k), str):
                raise Bad("bad request")


def _decor_shape(body):
    """(mesh group, triangles) from the request, photoshape.ShapeError if it can't be made."""
    from studio import photoshape
    spec = {k: body.get(k) for k in ("way", "profile", "width", "height", "turn", "detail", "smooth", "n")}
    if body["way"] == "model":
        try:
            spec["grid"] = base64.b64decode(body["grid"], validate=True)
        except ValueError:
            raise photoshape.ShapeError("the model's shape couldn't be read") from None
    return photoshape.made_shape(spec)


def decor_info(h, sc, qs):
    """What decor from a photo takes: {height, detail, price, tested, model: {"here", "offered", "mb", "job"}}."""
    from studio import measured, photoshape
    here = shape_model_here(h)
    return {"height": list(photoshape.HEIGHT), "detail": list(photoshape.BUDGET), "width": [2, 100], "price": list(measured.PRICE),
            "tested": DECOR_IN_GAME, "model": {"here": here, "offered": bool(SHAPE_MODEL_URL), "job": dict(_shape_job),
                                                  "mb": round(sum(m["size"] for m in SHAPE_MODEL) / 1e6)}}


def decor_shape(h, sc, body):
    """The shape as the game will have it, for the page to draw: {"pos" (cm, rounded), "faces", "triangles",
    "height", "across": [x, y] (cm)} or {"error"}."""
    from studio import photoshape
    _decor_asked(body, False)
    try:
        g, n = _decor_shape(body)
    except photoshape.ShapeError as e:
        return {"error": "Couldn't make its shape: %s." % e}
    pos = [[round(c * 100, 1) for c in p] for p in g["pos"]]
    span = lambda k: round(max(p[k] for p in pos) - min(p[k] for p in pos))
    return {"pos": pos, "uv": [[round(u, 4), round(v, 4)] for u, v in g["uv"]], "faces": g["faces"], "triangles": n,
            "height": round(max(p[2] for p in pos)), "across": [span(0), span(1)]}


def _decor_made(h, sc, body, doing):
    """(planner, install, made, world, resources from measured.make) or {"error"}."""
    from studio import measured, photoshape
    got = _make_ready(h, sc, body.get("hood", ""), doing)
    if isinstance(got, dict):
        return got
    planner, install, made = got
    world = _saved_sim_world(install, made.downloads)
    src = _table_source(planner, install)
    try:
        shape, _n = _decor_shape(body)
        crop = _table_picture({"top_picture": body.get("picture")}, "top")
        choice = {"shape": shape, "picture": (photoshape.PICTURE, photoshape.PICTURE, photoshape.picture(crop)), "price": body["price"]}
        groups = set(world.game_groups) | {(k >> 64) & 0xFFFFFFFF for k in world._dl}
        res = measured.make(src.objects(), src.scene, "decor", choice, _make_title(body, "decor"),
                            body.get("description") or "", world.object_guids | world.covering_guids, groups)
    except (measured.MeasuredError, photoshape.ShapeError) as e:
        return {"error": "Couldn't %s: %s." % (doing, e)}
    world.allow_objects(src.objects(), src.scene)
    return planner, install, made, world, res


def decor_check(h, sc, body):
    """The made decor, made and checked as Put in the game would check it, but not saved."""
    from studio import cc_check, dbpf_write
    _decor_asked(body, True)
    got = _decor_made(h, sc, body, "check it")
    if isinstance(got, dict):
        return got
    _, _, _, world, res = got
    raw = dbpf_write.package_bytes(res["resources"])
    rep = cc_check.check(raw, world)
    import gamegate
    facts = gamegate.inspect_bytes(raw)
    return {"ok": rep.ok, "problems": rep.problems[:5], "size": len(raw), "resources": len(res["resources"]),
            "height": round(res["height"] * 100), "cost": gamegate.cost([facts])["bytes"], "cost_medium": gamegate.cost([facts], 1)["bytes"], "tested": DECOR_IN_GAME, **_plain_words(body, *[_make_title(body, "decor")] * 2)}


def decor_put(h, sc, body):
    """Put the made decor in Downloads, as tables_put."""
    from studio import dbpf_write
    _decor_asked(body, True)
    if not DECOR_IN_GAME:
        return {"error": "Couldn't put it in the game: made decor waits for its test in the game first."}
    if _game_running():
        return {"error": "Couldn't put it in the game: The Sims 2 is open. Close the game, then try again."}
    got = _decor_made(h, sc, body, "put it in the game")
    if isinstance(got, dict):
        return got
    _, _, made, world, res = got
    raw = dbpf_write.package_bytes(res["resources"])
    if there := _same_there(made, res):
        return {"error": _same_said(made, there, res)}
    title = _make_title(body, "decor")
    first = stem = _file_stem(title, "decor", once=False)
    n = 2
    while os.path.lexists(os.path.join(made.folder, stem + ".package")):
        stem, n = "%s %d" % (first, n), n + 1
    try:
        rec = made.save(stem, raw, world, "the decor “%s”" % title, kind="decor")
    except dbpf_write.Refused as e:
        return {"error": str(e)}
    return {"file": rec["file"], "kind": "decor", "size": len(raw), **_plain_words(body, title, title)}


def decor_model_file(h, name):
    """Send a file of the photo-to-3D model (one of SHAPE_MODEL's, all of them here and matching) from the disk in
    pieces; True if sent."""
    if not any(m["name"] == name for m in SHAPE_MODEL) or not shape_model_here(h):
        return False
    ctype = {".mjs": "text/javascript", ".wasm": "application/wasm"}.get(os.path.splitext(name)[1], "application/octet-stream")
    _send_path(h, _shape_model_path(h, name), ctype, {"Cache-Control": "no-store"})
    return True


