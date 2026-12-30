# Studio server part: a small picture of each top, bottom and outfit in the clothes lists (plan 819). Runs in
# studio_server's namespace (SERVER_PARTS), after thing_pics.py. The game keeps no pictures of clothes, so each is
# drawn from its own mesh and texture, on a plain figure where skin would show. Nothing is written anywhere.

CLOTHES_PIC = 96            # pixels across
CLOTHES_PICS_KEPT = 1500    # kept in memory a planner
CLOTHES_FIGURE = (196, 190, 186)   # the figure's colour, like a shop's dummy


def clothes_pic(h, sc, qs):
    """{"png": data URL} of the top, bottom or full outfit `key` names (wardrobe's), seen from in front; {"png": ""}
    when it can't be drawn; {"error"} while the game's 3D files aren't read."""
    hood, key = qs.get("hood", [""])[0], qs.get("key", [""])[0]
    if not re.fullmatch(WEAR_KEY, key):
        raise Bad("bad request")
    got = _make_ready(h, sc, hood, "show it")
    if isinstance(got, dict):
        return got
    planner = got[0]
    with _lock:
        kept = getattr(planner, "_s2t_clothes_pics", None)
        if kept is None or kept[0] is not planner.install.idx:
            kept = planner._s2t_clothes_pics = (planner.install.idx, {})
        if key in kept[1]:
            return {"png": kept[1][key]}
    try:
        pic = thing_picture(_clothes_pieces(planner, key), CLOTHES_PIC, 0.0, 0.0)
    except Exception as e:  # noqa: BLE001 - one odd custom outfit has no picture; the list still works
        log.info("Studio: outfit %s couldn't be pictured: %s", key, e)
        pic = None
    png = "data:image/png;base64," + base64.b64encode(face3d_png(CLOTHES_PIC, CLOTHES_PIC, pic)).decode() if pic else ""
    with _lock:
        while len(kept[1]) >= CLOTHES_PICS_KEPT:
            kept[1].pop(next(iter(kept[1])))
        kept[1][key] = png
    return {"png": png}


def _clothes_pieces(planner, key, arms=False):
    """[(points, texture places, triangles, (w, h, RGBA))] of one part, arms down as Sims stand, for thing_picture. arms: a top's bare arms too."""
    out, cloth_z = [], []
    with planner.__dict__.setdefault("_work", threading.Lock()):
        v = planner.install.idx.get("outfits", {}).get(key)
        for mesh, cloth, skin in (planner._body_mesh(v, key, -1e9) if v else None) or []:
            tex = planner.tex._load(cloth, 256)
            if tex:
                rows = lambda name, kind, n: list(struct.iter_unpack("<%d%s" % (n, kind), base64.b64decode(mesh[name])))
                out.append((rows("pos", "f", 3), rows("uv", "f", 2), rows("tri", "I" if mesh.get("tri32") else "H", 3), _on_figure(tex) if skin else tex))
                if v[5] == 4 and not arms:
                    cloth_z += [p[2] for p, at in zip(*out[-1][:2]) if not skin or _alpha_at(tex, at) > 127]
    if cloth_z:   # (a top: the bare arms below it are left out, so the top fills the picture)
        low = min(cloth_z) - 0.01
        out = [(pts, uv, [t for t in tris if min(pts[i][2] for i in t) >= low], tex) for pts, uv, tris, tex in out]
    return out


def _alpha_at(tex, at):
    """How solid a texture is at a texture place, 0 to 255."""
    w, h, px = tex
    return px[4 * (min(h - 1, int((at[1] % 1.0) * h)) * w + min(w - 1, int((at[0] % 1.0) * w))) + 3]


def _on_figure(tex):
    """A clothes texture laid over the plain figure, as the game lays it over skin."""
    w, h, px = tex
    out = bytearray(px)
    for c, g in enumerate(CLOTHES_FIGURE):
        out[c::4] = bytes((p * a + g * (255 - a)) // 255 for p, a in zip(px[c::4], px[3::4]))
    out[3::4] = b"\xff" * (w * h)
    return w, h, bytes(out)
