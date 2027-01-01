# Sims 2 Tracker Studio's server: reading lots: custom objects, floors, walls, roofs and fences, the lot planner.
# One of the files studio/studio_server.py runs into its own namespace, in the order of SERVER_PARTS, so every
# name here is still studio_server.<name>, as it was before the server was split into parts (8.30).

# (0.44) Furniture from the game's Downloads folder (read only, as Try on reads custom content): a piece is offered
# when its scene graph (CRES) has the game's own seat or bed spots ("slot_0"...), so a Sim can use it. It's drawn by
# face3d's own object_stage, looking in Downloads' packages first and the game's second (a custom piece often borrows
# the game's meshes or textures). What it's for is guessed from its name ("bed", "dining") and its spots; it's labelled
# by its package's file name, as players know their downloads.
CC_FURNITURE_MAX = 300
_CC_OBJ_LOCK = threading.Lock()


class _CCObjects:
    """face3d's Planner, its furniture index Downloads' packages (then the game's), for object_stage. Names are looked
    up without their "##0x1c050000!" group prefix (the index keeps them bare; SimPE-made custom content writes its
    references with it), textures likewise, and a custom piece's pictures get ids of their own, so one that shares a
    texture name with a game piece isn't drawn with the game's."""

    class _Tex:
        def __init__(self, tex):
            self._tex = tex

        def __getattr__(self, name):
            return getattr(self._tex, name)

        def _load(self, name, *a, **k):
            import face3d
            return self._tex._load(face3d.bare(name), *a, **k)

    def __init__(self, planner, idx):
        self._planner, self._idx = planner, idx
        self.tex = _CCObjects._Tex(planner.tex) if hasattr(planner, "tex") else None

    def __getattr__(self, name):
        return getattr(self._planner, name)

    def _objects(self):
        return self._idx

    def _tid(self, kind, name, *a):
        return self._planner._tid("c" + kind, name, *a)

    def _obj_res(self, kind, name):
        import face3d
        name = face3d.bare(name)
        loc = self._idx.get(kind, {}).get(name)
        if loc:
            try:
                return face3d.read_res(*loc)
            except (OSError, ValueError):
                return None
        return self._planner._obj_res(kind, name)


def _cc_label_name(base):
    return _cc_label(re.sub(r"^0x[0-9a-f]+!", "", base))


def cc_furniture(planner):
    """[{"id", "base", "label", "use", "key", "spots"}] of Downloads' pieces with seat or bed spots, and their parts'
    index ({kind: {name: place}}); worked out once per reading of the install."""
    import face3d
    idx = planner.install.idx
    cache = _cache(planner)
    got = cache.get("_cc_furniture")
    if got and got[0] is idx:
        return got[1], got[2]
    with _CC_OBJ_LOCK:
        got = cache.get("_cc_furniture")
        if got and got[0] is idx:
            return got[1], got[2]
        kinds = {face3d.T_CRES: "cres", face3d.T_SHPE: "shpe", face3d.T_GMND: "gmnd", face3d.T_GMDC: "gmdc", face3d.T_TXMT: "txmt", face3d.T_TXTR: "txtr"}
        parts, owner, spots_of = {v: {} for v in kinds.values()}, {}, {}

        def bed_or_dining(low):   # (the game's own beds and dining chairs have no spots: object_stage gives them theirs)
            return "bed" if re.search(r"bed(?!side|spread|ding|room)", low) else "dine" if re.search(r"chairdining|diningchair|dining_?chair", low) else ""
        # (first only each package's scene graphs, so a folder of clothes and hair isn't read whole: then every part
        # of the packages that hold a piece Sims can use, kept only while they're needed)
        for p in idx["pkgs"][idx.get("cc_from", len(idx["pkgs"])):]:
            try:
                with safefile.open_shared(p) as fh:
                    total, here = os.fstat(fh.fileno()).st_size, []
                    entries = list(face3d._package_index(p))
                    for t, g, i, i2, off, size, comp in entries:
                        if t != face3d.T_CRES or size > 32 << 20:
                            continue
                        d = face3d._read_from(fh, off, size, comp, total=total)
                        name = face3d.bare(face3d._sgname(d) or "")   # (1.05: whole, as a bed's name comes after 500 bytes)
                        if not name.endswith("_cres"):
                            continue
                        sp = face3d.object_slots(d)
                        if sp or bed_or_dining(name.lower()):
                            here.append((name, sp))
                    if not here:
                        continue
                    for name, sp in here:
                        owner.setdefault(name, p); spots_of.setdefault(name, sp)
                    for t, g, i, i2, off, size, comp in entries:
                        kind = kinds.get(t)
                        if not kind or size > 32 << 20:
                            continue
                        name = face3d._sgname(face3d._read_from(fh, off, size, comp, limit=2400 if kind == "cres" else 300, total=total))
                        if name:
                            parts[kind].setdefault(face3d.bare(name), (p, off, size, comp))
            except (OSError, ValueError, struct.error):
                continue
        found, seen = [], {}
        for cname in sorted(spots_of):
            if len(found) >= CC_FURNITURE_MAX:
                break
            spots, base = spots_of[cname], cname[:-5]
            if not any(n.startswith(base + "_") for n in parts["shpe"]):
                base = base.split("_", 1)[0]   # (a bed's only scene graph is its thumbnail's: "<name>_thumbnail_..._cres")
                if base in (f["base"] for f in found) or not any(n.startswith(base + "_") for n in parts["shpe"]):
                    continue
            low, n = base.lower(), len(spots)
            kind = bed_or_dining(low)
            if kind == "bed":
                use, key = "bed", "doublebed" if n >= 2 or re.search(r"double|dbl|queen|king", low) else "singlebed"
            elif kind == "dine":
                use, key = "dine", "diningchair"
            elif spots:
                use, key = "sit", "sofa" if n >= 3 else "loveseat" if n == 2 else "armchair"
            else:
                continue
            label = os.path.splitext(os.path.basename(owner.get(cname, "")))[0] or _cc_label_name(base)
            seen[label] = seen.get(label, 0) + 1
            found.append({"id": "cc" + hashlib.sha256(base.encode("utf-8", "replace")).hexdigest()[:16], "base": base,
                          "label": (label if seen[label] == 1 else "%s %d" % (label, seen[label]))[:60], "use": use, "key": key, "spots": n})
        cache["_cc_furniture"] = (idx, found, parts)
        return found, parts


def cc_object(planner, cid):
    """One of cc_furniture's pieces as the page draws it (face3d's object_stage, labelled as it's listed);
    {"error": reason} if it can't be had."""
    import face3d
    found, parts = cc_furniture(planner)
    piece = next((f for f in found if f["id"] == cid), None)
    if not piece:
        return {"error": "it isn't in your Downloads any more"}
    # (only its own shapes and scene graphs: a set's other pieces named after it, "mysofa_loveseat_...", left out)
    base = piece["base"]
    longer = [f["base"] for f in found if f["base"] != base and f["base"].startswith(base + "_")]
    own = lambda n: not any(n.startswith(b + "_") for b in longer)   # noqa: E731
    view = _CCObjects(planner, {**parts, "shpe": {n: v for n, v in parts["shpe"].items() if own(n)}, "cres": {n: v for n, v in parts["cres"].items() if own(n)}})
    got = face3d.Planner.object_stage(view, piece["key"], base)
    if not got:
        return {"error": "the tracker couldn't read it"}
    return dict(got, label=piece["label"], model=cid, use=piece["use"])


# Rooms: a floor 8 by 6 tiles and three walls 3 m high (the back and both sides, open to the camera), each tile and
# wall segment drawn with one of the game's own floor or wall coverings. Floors and walls are listed from the
# Objects packages' materials ("floor_..._txmt", "wall_..._txmt"); a wall's trims and test pieces are left out.
ROOM_W, ROOM_D, ROOM_H = 8, 6, 3.0


def room_materials(planner):
    """{"floors": [[name, label]], "walls": [[name, label]]} or None while the game's 3D files aren't read."""
    if planner.status() != "ready":
        return None
    _models = _cache(planner)
    if "_room" not in _models:
        txmt = planner._objects()["txmt"]
        def pick(prefix):
            out = []
            for n in txmt:
                if not n.startswith(prefix) or not n.endswith("_txmt") or not re.fullmatch(r"[a-z0-9_]+", n):
                    continue
                core = n[len(prefix):-5]
                if re.search(r"test|road|terrain|pool|roof|swatch|dummy|shadow|mask|^whitemarble$|_(cut|top|bottom|trim|lt|md|dk|wh|t\d)$", core):
                    continue
                if core.endswith("_base"):
                    core = core[:-5]
                if "_" in core:
                    continue
                out.append([n[:-5], _words(core)])
            out = [x for x in out if _cover_texture(planner, x[0])]   # (a covering made of others has no picture of its own)
            return sorted({x[1]: x for x in sorted(out, reverse=True)}.values(), key=lambda x: x[1].lower())   # (one of each name)
        got = {"floors": pick("floor_"), "walls": pick("wall_")}
        if not got["floors"] or not got["walls"]:
            return got
        got = {k: _catalogue_named(v, _cover_names(planner)) for k, v in got.items()}
        _models["_room"] = got
    return _models["_room"]


def _cover_names(planner):
    """{a floor or wall covering's material: its name in Build mode} from the game's catalogue (726: "Deckred wood 2 b" was the file's)."""
    from dbpf import Package
    from studio import coverings
    out = {}
    for path in _game_catalogue_files(planner)[0]:
        try:
            pk = Package(path)
            for e in pk.of_type(coverings.COVER):
                p = coverings.entry_props(pk.data(e)) or {}
                name = str(p.get("name") or "").strip()
                if name and p.get("material") and p.get("showincatalog", 1) and not p.get("deprecated", 0):
                    out.setdefault(str(p["material"]).lower(), name)
        except (OSError, ValueError, struct.error):   # (a file that can't be read: those keep the name made from the file's)
            continue
    return out


def _catalogue_named(rows, names):
    """[[material, label]] with the catalogue's names, by name; one name for several colours is numbered, as _lot_coverings has it."""
    rows = sorted(([m, names.get(m) or names.get(m[:-5] if m.endswith("_base") else m + "_base") or label] for m, label in rows),
                  key=lambda r: (r[1].lower().lstrip('"'), r[0]))
    seen = {}
    for r in rows:
        seen[r[1]] = seen.get(r[1], 0) + 1
        if seen[r[1]] > 1:
            r[1] = "%s %d" % (r[1], seen[r[1]])
    return rows


def _cover_texture(planner, name):
    """The texture's name for one of the game's floor or wall coverings (its TXMT's; a wall's is kept as
    "<name>-base"), or None if the Objects packages haven't got it."""
    import face3d
    md = planner._obj_res("txmt", name + "_txmt")
    tex = face3d._txmt_texture(md) if md else None
    if tex and tex.startswith("##"):   # (1.05: a custom covering's, named with its group as custom content tools do)
        tex = face3d.bare(tex)
    have = planner._objects()["txtr"]
    return next((t for t in (tex, tex and tex + "-base") if t and t + "_txtr" in have), None)


def _material_tex(planner, name):
    """A picture id for one of the game's floor or wall coverings, or None."""
    import face3d
    tex = _cover_texture(planner, name)
    if not tex:
        return None
    tid = planner._tid("ob", tex)
    ok = planner._png(tid, lambda: planner.tex._load(tex, face3d.TEXTURE_SIZE, decode=False, get=lambda k: planner._obj_res("txtr", k)))
    return tid if ok else None


def room_stage(planner, floor, wall):
    """A room as the page draws a piece of furniture: {"body": {"parts": [...]}, "room": True, ...}, or None."""
    import face3d
    mats = room_materials(planner) or {}
    if floor not in {f for f, _ in mats.get("floors", [])} or wall not in {w for w, _ in mats.get("walls", [])}:
        return None
    ft, wt = _material_tex(planner, floor), _material_tex(planner, wall)
    if not ft or not wt:
        return None
    def quads(list_, normal, wall=False):
        V, uv, tris, nor = [], [], [], []
        for corners in list_:   # four corners each, from the bottom one at the viewer's right (+x is to the left as you look)
            k = len(V)
            V += corners; nor += [normal] * 4
            uv += [(1, 1), (0, 1), (0, 0), (1, 0)] if wall else [(0, 1), (1, 1), (1, 0), (0, 0)]   # (a wall's picture the right way round)
            tris += [(k, k + 1, k + 2), (k, k + 2, k + 3)]
        return face3d.mesh_json(V, uv, tris, nor)
    x0, y0, h = -ROOM_W / 2, -ROOM_D / 2, ROOM_H
    z = -0.02   # (just under the floor shadows, which lie at 0: any closer and the depth can't tell them apart)
    floor_q = [[(x, y, z), (x + 1, y, z), (x + 1, y + 1, z), (x, y + 1, z)] for x in range(int(x0), int(-x0)) for y in range(int(y0), int(-y0))]
    back = [[(x, y0, 0), (x + 1, y0, 0), (x + 1, y0, h), (x, y0, h)] for x in range(int(x0), int(-x0))]
    left = [[(x0, y + 1, 0), (x0, y, 0), (x0, y, h), (x0, y + 1, h)] for y in range(int(y0), int(-y0))]
    right = [[(-x0, y, 0), (-x0, y + 1, 0), (-x0, y + 1, h), (-x0, y, h)] for y in range(int(y0), int(-y0))]
    walls = [dict(quads(q, n, True), oneside=True) for q, n in ((back, (0, 1, 0)), (left, (1, 0, 0)), (right, (-1, 0, 0)))]
    return {"body": {"parts": [{"mesh": dict(quads(floor_q, (0, 0, 1)), base=1), "tex": ft}] + [{"mesh": w, "tex": wt} for w in walls]},
            "hair": None, "room": True, "noshadow": True, "noframe": True, "label": "Room", "slots": [], "use": ""}


