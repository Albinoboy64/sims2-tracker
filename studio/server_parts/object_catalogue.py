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
