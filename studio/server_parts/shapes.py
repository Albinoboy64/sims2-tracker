# Sims 2 Tracker Studio's server: new shapes of the game's clothes, hair, glasses and jewellery (8.47, OUTSTANDING 16 and 17; studio/reshape.py).
# One of the files studio/studio_server.py runs into its own namespace, in the order of SERVER_PARTS.

SHAPES_IN_GAME = True   # (on since the 22 Dec 2026 sitting: a dress, a top, hair and glasses worn in Create-a-Sim)
SHAPE_KINDS = ("clothes", "hair", "accessories")
SHAPE_SKIN = (214, 170, 140)


def _shape_asked(body):
    """(kind, key) of a request, Bad (a 400) for one its page never sends."""
    kind, key = body.get("kind"), body.get("key")
    if kind not in SHAPE_KINDS or not isinstance(key, str) or not PART_KEY.fullmatch(key):
        raise Bad("bad request")
    return kind, key


def _shape_start(h, sc, body, doing):
    """What a request is about: {"planner", "install", "made", "kind", "key", "what" (reshape.SLIDERS' name), "src", "acc", "items", "props",
    "refs", "near" (the near mesh read), "pictures", "label"} or {"error"}. Bad for one its page never sends."""
    from studio import recolour, reshape
    kind, key = _shape_asked(body)
    got = _make_ready(h, sc, body.get("hood", ""), doing)
    if isinstance(got, dict):
        return got
    planner, install, made = got
    src, acc = _hair_source(planner, install), _accessory_source(planner, install)
    try:
        if kind == "accessories":
            from studio import accessories
            ch, items, props, refs = reshape.worn_chain(acc, src, key)
            what = accessories.kind_of(props)
            pictures = _acc_pictures(acc, props, refs)
        else:
            from studio import hairstyles
            ch = hairstyles.chain(src, key, (1,) if kind == "hair" else tuple(reshape.CLOTHES))
            (items, refs), what = ch["part"], kind
            props = recolour.props_of(items)
            pictures = reshape.pictures_of(src, items, refs)
        near = reshape.read(ch["meshes"][0])
    except (reshape.ShapeError, recolour.RecolourError) + _accessory_error() as e:
        return {"error": "Couldn't %s: %s." % (doing, reshape.words(e))}
    return {"planner": planner, "install": install, "made": made, "kind": kind, "key": key, "what": what, "src": src, "acc": acc, "items": items,
            "props": props, "refs": refs, "near": near, "pictures": pictures, "chain": ch}


def _acc_pictures(acc, props, refs):
    """reshape.pictures_of for glasses and jewellery."""
    from studio import accessories, recolour
    out = {}
    for k in range(props.get("numoverrides", 0)):
        try:
            mat = acc.material(refs[props["override%dresourcekeyidx" % k]])
            names = recolour._source_textures(mat) if mat else []
            pic = acc.texture(names[0], 256) if names else None
        except (accessories.AccessoryError, recolour.RecolourError, KeyError, IndexError, TypeError):
            pic = None
        if pic:
            out[str(props.get("override%dsubset" % k, "")).lower()] = pic
    return out


def _shape_age(props):
    """(the age as Studio numbers it, sex) a part's shown and measured at: the youngest it's made for but a young adult."""
    bits = props.get("age", 8)
    age = next((a for bit, a in ((8, 3), (64, 3), (4, 2), (16, 4), (2, 1), (1, 0)) if bits & bit), 3)
    return age, "m" if props.get("gender") == 2 else "f"


def _shape_mover(got, body):
    """(reshape.Mover for a request's sliders or its OBJ file, a short code for the shape); reshape.ShapeError if it can't be."""
    from studio import reshape
    what, props = got["what"], got["props"]
    obj, sliders = body.get("obj"), body.get("sliders") or {}
    if obj is not None:
        if not isinstance(obj, str):
            raise Bad("bad request")
        points = reshape.read_obj(obj, got["near"], what)
        return reshape.Mover(what, near=got["near"], points=points), hashlib.sha256(repr(points).encode()).hexdigest()[:8]
    s = reshape.checked(what, sliders)
    if not any(s.values()):
        raise reshape.ShapeError("nothing's changed yet: move a slider first")
    head = None
    if what == "hair":
        pts = [v for V, _t in _head_meshes(got["planner"], *_shape_age(props)) for v in V]
        if not pts:
            raise reshape.ShapeError("that age's head couldn't be read")
        head = (tuple(min(p[c] for p in pts) for c in range(3)), tuple(max(p[c] for p in pts) for c in range(3)))
    return (reshape.Mover(what, s, props.get("outfit", 0), props.get("age", 8), got["pictures"], head),
            hashlib.sha256(json.dumps(s, sort_keys=True).encode()).hexdigest()[:8])