# ---------------------------------------------------------------- a lot as the scene's backdrop (step 13b)
# The game keeps a low-detail model of each lot in its lot file (the "imposter" the neighbourhood view draws: its
# ground, every wall section with a texture of its own, the roofs), as the tracker's map pictures already read it
# (hoodmap.lot_from_above). Studio draws that model around the scene, the chosen spot at the scene's middle and the
# ground there at the floor. Lot files are only ever read (shared, as the game may be saving).
LOT_WHERE = ("front", "inside", "middle")
LOT_WALLS = ("cut", "down")   # (13d: walls cut away in front of the camera, or down; up when neither)
LOT_GONE_MAX = 2000           # (at most this many things taken off one lot)
LOT_REACH = 1000.0          # (metres from the lot's corner: any corner further out, or not a number, means a damaged file)
LOT_GRASS = (86, 112, 48)   # (ours: a lawn green under the lot's ground paint, where the game shows the neighbourhood's grass)


def _lot_files(hood_dir):
    """{lot id: path} of the lot files in a neighbourhood's Lots folder."""
    prefix = os.path.basename(os.path.normpath(hood_dir))
    folder = os.path.join(hood_dir, "Lots")
    out = {}
    try:
        names = os.listdir(folder)
    except OSError:
        return out
    for n in names:
        m = re.fullmatch(re.escape(prefix) + r"_Lot(\d{1,5})\.package", n, re.I)
        if m:
            out[int(m.group(1))] = os.path.join(folder, n)
    return out


def lot_list(hood_dir):
    """[{id, name, kind, size}] of a neighbourhood's lots that have a lot file, by name."""
    import hoodmap
    from dbpf import Package
    prefix = os.path.basename(os.path.normpath(hood_dir))
    files = _lot_files(hood_dir)
    try:
        info = hoodmap.lots(Package(os.path.join(hood_dir, prefix + "_Neighborhood.package")))
    except (OSError, ValueError):
        info = []
    named = {x["id"]: x for x in info}
    out = [{"id": k, "name": (named.get(k) or {}).get("name") or "Lot %d" % k, "kind": (named.get(k) or {}).get("kind") or "Lot",
            "size": (named.get(k) or {}).get("size") or ""} for k in files]
    return sorted(out, key=lambda x: (x["name"].lower(), x["id"]))


def _height_at(tris, x, y):
    """The ground's height at (x, y), from the terrain's triangles (the nearest one's middle if none holds it)."""
    best, bd = None, 1e18
    for (a, _), (b, _), (c, _) in tris:
        den = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        if abs(den) > 1e-12:
            l1 = ((b[1] - c[1]) * (x - c[0]) + (c[0] - b[0]) * (y - c[1])) / den
            l2 = ((c[1] - a[1]) * (x - c[0]) + (a[0] - c[0]) * (y - c[1])) / den
            if l1 >= -1e-6 and l2 >= -1e-6 and 1 - l1 - l2 >= -1e-6:
                return l1 * a[2] + l2 * b[2] + (1 - l1 - l2) * c[2]
        mx, my = (a[0] + b[0] + c[0]) / 3, (a[1] + b[1] + c[1]) / 3
        d = (mx - x) ** 2 + (my - y) ** 2
        if d < bd:
            bd, best = d, (a[2] + b[2] + c[2]) / 3
    return best or 0.0


# (13d) each floor's height: the lot's c3DArray 0x2A51171B, instance 1 (OpenTS2's notes; checked on the Legacy copy's
# lots, 10 Dec 2026): width, height and levels (u32 each, after the block's name), then a float per grid corner per
# level, the corner at (x, y) at x * height + y. Level 0 is a basement's floor, level 1 the ground floor (the ground
# itself where nothing's built), each level above 3 m higher. Floors are drawn from the scene's floor up to the one
# chosen; Sims stand on the floor chosen.
LOT_LEVELS_MAX = 16
LOT_FOUNDATION = 1.5   # (a floor less than this above the ground is a foundation's: the game's are 0.75 m, on the Legacy copy)
# (13d) A lot's floor coverings: the imposter model has none (the house shows its lawn inside, and upper floors are
# open air), so they're laid from the lot's own tiles. c3DArray 0x2A51171B instance 0 holds four u16 numbers a tile
# (its quarters) for w x h tiles on each level, in the same order and on the same levels as the heights (instance 1,
# a corner more each way); 0 is no floor. The numbers are a cStringMap's (0xCAC4FC40, instance 14): the game's own
# floors by their catalogue GUID in hex, a few by material name. The catalogue (0xCCA8E925 property sets in the
# Catalog packages) gives each GUID's material. Read on the Legacy copy's Belladonna Cove and N001 lots, 10 Dec 2026.
LOT_FLOOR_MAP = 0xE
LOT_TILES_MAX = 40000   # (at most this many floor tiles on one lot)


def _lowest_level(pkg):
    """(0.88) The lowest level a lot's level tables start from: -1 where it has a pool's level under the ground, 0
    where it hasn't (the wall graph's header says which, its third number; read on the Legacy copy's 264 lots against
    the game's own stand-in models). -1, as the tables were first read, if it doesn't say."""
    for e in pkg.of_type(LOT_WALL_GRAPH):
        d = pkg.data(e)
        k = d.find(b"\x0acWallGraph")
        try:
            low = struct.unpack_from("<9i", d, k + 11)[2] if k >= 0 else None
        except struct.error:
            low = None
        if low in (-1, 0):
            return low
    return -1


def _from_level_minus_one(pkg, w, h, dep, vals, per, empty):
    """A level table laid as the Studio reads them, its first level -1 (a wall on level g on its g + 1 and g + 2, the
    ground floor its second): one that starts at level 0 gets the level under it added, as empty (floor tiles) or
    as level 0's own heights."""
    if _lowest_level(pkg) == 0 and dep < LOT_LEVELS_MAX:
        first = (0,) * (w * h * per) if empty else vals[:w * h * per]
        return w, h, dep + 1, tuple(first) + tuple(vals)
    return w, h, dep, vals


def lot_levels(pkg):
    """(width, height, levels, heights) of a lot's floor heights, or None if its file hasn't any Studio can read;
    its first level is -1 whichever the lot starts from (_from_level_minus_one)."""
    for e in pkg.of_type(0x2A51171B):
        if e[2] != 1:
            continue
        d = pkg.data(e)
        k = d.find(b"\x08c3DArray")
        if k < 0:
            return None
        try:
            w, h, dep = struct.unpack_from("<3I", d, k + 9)
            if not (2 <= w <= 300 and 2 <= h <= 300 and 1 <= dep <= LOT_LEVELS_MAX):
                return None
            vals = struct.unpack_from("<%df" % (w * h * dep), d, k + 21)
        except struct.error:
            return None
        if not all(math.isfinite(v) and abs(v) <= LOT_REACH for v in vals):
            return None
        return _from_level_minus_one(pkg, w, h, dep, vals, 1, False)
    return None


def _string_map(d):
    """A cStringMap's {number: name}, or {} if it doesn't read."""
    k = d.find(b"cStringMap")
    out = {}
    if k < 0:
        return out
    try:
        k += 10
        n, = struct.unpack_from("<I", d, k)
        k += 4
        for _ in range(min(n, 4096)):
            ln = d[k]
            name = d[k + 1:k + 1 + ln].decode("latin1").lower()
            k += 1 + ln
            num, _cnt = struct.unpack_from("<HI", d, k)
            k += 6
            out[num] = name
    except (struct.error, IndexError):
        return {}
    return out


def lot_tiles(pkg):
    """A lot's floor tiles: (w, h, levels, numbers: four a tile), or None if it has none or they don't read."""
    for e in pkg.of_type(0x2A51171B):
        if e[2] != 0:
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


def _game_catalogue_files(planner):
    """(catalogue packages, catalogue scripts) of the game's own folders, sorted: one walk through them, kept (1.05:
    the floors, roofs, fences and wall patterns each walked the whole game, about a second each)."""
    _models = _cache(planner)
    if "_catfiles" not in _models:
        import discovery
        pkgs, scripts = [], []
        for root in discovery.game_folders(discovery.game_installs()):
            for dp, dn, fn in os.walk(root):
                low = [x.lower() for x in dp.split(os.sep)]
                if "tsdata" in low and "catalog" in low and "locale" not in low:
                    pkgs += [os.path.join(dp, f) for f in fn if f.lower().endswith(".package")]
                if low[-4:] == ["tsdata", "res", "catalog", "scripts"]:
                    scripts += [os.path.join(dp, f) for f in fn if f.lower() in ("wallpatterns.txt", "roofpatterns.txt")]
        _models["_catfiles"] = (sorted(pkgs), sorted(scripts))
    return _models["_catfiles"]


LOT_TABLES_FORMAT = 1   # (raise when what lot_tables keeps changes: the saved copy is then made again)


def lot_tables(planner):
    """(1.05) The tables every lot needs, read from the game once: ground textures, floors, roofs, fences and wall
    patterns. Saved in the data folder beside the furniture index (studio_lot_tables.json) with each file's size and
    time, so the first lot after a start is as quick as the ones after it (4.6 s measured first, 1-2 s later); made
    again when any of those files changes, or the game folders' contents do."""
    import discovery
    _models = _cache(planner)
    keys = ("_groundtex", "_floormats", "_roofs", "_fences", "_scripts")
    if all(k in _models for k in keys):
        return
    folder = os.path.dirname(getattr(planner, "objects_file", "") or "")
    path = os.path.join(folder, "studio_lot_tables.json") if folder else None
    try:
        roots = [[r, sorted(os.listdir(r))] for r in discovery.game_folders(discovery.game_installs())]
    except OSError:
        roots = None

    def sig(files):
        import face3d
        return [LOT_TABLES_FORMAT, roots, face3d.Install._sig(files)]
    if path and roots is not None:
        try:
            with open(path, encoding="utf-8") as f:
                saved = json.load(f)
            files = saved["files"]
            if isinstance(files, list) and all(isinstance(x, str) for x in files) and saved["sig"] == json.loads(json.dumps(sig(files))):
                ground = {n: (files[v[0]],) + tuple(v[1:]) for n, v in saved["ground"].items() if type(v[0]) is int and 0 <= v[0] < len(files) and len(v) == 4}
                got = {"_groundtex": ground, "_floormats": {str(k): str(v) for k, v in saved["floormats"].items()},
                       "_roofs": {int(k): str(v) for k, v in saved["roofs"].items()},
                       "_fences": {int(k): tuple(str(x) for x in v) for k, v in saved["fences"].items()},
                       "_scripts": {"walls": {str(k): str(v) for k, v in saved["scripts"]["walls"].items()},
                                    "roofs": {int(k): str(v) for k, v in saved["scripts"]["roofs"].items()}}}
                for k, v in got.items():
                    _models.setdefault(k, v)
                return
        except (OSError, ValueError, TypeError, KeyError, AttributeError, IndexError):
            pass   # (none yet, or damaged: read again)
    ground, mats, cat, scripts = lot_ground_textures(planner), floor_materials(planner), _lot_catalogue(planner), _catalog_scripts(planner)
    if not path or roots is None or _models.get("_lot_partial"):
        return   # (a file that couldn't be read: used for now, not saved, so it's read again next time)
    tex_pkgs = sorted({v[0] for v in ground.values()})
    pkgs, script_files = _game_catalogue_files(planner)
    files = tex_pkgs + list(pkgs) + list(script_files)
    at = {p: k for k, p in enumerate(files)}
    try:
        safefile.write_json(path, {"sig": sig(files), "files": files,
                                   "ground": {n: [at[v[0]]] + list(v[1:]) for n, v in ground.items()},
                                   "floormats": mats, "roofs": cat["_roofs"], "fences": cat["_fences"], "scripts": scripts})
    except OSError as e:
        log.info("Studio: the lot tables couldn't be saved: %s", e)


