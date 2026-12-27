# Sims 2 Tracker Studio's server: what the game's own object catalogue says of a thing (its name, price and Buy mode group).
# One of the files studio/studio_server.py runs into its own namespace, in the order of SERVER_PARTS.

_OBJD_TILES = {}
# (an object definition's words, r56: master 0x0A, tile 0x0B, price 0x12, room sort 0x27, function sort 0x28, its catalogue text's number
# 0x29, build mode type 0x45)
OBJD_MASTER, OBJD_TILE, OBJD_PRICE, OBJD_FUNCTION, OBJD_TEXT, OBJD_BUILD = 0x0A, 0x0B, 0x12, 0x28, 0x29, 0x45
BUY_GROUPS = ((1, "Comfort"), (2, "Surfaces"), (4, "Appliances"), (8, "Electronics"), (16, "Plumbing"), (32, "Decorative"),
              (64, "Miscellaneous"), (128, "Lighting"), (256, "Hobbies"), (1024, "Aspiration rewards"), (2048, "Career rewards"))
BUILD_PLANTS = 4


def _objd_read(install):
    """{"tiles": {GUID: lotthings.multi_tile}, "rows": {GUID: (price, build type, function sort, (package, group, text number))}} of every
    pack's object definitions (TSData\\Res\\Objects\\objects.package, and a stuff pack's TSData\\Res\\StuffPack\\Objects\\
    SPObjects.package); a tile of a bigger thing has its main definition's. Kept for the files as they are; an unreadable package is
    left out."""
    import dbpf
    from studio import lotthings, measured
    files = []
    for pack in sorted(os.listdir(install)) if os.path.isdir(install) else ():
        for f in (os.path.join(install, pack, "TSData", "Res", "Objects", "objects.package"),
                  os.path.join(install, pack, "TSData", "Res", "StuffPack", "Objects", "SPObjects.package")):
            if re.fullmatch(r"[A-Za-z0-9]{1,12}", pack) and os.path.isfile(f):
                files.append(f)
    key = tuple((f, os.path.getsize(f), os.path.getmtime(f)) for f in files)
    with _lock:
        if _OBJD_TILES.get("key") == key:
            return _OBJD_TILES["got"]
    got = {"tiles": {}, "rows": {}}
    for f in files:
        try:
            p, mains, own = dbpf.Package(f), {}, []
            for e in p.of_type(measured.T_OBJD):
                d = p.data(e)
                if len(d) < 88:
                    continue
                got["tiles"].setdefault(measured.guid_of(d), lotthings.multi_tile(d))
                if len(d) >= 64 + 2 * (OBJD_BUILD + 1):
                    w = struct.unpack_from("<%dH" % (OBJD_BUILD + 1), d, 64)
                    own.append((measured.guid_of(d), e[1], w))
                    if w[OBJD_MASTER] and w[OBJD_TILE] == 0xFFFF:
                        mains[(e[1], w[OBJD_MASTER])] = w
            for guid, group, w in own:
                w = mains.get((group, w[OBJD_MASTER]), w) if w[OBJD_MASTER] else w
                got["rows"].setdefault(guid, (w[OBJD_PRICE], w[OBJD_BUILD], w[OBJD_FUNCTION], (f, group, w[OBJD_TEXT])))
        except (OSError, ValueError, struct.error, dbpf.Damaged):
            continue
    with _lock:
        _OBJD_TILES.clear()
        _OBJD_TILES.update(key=key, got=got)
    return got


def _objd_tiles(install):
    """{GUID: lotthings.multi_tile}, so lotthings.offers can tell a lot's live state record from a dead object's leftover (r101)."""
    return _objd_read(install)["tiles"]


def _object_catalogue(install, guids):
    """{GUID: {"name" (as Buy or Build mode lists it, or None), "cost", "fixture" (it stays with the house: a build-mode thing), "group"
    (its Buy mode group, "Garden", or "")}} of these objects, those the game's files define."""
    import dbpf
    import sims2data
    rows, out, wanted = _objd_read(install)["rows"], {}, {}
    for g in guids:
        if g in rows:
            cost, build, function, (f, group, text) = rows[g]
            wanted.setdefault(f, {}).setdefault((group, text), []).append(g)
            where = "Garden" if build == BUILD_PLANTS else next((n for bit, n in BUY_GROUPS if function & bit), "")
            out[g] = {"name": None, "cost": cost, "fixture": build != 0, "group": where}
    for f, texts in wanted.items():
        try:
            p = dbpf.Package(f)
            for e in p.of_type(sims2data.T_CTSS):
                for g in texts.get((e[1], e[2]), ()):
                    words = sims2data.english(sims2data.read_strings(p.data(e)))
                    out[g]["name"] = " ".join(words[0].split())[:80] or None if words else None
        except (OSError, ValueError, IndexError, struct.error, dbpf.Damaged) as e:
            log.info("Studio: the names in %s couldn't be read: %s", os.path.basename(f), e)
    return out


