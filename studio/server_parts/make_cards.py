# Studio server part: a small picture for each card in Make for the game's Start from list (8.37, item 47). Runs in
# studio_server's namespace (SERVER_PARTS), after make.py. Only reads the game's own textures, through the same
# index Make for the game uses; nothing is written anywhere.

CARD_SIZE = 64            # the texture's level nearest this many pixels across
CARD_KEPT = 1500          # pictures kept in memory a planner (the game's clothes and hair are about 1,300)
CARD_KINDS = ("hair", "clothes", "walls")   # (their textures are the item; other kinds' cards show their names and colours)


def make_card(h, sc, qs):
    """{"png": data URL} of the item's first texture, small; {"png": ""} when it has none to show; {"error"}."""
    from studio import recolour
    kind, key = qs.get("kind", [""])[0], qs.get("key", [""])[0]
    if kind not in MAKE_KINDS or not (COVER_KEY if kind == "walls" else PART_KEY).fullmatch(key or ""):
        raise Bad("bad request")
    if kind not in CARD_KINDS:
        return {"png": ""}
    got = _make_ready(h, sc, qs.get("hood", [""])[0], "show it")
    if isinstance(got, dict):
        return got
    planner, install, _ = got
    with _lock:
        kept = getattr(planner, "_s2t_cards", None)
        if kept is None or kept[0] is not planner.install.idx:
            kept = planner._s2t_cards = (planner.install.idx, {})
        if (kind, key) in kept[1]:
            return {"png": kept[1][(kind, key)]}
    png = ""
    if kind == "walls":   # (8.37, item 42: the Lot maker's walls and floors too, by their catalogue GUID)
        from studio import coverings
        try:
            src = _covering_source(planner, install)
            pic = src.texture(coverings._start(src, key)[2], CARD_SIZE)
        except coverings.CoveringError:
            pic = None
    else:
        src = _recolour_source(planner, install)
        try:
            names = recolour.plan(src, key)["textures"]
            pic = next((p for p in (src.texture(n, CARD_SIZE) for n in names) if p), None)
        except recolour.RecolourError:
            pic = None
    if pic:
        png = "data:image/png;base64," + base64.b64encode(face3d_png(*pic)).decode()
    with _lock:
        cards = kept[1]
        cards[(kind, key)] = png
        while len(cards) > CARD_KEPT:
            cards.pop(next(iter(cards)))
    return {"png": png}