def floor_materials(planner):
    """{catalogue GUID in hex: floor material name} for the game's own floors (read once)."""
    _models = _cache(planner)
    if "_floormats" not in _models:
        from dbpf import Package
        out, paths = {}, _game_catalogue_files(planner)[0]   # (the Catalog folders: the 3D index leaves them out)
        for path in paths:
            try:
                pk = Package(path)
                for e in pk.of_type(0xCCA8E925):
                    t = pk.data(e)[:4096].decode("utf-8", "replace")
                    g = re.search(r'key="guid"[^>]*>(\d+)<', t)
                    m = re.search(r'key="material"[^>]*>([a-z0-9_]{1,80})<', t, re.I)
                    if g and m:
                        out["%x" % int(g.group(1))] = m.group(1).lower()
            except (OSError, ValueError, struct.error):
                _models["_lot_partial"] = True   # (1.05: lot_tables won't save a half-read copy)
                continue
        _models["_floormats"] = out
    return _models["_floormats"]


def lot_floor_parts(planner, pkg, lv, bounds, place):
    """(13d) The floor coverings laid on a lot, as page parts [{mesh, tex}] (one per covering), each tile at its own
    level's corner heights; bounds (x0, x1, y0, y1): the lot's ground (the street round it is left out); place(X, Y,
    Z): the lot's space to the scene's. Coverings the game's files don't have (custom floors) are left out."""
    import face3d
    tiles = lot_tiles(pkg)
    if not tiles or not lv:
        return []
    w, h, dep, vals = tiles
    names = {}
    for e in pkg.of_type(0xCAC4FC40):
        if e[2] == LOT_FLOOR_MAP:
            names = _string_map(pkg.data(e))
    if not names:
        return []
    mats, texs, groups, count = {**floor_materials(planner), **_cc_cat(planner)["floormats"]}, {}, {}, 0
    W, H, LD, hv = lv
    x0, x1, y0, y1 = bounds

    def tex_of(num):   # (a covering's picture, or None: none laid there, or one the game's files haven't got)
        if not num:
            return None
        if num not in texs:
            nm = names.get(num, "")
            nm = mats.get(nm, nm)
            texs[num] = next((t for t in (_material_tex(planner, c) for c in (nm, "floor_" + nm) if re.fullmatch(r"[a-z0-9_]+", c)) if t), None) if nm else None
        return texs[num]
    for L in range(min(dep, LD)):
        for x in range(max(0, int(math.ceil(x0))), min(w, int(x1), W - 1)):
            for y in range(max(0, int(math.ceil(y0))), min(h, int(y1), H - 1)):
                k = ((L * w + x) * h + y) * 4
                four = vals[k:k + 4]
                if not any(four):
                    continue
                count += 1
                if count > LOT_TILES_MAX:
                    break
                lift = 0.01 if L <= 1 else 0.0   # (ground-level floors just over the lot's ground)
                at = lambda i, j: hv[(L * W + i) * H + j] + lift
                corner = {(x, y): (0, 1), (x + 1, y): (1, 1), (x + 1, y + 1): (1, 0), (x, y + 1): (0, 0)}
                if len(set(four)) == 1:   # (one covering: the tile whole, two triangles)
                    tid = tex_of(four[0])
                    if not tid:
                        continue
                    V, uv, T, N = groups.setdefault(tid, ([], [], [], []))
                    b = len(V)
                    for (i, j), t in corner.items():
                        V.append(place(i, j, at(i, j)))
                        uv.append(t)
                        N.append((0.0, 0.0, 1.0))
                    T += [(b, b + 1, b + 2), (b, b + 2, b + 3)]
                    continue
                # (1.05) a tile's four values are its quarters, each a triangle from the tile's middle to one edge:
                # the x-1, y+1, x+1 and y-1 edges in that order (from 2,154 half-floored tiles beside diagonal walls on
                # the installed lots: the floored half always meets floored neighbours across exactly those edges).
                # A diagonal floor is two quarters of each covering.
                mid = (sum(at(i, j) for i, j in corner) / 4)
                for num, (p, q) in zip(four, (((x, y + 1), (x, y)), ((x + 1, y + 1), (x, y + 1)), ((x + 1, y), (x + 1, y + 1)), ((x, y), (x + 1, y)))):
                    tid = tex_of(num)
                    if not tid:
                        continue
                    V, uv, T, N = groups.setdefault(tid, ([], [], [], []))
                    b = len(V)
                    for (i, j), t, z in ((p, corner[p], at(*p)), (q, corner[q], at(*q)), ((x + 0.5, y + 0.5), (0.5, 0.5), mid)):
                        V.append(place(i, j, z))
                        uv.append(t)
                        N.append((0.0, 0.0, 1.0))
                    T.append((b, b + 1, b + 2))
    return [{"mesh": dict(face3d.mesh_json(V, uv, T, N), floor=1), "tex": tid} for tid, (V, uv, T, N) in groups.items()]


# (0.87) A lot's ground, walls and roofs at the game's own full size. The lot file's model (above) is the game's
# stand-in for the neighbourhood view: one 128-pixel picture for all its ground and one for every few walls, with the
# windows painted in, so close up it's a blur. They're drawn instead from the lot's own records with the game's
# textures, laid as its shaders lay them (Materials.package: terrain.matShad, wall.matShad and the roof definitions;
# the records read on the Legacy copy's Belladonna Cove and N001 lots, 10 Dec 2026):
# - ground: the lot's 0x4B58975B names its base texture and its paint layers in order; 0x6B943B43 c2DArray instance
#   0x5CBC + k holds layer k's blend, a byte a quarter tile (4 w + 1 by 4 h + 1, x major). The base and each paint
#   repeat every 20 tiles and their "_detail" textures every 4, the detail laid over by its own see-through
#   (canvasBaseTextureScale, paintTextureScale, canvasDetailTextureScale, paintDetailTextureScale). The page blends
#   them (s3view's ground passes). The game's terrain shape is kept: it has the holes for pools and basements.
# - walls: the wall graph 0x0A284D0B (nodes: id, x, y, level; walls: id, node, room, node, room) and the wall layer
#   0x8A84D7B0 (each wall's type and its pattern on the left and on the right, looking from its first node to its
#   second; 65535 for none, as fences), patterns by cStringMap 13 (catalogue GUIDs in hex, or material names, or
#   (0.88) the catalogue scripts' own names, as "foundationbrick"). A wall on level g stands from floor level g + 1
#   to g + 2 of lot_levels, whose tables always start from level -1 (0.88: the lot's own tables start from 0 where
#   it has no pool, and are made to start from -1; before, every wall on those lots stood a storey too high). A
#   wallpaper is a tile across and a storey high; a deck's skirt has its pattern over its own height. Doors, windows
#   and arches cut openings their size. (0.88) A wall under a roof stops just under it, and an attic wall (the
#   game's gables) goes up to the roof over it. Walls with a side no texture is found for (custom wallpapers in
#   Downloads) keep the stand-in's pictures, see-through where the stand-in's are.
# - fences and railings: the wall layer gives a fence's catalogue GUID (0x2CB230B8) where a wall gives its kind; the
#   entry names its post, rail and diagonal rail models, the rail a tile long (the diagonal 1.41) along its +x.
# - roofs: 0xAB9406AA lists each roof's corners, level and pattern (a catalogue GUID); the catalogue's roof entry
#   (0xACA8EA06) names its top texture. That's a 5 x 5 atlas (roof-tile-key, roof-template: plain tiles, ridge caps,
#   hips, valleys) the game's roof mesh picks cells from, a cell to a floor tile seen from above (its hips run
#   corner to corner). The plain cell is laid that way, its rows of tiles along the eave. (0.88) Ridges and hips get
#   a strip of the ridge-cap cell down each side, valleys (where two roofs cut into each other) a strip of the
#   valley cell, each only where it shows (_roof_lines, _roof_seen).
LOT_PAINTS = 0x4B58975B
LOT_PAINT_MAP = 0x6B943B43
LOT_PAINT_FIRST = 0x5CBC
LOT_PAINT_LAYERS = 32
LOT_CANVAS_TILES = 20.0   # (tiles a ground or paint texture covers)
LOT_DETAIL_TILES = 4.0    # (tiles a detail texture covers)
LOT_WALL_GRAPH = 0x0A284D0B
LOT_WALL_LAYER = 0x8A84D7B0
LOT_WALL_MAP = 0xD
LOT_WALLS_MAX = 20000
LOT_WALL_HALF = 0.075     # (half a wall's thickness: ours, as the game's look; the stand-in's walls have none)
LOT_ATTIC = 3            # (the game's attic walls, walls.txt "verticalSpan floorToRoof": up to the roof over them)
LOT_ROOF_STEP = 0.25    # (how finely a wall's top follows the roof over it, in metres)
LOT_ROOF_GAP = 0.1      # (how far under a roof a wall cut to it stops: far enough that the two never flicker)
LOT_SKIRTS = (4, 23)      # (wall types with their pattern over their own height: a deck's skirt, a foundation's side)
LOT_OPENING = re.compile(r"^(door|window|arch)")
LOT_ROOFS = 0xAB9406AA
NO_PATTERN = 0xFFFF


def lot_ground_textures(planner):
    """{name: place} of the game's ground textures (Textures and CarryForward packages: the 3D index leaves them
    out), read once."""
    _models = _cache(planner)
    if "_groundtex" not in _models:
        import face3d
        out = {}
        idx = planner.install.idx or {}
        pkgs = idx.get("pkgs") or []
        for p in pkgs[:idx.get("cc_from", len(pkgs))]:
            if os.path.basename(p).lower() not in ("textures.package", "carryforward.sgfiles.package"):
                continue
            try:
                with safefile.open_shared(p) as fh:
                    total = os.fstat(fh.fileno()).st_size
                    for t, g, i, i2, off, size, comp in face3d._package_index(p):
                        if t not in (face3d.T_TXTR, face3d.T_LIFO) or size > 32 << 20:
                            continue
                        name = face3d.bare((face3d._sgname(face3d._read_from(fh, off, size, comp, limit=300, total=total)) or "").split("!")[-1])
                        if re.match(r"(terrain|lottexture)", name):
                            out.setdefault(name, (p, off, size, comp))
            except (OSError, ValueError, struct.error):
                _models["_lot_partial"] = True   # (1.05: lot_tables won't save a half-read copy)
                continue
        _models["_groundtex"] = out
    return _models["_groundtex"]


def _ground_tex(planner, name):
    """A picture id for one of the game's ground textures at full size, or None if the game hasn't got it."""
    import face3d
    have = lot_ground_textures(planner)
    if not name or name + "_txtr" not in have:
        return None
    tid = planner._tid("g", name)
    get = lambda k: face3d.read_res(*have[face3d.bare(k)]) if face3d.bare(k) in have else None
    return tid if planner._png(tid, lambda: planner.tex._load(name, face3d.TEXTURE_SIZE, decode=False, get=get)) else None


ROOF_CELLS = 5         # (a roof texture is a 5 x 5 atlas: plain tiles, ridge caps, hips and valleys; roof-tile-key numbers them)
ROOF_PLAIN = (3, 0)    # (row and column of the plain field of tiles on every game roof, as roof-template shows)
ROOF_CAP = (3, 3)      # (a ridge cap along the cell's top edge: the cap over its top 0.36, its shadow to 0.40)
ROOF_CAP_W = 0.40      # (how far the cap reaches down each side of a ridge or hip, in floor tiles seen from above)
ROOF_VALLEY = (1, 1)   # (a valley's gutter along the cell's diagonal, top left to bottom right)
ROOF_VALLEY_W = 0.17   # (half the gutter's width across the diagonal, in tiles)
ROOF_VALLEY_RUN = 0.6  # (the part of the diagonal sampled, away from the cell's corners: 0.85 of a tile along it)
ROOF_SLOPED = 0.25     # (a roof face steeper than this, its normal's height, is a gable end or a wall: no caps or gutters)


