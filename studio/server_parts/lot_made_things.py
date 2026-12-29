# Sims 2 Tracker Studio's server: tables and decor the player made, on the Lot maker's lots (8.47, OUTSTANDING 15; studio/lotmade.py).
# One of the files studio/studio_server.py runs into its own namespace, in the order of SERVER_PARTS.

MADE_THINGS_ON_LOTS = True   # (on since the 22 Dec 2026 sitting: ten on one lot, clicked, moved, sat on, saved and reopened)
_LOT_MADE_SOURCES = {}


def _lot_made_sources(install):
    """lotmade.sources of the game's objects, kept while its file is the same."""
    import dbpf
    from studio import lotmade, measured
    f = measured.objects_file(install)
    if not f or not os.path.isfile(f):
        return []
    key = (f, os.path.getsize(f), os.path.getmtime(f))
    with _lock:
        if _LOT_MADE_SOURCES.get("key") == key:
            return _LOT_MADE_SOURCES["got"]
    p = dbpf.Package(f)
    got = lotmade.sources([(e[1], p.data(e)) for e in p.of_type(measured.T_OBJD)])
    with _lock:
        _LOT_MADE_SOURCES.clear()
        _LOT_MADE_SOURCES.update(key=key, got=got)
    return got


def _lot_made_things(install, made, offered):
    """{"made/<GUID>": an offer as _lot_offers has them, with "made" (lotmade.read) and "file"} of the tables and decor made here that are
    still in Downloads as they were made, each from the placed game object it's a copy of that needs the oldest lot."""
    import dbpf
    from studio import dbpf_write, lotmade, lotthings
    try:
        rows = [r for r in made.manifest()["made"] if r.get("kind") in ("table", "decor") and not r.get("undone") and r.get("state") == "saved"
                and r.get("place", "downloads") == "downloads" and "BEDS_IN_GAME" not in (r.get("uses") or ())]   # (a bed on a made lot is untried)
        sources = _lot_made_sources(install) if rows else []
    except (dbpf_write.Refused, OSError, dbpf.Damaged):
        return {}
    out = {}
    for r in rows:
        try:
            with open(os.path.join(made.folder, r["file"]), "rb") as f:
                raw = f.read()
            if hashlib.sha256(raw).hexdigest() != r.get("sha256"):
                continue
            pk = dbpf.Package("", raw)
            if not lotmade.clickable(pk):   # (made before 8.47: no one could click it on the lot)
                continue
            got = lotmade.read(pk)
        except (OSError, ValueError, KeyError, struct.error, dbpf.Damaged) as e:
            log.info("Studio: %s couldn't be read for the Lot maker: %s", r.get("file"), e)
            continue
        got["swaps"] = lotmade.swaps(got, sources)
        placed = sorted((o["version"], k) for k, o in offered.items() if o["guid"] in got["swaps"] and o["kind"] == "thing")
        if placed:
            out["made/%08x" % got["guid"]] = dict(offered[placed[0][1]], guid=got["guid"], made=got, file=r["file"])
    return out


def _lot_things_offered(install, made):
    """_lot_offers with the player's own made tables and decor."""
    offered = _lot_offers(install)
    return {**offered, **_lot_made_things(install, made, offered)}


def _lot_things_known(install, offered, keys):
    """_object_catalogue of the things in keys, the made ones' from their own files."""
    keys = [k for k in keys if k in offered]
    known = _object_catalogue(install, {offered[k]["guid"] for k in keys if not offered[k].get("made")})
    for k in keys:
        m = offered[k].get("made")
        if m:
            known[m["guid"]] = {"name": m["name"], "cost": m["cost"], "fixture": False, "group": "Made by you"}
    return known


def _lot_thing_tiles(install, offered, things):
    """_objd_tiles with each made thing's tiles, as the game's own it's a copy of has them."""
    tiles = _objd_tiles(install)
    more = {}
    for x in things:
        for game, mine in ((offered.get(x[0]) or {}).get("made") or {"swaps": {}})["swaps"].items():
            if game in tiles:
                more[mine] = tiles[game]
    return {**tiles, **more} if more else tiles


def _lot_thing_parts(offer):
    """The shipped lot's parts to copy a thing from, a made one's turned into it."""
    from studio import lotmade
    parts = _lot_bin_parts(offer["path"])
    return lotmade.as_made(parts, offer["lead"], offer["made"]) if offer.get("made") else parts