def _shape_b64(rows, fmt):
    flat = [x for r in rows for x in r]
    return base64.b64encode(struct.pack("<%d%s" % (len(flat), fmt), *flat)).decode()


def shapes_plan(h, sc, body):
    """{"what", "sliders": [[key, label, lowest, highest, unit]], "colours", "tested", "mesh": {"v", "t", "c"} (base64: floats, triangle corners
    and a colour a triangle), "with": [the same, of the head it's worn on]} or {"error"}."""
    from studio import hairstyles, reshape
    got = _shape_start(h, sc, body, "start from that")
    if "error" in got:
        return got
    m, what = got["near"], got["what"]
    sliders = [list(s) for s in reshape.SLIDERS[what]]
    if what == "clothes":
        lo, hi = reshape.skirt_limits(m, got["props"].get("age", 8), got["pictures"])
        sliders = [s if s[0] != "length" else s[:2] + [lo, hi, s[4]] for s in sliders if s[0] != "length" or lo < hi]
    if what == "jewellery" and not any(x in " ".join(g[0].lower() for g in m["groups"]) for x in ("ear", "necklace")):
        sliders = [s for s in sliders if s[0] != "length"]
    tris, colours = reshape.triangles(m, got["pictures"], SHAPE_SKIN if what == "clothes" else None)
    worn = []
    if what != "clothes":
        for V, F in _head_meshes(got["planner"], *_shape_age(got["props"])):
            worn.append({"v": _shape_b64(V, "f"), "t": _shape_b64(F, "I"), "c": _shape_b64([SHAPE_SKIN] * len(F), "B")})
    n = 1 if got["kind"] == "accessories" else len(hairstyles.colours(got["src"], got["key"], got["chain"]))
    return {"what": what, "sliders": sliders, "colours": n, "tested": SHAPES_IN_GAME, "with": worn, "points": sum(len(p["v"]) for p in m["parts"]),
            "part": reshape.CLOTHES.get(got["props"].get("outfit"), what),
            "mesh": {"v": _shape_b64([v for p in m["parts"] for v in p["v"]], "f"), "t": _shape_b64(tris, "I"), "c": _shape_b64(colours, "B")}}


def shapes_move(h, sc, body):
    """{"v": the near mesh's points as asked (base64 floats)} or {"error"}."""
    from studio import reshape
    got = _shape_start(h, sc, body, "show it")
    if "error" in got:
        return got
    try:
        mover, _tag = _shape_mover(got, body)
        return {"v": _shape_b64([v for V in mover.moved(got["near"]) for v in V], "f")}
    except reshape.ShapeError as e:
        return {"error": "Couldn't show it: %s." % e}


def shapes_obj(h, sc, body):
    """{"name", "text"}: the game's shape as an OBJ file for Blender."""
    from studio import reshape
    got = _shape_start(h, sc, body, "save its shape")
    if "error" in got:
        return got
    name = re.sub(r"[^A-Za-z0-9_-]+", "_", str(got["props"].get("name") or "shape"))[:60]
    return {"name": name + ".obj", "text": reshape.obj_text(got["near"], name)}


def _shape_made(h, sc, body, doing):
    """({**_shape_start's, "world"}, reshape's resources, title, word) or {"error"}."""
    from studio import reshape
    got = _shape_start(h, sc, body, doing)
    if "error" in got:
        return got
    title = _make_title(body, "shapes")
    try:
        mover, tag = _shape_mover(got, body)
        res = reshape.make_worn(got["acc"], got["src"], got["key"], mover, title, tag) if got["kind"] == "accessories" \
            else reshape.make_part(got["src"], got["key"], mover, title, tag)
    except reshape.ShapeError as e:
        return {"error": "Couldn't %s: %s." % (doing, e)}
    if got["kind"] == "clothes":
        res["kind"] = "clothes"
    got["world"] = _saved_sim_world(got["install"], got["made"].downloads)
    got["world"].add_copied(res["copied"])
    word = {"clothes": reshape.CLOTHES.get(got["props"].get("outfit"), "outfit").replace("full ", ""), "hair": "hairstyle"}.get(got["kind"], got["what"])
    return got, res, title, word