def _roof_tex(planner, name, part="plain"):
    """A picture id for part of a roof's atlas, which the game lays a cell to a floor tile: "plain" its field of
    tiles, "cap" the strip of ridge cap down one side of a ridge or hip (u along the ridge, v down from it), "valley"
    the strip of gutter up one side of a valley (u along it, v out from its middle)."""
    import face3d
    if not name or name + "_txtr" not in planner._objects()["txtr"]:
        return None

    def make():
        w, h, px = planner.tex._load(name, face3d.TEXTURE_SIZE, get=lambda k: planner._obj_res("txtr", k))
        cw, ch = w / ROOF_CELLS, h / ROOF_CELLS
        if part == "valley":   # (the diagonal band turned to lie along u: the gutter's middle at v = 0)
            r, c = ROOF_VALLEY
            ow, oh = max(8, round(cw * ROOF_VALLEY_RUN * math.sqrt(2))), max(2, round(ch * ROOF_VALLEY_W))
            out = bytearray()
            for j in range(oh):
                off = (j + 0.5) / oh * ROOF_VALLEY_W / math.sqrt(2)
                for i in range(ow):
                    a = (1 - ROOF_VALLEY_RUN) / 2 + ROOF_VALLEY_RUN * (i + 0.5) / ow
                    x = min(w - 1, max(0, int((c + a + off) * cw)))
                    y = min(h - 1, max(0, int((r + a - off) * ch)))
                    out += px[4 * (y * w + x):4 * (y * w + x) + 4]
            return ow, oh, 0, bytes(out)
        r, c = ROOF_CAP if part == "cap" else ROOF_PLAIN
        x0, x1, y0 = round(c * cw), round((c + 1) * cw), round(r * ch)
        y1 = y0 + max(2, round(ch * ROOF_CAP_W)) if part == "cap" else round((r + 1) * ch)
        rows = b"".join(bytes(px[4 * (y * w + x0):4 * (y * w + x1)]) for y in range(y0, y1))
        return x1 - x0, y1 - y0, 0, rows

    tid = planner._tid("ob", name + "-" + part)
    return tid if planner._png(tid, make) else None


def _roof_lines(faces):
    """Where a lot's roofs need caps and gutters, from its stand-in roof triangles faces [(roof, corners, up normal)]:
    [("cap" | "valley", face index, (a, b), w)]: a strip on that face from the line a-b towards w (a unit direction in
    the face, across the line). A ridge or hip is an edge two faces of a roof share where they meet like a roof's top
    (each lies below the other's plane); a valley is where two roofs cut into each other (the game's own valleys: one
    roof's faces never meet that way), drawn on the part of each face that's above the other."""
    def sub(p, q):
        return (p[0] - q[0], p[1] - q[1], p[2] - q[2])

    def dot(p, q):
        return p[0] * q[0] + p[1] * q[1] + p[2] * q[2]

    def across(n, a, b, toward):   # (the unit direction in a face, square to a-b, on toward's side)
        e = sub(b, a)
        w = (n[1] * e[2] - n[2] * e[1], n[2] * e[0] - n[0] * e[2], n[0] * e[1] - n[1] * e[0])
        ln = math.sqrt(dot(w, w)) or 1.0
        w = (w[0] / ln, w[1] / ln, w[2] / ln)
        return w if dot(w, sub(toward, a)) >= 0 else (-w[0], -w[1], -w[2])

    out, edges = [], {}
    key = lambda p: (round(p[0], 3), round(p[1], 3), round(p[2], 3))
    for i, (_, P, n) in enumerate(faces):
        for a, b in ((0, 1), (1, 2), (2, 0)):
            edges.setdefault(tuple(sorted((key(P[a]), key(P[b])))), []).append((i, 3 - a - b))
    for (a, b), share in edges.items():
        if len(share) != 2:
            continue
        (i, fi), (j, fj) = share
        if faces[i][0] != faces[j][0] or dot(faces[i][2], faces[j][2]) > 0.985 or min(faces[i][2][2], faces[j][2][2]) < ROOF_SLOPED:
            continue
        if dot(faces[i][2], sub(faces[j][1][fj], a)) < -0.01:   # (convex: the other face's far corner below this one)
            for f, far in ((i, fi), (j, fj)):
                out.append(("cap", f, (a, b), across(faces[f][2], a, b, faces[f][1][far])))
    for i in range(len(faces)):   # (two roofs cutting into each other: the line where their triangles meet)
        for j in range(i + 1, len(faces)):
            (ri, Pi, ni), (rj, Pj, nj) = faces[i], faces[j]
            if ri == rj or dot(ni, nj) > 0.985 or min(ni[2], nj[2]) < ROOF_SLOPED:
                continue
            if any(max(p[k] for p in Pi) < min(p[k] for p in Pj) - 0.01 or max(p[k] for p in Pj) < min(p[k] for p in Pi) - 0.01 for k in range(3)):
                continue
            seg = _tri_cut(Pi, ni, Pj, nj)
            if not seg or math.dist(*seg) < 0.1:
                continue
            a, b = seg
            mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, (a[2] + b[2]) / 2)
            for f, (n, other_n, other_p) in ((i, (ni, nj, Pj[0])), (j, (nj, ni, Pi[0]))):
                w = across(n, a, b, (mid[0] + n[0], mid[1] + n[1], mid[2] + n[2]))
                w = w if dot(other_n, sub((mid[0] + 0.1 * w[0], mid[1] + 0.1 * w[1], mid[2] + 0.1 * w[2]), other_p)) > 0 else (-w[0], -w[1], -w[2])
                out.append(("valley", f, (a, b), w))
    return _roof_seen(faces, out)


def _roof_seen(faces, lines):
    """The parts of the cap and valley lines that show on the roofs' top surface: roofs that overlap (the game builds
    one roof per piece, and pieces often run into each other) hide each other's hips and make crossings inside or along
    their ridges. A cap is kept where the surface falls away on both sides of it, a valley where it rises on both;
    the same strip twice (two overlapping pieces lying in one plane) is drawn once."""
    # (lines are faces' (roof, corners, normal) indices with their strips, as _roof_lines gives them)
    cells = {}
    for i, (_, P, n) in enumerate(faces):
        if n[2] < 0.05:
            continue
        for cx in range(int(math.floor(min(p[0] for p in P))), int(math.floor(max(p[0] for p in P))) + 1):
            for cy in range(int(math.floor(min(p[1] for p in P))), int(math.floor(max(p[1] for p in P))) + 1):
                cells.setdefault((cx, cy), []).append(i)

    def top(x, y, cap):   # (the highest roof over a point up to cap, or None: a roof well above is another layer, such
        # as a higher roof's eaves, which hides nothing from the side)
        best = None
        for i in cells.get((int(math.floor(x)), int(math.floor(y))), ()):
            (x1, y1, z1), (x2, y2, z2), (x3, y3, z3) = faces[i][1]
            d = (y2 - y3) * (x1 - x3) + (x3 - x2) * (y1 - y3)
            if abs(d) < 1e-9:
                continue
            u = ((y2 - y3) * (x - x3) + (x3 - x2) * (y - y3)) / d
            v = ((y3 - y1) * (x - x3) + (x1 - x3) * (y - y3)) / d
            if min(u, v, 1 - u - v) < -1e-4:
                continue
            z = u * z1 + v * z2 + (1 - u - v) * z3
            if z <= cap:
                best = z if best is None or z > best else best
        return best

    out, seen = [], set()
    for kind, f, (a, b), w in lines:
        ln = math.dist(a, b)
        ex, ey = b[0] - a[0], b[1] - a[1]
        el = math.hypot(ex, ey)
        if el < 1e-6:
            continue
        px, py = -ey / el, ex / el   # (across the line, on the ground)
        steps = max(2, int(math.ceil(ln / 0.2)))
        ok = []
        for k in range(steps + 1):
            t = min(max(k / steps, 0.03), 0.97)
            x, y, z = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t)
            up = 0.3 if kind == "cap" else 0.8
            h, s1, s2 = top(x, y, z + 0.3), top(x + px * 0.25, y + py * 0.25, z + up), top(x - px * 0.25, y - py * 0.25, z + up)
            good = h is not None and abs(h - z) < 0.04
            if good and kind == "cap":   # (the surface falls away on both sides, or ends there)
                good = all(s is None or s < z - 0.02 for s in (s1, s2))
            elif good:   # (a valley: the surface rises on both sides)
                good = s1 is not None and s2 is not None and s1 > z + 0.02 and s2 > z + 0.02
            ok.append(good)
        k = 0
        while k <= steps:   # (each run of seen samples becomes one strip)
            if not ok[k]:
                k += 1
                continue
            m = k
            while m + 1 <= steps and ok[m + 1]:
                m += 1
            if m > k:
                t0, t1 = (0.0 if k == 0 else k / steps), (1.0 if m == steps else m / steps)
                p0 = tuple(a[c] + (b[c] - a[c]) * t0 for c in range(3))
                p1 = tuple(a[c] + (b[c] - a[c]) * t1 for c in range(3))
                sig = (kind, tuple(sorted((tuple(round(c, 2) for c in p0), tuple(round(c, 2) for c in p1)))), tuple(round(c, 1) for c in w))
                if sig not in seen:
                    seen.add(sig)
                    out.append((kind, f, (p0, p1), w))
            k = m + 1
    return out


def _tri_cut(P, n, Q, m):
    """The segment where triangles P and Q (with their normals n and m) cross, or None."""
    def side(T, nn, o):
        return [nn[0] * (p[0] - o[0]) + nn[1] * (p[1] - o[1]) + nn[2] * (p[2] - o[2]) for p in T]

    def cuts(T, d):   # (where the triangle's edges cross the other's plane)
        out = []
        for a, b in ((0, 1), (1, 2), (2, 0)):
            if (d[a] < 0) != (d[b] < 0) and abs(d[a] - d[b]) > 1e-9:
                t = d[a] / (d[a] - d[b])
                out.append(tuple(T[a][k] + t * (T[b][k] - T[a][k]) for k in range(3)))
        return out if len(out) == 2 else None

    sp, sq = cuts(P, side(P, m, Q[0])), cuts(Q, side(Q, n, P[0]))
    if not sp or not sq:
        return None
    line = (n[1] * m[2] - n[2] * m[1], n[2] * m[0] - n[0] * m[2], n[0] * m[1] - n[1] * m[0])
    at = lambda p: p[0] * line[0] + p[1] * line[1] + p[2] * line[2]
    sp.sort(key=at)
    sq.sort(key=at)
    lo = sp[0] if at(sp[0]) > at(sq[0]) else sq[0]
    hi = sp[1] if at(sp[1]) < at(sq[1]) else sq[1]
    return (lo, hi) if at(hi) - at(lo) > 1e-6 else None


def lot_paints(pkg):
    """(base texture, [paint layer textures]) of a lot's ground, or None."""
    for e in pkg.of_type(LOT_PAINTS):
        d = pkg.data(e)
        k = d.find(struct.pack("<I", LOT_PAINTS))
        if k < 0:
            return None
        try:
            k += 16   # (its type, version, width, height)
            n = d[k]
            base = d[k + 1:k + 1 + n].decode("latin1").lower()
            k += 1 + n
            cnt, = struct.unpack_from("<I", d, k)
            k += 4
            names = []
            for _ in range(min(cnt, LOT_PAINT_LAYERS)):
                n = d[k]
                names.append(d[k + 1:k + 1 + n].decode("latin1").lower())
                k += 1 + n
        except (struct.error, IndexError):
            return None
        if k > len(d):
            return None   # (cut short: a name runs past the end)
        return base, names
    return None


def lot_paint_map(pkg, k):
    """(w, h, blend bytes x major) of a lot's paint layer k, or None."""
    for e in pkg.of_type(LOT_PAINT_MAP):
        if e[2] != LOT_PAINT_FIRST + k:
            continue
        d = pkg.data(e)
        j = d.find(b"\x08c2DArray")
        if j < 0:
            return None
        try:
            w, h = struct.unpack_from("<2I", d, j + 9)
        except struct.error:
            return None
        body = d[j + 17:j + 17 + w * h]
        if not (2 <= w <= 1201 and 2 <= h <= 1201) or len(body) != w * h:
            return None
        return w, h, body
    return None


def lot_ground(planner, pkg, sig):
    """(base picture id, the page's ground layers {"detail", "paints": [[picture, detail, blend]], "map": [w, h],
    "rep": [...]}) of a lot's ground at full size, or None (then the stand-in's picture is drawn). sig: a name for
    this lot file as saved (its blend pictures are named from it)."""
    got = lot_paints(pkg)
    if not got:
        return None
    base, names = got
    btex = _ground_tex(planner, base)
    if not btex:
        return None
    out = {"detail": _ground_tex(planner, base + "_detail"), "paints": [], "rep": [1 / LOT_CANVAS_TILES, 1 / LOT_DETAIL_TILES]}
    for k, nm in enumerate(names):
        m = lot_paint_map(pkg, k)
        if not m or not any(m[2]):
            continue
        c = _ground_tex(planner, nm)
        if not c:
            continue
        w, h, body = m

        def make(w=w, h=h, body=body):   # (one row a y, x across, so the page reads it at (x, y))
            alpha = b"".join(body[y::h] for y in range(h))
            px = bytearray(b"\xff" * (4 * w * h))
            px[3::4] = alpha
            return w, h, 0, bytes(px)
        tid = "%s-p%d" % (sig, k)
        if not planner._png(tid, make):
            continue
        out["paints"].append([c, _ground_tex(planner, nm + "_detail"), tid])
        out["map"] = [w, h]
    return btex, out