# ---------------------------------------------------------------- the pieces that can be chosen (E13)
# Make for the game and Scene list the game's furniture as the Lot maker does: by the name, price and group Buy mode gives it, not
# by its file's name. A piece's colours (furniture.GameSource) say which objects they're for, and those have a catalogue entry.
BUILD_KINDS = ((8, "Windows", "window"), (8, "Doors and arches", ""), (1, "Columns", ""))
NOT_FOR_SALE = re.compile(r"\btest object\b|\byacas\b|^template\b|\btutorial\b", re.I)   # (names of the makers' own objects, which no player sees)
MODEL_LIST = 0x85


def _first_models(install, guids):
    """{GUID: the model its object shows first} of these objects, from each object's list of models."""
    import dbpf
    import sims2data
    from studio import measured
    rows, wanted, out = _objd_read(install)["rows"], {}, {}
    for g in guids:
        if g in rows:
            f, group, _ = rows[g][3]
            wanted.setdefault(f, {}).setdefault(group, []).append(g)
    for f, groups in wanted.items():
        try:
            p = dbpf.Package(f)
            for e in p.of_type(measured.T_STR):
                if e[2] == MODEL_LIST and e[1] in groups:
                    names = [n for n in sims2data.english(sims2data.read_strings(p.data(e))) if n]
                    for g in groups[e[1]]:
                        out[g] = names[0].lower() if names else ""
        except (OSError, ValueError, IndexError, struct.error, dbpf.Damaged):
            continue
    return out


def furniture_words(install, models):
    """{model: {"name", "cost", "group"}} for `models`, {model name: [GUIDs its colours are for]}: as Buy and Build mode have them. A
    model whose objects the game hasn't got, or that no player can buy or see named, is None. {} when no catalogue can be read."""
    rows = _objd_read(install)["rows"] if install and os.path.isdir(install) else {}
    if not rows:
        return {}
    known = _object_catalogue(install, {g for gs in models.values() for g in gs})
    sold = lambda g: g in known and known[g]["name"] and not NOT_FOR_SALE.search(known[g]["name"])   # noqa: E731
    many = {g for gs in models.values() if len({known[g]["name"] for g in gs if sold(g)}) > 1 for g in gs if sold(g)}
    shows = _first_models(install, many) if many else {}
    out = {}
    for model, gs in models.items():
        base = model[:-len("_cres")] if model.endswith("_cres") else model
        best = sorted((g for g in gs if sold(g)), key=lambda g: (not shows.get(g, "").startswith(base), not known[g]["cost"], g))
        if best:
            k = known[best[0]]
            build = rows[best[0]][1]
            group = k["group"] or next((n for bit, n, start in BUILD_KINDS if build == bit and base.startswith(start)), "") \
                or ("Windows" if base.startswith("window") else "Doors and arches" if base.startswith("door") else "Curtains" if base.startswith("curtain") else "Other")
            out[model] = {"name": k["name"], "cost": k["cost"], "group": group}
        else:   # (a bed the game names nowhere is still one to colour; a test piece, or one whose pack isn't installed, isn't)
            priced = [g for g in gs if g in known and known[g]["cost"] and not known[g]["name"]]
            out[model] = {"name": None, "cost": known[priced[0]]["cost"], "group": known[priced[0]]["group"] or "Other"} if priced else None
    said = {}
    for model, k in out.items():
        if k and k["name"]:
            said.setdefault(k["name"], []).append(model)
    for same in said.values():   # (a window and its diagonal twin have one name; so do a wide and a narrow curtain)
        plain = [m for m in same if "diagonal" not in m]
        for m in same if len(same) > 1 else ():
            if "diagonal" in m:
                out[m]["name"] += ", diagonal"
            if len(plain) > 1 and m in plain or len(same) - len(plain) > 1 and m not in plain:
                out[m]["name"] += " (%s)" % _words(re.sub(r"diagonal|_cres$", "", m)).lower()
    return out
