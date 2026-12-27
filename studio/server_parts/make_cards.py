# Studio server part: a small picture for each card in Make for the game's Start from list (8.37, item 47). Runs in
# studio_server's namespace (SERVER_PARTS), after make.py. Only reads the game's own textures, through the same
# index Make for the game uses; nothing is written anywhere.

CARD_SIZE = 64            # the texture's level nearest this many pixels across
CARD_KEPT = 1500          # pictures kept in memory a planner (the game's clothes and hair are about 1,300)


def make_card(h, sc, qs):
    """{"png": data URL} of the item's first texture, small; {"png": ""} when it has none to show; {"error"}."""
    from studio import recolour
    kind, key = qs.get("kind", [""])[0], qs.get("key", [""])[0]
    kind, key = _make_args({"kind": kind, "key": key})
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
            pic = src.texture(coverings.plan(src, key)["texture"], CARD_SIZE)
        except coverings.CoveringError:
            pic = None
    elif kind == "furniture" and (png := model_picture(planner, key[:-len("_cres")], bool(re.match("door|window|curtain|painting|mirror", key)))):
        pic = None   # (E13: the piece itself, as the Lot maker shows it, not a patch of its cloth)
    elif kind not in ("hair", "clothes"):   # (8.45: every other kind too)
        pic = _card_texture(planner, install, kind, key)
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


def _card_texture(planner, install, kind, key):
    """(width, height, RGBA) of the texture that shows best what a piece of make-up, an eye colour, glasses, jewellery, furniture, a skin
    tone or a hairstyle is, or None. Make-up is drawn on a whole face's picture, so only the part with something on it is shown."""
    from studio import accessories, furniture, hairstyles, makeup, recolour, skins
    try:
        if kind in OVERLAY_KINDS:
            src = _makeup_source(planner, install)
            return _cropped(src.texture(makeup.plan(src, key)["texture"], 256))
        if kind == "pets":   # (8.47)
            from studio import petcoats
            src = _pet_source(planner, install)
            try:
                return src.texture(petcoats.plan(src, key)["pictures"][0][4], CARD_SIZE)
            except petcoats.PetError:
                return None
        if kind == "accessories":
            src = _accessory_source(planner, install)
            mats = accessories.plan(src, key)["materials"]
            return src.texture(next(t for _, (_, names, paint_it) in sorted(mats.items()) if paint_it for t in names), CARD_SIZE)
        if kind == "furniture":
            src = _furniture_source(planner, install)
            return next((p for p in (src.texture(q["texture"], CARD_SIZE) for q in furniture.plan(src, key)["parts"]) if p), None)
        if kind == "skins":
            src = _skin_source(planner, install)
            return src.texture(skins.plan(src, key)["face"], CARD_SIZE)
        if kind == "hairstyles":
            src = _hair_source(planner, install)
            part = hairstyles.colours(src, key, hairstyles.chain(src, key))[0][0]
            src = _recolour_source(planner, install)
            return next((p for p in (src.texture(n, CARD_SIZE) for n in recolour.plan(src, part)["textures"]) if p), None)
    except (makeup.MakeupError, accessories.AccessoryError, furniture.FurnitureError, skins.SkinError, hairstyles.HairstyleError, recolour.RecolourError,
            StopIteration, LookupError):
        pass
    return None


def _cropped(pic):
    """A picture cut to the square round what shows in it, at most CARD_SIZE across, on a light skin-like ground."""
    if not pic:
        return None
    w, h, px = pic
    on = [(i % w, i // w) for i in range(w * h) if px[4 * i + 3] > 24]
    if not on:
        return None
    x0, x1, y0, y1 = min(x for x, _ in on), max(x for x, _ in on) + 1, min(y for _, y in on), max(y for _, y in on) + 1
    side = min(max(x1 - x0, y1 - y0) + 4, w, h)
    x0, y0 = max(0, min(w - side, (x0 + x1 - side) // 2)), max(0, min(h - side, (y0 + y1 - side) // 2))
    n, out = min(side, CARD_SIZE), bytearray()
    for j in range(n):
        for i in range(n):
            o = 4 * ((y0 + j * side // n) * w + x0 + i * side // n)
            a = px[o + 3]
            out += bytes((px[o + c] * a + g * (255 - a)) // 255 for c, g in enumerate((236, 205, 184))) + b"\xff"
    return n, n, bytes(out)