def _wall_layer(pkg):
    """{wall id: (type, first pattern, second pattern)} from a lot's biggest wall layer, or {}: the first is on the side
    of a wall from A to B that its graph's first room is, (dy, -dx), the second the other (lotwalls.py; Phase 6)."""
    best = {}
    for e in pkg.of_type(LOT_WALL_LAYER):
        d = pkg.data(e)
        k = d.find(b"\x0acWallLayer")
        if k < 0:
            continue
        try:
            n, = struct.unpack_from("<i", d, k + 11)
            if not 0 <= n <= LOT_WALLS_MAX:
                continue
            got = {}
            for j in range(n):
                i, t, a, b = struct.unpack_from("<iiHH", d, k + 15 + 12 * j)
                got[i] = (t, a, b)
        except struct.error:
            continue
        if len(got) > len(best):
            best = got
    return best


def _wall_graph(pkg, ids):
    """[(id, (x1, y1), (x2, y2), level)] of a lot's walls in ids, from the wall graph holding most of them."""
    best = []
    for e in pkg.of_type(LOT_WALL_GRAPH):
        d = pkg.data(e)
        k = d.find(b"\x0acWallGraph")
        if k < 0:
            continue
        try:
            k += 11
            n = struct.unpack_from("<9i", d, k)[8]
            k += 36
            if not 0 <= n <= 4 * LOT_WALLS_MAX:
                continue
            nodes = {}
            for j in range(n):
                i, x, y, lv = struct.unpack_from("<iffi", d, k + 16 * j)
                nodes[i] = (x, y, lv)
            k += 16 * n
            m, = struct.unpack_from("<i", d, k)
            if not 0 <= m <= 4 * LOT_WALLS_MAX:
                continue
            k += 4 + 4 * m
            ne, = struct.unpack_from("<i", d, k)
            if not 0 <= ne <= LOT_WALLS_MAX:
                continue
            k += 4
            got = []
            for j in range(ne):
                wid, a, _, b, _ = struct.unpack_from("<5i", d, k + 20 * j)
                if wid in ids and a in nodes and b in nodes:
                    (x1, y1, lv), (x2, y2, _) = nodes[a], nodes[b]
                    if all(math.isfinite(v) and abs(v) <= LOT_REACH for v in (x1, y1, x2, y2)):
                        got.append((wid, (x1, y1), (x2, y2), lv))
        except struct.error:
            continue
        if len(got) > len(best):
            best = got
    return best


def lot_openings(planner, pkg, gone=()):
    """[[corner, ...]] of the doors, windows and arches on a lot: each one's box (its meshes' own, turned as it
    stands) in the lot's space, eight corners."""
    out, gone = [], set(gone)
    for n_rec, e in enumerate(pkg.of_type(0xFA1C39F7)):
        if n_rec in gone:
            continue
        rec = lot_object_record(pkg.data(e))
        if not rec or not LOT_OPENING.match(rec[0]):
            continue
        model, mats, pos, q = rec
        pts = [v for pc in _object_pieces(planner, model, mats) for v in pc[3]]
        if not pts:
            continue
        lo = [min(p[c] for p in pts) for c in range(3)]
        hi = [max(p[c] for p in pts) for c in range(3)]
        corners = []
        for cx in (lo[0], hi[0]):
            for cy in (lo[1], hi[1]):
                for cz in (lo[2], hi[2]):
                    w = _qturn(q, (cx, cy, cz))
                    corners.append((w[0] + pos[0], w[1] + pos[1], w[2] + pos[2]))
        out.append(corners)
    return out


def _roof_over(roofs):
    """roof_at(x, y, above, foot): the height of the lowest roof over (x, y) that's higher than above (the lot's roof
    triangles [(p0, p1, p2)], seen from above), or None. foot: only of the roofs that start within a metre of that height."""
    boxes = [(min(p[0] for p in T), max(p[0] for p in T), min(p[1] for p in T), max(p[1] for p in T), min(p[2] for p in T), T) for T in roofs]

    def roof_at(x, y, above, foot=None):
        best = None
        for x0, x1, y0, y1, z0, ((ax, ay, az), (bx, by, bz), (cx, cy, cz)) in boxes:
            if not (x0 - 1e-6 <= x <= x1 + 1e-6 and y0 - 1e-6 <= y <= y1 + 1e-6) or foot is not None and abs(z0 - foot) > 1.0:
                continue
            d = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
            if abs(d) < 1e-9:
                continue
            l1 = ((by - cy) * (x - cx) + (cx - bx) * (y - cy)) / d
            l2 = ((cy - ay) * (x - cx) + (ax - cx) * (y - cy)) / d
            if l1 < -1e-6 or l2 < -1e-6 or l1 + l2 > 1 + 1e-6:
                continue
            z = l1 * az + l2 * bz + (1 - l1 - l2) * cz
            if z > above and (best is None or z < best):
                best = z
        return best
    return roof_at


def lot_wall_parts(planner, pkg, lv, place, turn, openings=(), roofs=()):
    """(parts, drawn): a lot's walls with their wallpapers at full size as page parts (one per wallpaper), and the
    walls drawn [(x1, y1, x2, y2, bottom, top)] in the lot's space, for leaving the stand-in's out there. roofs: the
    lot's roof triangles; a wall under a roof is cut to it, as the game cuts them (one beside a lower roof isn't)."""
    import face3d
    lay = _wall_layer(pkg)
    if not lay or not lv:
        return [], []
    walls = _wall_graph(pkg, lay)
    names = {}
    for e in pkg.of_type(0xCAC4FC40):
        if e[2] == LOT_WALL_MAP:
            names = _string_map(pkg.data(e))
    mats, texs, groups, drawn = {**floor_materials(planner), **_cc_cat(planner)["floormats"]}, {}, {}, []
    W, H, LD, hv = lv

    def tex_of(num):
        if num == NO_PATTERN:
            return None
        if num not in texs:
            nm = names.get(num, "")
            nm = mats.get(nm) or _catalog_scripts(planner)["walls"].get(nm) or nm
            texs[num] = next((t for t in (_material_tex(planner, c) for c in (nm, "wall_" + nm) if re.fullmatch(r"[a-z0-9_]+", c)) if t), None) if nm else None
        return texs[num]

    def height(L, x, y):
        i, j = int(round(x)), int(round(y))
        return hv[(L * W + i) * H + j] if 0 <= L < LD and 0 <= i < W and 0 <= j < H else None

    roof_at = _roof_over(roofs) if roofs else None
    for wid, (x1, y1), (x2, y2), g in walls:
        kind, a, b = lay[wid]
        ta, tb = tex_of(a), tex_of(b)
        dx, dy = x2 - x1, y2 - y1
        ln = math.hypot(dx, dy)
        if not (ta or tb) or (a != NO_PATTERN and not ta) or (b != NO_PATTERN and not tb) or not 0.5 <= ln <= 2.0:
            continue   # (a side the game's files haven't got, as a foundation's brick, which its own models draw: the stand-in's kept)
        z1, z2 = height(g + 1, x1, y1), height(g + 1, x2, y2)
        if z1 is None or z2 is None:
            continue
        t1, t2 = height(g + 2, x1, y1), height(g + 2, x2, y2)
        t1 = t1 if t1 is not None and t1 > z1 + 0.05 else z1 + 3.0
        t2 = t2 if t2 is not None and t2 > z2 + 0.05 else z2 + 3.0
        ux, uy = dx / ln, dy / ln
        # (the side its first pattern faces: (dy, -dx), where its graph's first room is. On the game's own 169 lots the
        # first room is on that side of all 29,451 whole-tile walls, and the first pattern is the outdoor one (siding,
        # brick, stucco) where that room is outdoors; 0.86 to 1.07 had the patterns the other way round (Phase 6))
        nx, ny = uy, -ux
        bot = lambda s: z1 + (z2 - z1) * s / ln
        rim = lambda s: t1 + (t2 - t1) * s / ln   # (its own top, which its wallpaper is laid from)
        under, attic = {}, kind == LOT_ATTIC
        if roof_at:   # (a roof over the wall, both sides of it, lower than its top: the wall stops at the roof; an attic
            # wall, the game's gables, goes from its floor up to the roof over it, however high)
            def over(zs):
                """The heights that count for the wall: all of them on one roof. (2381) Two roofs, one each side, as a lower room's beside
                an upstairs with its own: their heights jump at the wall, by more than their slopes come to there, and the wall goes up
                between them, to the higher one."""
                a, b, _, c, d = zs
                if None in zs or abs(c - b - (b - a + d - c) / 3) <= 0.02:
                    return [z for z in zs if z is not None]
                return [a, b] if a > d else [c, d]

            steps = [min(ln, k * LOT_ROOF_STEP) for k in range(int(math.ceil(ln / LOT_ROOF_STEP)) + 1)]
            across = (-0.2, -0.05, 0.0, 0.05, 0.2)
            if attic:   # (2381: an attic wall's own roof starts at its foot and is over all of it, on one side or both: not a lower room's
                # roof that runs up to it, nor the eaves of a taller one that reach over its end)
                own = [[roof_at(x1 + ux * s + nx * d, y1 + uy * s + ny * d, bot(s) - 0.05, bot(s)) for d in across] for s in steps]
                sides = [c for c in ((0, 1), (3, 4)) if all(row[c[0]] is not None and row[c[1]] is not None for row in own)]
            for k, s in enumerate(steps):
                X, Y, above = x1 + ux * s, y1 + uy * s, bot(s) - 0.05   # (a roof from the wall's foot up: one whose eaves
                # sit on this floor covers the walls built on it, which the game hides under it)
                zs = [roof_at(X + nx * d, Y + ny * d, above) for d in across]
                if attic:   # (the lowest of the roof over its middle and its faces: on a slope neither face shows through)
                    near = over(own[k]) if len(sides) == 2 else [own[k][c] for c in sides[0]] if sides else [z for z in zs if z is not None]
                    if near:
                        under[s] = min(near) - LOT_ROOF_GAP
                elif None not in zs and min(over(zs)) < rim(s) - 0.01:
                    under[s] = min(over(zs)) - LOT_ROOF_GAP
            if not attic:   # (2381: under it at one point only: it runs up to the roof's edge, and isn't under it)
                at = sorted(under)
                under = {s: under[s] for s in at if any(s != o and abs(s - o) <= LOT_ROOF_STEP + 1e-6 for o in at)}
        cut_at = sorted(under)
        drawn.append((x1, y1, x2, y2, min(z1, z2), max(t1, t2, *under.values())))
        if under and len(under) == int(math.ceil(ln / LOT_ROOF_STEP)) + 1 and all(z < bot(s) + 0.05 for s, z in under.items()):
            continue   # (wholly under the roof)

        def top(s):
            if not under:
                return rim(s)
            r = math.inf if attic else rim(s)
            for sa, sb in zip(cut_at, cut_at[1:]):   # (between two cut points the roof's height is read off in proportion)
                if sa <= s <= sb and sb - sa <= LOT_ROOF_STEP + 1e-6:
                    f = (s - sa) / (sb - sa) if sb > sa else 0.0
                    return max(bot(s), min(r, under[sa] + (under[sb] - under[sa]) * f))
            return max(bot(s), min(r, under[s])) if s in under else rim(s)
        # (openings through this wall: their extent along it and their heights, where they cross its line)
        holes = []
        for corners in openings:
            ss = [(p[0] - x1) * ux + (p[1] - y1) * uy for p in corners]
            ds = [(p[0] - x1) * nx + (p[1] - y1) * ny for p in corners]
            zs = [p[2] for p in corners]
            if min(ds) < -0.02 and max(ds) > 0.02 and max(ds) - min(ds) < 2.0 and min(ss) < ln - 0.05 and max(ss) > 0.05 \
                    and min(zs) < max(t1, t2) and max(zs) > min(z1, z2):
                holes.append((max(0.0, min(ss)), min(ln, max(ss)), min(zs), max(zs)))
        cuts = sorted({0.0, ln, *[h[0] for h in holes], *[h[1] for h in holes], *cut_at})
        span = None if kind in LOT_SKIRTS else 3.0
        for side, tid in ((1, ta), (-1, tb)):
            if not tid:
                continue
            V, uv, T, N = groups.setdefault(tid, ([], [], [], []))
            ox, oy = side * nx * LOT_WALL_HALF, side * ny * LOT_WALL_HALF
            normal = turn(side * nx, side * ny, 0.0)
            for sa, sb in zip(cuts, cuts[1:]):
                if sb - sa < 1e-3:
                    continue
                mid = (sa + sb) / 2
                over = sorted((h[2], h[3]) for h in holes if h[0] <= mid <= h[1])
                bands, lo_z = [], None
                for hz0, hz1 in over + [(None, None)]:   # (the wall between the openings above each other)
                    bands.append((lo_z, hz0))
                    lo_z = hz1 if lo_z is None or hz1 is None else max(lo_z, hz1)
                for za, zb in bands:
                    q = []
                    for s in (sa, sb):
                        b_, t_ = bot(s), top(s)
                        lo = b_ if za is None else min(max(za, b_), t_)
                        hi = t_ if zb is None else min(max(zb, b_), t_)
                        q.append((s, lo, hi))
                    if all(hi - lo < 1e-3 for _, lo, hi in q):
                        continue
                    k = len(V)
                    for s, z in ((q[0][0], q[0][1]), (q[1][0], q[1][1]), (q[1][0], q[1][2]), (q[0][0], q[0][2])):
                        V.append(place(x1 + ux * s + ox, y1 + uy * s + oy, z))
                        u = s / ln if side > 0 else 1.0 - s / ln   # (the picture the right way round from its side)
                        tall = span or max(rim(s) - bot(s), 0.05)
                        uv.append((u, (rim(s) - z) / tall))
                        N.append(normal)
                    T += [(k, k + 1, k + 2), (k, k + 2, k + 3)]
        if under:
            continue   # (its top's under the roof)
        tid = ta or tb   # (the top: a strip of the wallpaper's top edge)
        V, uv, T, N = groups.setdefault(tid, ([], [], [], []))
        k = len(V)
        for x, y, z in ((x1 + nx * LOT_WALL_HALF, y1 + ny * LOT_WALL_HALF, t1), (x2 + nx * LOT_WALL_HALF, y2 + ny * LOT_WALL_HALF, t2),
                        (x2 - nx * LOT_WALL_HALF, y2 - ny * LOT_WALL_HALF, t2), (x1 - nx * LOT_WALL_HALF, y1 - ny * LOT_WALL_HALF, t1)):
            V.append(place(x, y, z))
            uv.append((0.5, 0.01))
            N.append((0.0, 0.0, 1.0))
        T += [(k, k + 1, k + 2), (k, k + 2, k + 3)]
    parts = [{"mesh": dict(face3d.mesh_json(V, uv, T, N), wall=1, repeat=1), "tex": tid} for tid, (V, uv, T, N) in groups.items()]
    return parts, drawn


