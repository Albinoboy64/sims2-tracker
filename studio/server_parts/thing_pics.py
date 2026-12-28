# Studio server part: a small 3D picture of each thing the Lot maker offers (8.61, plan 267), for its Choose… panel. Runs in
# studio_server's namespace (SERVER_PARTS), after lot_maker.py. Only reads the game's own meshes and textures; nothing is written.

THING_PIC = 72           # pixels across
THING_PICS_KEPT = 1400   # kept in memory a planner (the game has about 1,030 pieces with colours: E13)
THING_PIC_TRIS = 12000   # a mesh with more is made simpler first (_simpler): the picture is only THING_PIC across


def lot_thing_pic(h, sc, qs):
    """{"png": data URL} of the thing `key` names (lots_things), seen from in front and above; {"png": ""} when there's nothing to draw it
    from; {"error"} while the game's 3D files aren't read."""
    hood, key = qs.get("hood", [""])[0], qs.get("key", [""])[0]
    if not re.fullmatch(r"[A-Za-z0-9/]{1,40}", key):
        raise Bad("bad request")
    got = _make_ready(h, sc, hood, "show it")
    if isinstance(got, dict):
        return got
    planner, install, made = got
    offer = _lot_things_offered(install, made).get(key)
    if not offer or offer.get("made"):   # (the ones made here: their mesh is in Downloads, not in the game's index)
        return {"png": ""}
    model, turn = offer["model"], offer["kind"] in ("door", "window")
    return {"png": model_picture(planner, model, turn)}


def model_picture(planner, model, front=False):
    """A data URL of the game's piece `model` in 3D, from in front and above (front: straight on, as a door or a painting shows best),
    or "" when there's nothing to draw it from. Kept while the game's index is."""
    with _lock:
        kept = getattr(planner, "_s2t_thing_pics", None)
        if kept is None or kept[0] is not planner.install.idx:
            kept = planner._s2t_thing_pics = (planner.install.idx, {})
        if model in kept[1]:
            return kept[1][model]
    pic = thing_picture(_thing_pieces(planner, model), THING_PIC, 0.0 if front else 0.6)
    png = "data:image/png;base64," + base64.b64encode(face3d_png(THING_PIC, THING_PIC, pic)).decode() if pic else ""
    with _lock:
        while len(kept[1]) >= THING_PICS_KEPT:
            kept[1].pop(next(iter(kept[1])))
        kept[1][model] = png
    return png


def cover_pic(planner, name):
    """{"png": data URL} of one of room_materials' floors or walls (E11), or {"png": ""} when its picture can't be read."""
    mats = room_materials(planner) or {}
    if name not in {n for k in ("floors", "walls") for n, _ in mats.get(k, [])}:
        return {"png": ""}
    kept = _cache(planner).setdefault("_cover_pics", {})
    if name not in kept:
        tex = _cover_texture(planner, name)
        got = planner.tex._load(tex, THING_PIC, get=lambda k: planner._obj_res("txtr", k)) if tex else None
        w, h, px = got if got else (0, 0, b"")
        kept[name] = "data:image/png;base64," + base64.b64encode(face3d_png(w, h, px)).decode() if got else ""
    return {"png": kept[name]}


def _thing_pieces(planner, model):
    """[(points, texture places, triangles, (w, h, RGBA))] of a game piece, as _object_pieces has it."""
    import face3d
    out = []
    with planner.__dict__.setdefault("_work", threading.Lock()):
        for tid, _, _, V, uv, tris, _ in _object_pieces(planner, model, {}):
            small = planner.tex._load(tid[3:], THING_PIC, get=lambda k: planner._obj_res("txtr", k))   # ("ob-<name>": Planner._tid, for the game's plain names)
            tex = planner.texture(tid)   # ("S2TX", width, height, format and the game's own data: Planner._png)
            if small:
                out.append((V, uv, tris, small))
            elif tex:
                w, h, fmt = struct.unpack_from("<3I", tex, 4)
                out.append((V, uv, tris, (w, h, face3d.dxt_decode(tex[16:], w, h, fmt) if fmt else tex[16:])))
    return out