def shapes_check(h, sc, body):
    """The Check only button: made and checked as Put in the game would, not saved."""
    from studio import cc_check, dbpf_write
    out = _shape_made(h, sc, body, "check it")
    if isinstance(out, dict):
        return out
    got, res, _title, _word = out
    raw = dbpf_write.package_bytes(res["resources"])
    rep = cc_check.check(raw, got["world"])
    return {"ok": rep.ok, "problems": rep.problems[:5], "size": len(raw), "resources": len(res["resources"]), "colours": res["parts"], **_plain_words(body, _title)}


def shapes_put(h, sc, body):
    """Put in the game: made, checked twice and saved into Downloads by MadeFolder.save, recorded, with Undo."""
    from studio import dbpf_write, plaintext
    _shape_asked(body)
    if not SHAPES_IN_GAME:
        return {"error": "Couldn't put it in the game: new shapes wait for their test in the game first."}
    if _game_running():
        return {"error": "Couldn't put it in the game: The Sims 2 is open. Close the game, then try again."}
    out = _shape_made(h, sc, body, "put it in the game")
    if isinstance(out, dict):
        return out
    got, res, title, word = out
    made, raw, mine = got["made"], dbpf_write.package_bytes(res["resources"]), {tuple(r[:4]) for r in res["resources"]}
    words = plaintext.file_words(title)
    whole = words if words.lower().endswith(word) else "%s %s" % (words, word)
    stem, n = "Sims 2 Tracker %s" % whole, 2
    while os.path.lexists(os.path.join(made.folder, stem + ".package")):
        stem, n = "Sims 2 Tracker %s %d" % (whole, n), n + 1
    try:
        if any(mine & {tuple(x) for x in r.get("resources") or ()} for r in made.manifest()["made"]
               if not r.get("undone") and os.path.isfile(os.path.join(made.folder, r["file"]))):
            return {"error": "Couldn't put it in the game: the same thing is already there. Change it a little, or Undo the one in the game first."}
        rec = made.save(stem, raw, got["world"], "the %s “%s”" % (word, title), kind=res["kind"], uses=("SHAPES_IN_GAME",))
    except dbpf_write.Refused as e:
        return {"error": str(e)}
    _shape_note(os.path.dirname(made.home), rec["sha256"], {"kind": got["kind"], "key": got["key"]})
    return {"file": rec["file"], "kind": res["kind"], "size": len(raw), "colours": res["parts"], **_plain_words(body, title)}


def _shape_note(data, sha, note=None):
    """What a made shape was copied from ({"kind", "key"}), kept or (note None) read back, so Put it back can check it again."""
    path = os.path.join(data, "made", "shapes", "%s.json" % sha)
    try:
        if note is not None:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            safefile.write_json(path, note)
            return note
        with open(path, encoding="utf-8") as f:
            got = json.load(f)
        return got if isinstance(got, dict) and got.get("kind") in SHAPE_KINDS and isinstance(got.get("key"), str) and PART_KEY.fullmatch(got["key"]) else None
    except (OSError, ValueError):
        return None


def _shape_world(h, install, world, note):
    """The checker's world with the game's files a made shape was copied from, or {"error"}."""
    from studio import hairstyles, reshape
    planner = h._get_planner()
    src = _hair_source(planner, install)
    try:
        ch = reshape.worn_chain(_accessory_source(planner, install), src, note["key"])[0] if note["kind"] == "accessories" \
            else hairstyles.chain(src, note["key"], (1,) if note["kind"] == "hair" else tuple(reshape.CLOTHES))
    except (hairstyles.HairstyleError, reshape.ShapeError) as e:
        return {"error": "Couldn't put it back: %s." % reshape.words(e)}
    world.add_copied([ch["cres"]] + ch["nodes"])
    return world


SHAPE_ROUTES = {"/api/studio/shapes/plan": shapes_plan, "/api/studio/shapes/move": shapes_move, "/api/studio/shapes/obj": shapes_obj,
                "/api/studio/shapes/check": shapes_check, "/api/studio/shapes/put": shapes_put}