def _on_drawn_wall(drawn, tri):
    """Whether a stand-in wall triangle lies on walls drawn at full size (each of its corners on one of them)."""
    def on(X, Y, Z):
        for x1, y1, x2, y2, lo, hi in drawn:
            ln = math.hypot(x2 - x1, y2 - y1)
            s = ((X - x1) * (x2 - x1) + (Y - y1) * (y2 - y1)) / ln
            d = abs((X - x1) * (y2 - y1) - (Y - y1) * (x2 - x1)) / ln
            if d <= 0.05 and -0.05 <= s <= ln + 0.05 and lo - 0.1 <= Z <= hi + 0.1:
                return True
        return False
    return all(on(*p) for p, _ in tri)


LOT_FENCES = 0x2CB230B8   # (a fence's catalogue entry: its GUID, post, rail and diagonal rail models)


def _prop_set(d):
    """{key: value} of a game property set (0xCCA8E925, 0x2CB230B8 and the like), binary or XML; {} if it can't be
    read. Most catalogue entries are XML, but some packs' (the base game's catpatterns bundle) are binary."""
    if d[:4] == b"\xe0\x50\xe7\xcb":
        out = {}
        try:
            o, n = 10, struct.unpack_from("<I", d, 6)[0]
            for _ in range(min(n, 512)):
                typ, kl = struct.unpack_from("<2I", d, o); o += 8
                key = d[o:o + kl].decode("latin1").lower(); o += kl
                if typ == 0x0B8BEA18:
                    vl = struct.unpack_from("<I", d, o)[0]; o += 4
                    out[key] = d[o:o + vl].decode("latin1"); o += vl
                elif typ == 0xCBA908E1:
                    out[key] = str(d[o]); o += 1
                elif typ in (0xEB61E4F7, 0x0C264712, 0xABC78708):
                    out[key] = str(struct.unpack_from({0xEB61E4F7: "<I", 0x0C264712: "<i", 0xABC78708: "<f"}[typ], d, o)[0]); o += 4
                else:
                    break   # (a kind not known: what came before is kept)
        except (struct.error, IndexError):
            pass
        return out
    t = d[:8192].decode("utf-8", "replace")
    return {k.lower(): v for k, v in re.findall(r'key="([A-Za-z0-9_]{1,40})"[^>]*>([^<]{0,200})<', t)}


def _catalog_scripts(planner):
    """The game's own catalogue scripts (TSData/Res/Catalog/Scripts), read once: {"walls": {pattern name: material},
    "roofs": {pattern id: top texture}}. Lots name a few things by these rather than by catalogue GUID: a foundation's
    sides ("foundationbrick", the material wall_brick_base), a bare wall ("blank", wall_wallBoard), deck skirts and pool
    lips; and a roof with no pattern chosen is roofPattern 0 (roof-manor)."""
    _models = _cache(planner)
    if "_scripts" not in _models:
        walls, roofs = {}, {}
        for path in _game_catalogue_files(planner)[1]:
            try:
                with open(path, encoding="latin1") as f:
                    s = f.read()
            except OSError:
                _models["_lot_partial"] = True   # (1.05: lot_tables won't save a half-read copy)
                continue
            if os.path.basename(path).lower().startswith("wall"):
                for m in re.finditer(r'^\s*wallPattern\s+"([^"]{1,80})"\s*\n\s*material\s+"([^"]{1,80})"', s, re.M):
                    walls.setdefault(m.group(1).lower(), m.group(2).lower())
            else:
                for m in re.finditer(r'^\s*roofPattern\s+(\d+)\s*\n\s*rooftop\s+"([^"]{1,80})"', s, re.M):
                    roofs.setdefault(int(m.group(1)), m.group(2).lower())
        _models["_scripts"] = {"walls": walls, "roofs": roofs}
    return _models["_scripts"]


def _lot_catalogue(planner):
    """Read the game's catalogue once for what lots name by GUID: roofs' top textures and fences' models."""
    _models = _cache(planner)
    if "_roofs" not in _models or "_fences" not in _models:
        from dbpf import Package
        roofs, fences = {}, {}
        for path in _game_catalogue_files(planner)[0]:
            try:
                pk = Package(path)
                for e in pk.of_type(0xACA8EA06):
                    kv = _prop_set(pk.data(e))
                    g, top = kv.get("guid", ""), kv.get("texturetop", "")
                    if g.isdigit() and kv.get("type", "").lower() == "roof" and re.fullmatch(r"[A-Za-z0-9_\-]{1,80}", top):
                        roofs[int(g)] = top.lower()
                for e in pk.of_type(LOT_FENCES):
                    kv = _prop_set(pk.data(e))   # (the base game's own fences are binary sets)
                    if kv.get("guid", "").isdigit() and re.fullmatch(r"[A-Za-z0-9_]+", kv.get("rail", "")):
                        fences[int(kv["guid"])] = tuple(kv.get(k, "").lower() for k in ("post", "rail", "diagrail"))
            except (OSError, ValueError, struct.error):
                _models["_lot_partial"] = True   # (1.05: lot_tables won't save a half-read copy)
                continue
        _models["_roofs"], _models["_fences"] = roofs, fences
    return _models


def walk_over_fences(planner):
    """The catalogue GUIDs of the game's fences Sims step over (maywalkover 1: flowerbed edges, short brick walls, the
    Great Divide room dividers; 24 of the Legacy Collection's 188, 17 Dec 2026), read once. Research r63: the game
    gives a fence's walls "blocks" = maywalkover != 1 from this entry alone (the lot file keeps no copy), for its own
    fences and Downloads' alike; lot_health adds Downloads' (_cc_cat's "walkover"), theirs first."""
    _models = _cache(planner)
    if "_walkover" not in _models:
        from dbpf import Package
        got = set()
        for path in _game_catalogue_files(planner)[0]:
            try:
                pk = Package(path)
                for e in pk.of_type(LOT_FENCES):
                    kv = _prop_set(pk.data(e))
                    if kv.get("guid", "").isdigit() and kv.get("maywalkover", "") == "1":
                        got.add(int(kv["guid"]))
            except (OSError, ValueError, struct.error):
                continue
        _models["_walkover"] = got
    return _models["_walkover"]


def _walk_over_with_downloads(planner, view):
    """The fences Sims step over, the game's (walk_over_fences, where the planner has the game) and Downloads' (a
    lot_planner view's): a GUID in both goes by Downloads' entry, as the game loads Downloads last (r63)."""
    got = set(walk_over_fences(planner)) if getattr(planner, "install", None) is not None else set()
    cc = _cc_cat(view).get("walkover", {})
    return (got - set(cc)) | {g for g, w in cc.items() if w}


def fence_models(planner):
    """{catalogue GUID: (post, rail, diagonal rail)} model names for the game's fences and railings (read once). A
    lot's wall layer gives a fence's GUID where a wall gives its kind. (1.05) Downloads' own too."""
    return {**_lot_catalogue(planner)["_fences"], **_cc_cat(planner)["fences"]}


def lot_fence_parts(planner, pkg, lv, place, turn):
    """(parts, more, drawn): a lot's fences and railings as the game's own models (a rail along each tile edge, the
    diagonal rail across a tile, sloped where its ends differ in height as on stairs, and a post at each corner),
    solid parts and see-through ones (more) as lot_objects gives them, and where they stand as lot_wall_parts'
    drawn, for leaving the stand-in's pictures out there."""
    import face3d
    lay = _wall_layer(pkg)
    if not lay or not lv:
        return [], [], []
    fences = fence_models(planner)
    W, H, LD, hv = lv

    def height(L, x, y):
        i, j = int(round(x)), int(round(y))
        return hv[(L * W + i) * H + j] if 0 <= L < LD and 0 <= i < W and 0 <= j < H else None

    merged, drawn, posts = {}, [], {}

    def lay_piece(pieces, x1, y1, z1, x2, y2, z2, reach):
        dx, dy = x2 - x1, y2 - y1
        ln = math.hypot(dx, dy) or 1.0
        c, s = dx / ln, dy / ln
        top = 0.0
        for tid, blended, alpha, V, uv, T, N in pieces:
            m = merged.setdefault((tid, blended, alpha), ([], [], [], []))
            base = len(m[0])
            for vx, vy, vz in V:
                f = min(1.0, max(0.0, vx / reach)) if reach else 0.0
                m[0].append(place(x1 + vx * c * ln / (reach or ln) - vy * s, y1 + vx * s * ln / (reach or ln) + vy * c, z1 + (z2 - z1) * f + vz))
                top = max(top, vz)
            m[1].extend(uv)
            m[2].extend((a + base, b + base, cc + base) for a, b, cc in T)
            m[3].extend(turn(nx * c - ny * s, nx * s + ny * c, nz) for nx, ny, nz in N)
        return top

    for wid, (x1, y1), (x2, y2), g in _wall_graph(pkg, lay):
        models = fences.get(lay[wid][0] & 0xFFFFFFFF)
        if not models:
            continue
        z1, z2 = height(g + 1, x1, y1), height(g + 1, x2, y2)
        ln = math.hypot(x2 - x1, y2 - y1)
        if z1 is None or z2 is None or not 0.5 <= ln <= 2.0:
            continue
        diag = abs(x2 - x1) > 0.01 and abs(y2 - y1) > 0.01
        rail = models[2] if diag and models[2] else models[1]
        pieces = _object_pieces(planner, rail, {})
        if not pieces:
            continue
        reach = math.sqrt(2.0) if diag else 1.0   # (the length the game's rail models are made to)
        top = lay_piece(pieces, x1, y1, z1, x2, y2, z2, reach)
        for x, y, z in ((x1, y1, z1), (x2, y2, z2)):
            posts.setdefault((round(x, 2), round(y, 2), round(z, 2)), models[0])
        drawn.append((x1, y1, x2, y2, min(z1, z2), max(z1, z2) + max(top, 0.3) + 0.05))
    for (x, y, z), post in posts.items():
        pieces = _object_pieces(planner, post, {}) if post else []
        if pieces:
            lay_piece(pieces, x, y, z, x + 1.0, y, z, 0.0)
    parts, more = [], []
    for (tid, blended, alpha), (V, uv, T, N) in merged.items():
        piece = face3d.mesh_json(V, uv, T, N)
        if blended:
            more.append({"mesh": dict(piece, solid=0, **({"tested": [[0, len(T) * 3, alpha]]} if alpha else {})), "tex": tid})
        else:
            parts.append({"mesh": dict(piece, **face3d.cut_at(alpha, tid in getattr(planner, "_both", ())), **face3d._run_on(tid in getattr(planner, "_clamped", ()), uv)), "tex": tid})
    return parts, more, drawn


def roof_patterns(planner):
    """{catalogue GUID: roof top texture name} for the game's roofs (read once), and (1.05) Downloads' own."""
    return {**_lot_catalogue(planner)["_roofs"], **_cc_cat(planner)["roofs"]}