def thing_picture(pieces, size, yaw, tilt=0.42):
    """RGBA of the pieces, seen without perspective from `yaw` round and `tilt` above, on a see-through ground; None with nothing to draw.
    A plain depth-buffered painter: enough for a picture this small."""
    pieces = [p for p in pieces if p[0] and p[2]]
    if not pieces:
        return None
    ca, sa, ct, st = math.cos(yaw), math.sin(yaw), math.cos(tilt), math.sin(tilt)

    def seen(p):   # (across, up, towards the viewer)
        x, y, z = p
        u, v = -x * ca - y * sa, -x * sa + y * ca   # (965: as the 3D views have it, a Sim's left on the viewer's right; x to the right is a mirror image)
        return u, z * ct - v * st, v * ct + z * st
    placed = [([seen(p) for p in V], uv, tris, tex) for V, uv, tris, tex in pieces]
    used = [pts[i] for pts, _, tris, _ in placed for t in tris for i in t]
    x0, x1, y0, y1 = min(p[0] for p in used), max(p[0] for p in used), min(p[1] for p in used), max(p[1] for p in used)
    k = (size - 4) / max(x1 - x0, y1 - y0, 1e-6)
    ox, oy = size / 2 - k * (x0 + x1) / 2, size / 2 + k * (y0 + y1) / 2
    out, depth = bytearray(4 * size * size), [-1e9] * (size * size)
    fine = sum(len(t) for _, _, t, _ in placed) > THING_PIC_TRIS
    for pts, uv, tris, (tw, th, px) in placed:
        if fine:
            pts, tris = _simpler(pts, tris, 0.75 / k)
        scr = [(ox + k * p[0], oy - k * p[1], p[2]) for p in pts]
        for a, b, c in tris:
            (ax, ay, az), (bx, by, bz), (cx, cy, cz) = scr[a], scr[b], scr[c]
            area = (bx - ax) * (cy - ay) - (cx - ax) * (by - ay)
            if abs(area) < 1e-9:
                continue
            pa, pb, pc = pts[a], pts[b], pts[c]
            n = _cross3([pb[i] - pa[i] for i in range(3)], [pc[i] - pa[i] for i in range(3)])
            ln = math.sqrt(sum(q * q for q in n)) or 1.0
            light = 0.62 + 0.38 * abs(0.35 * n[0] + 0.62 * n[1] + 0.70 * n[2]) / ln
            for y in range(max(0, int(min(ay, by, cy))), min(size - 1, int(max(ay, by, cy))) + 1):
                for x in range(max(0, int(min(ax, bx, cx))), min(size - 1, int(max(ax, bx, cx))) + 1):
                    qx, qy = x + 0.5, y + 0.5
                    wb = ((qx - ax) * (cy - ay) - (cx - ax) * (qy - ay)) / area
                    wc = ((bx - ax) * (qy - ay) - (qx - ax) * (by - ay)) / area
                    wa = 1 - wb - wc
                    if wa < 0 or wb < 0 or wc < 0:
                        continue
                    z, at = wa * az + wb * bz + wc * cz, y * size + x
                    if z <= depth[at]:
                        continue
                    u = wa * uv[a][0] + wb * uv[b][0] + wc * uv[c][0]
                    v = wa * uv[a][1] + wb * uv[b][1] + wc * uv[c][1]
                    o = 4 * (min(th - 1, int((v % 1.0) * th)) * tw + min(tw - 1, int((u % 1.0) * tw)))
                    if px[o + 3] < 40:   # (see-through there: glass is drawn, a leaf's gap isn't)
                        continue
                    depth[at] = z
                    out[4 * at:4 * at + 4] = bytes((int(px[o] * light), int(px[o + 1] * light), int(px[o + 2] * light), 255))
    return bytes(out) if any(out) else None


def _simpler(pts, tris, cell):
    """A mesh with its points moved to the first one in each cell of a grid, and the triangles that closes up left out. Neighbours move
    together, so nothing opens between them (972: every so many triangles used to be left out, which left holes)."""
    first, seen, out = {}, set(), []
    near = [first.setdefault((int(x // cell), int(y // cell), int(z // cell)), i) for i, (x, y, z) in enumerate(pts)]
    for t in tris:
        a, b, c = near[t[0]], near[t[1]], near[t[2]]
        if a != b and b != c and a != c:
            key = tuple(sorted((a, b, c)))
            if key not in seen:
                seen.add(key)
                out.append(t)
    return [pts[i] for i in near], out


def _cross3(a, b):
    return a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]


def scene_furniture(h, sc, qs):
    """(E13) {"pieces": [[model, name, kind of piece (its seats and uses: OBJ_FAMILY's, or "plant", which has none), Buy mode group, price]]}
    for Scene's Add box: the same list Make for the game starts from, by the game's own names."""
    got = make_items(h, sc, {**qs, "kind": ["furniture"]}, every=True)
    if got.get("error"):
        return {"pieces": [], "error": got["error"]}
    planner, out = h._get_planner(), []
    for x in got["items"]:
        model = x["key"][:-len("_cres")]
        out.append([model, x["label"], lot_thing_key(model) if model in {b for b, _ in object_models(planner, lot_thing_key(model) or "")} else "plant",
                    x["what"] if "cost" in x else "Other", x.get("cost")])
    _cache(planner)["scene_names"] = {p[0]: p[1] for p in out if p[2] == "plant"}
    return {"pieces": out}


def scene_piece(planner, key, model):
    """One piece of Scene's furniture as the page draws it, or None when the game hasn't got it: of `key`'s own styles, or (E13) any other
    of the game's as a piece Sims don't use, under the game's name for it ("guess": in plain words, its name not read yet)."""
    if model in {b for b, _ in object_models(planner, key)}:
        return moving_piece(planner, model, sunken_tub(planner, model, planner.object_stage(key, model)))
    if key != "plant" or planner.status() != "ready" or not any(n.startswith(model + "_") for n in planner._objects()["shpe"]):
        return None
    got = as_station(planner, model, planner.object_stage("plant", model))   # (E8: an easel, a piano: pieces they can use)
    name = _cache(planner).get("scene_names", {}).get(model)
    return got and {**got, "label": name or _words(model), **({} if name else {"guess": True})}
