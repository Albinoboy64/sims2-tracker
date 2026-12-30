# (P1, 30 Dec 2026) Clothes compared with a photo by their shape, their colour left out (web/scene/clothes_match.js): a larger drawing of a
# piece worn whole for the picture-matching model to look at, and its numbers for Downloads clothes, kept in <data>/studio/clotheslooks.json as
# hairstyles' are (hair_looks.py): the top half, the legs and all of it. The game's own come with Studio (web/clothes_looks.json).
# Runs in studio_server's namespace (SERVER_PARTS), after clothes_pics.py. Nothing is written into the game.
CLOTHES_LOOKS = ("clotheslooks.json", 768 * 3)
CLOTHES_LOOK_PIC = 320      # pixels across
CLOTHES_LOOK_WITH = {4: re.compile(r"bottom(slacks|pants|bragg)"), 16: re.compile(r"top(tank|shirtpolo|poloshirt|tshirt)")}   # (what a top, and a bottom, is drawn with)


def clothes_worn_with(planner, age, sex, key):
    """The plain piece of the game's a top or a bottom is drawn with, so it's looked at as part of someone dressed; None for a full outfit."""
    outfits = planner.install.idx.get("outfits", {})
    part = outfits[key][5]
    if part not in CLOTHES_LOOK_WITH:
        return None
    have = studio_bottoms(planner, age, sex) if part == 4 else [k for k in studio_outfits(planner, age, sex, "everyday") if outfits[k][5] == 4]
    own = sorted((outfits[k][0], k) for k in have if not _is_cc(planner, outfits[k][1]))
    return next((k for n, k in own if CLOTHES_LOOK_WITH[part].search(n)), own[0][1] if own else None)


def clothes_look_pic(h, qs):
    """{"png": data URL} of the piece `key` names on the plain figure, from in front, a top or a bottom with a plain other half; {"png": ""} when
    it can't be drawn; {"error"} while the game's 3D files aren't read."""
    hood, key = qs.get("hood", [""])[0], qs.get("key", [""])[0]
    age, sex = AGES.get(qs.get("age", ["Adult"])[0] or "Adult"), qs.get("sex", [""])[0]
    if age is None or sex not in ("f", "m") or not re.fullmatch(WEAR_KEY, key):
        raise Bad("bad request")
    got = _make_ready(h, _scenes(h), hood, "show it")
    if isinstance(got, dict):
        return got
    planner = got[0]
    if key not in planner.install.idx.get("outfits", {}):
        return {"png": ""}
    try:
        with planner.__dict__.setdefault("_work", threading.Lock()):
            other = clothes_worn_with(planner, age, sex, key)
        pic = thing_picture([p for k in (key, other) if k for p in _clothes_pieces(planner, k, True)], CLOTHES_LOOK_PIC, 0.0, 0.0)
    except Exception as e:  # noqa: BLE001 - one odd custom outfit isn't compared; the rest are
        log.info("Studio: outfit %s couldn't be drawn to compare: %s", key, e)
        pic = None
    return {"png": "data:image/png;base64," + base64.b64encode(face3d_png(CLOTHES_LOOK_PIC, CLOTHES_LOOK_PIC, pic)).decode() if pic else ""}