# (Studio 1.05, part C) Custom content on lots. A lot names its things by model and its floors, wallpapers, fences
# and roofs by catalogue GUID; any of them may be in the game's Downloads folder rather than the game. lot_planner
# gives lot_stage and lot_thing the furniture index with Downloads' object parts over the game's (as the game loads
# Downloads after its own packages) and Downloads' catalogue entries for floors, walls, fences and roofs. Only
# packages holding an object (OBJD), a recolour (MMAT) or one of those catalogue entries are read, so a folder of
# clothes and hair costs only its index. Where Downloads has none of them, lots are drawn as before, unchanged.
LOT_CC_CATALOGUE = (0xCCA8E925, 0xACA8EA06, LOT_FENCES)


class _LotView(_CCObjects):
    """_CCObjects for a lot: the game's index and Downloads' together, Downloads' first; a texture of Downloads'
    gets a picture id of its own (a game texture keeps its usual one); the Studio's lists are the planner's."""

    def __init__(self, planner, idx, cat):
        super().__init__(planner, idx)
        self.cc_cat = cat
        self.__dict__["_studio_lists"] = _cache(planner)
        self._merged = None

    def _objects(self):
        game = self._planner._objects()
        if self._merged is None or self._merged[0] is not game:
            self._merged = (game, {k: {**game.get(k, {}), **self._idx.get(k, {})} for k in set(game) | set(self._idx)})
        return self._merged[1]

    def _tid(self, kind, name, *a):
        import face3d
        cc = face3d.bare(name) + "_txtr" in self._idx.get("txtr", {})
        return self._planner._tid(("c" if cc else "") + kind, name, *a)

    def object_nodes(self, base):
        import face3d
        return face3d.Planner.object_nodes(self, base)


def _hood_downloads(hood_dir):
    """The Downloads folder of the game a neighbourhood folder is in (beside its Neighborhoods folder)."""
    return discovery.downloads_of(discovery.user_dir_of(os.path.abspath(hood_dir)))


def _cc_cat(planner):
    """Downloads' floors and walls ({GUID in hex: material}), roofs and fences (as the game's tables), and whether
    Sims may step over each fence ({GUID: True or False}), for a lot_planner view; empty ones for the planner itself."""
    return getattr(planner, "cc_cat", None) or {"floormats": {}, "roofs": {}, "fences": {}, "walkover": {}}


def lot_planner(planner, downloads=None):
    """(1.05) The planner to draw a lot with: a _LotView when Downloads has objects, recolours or lot coverings,
    else the planner itself. Worked out once per reading of the install."""
    import face3d
    install = getattr(planner, "install", None)
    if downloads and install is not None:
        try:
            # (Part 9) under the planner's own lock, as every other reading of the index is: a new index swapped in
            # part-way through a face would give it package numbers from the old one
            with planner.__dict__.setdefault("_work", threading.Lock()):
                install.ready(downloads)
        except Exception as e:  # noqa: BLE001 - the game's own things are still drawn
            log.info("Studio: Downloads couldn't be read for a lot: %s", e)
    idx = getattr(install, "idx", None)
    if not idx:
        return planner
    cache = _cache(planner)
    got = cache.get("_cc_lot")
    if got and got[0] is idx:
        return got[1] or planner
    with _CC_OBJ_LOCK:
        got = cache.get("_cc_lot")
        if got and got[0] is idx:
            return got[1] or planner
        kinds = {face3d.T_CRES: "cres", face3d.T_SHPE: "shpe", face3d.T_GMND: "gmnd", face3d.T_GMDC: "gmdc", face3d.T_TXMT: "txmt",
                 face3d.T_TXTR: "txtr", face3d.T_LIFO: "txtr"}
        parts, cat, found = {v: {} for v in kinds.values()}, {"floormats": {}, "roofs": {}, "fences": {}, "walkover": {}}, 0
        wanted = {face3d.T_OBJD, face3d.T_MMAT, *LOT_CC_CATALOGUE}
        for p in idx["pkgs"][idx.get("cc_from", len(idx["pkgs"])):]:
            try:
                entries = list(face3d._package_index(p))
                if not any(e[0] in wanted for e in entries):
                    continue
                found += 1
                with safefile.open_shared(p) as fh:
                    total = os.fstat(fh.fileno()).st_size
                    for t, g, i, i2, off, size, comp in entries:
                        if size > 32 << 20:
                            continue
                        kind = kinds.get(t)
                        if kind:
                            name = face3d._sgname(face3d._read_from(fh, off, size, comp, limit=2400 if kind == "cres" else 300, total=total))
                            if name:
                                parts[kind].setdefault(face3d.bare(name), (p, off, size, comp))
                        elif t in LOT_CC_CATALOGUE and size <= 1 << 20:
                            kv = _prop_set(face3d._read_from(fh, off, size, comp, total=total))
                            gid = kv.get("guid", "")
                            if not gid.isdigit():
                                continue
                            if t == LOT_FENCES:
                                cat["walkover"].setdefault(int(gid), kv.get("maywalkover", "") == "1")   # (r63: missing is 0)
                                if re.fullmatch(r"[A-Za-z0-9_]+", face3d.bare(kv.get("rail", ""))):
                                    cat["fences"].setdefault(int(gid), tuple(face3d.bare(kv.get(k, "")) for k in ("post", "rail", "diagrail")))
                            elif kv.get("type", "").lower() == "roof":
                                top = face3d.bare(kv.get("texturetop", ""))
                                if re.fullmatch(r"[a-z0-9_\-]{1,80}", top):
                                    cat["roofs"].setdefault(int(gid), top)
                            else:
                                mat = face3d.bare(kv.get("material", ""))
                                if re.fullmatch(r"[a-z0-9_]{1,80}", mat):
                                    cat["floormats"].setdefault("%x" % int(gid), mat)
            except (OSError, ValueError, struct.error):
                continue
        view = _LotView(planner, parts, cat) if found and (any(parts.values()) or any(cat.values())) else None
        cache["_cc_lot"] = (idx, view)
        return view or planner


def lot_roofs(pkg):
    """[(x0, x1, y0, y1, pattern GUID)] of a lot's roofs, or []."""
    for e in pkg.of_type(LOT_ROOFS):
        d = pkg.data(e)
        k = d.find(struct.pack("<I", LOT_ROOFS))
        if k < 0:
            return []
        try:
            ver, n = struct.unpack_from("<2I", d, k + 4)
            size = {1: 36, 2: 40}.get(ver, 44)   # (2 adds the pitch, 3 one more number; the pattern stays at byte 32)
            if not 0 <= n <= 4096:
                return []
            out = []
            for j in range(n):
                _, xa, ya, _, xb, yb, _, _, guid = struct.unpack_from("<iffiffiiI", d, k + 12 + size * j)
                out.append((min(xa, xb), max(xa, xb), min(ya, yb), max(ya, yb), guid))
            return out
        except struct.error:
            return []
    return []


def _level_at(lv, level, x, y):
    """A floor's height at (x, y) on the lot (between grid corners, in proportion), or None past its levels."""
    w, h, dep, vals = lv
    if not 0 <= level < dep:
        return None
    x, y = min(max(x, 0.0), w - 1.0), min(max(y, 0.0), h - 1.0)
    x0, y0 = min(int(x), w - 2), min(int(y), h - 2)
    fx, fy = x - x0, y - y0
    at = lambda i, j: vals[level * w * h + i * h + j]
    return (at(x0, y0) * (1 - fx) * (1 - fy) + at(x0 + 1, y0) * fx * (1 - fy)
            + at(x0, y0 + 1) * (1 - fx) * fy + at(x0 + 1, y0 + 1) * fx * fy)


def lot_stage(planner, hood_dir, lot_id, where="front", objects=False, at=None, level=None, gone=(), near=False, lit=False, downloads=None):
    """A lot as the page draws a room: {"body": {"parts": [...]}, "room": True, "lot": {...}}, or None if its file
    has no model. where: the spot at the scene's middle ("front": before the buildings on the lot's front side,
    "inside": the middle of the buildings, "middle": the middle of the lot); (13d) at: (x, y) on the lot instead,
    level: the floor the scene stands on (1 the ground; None: a house's floor where the spot is on its foundation,
    else the ground), gone: the things on the lot left out (their record numbers: taken into the scene or removed),
    near: a floor asked for with no tile at the spot goes to its nearest tile (else to the ground); lit (1.05): the
    lot's lights on, for an evening or night scene. downloads (Phase 6, Lot history): the Downloads folder to draw with,
    where hood_dir is a copy out of a backup."""
    import face3d
    import hoodmap
    from dbpf import Package
    path = _lot_files(hood_dir).get(lot_id)
    if not path:
        return None
    planner = lot_planner(planner, downloads or _hood_downloads(hood_dir))   # (1.05: with Downloads' things and coverings)
    try:
        lot_tables(planner)   # (1.05: from the data folder where they were read before)
    except Exception as e:  # noqa: BLE001 - each table is read on its own when it's wanted, as before
        log.info("Studio: the lot tables couldn't be had: %s", e)
    p = Package(path)
    gmdc = list(p.of_type(hoodmap.T_GMDC))
    if not gmdc:
        return None
    parts = hoodmap._gmdc_parts(p.data(gmdc[0]))
    terrain = parts.get("terrain") or []
    if not terrain:
        return None
    # (0.74: a damaged file's corners can be anything; the game's lots and the street round them stay well inside this)
    for tris in parts.values():
        for t in tris:
            for (X, Y, Z), _ in t:
                if not (-LOT_REACH <= X <= LOT_REACH and -LOT_REACH <= Y <= LOT_REACH and -LOT_REACH <= Z <= LOT_REACH):
                    return None
    tex = {}
    for e in p.of_type(hoodmap.T_TXTR):
        d = p.data(e)
        k = d.find(b"cSGResource")
        nm = d[k + 20:k + 20 + d[k + 19]].decode("latin1").lower() if k >= 0 else ""
        tex[nm.split("!")[-1].replace("_txtr", "")] = d
    xs = [v[0][0] for t in terrain for v in t]
    ys = [v[0][1] for t in terrain for v in t]
    walls = [v[0] for n, tris in parts.items() if n.startswith("walls") for t in tris for v in t]
    if where == "inside" and walls:
        sx, sy = (min(w[0] for w in walls) + max(w[0] for w in walls)) / 2, (min(w[1] for w in walls) + max(w[1] for w in walls)) / 2
    elif where == "front" and walls:   # (the lot's front is its y = 0 side, where the game puts the street: to check in game)
        sx, sy = (min(w[0] for w in walls) + max(w[0] for w in walls)) / 2, max(min(ys) + 1.0, min(w[1] for w in walls) - 3.0)
    else:
        sx, sy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    if at is not None:   # (13d: a spot the player picked, kept on the lot)
        sx, sy = min(max(at[0], min(xs)), max(xs)), min(max(at[1], min(ys)), max(ys))
    sz = _height_at(terrain, sx, sy)
    lv = lot_levels(p)
    tiles = lot_tiles(p)
    raised = lambda a, b: False   # noqa: E731
    if lv and lv[2] > 2:   # (1210: a foundation with no floor laid on it yet is a floor to stand on all the same: where its corners are up)
        W, H, _, hv = lv
        raised = lambda a, b: a + 1 < W and b + 1 < H and all(0 < hv[2 * W * H + k] - hv[W * H + k] < LOT_FOUNDATION for k in (a * H + b, a * H + b + 1, (a + 1) * H + b, (a + 1) * H + b + 1))   # noqa: E731
    laid = lambda L: L < tiles[2] and any(tiles[3][L * tiles[0] * tiles[1] * 4:(L + 1) * tiles[0] * tiles[1] * 4])   # noqa: E731
    if level and level > 1 and tiles and lv:   # (a floor with no tile at the spot, as off the house: the ground instead)
        tw, th, tdep, tv = tiles
        i, j = int(sx), int(sy)
        on = lambda a, b: level < tdep and 0 <= a < tw and 0 <= b < th and any(tv[((level * tw + a) * th + b) * 4:((level * tw + a) * th + b) * 4 + 4])
        if level == 2 and not laid(2):
            on = lambda a, b: 0 <= a < tw and 0 <= b < th and raised(a, b)   # noqa: E731
        if not on(i, j):
            best = min((((a - i) ** 2 + (b - j) ** 2, a, b) for a in range(tw) for b in range(th) if on(a, b)), default=None) if near and level < tdep else None
            if best and min(xs) <= best[1] + 0.5 <= max(xs) and min(ys) <= best[2] + 0.5 <= max(ys):
                sx, sy = best[1] + 0.5, best[2] + 0.5
                sz = _height_at(terrain, sx, sy)
            else:
                level = None
    top = max((z for z in (v[0][2] for n, tris in parts.items() if n.startswith("walls") for t in tris for v in t)), default=sz)
    floors = [[1, 0.0]]
    if lv:
        ground = _level_at(lv, 1, sx, sy)
        for L in range(2, lv[2]):
            z = _level_at(lv, L, sx, sy)
            if z is None or z > top - 0.5:   # (a floor with nothing built on it: not offered)
                break
            floors.append([L, z - ground])
        if level is None and len(floors) > 1 and 0 < floors[1][1] < LOT_FOUNDATION:   # (on a foundation: its floor)
            level = 2
        # (1089: a floor's own height, not so much above the ground drawn: that has few corners, and under 1 Tesla Court it's 1.6 m lower than the
        # ground really is, so Sims stood there with their heads through the floor)
        floors = [floors[0]] + [[L, _level_at(lv, L, sx, sy) - sz] for L, _ in floors[1:]]
        if level and level > 1 and any(L == level for L, _ in floors):
            up = dict(floors)[level]
            sz, floors = sz + up, [[L, z - up] for L, z in floors]
    level = level if any(L == level for L, _ in floors) else 1
    floors = [[L, round(z, 3)] for L, z in floors]
    # (the ground's texture mapping, for the roofs, which have none: u = a x + c, v = b y + d, as the map's pictures)
    ground = [v for t in terrain for v in t if v[1]]
    su, sv = (1 / 64, 0.0), (-1 / 64, 1.0)
    if len(ground) >= 3:
        gx, gy = [v[0][0] for v in ground], [v[0][1] for v in ground]
        gu, gv = [v[1][0] for v in ground], [v[1][1] for v in ground]
        if max(gx) > min(gx) and max(gy) > min(gy):
            ia, ib, ja, jb = gx.index(max(gx)), gx.index(min(gx)), gy.index(max(gy)), gy.index(min(gy))
            a = (gu[ia] - gu[ib]) / (gx[ia] - gx[ib])
            b = (gv[ja] - gv[jb]) / (gy[ja] - gy[jb])
            su, sv = (a, gu[ib] - a * gx[ib]), (b, gv[jb] - b * gy[jb])
    prefix = os.path.basename(os.path.normpath(hood_dir)).lower()

    def on_grass(r):   # (the lot's own ground paint is see-through where the neighbourhood's grass shows: laid on a lawn green)
        w, h, px = r
        out = bytearray(px)
        for k in range(0, len(out), 4):
            al = out[k + 3] / 255.0
            for c, g in ((0, LOT_GRASS[0]), (1, LOT_GRASS[1]), (2, LOT_GRASS[2])):
                out[k + c] = int(out[k + c] * al + g * (1 - al))
            out[k + 3] = 255
        return w, h, bytes(out)

    def texture(name):
        d = tex.get(name)
        if d is None:
            return None
        # (named with the lot file's time and size: a lot saved again gets new names, never an old cached picture)
        st = os.stat(path)
        tid = "l2-%s-%d-%x-%x-%s" % (re.sub(r"[^a-z0-9_]", "", prefix)[:12], lot_id, st.st_mtime_ns, st.st_size, re.sub(r"[^a-z0-9_]", "", name)[:40])
        def make():
            r = hoodmap._texture(d)
            if r and name == "terrain":
                r = on_grass(r)
            return (r[0], r[1], 0, r[2]) if r else None
        got = planner._png(tid, make)
        return tid if got else None

    # (0.87) the ground, walls and roofs at the game's full size where the lot's records and the game's files allow
    st = os.stat(path)
    sig = "l3-%s-%d-%x-%x" % (re.sub(r"[^a-z0-9_]", "", prefix)[:12], lot_id, st.st_mtime_ns, st.st_size)
    place = lambda X, Y, Z: (sx - X, sy - Y, Z - sz)
    turn = lambda nx, ny, nz: (-nx, -ny, nz)
    try:
        ground = lot_ground(planner, p, sig)
    except Exception as e:  # noqa: BLE001 - the stand-in's ground picture instead
        log.info("Studio: a lot's ground couldn't be read: %s", e)
        ground = None
    try:
        roof_tris = [tuple(v[0] for v in tri) for n, tris in parts.items() if n.startswith("roo") for tri in tris]
        wall_parts, drawn = lot_wall_parts(planner, p, lv, place, turn, lot_openings(planner, p, gone), roof_tris)
    except Exception as e:  # noqa: BLE001 - the stand-in's walls instead
        log.info("Studio: a lot's walls couldn't be read: %s", e)
        wall_parts, drawn = [], []
    try:
        fence_parts, fence_more, fence_drawn = lot_fence_parts(planner, p, lv, place, turn)
        for part in fence_parts + fence_more:
            part["mesh"]["fence"] = 1   # (1278: so the page can say it's a fence in the way)
    except Exception as e:  # noqa: BLE001 - the stand-in's fences instead
        log.info("Studio: a lot's fences couldn't be read: %s", e)
        fence_parts, fence_more, fence_drawn = [], [], []
    drawn = drawn + fence_drawn
    try:
        roofs, roof_tex = lot_roofs(p), roof_patterns(planner)
    except Exception as e:  # noqa: BLE001 - the stand-in's roof picture instead
        log.info("Studio: a lot's roofs couldn't be read: %s", e)
        roofs, roof_tex = [], {}

    def roof_of(tri):   # (the roof a triangle belongs to: the smallest whose corners, a tile out for the eaves, hold its middle)
        if not roofs:
            return None, None
        cx, cy = sum(v[0][0] for v in tri) / 3, sum(v[0][1] for v in tri) / 3
        hold = [r for r in roofs if r[0] - 1 <= cx <= r[1] + 1 and r[2] - 1 <= cy <= r[3] + 1]
        guid = min(hold, key=lambda r: (r[1] - r[0]) * (r[3] - r[2]))[4] if hold else max({r[4] for r in roofs}, key=[r[4] for r in roofs].count)
        name = roof_tex.get(guid) or _catalog_scripts(planner)["roofs"].get(guid)
        return name, _roof_tex(planner, name)

    out, groups, roof_faces = [], {}, []
    for name, tris in parts.items():
        kind = "terrain" if name == "terrain" else "walls" if name.startswith("walls") else "roofs" if name.startswith("roo") else ""
        if not kind:
            continue   # (the "slices": flat pictures of objects, left out for now)
        full = kind == "terrain" and ground
        tid = ground[0] if full else texture(name if kind == "walls" else kind)
        if not tid:
            continue
        for tri in tris:
            (p0, _), (p1, _), (p2, _) = tri
            ux, uy, uz = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
            vx, vy, vz = p2[0] - p0[0], p2[1] - p0[1], p2[2] - p0[2]
            nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
            ln = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
            if kind != "walls" and nz < 0:
                nx, ny, nz = -nx, -ny, -nz
            if kind == "walls" and drawn and abs(nz) < 0.3 * ln and _on_drawn_wall(drawn, tri):
                continue   # (drawn at full size)
            atlas, rt = roof_of(tri) if kind == "roofs" else (None, None)
            if rt:
                roof_faces.append((name, atlas, [v[0] for v in tri], (nx / ln, ny / ln, nz / ln)))
            key = (kind, rt or tid)
            V, uv, T, N = groups.setdefault(key, ([], [], [], []))
            k = len(V)
            hx, hy = (nx / ln, ny / ln) if rt else (0.0, 0.0)
            down = math.hypot(hx, hy)
            for (X, Y, Z), t in tri:   # (half turned about the spot: the lot's front faces Scene's camera, the buildings behind the Sims)
                V.append((sx - X, sy - Y, Z - sz))
                if full:
                    uv.append((X, Y))   # (the lot's own metres: the page lays each texture at its own scale)
                elif rt and down > 0.05:   # (one cell to a floor tile seen from above, its rows of tiles along the eave, as the game lays them)
                    ex, ey = -hy / down, hx / down
                    uv.append((X * ex + Y * ey, (X * hx + Y * hy) / down))
                elif rt:
                    uv.append((X, Y))
                else:
                    uv.append(t if t and kind != "roofs" else (su[0] * X + su[1], sv[0] * Y + sv[1]))
                N.append((-nx / ln, -ny / ln, nz / ln))
            T.append((k, k + 1, k + 2))
    try:   # (ridge and hip caps, and the gutters where roofs meet, from the atlas as the game lays them)
        lines = _roof_lines([(f[0], f[2], f[3]) for f in roof_faces]) if len(roof_faces) < 800 else []
    except Exception as e:  # noqa: BLE001 - the roofs are still drawn, without them
        log.info("Studio: a lot's roof caps couldn't be worked out: %s", e)
        lines = []
    for what, f, (a, b), w in lines:
        tid = _roof_tex(planner, roof_faces[f][1], what)
        if not tid:
            continue
        n = roof_faces[f][3]
        flat = math.hypot(w[0], w[1])
        reach = (ROOF_CAP_W if what == "cap" else ROOF_VALLEY_W) / max(flat, 0.3)   # (so many tiles seen from above)
        lift = 0.02 if what == "cap" else 0.015
        ln = math.dist(a, b)
        run = 1.0 if what == "cap" else ROOF_VALLEY_RUN * math.sqrt(2)
        V, uv, T, N = groups.setdefault(("roofs", tid), ([], [], [], []))
        k = len(V)
        for (X, Y, Z), u, v in ((a, 0.0, 0.0), (b, ln / run, 0.0), (tuple(b[i] + reach * w[i] for i in range(3)), ln / run, 1.0),
                                (tuple(a[i] + reach * w[i] for i in range(3)), 0.0, 1.0)):
            X, Y, Z = X + lift * n[0], Y + lift * n[1], Z + lift * n[2]
            V.append((sx - X, sy - Y, Z - sz))
            uv.append((u, min(max(v, 0.002), 0.998)))
            N.append((-n[0], -n[1], n[2]))
        T += [(k, k + 1, k + 2), (k, k + 2, k + 3)]
    for (kind, tid), (V, uv, T, N) in groups.items():
        if not T:
            continue
        # (13d) which kind each part is, for the page's walls up, cut away or down, and its floors shown
        extra = {"terrain": {"ground": 1}, "walls": {"wall": 1, "cut": 0.5}, "roofs": {"roof": 1}}[kind]   # (the stand-in's fences: see-through where the game's are)
        if kind == "terrain" and ground:
            extra = dict(extra, repeat=1, terr=ground[1])
        elif kind == "roofs" and tid != texture("roofs"):
            extra = dict(extra, repeat=1)
        out.append({"mesh": dict(face3d.mesh_json(V, uv, T, N), **extra), "tex": tid})
    out += wall_parts + fence_parts
    if not out:
        return None
    try:
        out += lot_floor_parts(planner, p, lv, (min(xs), max(xs), min(ys), max(ys)), lambda X, Y, Z: (sx - X, sy - Y, Z - sz))
    except Exception as e:  # noqa: BLE001 - the lot is still drawn without its floors
        log.info("Studio: a lot's floors couldn't be laid: %s", e)
    more, things, listed, moves, flicker, lamps = list(fence_more), None, None, None, None, None
    if objects:   # (0.83: the things on the lot, each the game's own model where it stands)
        try:
            got = lot_objects(planner, p, lambda X, Y, Z: (sx - X, sy - Y, Z - sz), lambda nx, ny, nz: (-nx, -ny, nz), gone, lit)
        except Exception as e:  # noqa: BLE001 - the lot shell is still drawn without them
            log.info("Studio: a lot's objects couldn't be drawn: %s", e)
            got = None
        if got:
            out += got["parts"]
            more += got["more"]
            things = got["counts"]
            listed = got["things"]
            moves = got.get("moves")
            flicker = got.get("flicker")
            lamps = got.get("lamps")
    info = {"w": round(max(xs) - min(xs)), "d": round(max(ys) - min(ys)), "spot": [round(sx, 3), round(sy, 3)], "level": level, "floors": floors}
    if lv and lv[2] > 2:   # (a house on a foundation anywhere on the lot: its floors are named from the foundation's)
        W, H, _, hv = lv
        if any(0 < hv[2 * W * H + k] - hv[W * H + k] < LOT_FOUNDATION for k in range(W * H)):
            info["found"] = 1
    if tiles:   # (1179: walls can go up past the last floor laid: nowhere to stand on those, so Scene doesn't offer them)
        bare = [L for L, _ in floors if L > 1 and not laid(L) and not (L == 2 and any(raised(a, b) for a in range(tiles[0]) for b in range(tiles[1])))]
        if bare:
            info["bare"] = bare
    if things:
        info["things"] = things
    if gone:
        try:
            info["off"] = lot_gone_heights(planner, p, lambda X, Y, Z: (sx - X, sy - Y, Z - sz), gone)
        except Exception as e:  # noqa: BLE001 - those pieces stay at the height the scene has
            log.info("Studio: the heights of things taken off a lot couldn't be read: %s", e)
    holes = lot_holes(listed)
    return {"body": {"parts": out}, "hair": {"more": more} if more else None, "room": True, "noshadow": True, "noframe": True, "label": "Lot", "slots": [], "use": "",
            **({"holes": holes} if holes else {}),
            "lot": info, **({"things": listed} if listed else {}), **({"moves": moves} if moves else {}), **({"flicker": True} if flicker else {}), **({"lamps": lamps} if lamps else {})}


