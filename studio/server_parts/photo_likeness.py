# Sims 2 Tracker Studio's server: photo Sims: make-up, accessories, the face spec, marks, face details and fitting.
# One of the files studio/studio_server.py runs into its own namespace, in the order of SERVER_PARTS, so every
# name here is still studio_server.<name>, as it was before the server was split into parts (8.30).

# ---------------------------------------------------------------- a Sim from a photo (step 11)
# The face: Create-a-Sim's own sliders (the game's "uumod" shapes, the tracker's face basis), fitted in the page's
# photo to the points MediaPipe's Face Landmarker finds, each within its range. Drawn by the same code as Babies'
# parents (face3d's _parent_face) from a made-up parent record: no save file, nothing written to the game.
PHOTO_EYES = ("dkbrown", "dkblue", "ltblue", "green", "gray")
PHOTO_HAIR = ("black", "brown", "blond", "red")
PHOTO_BROWS = ("combed", "bushy", "tweased")   # (the install spells it "tweased")
# (0.63) facial hair painted on the face, as Create-a-Sim's: the texture's name less its colour ("uuface-stubble2" ->
# "uuface-stubble2-brown"), on men, adults and elders only
PHOTO_BEARDS = ("", "uuface-stubble1", "uuface-stubble2", "uuface-stubble3", "uuface-stubble4", "uuface-beard", "uuface-goatee",
                "uuface-mustache")
# (not the "um..." soul patch, wispy beard or thin moustache: those textures are drawn on the game's beard meshes, laid
# out differently, so painted on the face they show as a dark patch)
_MAKEUP = {}


def photo_makeup():
    """(0.70, B7) The game's make-up a photo Sim can wear (studio/web/makeup.json, tools/make_makeup_table.py):
    {kind: {texture: item}}, read once; {} if missing."""
    if "d" not in _MAKEUP:
        try:
            with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "web", "makeup.json"), encoding="utf-8") as f:
                _MAKEUP["d"] = {k: {i["tex"]: i for i in v["items"]} for k, v in json.load(f)["kinds"].items()}
        except (OSError, ValueError, KeyError, TypeError):
            _MAKEUP["d"] = {}
    return _MAKEUP["d"]


def _photo_makeup(v):
    """A photo Sim's make-up, checked: {kind: texture}, each one of the game's for that kind."""
    if v in (None, {}):
        return {}
    table = photo_makeup()
    if not isinstance(v, dict) or len(v) > len(table) or any(k not in table or v[k] not in table[k] for k in v):
        raise Bad("that photo Sim isn't what the Studio writes")
    return dict(v)


# ---- (0.70c, B8) glasses and jewellery: the game's own, from studio/web/accessories.json (tools/make_accessory_table.py)
_ACC = {}
ACC_MENUS = ("glasses", "earrings", "nose")
ACC_INDEX_VERSION = 1


def photo_accessories():
    """{"looks": {menu: {look: {"name", "at": {"3f": [item, ...]}}}}, "items": {item: {"mesh", "mask", "mats"}}}, read
    once; empty menus if the file is missing."""
    if "d" not in _ACC:
        try:
            with open(os.path.join(WEB, "accessories.json"), encoding="utf-8") as f:
                d = json.load(f)
            _ACC["d"] = {"looks": {m: d["looks"].get(m, {}) for m in ACC_MENUS}, "items": d["items"]}
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            _ACC["d"] = {"looks": {m: {} for m in ACC_MENUS}, "items": {}}
    return _ACC["d"]


def _photo_acc(v):
    """A photo Sim's glasses and jewellery, checked: {menu: look}, each one of the table's."""
    if v in (None, {}):
        return {}
    looks = photo_accessories()["looks"]
    if not isinstance(v, dict) or any(k not in looks or not isinstance(x, str) or x not in looks[k] for k, x in v.items()):
        raise Bad("that photo Sim isn't what the Studio writes")
    return dict(v)


def _acc_index(planner):
    """Where the game keeps its glasses' and jewellery's meshes and textures ({"gmdc": {name: [path, off, size, comp]},
    "tex": {...}}): the tracker's own index leaves them out, so the game's 3D packages are looked through once (about
    10 s) and the answer kept in the data folder until those packages change."""
    import face3d
    got = planner.__dict__.get("_acc_index")
    if got is not None:
        return got
    idx = planner.install.idx
    cc_from = idx.get("cc_from", len(idx["pkgs"]))
    pkgs = [p for p in idx["pkgs"][:cc_from] if any(os.sep + d + os.sep in p.lower() for d in ("sims3d", "3d", "textures"))]
    sig = []
    for p in pkgs:
        try:
            st = os.stat(p)
            sig.append([p, st.st_size, int(st.st_mtime)])
        except OSError:
            continue
    path = os.path.join(os.path.dirname(planner.rig_file), "studio", "studio_accessories.json")   # (0.72c: in Studio's own folder)
    try:
        with open(path, encoding="utf-8") as f:
            kept = json.load(f)
        if kept.get("version") == ACC_INDEX_VERSION and kept.get("sig") == sig:
            planner._acc_index = kept
            return kept
    except (OSError, ValueError, AttributeError):
        pass
    found = face3d._scan_packages([(p, False) for p, _, _ in sig], keep=(r"acc", r"acc"))
    out = {"version": ACC_INDEX_VERSION, "sig": sig, "gmdc": {}, "tex": {}}
    for p, f in found.items():
        for kind in ("gmdc", "tex"):
            for name, loc in f[kind].items():
                out[kind][name] = [p] + list(loc[1:])   # (a later pack's copy wins, as in the tracker's index)
    try:
        import safefile
        os.makedirs(os.path.dirname(path), exist_ok=True)
        safefile.write_json(path, out)
    except Exception as e:  # noqa: BLE001 - kept for this run only; looked through again next time
        log.info("Studio: the glasses list couldn't be kept: %s", e)
    planner._acc_index = out
    return out


def _acc_mesh(planner, name):
    import face3d
    cache = planner.__dict__.setdefault("_acc_meshes", {})
    if name not in cache:
        loc = _acc_index(planner)["gmdc"].get(name.lower() + "_tslocator_gmdc")
        m = planner.model.mesh(name)   # (the masks are in the tracker's own index)
        if not m and loc:
            m = face3d.Mesh(face3d.read_res(*loc))
        cache[name] = m
    return cache[name]


def _acc_anchors(mask):
    """The mask's anchor points: those whose colour's alpha is over half (the game's rule, STUDIO_DATA section 23)."""
    import face3d
    col = face3d.element(mask._g, 0xDB830795, "<4B") if mask else []
    return [p for p, c in zip(mask.v, col) if c[3] > 127] if mask and len(col) == len(mask.v) else []


def acc_bind(points, anchors, rest, now):
    """An accessory's points moved with the face the game's way (FUN_010ef6f0, STUDIO_DATA section 23): a point within
    0.1 mm of an anchor holds on (no anchors at all: every point does); one sitting on a face corner goes where that
    corner goes, another moves as its 3 nearest corners do on average; the rest move as their up to 5 nearest held
    points do. rest, now: the face's corners on the plain head and on this Sim's face (same order). anchors None: no
    mask, so the piece stays as it is on the head."""
    if anchors is None:
        return [list(p) for p in points]
    cells = {}
    for a in anchors:
        cells.setdefault(tuple(round(x / 1e-4) for x in a), []).append(a)
    near = lambda p: any(all(abs(x - y) <= 1e-4 for x, y in zip(p, a))   # noqa: E731
                         for dx in (-1, 0, 1) for dy in (-1, 0, 1) for dz in (-1, 0, 1)
                         for a in cells.get((round(p[0] / 1e-4) + dx, round(p[1] / 1e-4) + dy, round(p[2] / 1e-4) + dz), ()))
    held = [k for k, p in enumerate(points) if not anchors or near(p)]
    move = {}
    for k in held:
        p = points[k]
        d2 = sorted((sum((x - y) ** 2 for x, y in zip(p, r)), j) for j, r in enumerate(rest))
        if d2[0][0] < 1e-6:
            j = d2[0][1]
            move[k] = [b - a for a, b in zip(rest[j], now[j])]
        else:
            js = [j for _, j in d2[:3]]
            move[k] = [sum(now[j][i] - rest[j][i] for j in js) / len(js) for i in range(3)]
    out = []
    for k, p in enumerate(points):
        if k in move:
            m = move[k]
        elif held:
            ks = [h for _, h in sorted((sum((x - y) ** 2 for x, y in zip(p, points[h])), h) for h in held)[:5]]
            m = [sum(move[h][i] for h in ks) / len(ks) for i in range(3)]
        else:
            m = (0.0, 0.0, 0.0)
        out.append([x + y for x, y in zip(p, m)])
    return out


def acc_extras(planner, acc, sex, stage):
    """face3d's P["extras"] for a photo Sim's glasses and jewellery ({menu: look}): a function (href, V, age) giving
    each item as a hair piece, fitted to the face V (the plain head href's corners moved), drawn with its own
    textures, or a plain colour where the game's material has none (lenses and most jewellery, see-through where
    it is). Items the game hasn't got for that life stage are left out."""
    import face3d
    table = photo_accessories()

    def extras(href, V, age):
        at = "%d%s" % (age if age in (1, 2, 3, 4) else stage, sex)
        out = []
        for menu in ACC_MENUS:
            look = table["looks"][menu].get(acc.get(menu) or "")
            for name in (look or {}).get("at", {}).get(at, []):
                item = table["items"].get(name)
                try:
                    out += _acc_pieces(planner, item, href, V)
                except Exception as e:  # noqa: BLE001 - one odd item is left out, the face still shows
                    log.info("Studio: %s isn't drawn: %s", name, e)
        return out
    return extras


def _acc_pieces(planner, item, href, V):
    import face3d
    hm = _acc_mesh(planner, item["mesh"]) if item else None
    if not (hm and hm.v and hm.uv):
        raise ValueError("its mesh isn't in the game")
    anchors = _acc_anchors(_acc_mesh(planner, item["mask"])) if item.get("mask") else None
    moved = acc_bind(hm.v, anchors, href.v, V) if len(V) == len(href.v) else [list(p) for p in hm.v]
    mats, first = {}, None
    for g, (tex, blend, alpha, rgb) in item["mats"].items():
        name = tex or "plain:%02x%02x%02x%02x" % (*(max(0, min(255, round(255 * c))) for c in rgb), max(0, min(255, round(255 * alpha))))
        mats[g.lower()] = (name, bool(blend), 0, False, "")
        first = first or name
    mesh = face3d.hair_json(hm, planner.__dict__.get("_turns"), mats, first, reshape=lambda v: moved)
    out = []
    for t, piece in [(first, mesh)] + mesh.pop("more", []):
        if not piece.get("tri"):
            continue
        tid = _acc_tex(planner, t)
        if tid:
            out.append({"mesh": piece, "tex": tid, "acc": True})
    return out


def _acc_tex(planner, name):
    """A texture id for the page: the game's own texture, or a plain colour ("plain:rrggbbaa")."""
    import face3d
    if name.startswith("plain:"):
        rgba = bytes.fromhex(name[6:])
        return planner._tid("h", "acc-plain-" + name[6:]) if planner._png(planner._tid("h", "acc-plain-" + name[6:]), lambda: (4, 4, 0, rgba * 16)) else None
    idx = _acc_index(planner)["tex"]

    def get(key):
        loc = idx.get(key)
        return face3d.read_res(*loc) if loc else planner.install.get("tex", key)
    tid = planner._tid("h", name)
    return tid if planner._png(tid, lambda: planner.tex._load(name, face3d.TEXTURE_SIZE, decode=False, get=get)) else None


SLIDER = r"uumod[a-z]{3,40}"
NOT_FITTED = ("uumodfat", "uumodteethonly", "uumodeyelashbigsmall", "uumodpinchorpullface", "uumodunderneckupdown")
# (0.63) the game's own range: every Create-a-Sim slider record in Skins.package ("facemodifier") has positivelimit 1.5
# and negativelimit -1.5, past the -1..1 the sliders were held to before. And the face templates Create-a-Sim starts
# from (face3d.ARCH, less the alien), each 0..1, mixed in as a Sim's face mixes them (face3d's project).
SLIDER_LIMIT = 1.5
TEMPLATES = ("Heart", "Cara", "Caus", "Cban", "Ccel", "Ceth", "Cind", "Cino", "Cmas", "Cmay", "Cmed", "Cper", "Cpla", "Cpol", "Csla", "Cteu",
             "Eafr", "Easi", "Ecer", "Eeas", "Eelf", "Eeng", "Emed", "Erus", "Este", "Etge")


def _fit_value(k, x):
    return round(_num(x, 0, 1), 4) if k in TEMPLATES else round(_num(x, -SLIDER_LIMIT, SLIDER_LIMIT), 4)


PHOTO_AGES = {"Child": 1, "Teen": 2, "Adult": 3, "Elder": 4}   # (0.67, B11: the ages a photo can show; young adults use the adult head)
PHOTO_OPTIONAL = ("makeup", "acc", "hshape", "body")   # (0.72c: a photo Sim's extras that hang on the game's tables; see Scenes.photo_sims)
PHOTO_SPEC = 2   # (0.64) the photo Sim format: 2 = slider values in Create-a-Sim's units and sign, drawn by the game's formula
# (0.64) New photo Sims fitted on the game's own face model (photo_fit) rather than the tracker's (photo_fit_tracker), and
# older ones moved to it. On since 0.64b (owner, 8 Dec), so the face Studio draws is one the game can make. Measured on
# the ten portraits at the switch, three seeds: SFace 0.267 -> 0.262, FaceNet 0.268 -> 0.256 (the tracker's model draws faces the
# game can't, such as ears up to twice Ear Size's reach); studio/STAGE_LEDGER.md tracks it being won back.
# S2T_STUDIO_GAME_FACES=0 brings back the 0.63 fit, for measuring only.
PHOTO_GAME_MODEL = os.environ.get("S2T_STUDIO_GAME_FACES", "1") != "0"
# (0.67, B3) The photo fit's prior from real Sims (photo_fit's prior): 0 is off. S2T_STUDIO_PRIOR sets it for measuring.
PHOTO_PRIOR = float(os.environ.get("S2T_STUDIO_PRIOR", "0") or 0)
PHOTO_RIDGE = float(os.environ.get("S2T_STUDIO_RIDGE", "0.02") or 0.02)   # (the plain hold, against the points' average weight)
_PRIOR = {}


def _face_prior():
    """{sex: {slider name: [mean, sd]}} from face_prior.json (tools/make_face_prior.py), read once; {} if missing."""
    if "d" not in _PRIOR:
        try:
            with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "face_prior.json"), encoding="utf-8") as f:
                _PRIOR["d"] = {s: v["sliders"] for s, v in json.load(f)["sexes"].items()}
        except (OSError, ValueError, KeyError, TypeError):
            _PRIOR["d"] = {}
    return _PRIOR["d"]


def _photo_spec(v):
    """A photo Sim as the page sends it: {name, sex, fit {slider: -1..1}, tone 1-4, eye, brow, hair}."""
    v = _dict(v, ("name", "sex", "fit", "tone", "eye", "brow", "hair", "beard", "style", "sname", "outfit", "oname", "photo", "photos", "pick", "strength", "made", "id", "v", "tried", "age", "hshape", "makeup", "acc", "sims", "body", "fmt", "skin", "eyeg", "hairg", "cmk", "codes", "marks", "look", "agel", "xs"), "photo Sim")
    fit = v.get("fit") or {}
    if not isinstance(fit, dict) or len(fit) > 100 or any(not isinstance(k, str) or not (re.fullmatch(SLIDER, k) or k in TEMPLATES) for k in fit):
        raise Bad("that photo Sim's face isn't what the Studio writes")
    if v.get("sex") not in ("f", "m") or type(v.get("tone")) is not int or v.get("tone") not in (1, 2, 3, 4) or v.get("eye") not in PHOTO_EYES \
            or v.get("brow") not in PHOTO_BROWS or v.get("hair") not in PHOTO_HAIR or v.get("beard", "") not in PHOTO_BEARDS:
        raise Bad("that photo Sim isn't what the Studio writes")
    name = re.sub(r"[\x00-\x1f\x7f]+", " ", v.get("name") if isinstance(v.get("name"), str) else "").strip()[:60]
    return {"name": name or "A photo Sim", "sex": v["sex"], "fit": {k: _fit_value(k, x) for k, x in fit.items()},
            "tone": v["tone"], "eye": v["eye"], "brow": v["brow"], "hair": v["hair"], "beard": v.get("beard", ""),
            "style": _text(v.get("style"), 17, WEAR_KEY), "sname": _text(v.get("sname"), 120),   # (0.48: a hairstyle of the game's or Downloads', by its key)
            "outfit": _text(v.get("outfit"), 17, WEAR_KEY), "oname": _text(v.get("oname"), 120),   # (0.50: their everyday clothes, by key)
            "photo": _text(v.get("photo"), 16, r"[0-9a-f]{16}"),   # (0.49: the photo, only if the player chose to keep it: a picture in studio/pictures)
            "pick": int(_num(v.get("pick", 0), 0, 9)), "strength": _num(v.get("strength", 1.5), 0.5, 2),   # (0.49: which face in it, and how closely it was followed)
            **({"age": v["age"]} if v.get("age") in PHOTO_AGES and v["age"] != "Adult" else {}),   # (0.67, B11: the photo's age, which the scene shows them at first)
            **({"hshape": _hair_shape(v["hshape"])} if v.get("hshape") and v.get("style") else {}),   # (0.67, D3: their hairstyle made to the photo)
            **({"makeup": _photo_makeup(v["makeup"])} if v.get("makeup") else {}),   # (0.70, B7: the game's make-up, by kind)
            **({"acc": _photo_acc(v["acc"])} if v.get("acc") else {}),   # (0.70c, B8: the game's glasses and jewellery, by menu)
            **({"sims": True} if v.get("sims") is True else {}),   # (0.71, B4: made with the Sims-style face ticked)
            **({"body": v["body"]} if v.get("body") in PHOTO_BODIES else {}),   # (0.72, B6: fit or fat, as the game's Body Flags)
            **({"agel": v["agel"]} if v.get("agel") in PHOTO_AGE_LINES else {}),   # (Phase 4b, item 12: the game's age lines, light to strong)
            **({"xs": _extra_shape(v["xs"])} if v.get("xs") else {}),   # (Phase 4b, 2b: the extra shape beyond the sliders)
            "v": PHOTO_SPEC if v.get("v") == PHOTO_SPEC else 1,   # (0.64: 2 = the fit in the game's own units and sign; 1 = before)
            **({"tried": PHOTO_SPEC} if v.get("tried") == PHOTO_SPEC and v.get("v") != PHOTO_SPEC else {}),   # (0.64: couldn't be moved; not tried again)
            **_photo_custom(v),   # (phase 2: custom skins, colours and make-up, by GUID; format 2)
            **({"codes": _photo_codes(v["codes"])} if v.get("codes") else {}),
            **({"look": _photo_look(v["look"])} if v.get("look") else {}),   # (13 Dec 2026: what the photo showed, for things made to it later)   # (phase 2: the photo's colours, for Check for closer matches without it)
            **({"marks": _photo_marks(v["marks"])} if v.get("marks") else {}),   # (phase 2, 2.5: skin marks from the photo)
            **({"photos": _photo_more(v["photos"])} if v.get("photos") else {})}   # (13 Dec 2026: more photos from other angles, if kept)


PHOTO_ANGLES = ("front", "angled", "side", "back")
EXTRA_PLACES = 600   # (Phase 4b, 2b: at most this many places in an extra shape: the face model has 468 points)
EXTRA_SHAPE_IN_GAME = False   # (written by Put in the game only after a test on the Legacy copy: it loads, ages, a baby
#                              inherits it by region, and a Create-a-Sim slider edit keeps it)


def extra_list(s):
    """(Phase 4b, 2b) A photo Sim's extra shape as kept (base64 of little-endian 16-bit numbers, five a place: u and
    v in ten-thousandths, then x, y and z in hundredths of a millimetre; short enough to go in a picture's address)
    as [[u, v, x, y, z]] (metres); Bad if it isn't one."""
    import face3d
    bad = Bad("that photo Sim isn't what the Studio writes")
    try:
        raw = base64.b64decode(s.encode("ascii"), validate=True) if isinstance(s, str) and len(s) <= EXTRA_PLACES * 14 else None
    except (ValueError, UnicodeEncodeError):
        raw = None
    if not raw or len(raw) % 10:
        raise bad
    out = []
    for k in range(0, len(raw), 10):
        u, v, x, y, z = struct.unpack_from("<HHhhh", raw, k)
        if u > 10000 or v > 10000 or max(abs(x), abs(y), abs(z)) > face3d.EXTRA_MAX * 1e5 + 0.5:
            raise bad
        out.append([u / 1e4, v / 1e4, x / 1e5, y / 1e5, z / 1e5])
    if len(out) > EXTRA_PLACES:
        raise bad
    return out


def extra_text(xs):
    """extra_list's other way round."""
    return base64.b64encode(b"".join(struct.pack("<HHhhh", round(c[0] * 1e4), round(c[1] * 1e4), *(round(x * 1e5) for x in c[2:])) for c in xs)).decode("ascii")


def _extra_shape(v):
    """(Phase 4b, 2b) A photo Sim's extra shape (face3d.EXTRA_SPREAD) as kept, checked (see extra_list)."""
    extra_list(v)
    return v


def photo_extra(planner, sex, age, rows, deltas, xs=None, gain=1.0, wz=0.3, spread=0.025):
    """(Phase 4b, 2b) The next extra shape: what the sliders leave off at each face point (deltas: per row, metres in
    the head's own axes, as the page's draw-compare-adjust rounds see it), times gain, added to the shape so far (xs),
    smoothed over its neighbours on the face's texture (a Gaussian of `spread`), depth counted wz as much (the photo's
    is a guess), each move held within face3d.EXTRA_MAX. Only for adult heads: the average person the moves are read
    against is an adult's."""
    import face3d
    gf = planner.game_faces()
    if gf is None:
        raise Bad("the game's face sliders aren't read yet")
    st = gf.stages.get("3|%d|0|0" % (1 if sex == "f" else 0))
    if not st:
        raise Bad("the game's face sliders aren't read yet")
    uvs = st["uv"]
    have = {face3d._key(c[0], c[1]): c[2:] for c in (xs or ())}
    pts = []
    for v, d in zip(rows, deltas):
        if not (isinstance(v, int) and 0 <= v < len(uvs)) or not (isinstance(d, list) and len(d) == 3):
            raise Bad("those face points aren't what the Studio sends")
        u, w = uvs[v]
        was = have.get(face3d._key(u, w), (0.0, 0.0, 0.0))
        step = (_num(d[0], -0.05, 0.05), wz * _num(d[1], -0.05, 0.05), _num(d[2], -0.05, 0.05))
        pts.append((u, w, [was[i] + gain * step[i] for i in range(3)]))
    s2, out = 2 * spread ** 2, []
    for u, w, _ in pts:
        sw, acc = 0.0, [0.0, 0.0, 0.0]
        for u2, w2, m in pts:
            d2 = (u - u2) ** 2 + (w - w2) ** 2
            if d2 < 9 * spread ** 2:
                g = math.exp(-d2 / s2)
                sw += g
                for i in range(3):
                    acc[i] += g * m[i]
        m = [a / sw for a in acc]
        size = math.sqrt(sum(x * x for x in m))
        if size > face3d.EXTRA_MAX:
            m = [x * face3d.EXTRA_MAX / size for x in m]
        out.append([round(u, 4), round(w, 4)] + [round(x, 5) for x in m])
    return extra_text(out)


def _photo_more(v):
    """(13 Dec 2026) A photo Sim's other kept photos: up to five {photo: picture id, kind, yaw in radians}."""
    if not isinstance(v, list) or len(v) > 5:
        raise Bad("that photo Sim isn't what the Studio writes")
    out = []
    for x in v:
        if not isinstance(x, dict) or not isinstance(x.get("photo"), str) or not re.fullmatch(r"[0-9a-f]{16}", x["photo"]) or x.get("kind") not in PHOTO_ANGLES:
            raise Bad("that photo Sim isn't what the Studio writes")
        out.append({"photo": x["photo"], "kind": x["kind"], "yaw": round(_num(x.get("yaw", 0), -3.2, 3.2), 3)})
    return out


# (Phase 2, 2.1) The photo Sim format. 1: only the game's own tables (tone 1-4, the game's eye and hair colours, make-up
# from makeup.json). 2: also custom content and Studio-made items, each by its GUID ("family"), always beside a game
# value to fall back on (tone, eye, hair stay required), so a Sim whose custom item has gone still opens as before:
#   skin   a custom skin tone (its face and body textures; tone is the game's nearest);
#   eyeg   a custom eye colour; hairg: a custom hair colour (the hairstyle in it, and the genes children inherit);
#   cmk    custom make-up, brows and facial hair, {kind: family}, kinds as face3d.OVERLAY_KINDS (one each).
# A Sim without any of them is written exactly as before (no "fmt"), so older photo Sims open and save unchanged.
PHOTO_FORMAT = 2
PHOTO_CUSTOM_KINDS = ("lipstick", "blush", "eyeshadow", "eyeliner", "brows", "beard", "stubble")
_GUID = r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"
_GAME_GUID = r"0000000[0-6]-0000-0000-0000-000000000000"


def _photo_custom(v):
    """The format-2 fields of a photo Sim, checked ({} when it has none)."""
    out = {}
    for k in ("skin", "eyeg", "hairg"):
        x = v.get(k)
        if x in (None, ""):
            continue
        if not isinstance(x, str) or not re.fullmatch(_GUID, x) or re.fullmatch(_GAME_GUID, x):
            raise Bad("that photo Sim isn't what the Studio writes")
        out[k] = x
    cmk = v.get("cmk")
    if cmk not in (None, {}):
        if not isinstance(cmk, dict) or len(cmk) > len(PHOTO_CUSTOM_KINDS) \
                or any(k not in PHOTO_CUSTOM_KINDS or not isinstance(x, str) or not re.fullmatch(_GUID, x) for k, x in cmk.items()):
            raise Bad("that photo Sim isn't what the Studio writes")
        out["cmk"] = dict(sorted(cmk.items()))
    if out or v.get("fmt") == PHOTO_FORMAT:
        if v.get("fmt") not in (None, 1, PHOTO_FORMAT):
            raise Bad("that photo Sim isn't what the Studio writes")
        if out:
            out["fmt"] = PHOTO_FORMAT
    elif v.get("fmt") not in (None, 1):
        raise Bad("that photo Sim isn't what the Studio writes")
    return out


def _photo_codes(v):
    """(Phase 2, 2.3) The colours read from a photo Sim's photo ({"skin", "eye", "hair": "#rrggbb"}), checked: kept so
    Check for closer matches can still compare colours when the photo itself wasn't kept."""
    if not isinstance(v, dict) or not v or any(k not in ("skin", "eye", "hair") or not isinstance(x, str) or not re.fullmatch(r"#[0-9a-f]{6}", x) for k, x in v.items()):
        raise Bad("that photo Sim isn't what the Studio writes")
    return dict(sorted(v.items()))


# (13 Dec 2026) What a photo Sim's photos showed, kept so things made to the photo later (a skin, a hairstyle, marks
# in the game) can be made from a saved Sim whose photos weren't kept:
#   v      1
#   skin   each face area's colour ({area: "#rrggbb"}, the area reader's nine)
#   cast   the light's colour as the reader saw it ([r, g, b] near 1), when one was read
#   hair   the hair outline seen in each photo: [{turn, grid: 64 x 64 bits as base64}], at most six
PHOTO_LOOK_AREAS = ("forehead", "foreheadL", "foreheadR", "underL", "underR", "cheekL", "cheekR", "nose", "chin")


def _grid_ok(g):
    """A hair outline as the page keeps it: base64 of HAIR_GRID x HAIR_GRID bits."""
    if not isinstance(g, str) or len(g) > 800:
        return False
    try:
        return len(base64.b64decode(g, validate=True)) == HAIR_GRID * HAIR_GRID // 8
    except ValueError:
        return False


def _photo_look(v):
    bad = Bad("that photo Sim isn't what the Studio writes")
    if not isinstance(v, dict) or v.get("v") != 1 or set(v) - {"v", "skin", "cast", "hair"}:
        raise bad
    out = {"v": 1}
    skin = v.get("skin")
    if skin is not None:
        if not isinstance(skin, dict) or any(k not in PHOTO_LOOK_AREAS or not isinstance(x, str) or not re.fullmatch(r"#[0-9a-f]{6}", x) for k, x in skin.items()):
            raise bad
        out["skin"] = dict(sorted(skin.items()))
    cast = v.get("cast")
    if cast is not None:
        if not isinstance(cast, list) or len(cast) != 3:
            raise bad
        out["cast"] = [round(_num(x, 0.3, 3), 3) for x in cast]
    hair = v.get("hair")
    if hair is not None:
        if not isinstance(hair, list) or len(hair) > 6:
            raise bad
        out["hair"] = []
        for x in hair:
            g = x.get("grid") if isinstance(x, dict) else None
            if not isinstance(g, str) or set(x) - {"turn", "grid", "fit"} or not _grid_ok(g):
                raise bad
            one = {"turn": round(_num(x.get("turn", 0), -3.2, 3.2), 3), "grid": g}
            fit = x.get("fit")
            if fit is not None:   # (Phase 4b group 4: the server's way round, for making a hairstyle to it)
                if not isinstance(fit, dict) or set(fit) != {"hair", "known", "box", "turn", "mid"} or not _grid_ok(fit["hair"]) \
                        or not _grid_ok(fit["known"]) or not isinstance(fit["box"], list) or len(fit["box"]) != 4 \
                        or not isinstance(fit["mid"], list) or len(fit["mid"]) != 2:
                    raise bad
                box = [round(_num(b, -1, 3), 4) for b in fit["box"]]
                if not (box[0] < box[1] and box[2] < box[3]):
                    raise bad
                one["fit"] = {"hair": fit["hair"], "known": fit["known"], "box": box, "turn": round(_num(fit["turn"], -3.2, 3.2), 3),
                              "mid": [round(_num(m, -1, 1), 4) for m in fit["mid"]]}
            out["hair"].append(one)
    return out


# (Phase 2, 2.5) Skin marks found on a photo (moles, freckles, scars, birthmarks), placed on the head's texture by the
# page (scene.js skinMarks / marksOnHead) and drawn as one face layer over the skin, under the eyes and make-up. Each:
#   k  kind; u, v  its middle on the face texture (0-1, as the head's UVs); r  its short radius (texture widths);
#   e  how many times longer than wide (1 round; a scar's long thin line up to 12); t  its turn (radians);
#   c  colour "#rrggbb"; a  how strongly it shows (0-1); n  freckles in a patch (freckles only); off  turned off.
# Kept with the photo Sim; nothing goes into the game until the owner's face overlay test (Phase 1.6) picks the route.
# (16 Dec 2026) "undereye": the colour under one eye (dark circles), a wide soft patch whose edge fades over its whole
# size rather than a mark's narrow soft edge; placed by the page under each eye (scene.js underEyeMarks), from the photo
# or chosen by hand, and goes into the game with the other marks as part of the face details.
MARK_KINDS = ("mole", "freckles", "scar", "birthmark", "undereye")
MARKS_MAX = 40
MARKS_SIZE = 512   # (the layer's side: a mole of 2 mm is 2-3 texels, as the game's own face texture at 1,024 shows it)


def _photo_marks(v):
    """A photo Sim's skin marks, checked and rounded (see MARK_KINDS)."""
    if not isinstance(v, list) or len(v) > MARKS_MAX:
        raise Bad("that photo Sim isn't what the Studio writes")
    out = []
    for m in v:
        if not isinstance(m, dict) or set(m) - {"k", "u", "v", "r", "e", "t", "c", "a", "n", "off", "where"} or m.get("k") not in MARK_KINDS \
                or not re.fullmatch(r"[a-z ]{0,40}", m.get("where", "")) \
                or not isinstance(m.get("c"), str) or not re.fullmatch(r"#[0-9a-f]{6}", m["c"]) or m.get("off") not in (None, True):
            raise Bad("that photo Sim isn't what the Studio writes")
        x = {"k": m["k"], "u": round(_num(m.get("u"), 0, 1), 4), "v": round(_num(m.get("v"), 0, 1), 4), "r": round(_num(m.get("r"), 0.0005, 0.08), 5),
             "e": round(_num(m.get("e", 1), 1, 12), 2), "t": round(_num(m.get("t", 0), -3.1416, 3.1416), 3), "c": m["c"], "a": round(_num(m.get("a", 0.6), 0, 1), 3)}
        if m["k"] == "freckles":
            x["n"] = int(_num(m.get("n", 12), 1, 80))
        if m.get("where"):
            x["where"] = m["where"]
        if m.get("off"):
            x["off"] = True
        out.append(x)
    return out


def marks_layer(planner, marks, size=MARKS_SIZE):
    """(Phase 2, 2.5) The face layer for a photo Sim's skin marks that are on: its picture id (painted by the page over
    the skin, as the game paints its face layers), or None when none is on. The same marks always give the same id
    and picture (freckles are scattered by a seed from their own place)."""
    import random
    import zlib as _z
    on = [{k: x for k, x in m.items() if k != "where"} for m in marks or () if not m.get("off")]
    if not on:
        return None
    tid = "t-s2tmarks-%08x" % _z.crc32(json.dumps(on, sort_keys=True).encode())

    def paint():
        px = bytearray(size * size * 4)

        def spot(cx, cy, rx, ry, turn, rgb, alpha, soft=False):
            cs, sn = math.cos(turn), math.sin(turn)
            reach = max(rx, ry) + 1.5
            for y in range(max(0, int(cy - reach)), min(size, int(cy + reach) + 2)):
                for x in range(max(0, int(cx - reach)), min(size, int(cx + reach) + 2)):
                    dx, dy = x + 0.5 - cx, y + 0.5 - cy
                    d = math.hypot((dx * cs + dy * sn) / max(rx, 0.5), (-dx * sn + dy * cs) / max(ry, 0.5))
                    if soft:   # (under the eyes: strongest in the middle, fading to nothing at the edge)
                        w = alpha * (max(0.0, 1.0 - d) ** 2) * (3 - 2 * max(0.0, 1.0 - d)) if d < 1 else 0.0
                    else:
                        w = alpha * min(1.0, max(0.0, (1.0 - d) / 0.4))   # (a soft edge, as a real mark's)
                    if w <= 0:
                        continue
                    o = 4 * (y * size + x)
                    a0 = px[o + 3] / 255
                    a1 = w + a0 * (1 - w)
                    for k in range(3):
                        px[o + k] = int(round((rgb[k] * w + px[o + k] * a0 * (1 - w)) / a1)) if a1 > 0 else 0
                    px[o + 3] = int(round(a1 * 255))
        for m in on:
            rgb = [int(m["c"][i:i + 2], 16) for i in (1, 3, 5)]
            cx, cy, r = m["u"] * size, m["v"] * size, m["r"] * size
            if m["k"] == "freckles":   # (a patch of small dots, scattered the same way every time)
                rnd = random.Random(int(m["u"] * 1e4) * 10007 + int(m["v"] * 1e4))
                for _ in range(m.get("n", 12)):
                    ang, dist = rnd.uniform(0, 2 * math.pi), r * math.sqrt(rnd.random())
                    dr = max(0.6, r * rnd.uniform(0.06, 0.12))
                    spot(cx + dist * math.cos(ang) * m["e"], cy + dist * math.sin(ang), dr, dr, 0, rgb, m["a"] * rnd.uniform(0.6, 1.0))
            else:
                spot(cx, cy, r * m["e"], r, m["t"], rgb, m["a"], m["k"] == "undereye")
        return (size, size, 0, bytes(px))
    return tid if planner._png(tid, paint) else None


def _hair_shape(v):
    """(0.67, D3) A stored hair shape (hair_reshape's), checked: 1 + 2 * HAIR_SHAPE_K numbers, each -0.5..0.5."""
    if not isinstance(v, list) or len(v) != 1 + 2 * HAIR_SHAPE_K or any(type(x) not in (int, float) or not -0.5 <= x <= 0.5 for x in v):
        raise Bad("that photo Sim isn't what the Studio writes")
    return [round(float(x), 4) for x in v]


def _photo_names(spec, age, planner=None):
    """The face's texture layers at a life stage (skin, eyes, brows), named as Babies' children's are. planner (phase
    2): to draw format 2's custom skin, eye colour, make-up, brows and facial hair, each found through the index;
    any it can't find is drawn as the game's value beside it (the tone, eye and the game's make-up)."""
    import face3d
    fp = face3d.HEAD_PFX[age] if age in (0, 1, 5) else face3d.HEAD_PFX[age] + spec["sex"]
    fp = "af" if fp == "tf" else fp   # (the game has no teen-girl skin: it uses the adult one)
    beard = ["%s-%s" % (spec["beard"], "grey" if age == 4 else spec["hair"])] if spec.get("beard") and spec["sex"] == "m" and age in (3, 4) else []   # (the game's order: skin, eyes, stubble or beard, brows)
    # (0.70, B7) make-up in the game's layer order (blush 20, eyeshadow 30, eyeliner 40, under facial hair at 60-70;
    # lipstick 90, over it), at the ages the game offers each item (children to elders)
    table, ages = photo_makeup(), {1: "child", 2: "teen", 3: "adult", 4: "elder"}
    mk = sorted((table[k][t]["layer"], t) for k, t in (spec.get("makeup") or {}).items() if k in table and t in table[k] and ages.get(age) in table[k][t]["ages"])
    skin, eye = "%sface-s%d" % (fp, spec["tone"]), "uuface-eye-" + spec["eye"]
    brow = "uuface-brow%s-%s" % (spec["brow"], "grey" if age == 4 else spec["hair"])
    if planner is not None and spec.get("fmt") == PHOTO_FORMAT:
        sex = spec["sex"]
        skin = (planner.skin_face(spec["skin"], age, sex) if spec.get("skin") else None) or skin
        got = planner.overlay_layer(spec["eyeg"], age, sex) if spec.get("eyeg") else None
        eye = got[0] if got and got[1] == "eye" else eye
        cmk = spec.get("cmk") or {}
        kinds = {"blush", "eyeshadow", "eyeliner", "lipstick"}
        for kind, fam in cmk.items():
            got = planner.overlay_layer(fam, age, sex) if age in (1, 2, 3, 4) else None
            if not got:
                continue
            if kind == "brows":
                brow = got[0]
            elif kind in ("beard", "stubble"):
                if sex == "m" and age in (3, 4):
                    beard = [got[0]]
            elif kind in kinds:
                mk = [x for x in mk if not (table.get(kind) and x[1] in table[kind])] + [(got[2] or {"blush": 20, "eyeshadow": 30, "eyeliner": 40, "lipstick": 90}[kind], got[0])]
        mk.sort(key=lambda x: x[0])
    if spec.get("agel") in PHOTO_AGE_LINES and age in (3, 4):   # (Phase 4b, item 12; held lighter, as they go in the game)
        mk = sorted(mk + [(60, age_lines_name(planner, spec["agel"]))], key=lambda x: x[0])
    under, over = [t for l, t in mk if l < 60], [t for l, t in mk if l >= 60]
    return [skin, eye] + under + beard + over + [brow]


# (Phase 4b, item 12) Age lines: the game's own three age-line pictures (uuface_aging1-3: one picture at about 0.37,
# 0.71 and 1 times aging3's strength, a dark brown, mean alpha up to 0.17 round the eyes, peak 0.8; research R5), drawn
# at their own layer (60) on adults and elders. Chosen by the player: read from the photo they told a person in their
# twenties from one over 60 only 61-68% of the time on FairFace (STAGE_LEDGER), too weakly to set.
PHOTO_AGE_LINES = (1, 2, 3)
# Age lines are held to half the game's own strength wherever Studio draws them and in face details (Sitting A, 16 Dec:
# the game's picture, worn at full strength in the blush place, gave an adult deep elder wrinkles). The game offers its
# own only to young adults and elders, on an elder skin that already carries faint creases; face details are worn
# from adult on, on smoother skin. So Strong is now between the game's aging1 and aging2, Light far below aging1
# (R5: the three are one picture at x0.37, x0.71 and x1). Judged in the game before AGE_LINES_IN_GAME goes on.
AGE_LINES_HELD = 0.5
AGE_LINES_IN_GAME = True   # (switched on in 8.06 after the short sitting on the Legacy copy, 16 Dec 2026: a saved adult
#                           wore Medium lines at AGE_LINES_HELD, clear but moderate; they go in as part of face details)
# (Phase 4b, 2b) Face details: a photo Sim's skin marks and age lines made as one make-up item of their own, a copy
# of the game's first blush with their picture in place of its texture (layer 20: over the skin, under the eyes and
# make-up; children to elders, so an adult's age lines show too, which the game's own age lines don't). Put in the
# game makes it (recorded, with Undo and sharing) and the saved Sim wears it in the blush place. Off until a test on
# the Legacy copy: it loads, Create-a-Sim lists it and shows it at every age, and a saved Sim wears it. Switched on in
# 8.06: Sitting A (16 Dec 2026) saw it listed and worn at adult and elder, the short sitting a saved Sim wearing it on load.
DETAILS_IN_GAME = True


def _held(layer):
    """(w, h, RGBA) of a game age-line picture with its alpha held to AGE_LINES_HELD."""
    w, h, px = layer
    px = bytearray(px)
    px[3::4] = bytes(int(round(a * AGE_LINES_HELD)) for a in px[3::4])
    return w, h, bytes(px)


def age_lines_name(planner, step):
    """The face layer name for a photo Sim's age lines at step 1-3: the game's picture held to AGE_LINES_HELD, painted
    by Studio (face3d's made_layers). Without a planner (nothing drawn), the game's own name."""
    game = "uuface-aging%d" % step
    if planner is None:
        return game
    name = "s2t-agel%d-held%02d" % (step, round(AGE_LINES_HELD * 100))

    def paint(size):
        got = planner.tex.rgba(game, size)
        if not got:
            return None
        w, h, px = _held(got)
        return w, h, 0, px
    planner.__dict__.setdefault("made_layers", {})[name] = paint
    return name


def _details_base(src):
    """The game blush a photo Sim's face details are copied from: the plainest (shortest name, then key: the base
    game's "uuface_makeup") that the writer can make and that every skin tone wears (some of the game's blushes are
    made for one tone only, and some are face paint)."""
    from studio import cc_check, makeup
    items = src.items()
    for key in sorted(items, key=lambda k: (len(str(items[k][1].get("name", ""))), k)):
        props = items[key][1]
        if (makeup.kind_of(props) or {}).get("what") == "blush" and props.get("skintone") == cc_check.ZERO_GUID:
            try:
                makeup.plan(src, key)
            except makeup.MakeupError:
                continue
            return key
    return None


def _over(px, w, h, layer):
    """Lays (lw, lh, RGBA) over px (w by h, straight alpha), scaled to w by h by nearest texel."""
    lw, lh, lp = layer
    for y in range(h):
        sy = y * lh // h
        for x in range(w):
            o, s = 4 * (y * w + x), 4 * (sy * lw + x * lw // w)
            a1 = lp[s + 3] / 255
            if a1 <= 0:
                continue
            a0 = px[o + 3] / 255
            a = a1 + a0 * (1 - a1)
            for k in range(3):
                px[o + k] = int(round((lp[s + k] * a1 + px[o + k] * a0 * (1 - a1)) / a))
            px[o + 3] = int(round(a * 255))


def _has_details(spec):
    """Whether a photo Sim has face details to put in: a mark that's on, or age lines."""
    return any(not m.get("off") for m in spec.get("marks") or ()) or spec.get("agel") in PHOTO_AGE_LINES


def face_details(planner, src, spec):
    """(key of the game blush, (w, h, RGBA)) of a photo Sim's face details: age lines (the game's own picture), then
    the skin marks that are on; None when there are none. Raises makeup.MakeupError when the game's parts can't be
    read."""
    from studio import makeup
    marks = [m for m in spec.get("marks") or () if not m.get("off")]
    lines = spec.get("agel") if spec.get("agel") in PHOTO_AGE_LINES else None
    if not _has_details(spec):
        return None
    key = _details_base(src)
    if key is None:
        raise makeup.MakeupError("the game's blush couldn't be read")
    got = src.texture(makeup.plan(src, key)["texture"])
    if got is None:
        raise makeup.MakeupError("the game's blush picture couldn't be read")
    w, h = got[0], got[1]
    px = bytearray(w * h * 4)
    if lines:
        age = src.texture("uuface-aging%d" % lines)
        if age is None:
            raise makeup.MakeupError("the game's age lines couldn't be read")
        _over(px, w, h, _held(age))
    if marks:
        tid = marks_layer(planner, marks)
        data = planner.pngs.get(tid) if tid else None
        if not data:
            raise makeup.MakeupError("the skin marks couldn't be drawn")
        mw, mh, fmt = struct.unpack_from("<3I", data, 4)
        _over(px, w, h, (mw, mh, data[16:]))
    return key, (w, h, bytes(px))


def _details_spec(spec):
    """A photo Sim's spec as it goes into the game: age lines left out until they're switched on (Sitting A, 16 Dec:
    with face details on they went in anyway, at full strength, so an adult showed deep elder lines)."""
    return spec if AGE_LINES_IN_GAME else {k: v for k, v in spec.items() if k != "agel"}


def details_label(spec):
    return re.sub(r" {2,}", " ", re.sub(r"[^A-Za-z0-9 _-]+", " ", "Face details %s" % (spec.get("name") or ""))).strip()[:40].strip()


def photo_details_check(h, sc, body):
    """(Phase 4b, 2b) A photo Sim's face details made and checked as Put in the game would, but not saved: {"ok",
    "problems", "size", "name", "family"}, {"none": True} when they have no marks or age lines, or {"error"}."""
    from studio import cc_check, dbpf_write, makeup
    sid = body.get("id")
    if not isinstance(sid, str) or not re.fullmatch(r"[0-9a-f]{16}", sid):
        raise Bad("bad request")
    spec = next((x for x in sc.photo_sims()["sims"] if x["id"] == sid), None)
    if spec is None:
        raise Bad("that photo Sim isn't one the Studio knows")
    got = _make_ready(h, sc, body.get("hood", ""), "check it")
    if isinstance(got, dict):
        return got
    planner, install, made = got
    src = _makeup_source(planner, install)
    try:
        det = face_details(planner, src, _details_spec(spec))
        if det is None:
            return {"none": True}
        res = makeup.make(src, det[0], None, details_label(spec), small=True, pixels=det[1])
    except makeup.MakeupError as e:
        return {"error": "Couldn't check it: %s." % e}
    raw = dbpf_write.package_bytes(res["resources"])
    rep = cc_check.check(raw, _saved_sim_world(install, made.downloads))
    return {"ok": rep.ok, "problems": rep.problems[:5], "size": len(raw), "name": res["name"], "family": res["family"]}


def _details_into_game(planner, install, made, spec):
    """Put in the game's own step for face details: made (or the same file found already made). (family, the file
    name if it was made just now, else None), or (None, None) when there are none. Raises makeup.MakeupError or
    dbpf_write.Refused."""
    from studio import dbpf_write, makeup
    if not _has_details(spec):   # (8.06: nothing to make, so the game's make-up isn't read for it)
        return None, None
    src = _makeup_source(planner, install)
    det = face_details(planner, src, spec)
    if det is None:
        return None, None
    title = details_label(spec)
    res = makeup.make(src, det[0], None, title, small=True, pixels=det[1])
    raw = dbpf_write.package_bytes(res["resources"])
    digest = hashlib.sha256(raw).hexdigest()
    live = [r for r in made.manifest()["made"] if not r.get("undone") and os.path.isfile(os.path.join(made.folder, r["file"]))]
    new = None
    if not any(r.get("sha256") == digest for r in live):
        stem, n = "Sims 2 Tracker %s" % title, 2
        while os.path.lexists(os.path.join(made.folder, stem + ".package")):
            stem, n = "Sims 2 Tracker %s %d" % (title, n), n + 1
        new = made.save(stem, raw, _saved_sim_world(install, made.downloads), "the face details “%s”" % title, kind="makeup", full_colour=False)["file"]
    return res["family"], new


PHOTO_BODIES = {"fit": 0x10, "fat": 0x1}   # (0.72, B6) the Body Flags bits a photo Sim's body shape stands for (face3d.body_shape)


def photo_parent(spec, age=None, planner=None):
    """(0.68) A photo Sim as a parent record, the shape face3d.Planner.parent gives: no stored faces, so each age's
    and sex's face is made by the game's own formula from their sliders (GameFaces), as the game replays
    Create-a-Sim on every stage head when it saves a Sim. age: the life stage drawn (4: their elder skin)."""
    game_fit = spec.get("v") == PHOTO_SPEC   # (0.64: in the game's own units; older ones in the tracker's)
    return {"sex": spec["sex"], "shapes": None, "fit": None if game_fit else dict(spec["fit"]), "own": None, "file": None,
            "game": dict(spec["fit"]) if game_fit else None, "extra": extra_list(spec["xs"]) if game_fit and spec.get("xs") else None,
            "faces": {a: _photo_names(spec, a, planner) for a in (0, 1, 2, 3, 4, 5)}, "tex": _photo_names(spec, 4 if age == 4 else 3, planner), "style": None,
            "outfits": {}, "outfits_by_age": {}, "skin_guid": spec.get("skin", "") if spec.get("fmt") == PHOTO_FORMAT else ""}   # (phase 2: a custom skin's body too)


def photo_genes(spec, pid):
    """(0.68) A photo Sim's genes as the tracker reads a saved Sim's ("raw": {gene: [dominant, recessive]}): their hair,
    skin and eye colours on both sides, as for a Sim made in Create-a-Sim, and their dominant face parts drawn once
    with the game's own dice and table for a new Sim (ts2gen.reference.assign_dominant_regions), seeded by their id
    so they never change."""
    import face3d
    from ts2gen import reference as R
    from ts2gen.genetics import GAME_CATALOG
    by = lambda kind, name: next(it["id"] for it in GAME_CATALOG[kind] if it["name"] == name)   # noqa: E731
    hair = by("hair", spec["hair"].capitalize())
    skin = by("skin", ("Light", "Medium", "Medium-Dark", "Dark")[spec["tone"] - 1])
    eye = by("eye", {v: k for k, v in face3d.EYE_TEX.items()}[spec["eye"]])
    dna = R.Dna({5: ["", ""]})
    R.assign_dominant_regions(R.Rng(int(pid[:8], 16)), dna, 1 if spec["sex"] == "f" else 0, R.GAME_DOMINANCE_THRESHOLDS)
    if spec.get("fmt") == PHOTO_FORMAT:   # (phase 2: a custom colour is the gene children inherit, by its GUID, as a saved Sim's)
        hair, skin, eye = spec.get("hairg") or hair, spec.get("skin") or skin, spec.get("eyeg") or eye
    raw = {"1": [hair, hair], "2": [skin, skin], "3": [eye, eye], "5": dna.get(5), "6": [skin, skin]}
    return {"hair": [spec["hair"].capitalize()], "skin": [("Light", "Medium", "Medium-Dark", "Dark")[spec["tone"] - 1]], "raw": raw, "no_genes": 0,
            "body": PHOTO_BODIES.get(spec.get("body"), 0)}   # (0.72: drawn fit or fat as a parent too)


def photo_face(planner, game, spec, outfit="everyday", oseed=0, stance="", age=None, whole=True):
    """{"face": ...} for a photo Sim, as sim_face gives a saved Sim's (whole body, Studio's skeleton). whole=False: the
    face alone, its head untilted (no body pose), for the photo dialog: quicker, and in the head's own axes."""
    import random
    import face3d
    with planner.__dict__.setdefault("_work", threading.Lock()):
        try:
            planner._turns = planner._head_turns = None
            planner._whole, planner._stance_key = bool(whole), stance if whole and stance in face3d.STANCE_KEYS + face3d.OBJECT_POSE_KEYS else ""
            planner._anim_key, planner._studio, planner._partner_age = "", bool(whole), None
            outfit = outfit if outfit in face3d.OUTFIT_CATS else "everyday"
            planner.job = {"pct": 5, "text": "Reading the game's 3D files"}
            planner.install.ready(discovery.downloads_of(game))
            rig, why = planner.rig(game)
            if rig is None:
                raise ValueError(why)
            planner.job = {"pct": 60, "text": "Making the face"}
            P = photo_parent(spec, age, planner)   # (0.64: drawn by the game's own formula, GameFaces, at every age)
            if spec.get("acc"):   # (0.70c: their glasses and jewellery, only here: Faces and Babies show them without)
                P["extras"] = acc_extras(planner, spec["acc"], spec["sex"], age if age in (1, 2, 3, 4) else 3)
            genes = {"hair": [spec["hair"].capitalize()], "skin": [("Light", "Medium", "Medium-Dark", "Dark")[spec["tone"] - 1]],
                     "body": PHOTO_BODIES.get(spec.get("body"), 0) if age in (None, 2, 3, 4) else 0}   # (0.72, B6: fit or fat skin and shape, teens to elders)
            face = planner._parent_face(P, genes, 1, outfit, random.Random(oseed or 1), rig,
                                        None if age in (None, 3, 4) else age)   # (an elder: from their elder skin, as a saved elder's)
            if not face:
                raise ValueError("The tracker couldn't make a 3D face for this photo Sim.")
            if spec.get("marks") and isinstance(face.get("tex"), list) and face["tex"]:   # (phase 2, 2.5: over the skin, under the eyes)
                mid = marks_layer(planner, spec["marks"])
                if mid:
                    face["tex"] = face["tex"][:1] + [mid] + face["tex"][1:]
            if whole:
                face.update(planner.studio_for(face) or {})
            return face3d._drop_private({"face": face, "outfit": outfit, "expressions": planner.expressions(), "poses": sorted(planner.head_poses()),
                                         "portrait": planner.portrait(game)})
        finally:
            planner.job = None
            planner._whole, planner._anim_key, planner._studio, planner._partner_age = False, "", False, None


def photo_fit(planner, sex, rows, deltas, wz=0.3, strength=1.0, limit=1.0, templates=0.0, prior=None, weights=None, report=None, aim=None, aim_hold=1.0, age=3):
    """{slider: amount}: Create-a-Sim's sliders that move these points of the plain adult head (rows: point numbers
    in the head's order) by these amounts (metres, the head's own axes), each kept within -limit..limit (a ridge fit,
    then held within range one slider at a time). wz: how much the depth counts (the photo's is a guess). templates
    (0.63): above 0, the face templates join in, each 0..1, held back that many times more than a slider.
    0.64: the game's own face model (face3d.GameFaces): amounts in Create-a-Sim's units and sign, each slider's move
    scaled as the game scales it for adults on that side (ten sliders differ by side), so the face drawn and the face
    the game would make are the same.
    prior (0.67, B3): above 0, each slider is held towards real Sims' average for it rather than 0, held harder the
    less real Sims use it (face_prior.json, from the saves); that many times the plain hold. None: PHOTO_PRIOR.
    weights (0.67, B1): how much each point counts (0..1, one per row; None: all 1).
    report (0.67a): a dict given the share of the asked moves the fitted sliders leave unexplained ("resid", 0..1+,
    weighted as the fit weights them), for the bench's loss breakdown.
    aim (0.67a): {slider: value} each slider is held towards instead of 0 (the learned mapping's guess from the face
    points), aim_hold times the plain hold; sliders it leaves out keep the plain hold towards 0.
    age (0.67, B11): the photo's life stage (1 child, 2 teen, 3 adult, 4 elder). The rows are that stage's head points
    and each slider moves them as the game moves them at that age (the same values make every age, A6), so a child's
    photo isn't read as an adult head pushed to extremes."""
    prior = PHOTO_PRIOR if prior is None else prior
    gf = planner.game_faces()
    if gf is None:
        raise Bad("the game's face sliders aren't read yet")
    age = age if age in (1, 2, 3, 4) else 3
    # (Studio draws an elder woman on the adult woman's head, 571 points, until elder women get a made face of their
    # own (plan A1b), so her points are matched to that head's columns; the elder scales still apply.)
    tnames, tcols, scols = gf.columns(3 if (age == 4 and sex == "f") else age, sex)
    names, cols = list(tnames) + list(gf.names_sliders), list(tcols) + list(scols)
    use = [k for k, n in enumerate(names) if (re.fullmatch(SLIDER, n) and n not in NOT_FITTED) or (templates > 0 and n in TEMPLATES)]
    if not use:
        raise Bad("the game's face sliders aren't read yet")
    # (each one's scale on its plus and minus side: 1 for templates; the fit works on the moves themselves, c = v x scale)
    side = [(1.0, 1.0) if names[k] in TEMPLATES else (gf.scale(names[k], age, 1.0), gf.scale(names[k], age, -1.0)) for k in use]
    W = (1.0, wz, 1.0)   # (the head's axes: x across, y to the front (the photo's guess of depth), z up)
    A = []   # (row of the basis, weight, target)
    V = len(cols[0]) // 3
    for j, (v, d) in enumerate(zip(rows, deltas)):
        if not (isinstance(v, int) and 0 <= v < V) or not (isinstance(d, list) and len(d) == 3):
            raise Bad("those face points aren't what the Studio sends")
        wt = 1.0 if weights is None else weights[j]
        for i in range(3):
            A.append((3 * v + i, W[i] * wt, _num(d[i], -1, 1) * strength))
    n = len(use)
    G = [[0.0] * n for _ in range(n)]
    b = [0.0] * n
    for r, w, y in A:
        x = [cols[k][r] for k in use]
        for i in range(n):
            if x[i]:
                b[i] += w * x[i] * y
                for j in range(i, n):
                    G[i][j] += w * x[i] * x[j]
    for i in range(n):
        for j in range(i):
            G[i][j] = G[j][i]
    lam = PHOTO_RIDGE * (sum(G[i][i] for i in range(n)) / n or 1.0)
    hold = [lam * (templates if names[k] in TEMPLATES else 1.0) for k in use]
    tpl = [names[k] in TEMPLATES for k in use]
    aim, aim_to = [0.0] * n, aim   # (the value each one is held towards)
    if prior > 0:
        real, gnames = _face_prior().get(sex, {}), {k: v.get("name") for k, v in gf.sliders.items()}
        sds = sorted(sd for _, sd in real.values() if sd > 0)
        mid = sds[len(sds) // 2] if sds else 0.0
        for i, k in enumerate(use):
            got = real.get(gnames.get(names[k])) if not tpl[i] else None
            if got and got[1] > 0 and mid:
                hold[i] = lam * prior * (mid / max(got[1], 0.25 * mid)) ** 2
                aim[i] = got[0]
    if aim_to:
        for i, k in enumerate(use):
            if not tpl[i] and names[k] in aim_to:
                hold[i], aim[i] = lam * aim_hold, aim_to[names[k]]
    c = [0.0] * n
    for _ in range(300):   # (box-constrained: one at a time, each held in range; the ridge is on the slider's value, so per side: measured
                           # against a ridge on the move, which judged 0.246 / 0.235 against 0.267 / 0.250)
        moved = 0.0
        for i in range(n):
            r = b[i] - sum(G[i][j] * c[j] for j in range(n) if j != i)
            pos, neg = side[i]
            hi, lo = (1.0, 0.0) if tpl[i] else (limit * pos, -limit * neg)
            new, best = 0.0, 0.5 * hold[i] * aim[i] * aim[i]   # (c = 0, then the best on each side, its own scale there)
            for sc, sgn, edge in ((pos, 1, hi), (neg, -1, lo)):
                if sc <= 0:
                    continue
                h = hold[i] / (sc * sc)
                x = (r + h * sc * aim[i]) / (G[i][i] + h)
                x = min(edge, x) if sgn > 0 else max(edge, x)
                if x * sgn <= 0:
                    continue
                cost = 0.5 * G[i][i] * x * x - r * x + 0.5 * h * (x - sc * aim[i]) ** 2
                if cost < best:
                    new, best = x, cost
            moved = max(moved, abs(new - c[i]))
            c[i] = new
        if moved < 1e-6:
            break
    if report is not None:   # (what's left: the asked moves the sliders can't make, against the moves asked)
        left = sum(w * (y - sum(cols[k][r] * c[i] for i, k in enumerate(use))) ** 2 for r, w, y in A)
        asked = sum(w * y * y for r, w, y in A)
        report["resid"] = round(math.sqrt(left / asked), 4) if asked > 0 else 0.0
    out = {}
    for i, k in enumerate(use):
        sc = side[i][0] if c[i] >= 0 else side[i][1]
        val = c[i] / sc if sc else 0.0
        if abs(val) >= 1e-4:
            out[names[k]] = round(max(0.0 if tpl[i] else -limit, min(1.0 if tpl[i] else limit, val)), 4)
    return out


def photo_fit_tracker(planner, sex, rows, deltas, wz=0.3, strength=1.0, limit=1.0, templates=0.0):
    """(The fit before 0.64b, kept for measuring with S2T_STUDIO_GAME_FACES=0.) {slider: amount}: Create-a-Sim's sliders that move these points of the plain adult head (rows: point numbers
    in the head's order) by these amounts (metres, the head's own axes), each kept within -limit..limit (a ridge fit,
    then held within range one slider at a time). wz: how much the depth counts (the photo's is a guess). templates
    (0.63): above 0, the face templates join in, each 0..1, held back that many times more than a slider."""
    names, cols, _ = planner.model.basis(3, sex)
    use = [k for k, n in enumerate(names) if (re.fullmatch(SLIDER, n) and n not in NOT_FITTED) or (templates > 0 and n in TEMPLATES)]
    if not use:
        raise Bad("the game's face sliders aren't read yet")
    W = (1.0, wz, 1.0)   # (the head's axes: x across, y to the front (the photo's guess of depth), z up)
    A = []   # (row of the basis, weight, target)
    V = len(cols[0]) // 3
    for v, d in zip(rows, deltas):
        if not (isinstance(v, int) and 0 <= v < V) or not (isinstance(d, list) and len(d) == 3):
            raise Bad("those face points aren't what the Studio sends")
        for i in range(3):
            A.append((3 * v + i, W[i], _num(d[i], -1, 1) * strength))
    n = len(use)
    G = [[0.0] * n for _ in range(n)]
    b = [0.0] * n
    for r, w, y in A:
        x = [cols[k][r] for k in use]
        for i in range(n):
            if x[i]:
                b[i] += w * x[i] * y
                for j in range(i, n):
                    G[i][j] += w * x[i] * x[j]
    for i in range(n):
        for j in range(i):
            G[i][j] = G[j][i]
    lam = 0.02 * (sum(G[i][i] for i in range(n)) / n or 1.0)
    lo = [0.0 if names[k] in TEMPLATES else -limit for k in use]
    hi = [1.0 if names[k] in TEMPLATES else limit for k in use]
    for i, k in enumerate(use):
        G[i][i] += lam * (templates if names[k] in TEMPLATES else 1.0)
    w = [0.0] * n
    for _ in range(300):   # (box-constrained: one slider at a time, each held within -1..1; converges, G is positive)
        moved = 0.0
        for i in range(n):
            s = b[i] - sum(G[i][j] * w[j] for j in range(n) if j != i)
            new = max(lo[i], min(hi[i], s / G[i][i]))
            moved = max(moved, abs(new - w[i]))
            w[i] = new
        if moved < 1e-6:
            break
    return {names[k]: round(w[i], 4) for i, k in enumerate(use) if abs(w[i]) >= 1e-4}


def migrate_photo_fit(planner, spec):
    """(0.64) A photo Sim saved before 0.64 (spec version 1: the tracker's own slider model, its sign the opposite of
    the game's, adult columns size-scaled) re-fitted onto the game's model: the adult face it drew matched point for
    point by the game's sliders and templates (least squares, each held in its range while fitting: sliders
    -1.5..1.5, templates 0..1; Base and Alien aren't among the Studio's templates, so they stay 0). (fit, largest point
    move in mm), or None when the game's face files aren't read. The move is measured where the game's model moves
    points at all. Many older photo Sims can't be matched this closely (the old model drew ears up to twice what the
    game's Ear Size allows, for one): those stay as they were (see Scenes.migrate_photo_sims)."""
    import face3d
    gf = planner.game_faces()
    if gf is None:
        return None
    sex = spec["sex"]
    href = planner.model.head(3, sex)
    # (the old model's face without its fill step, which copied a moved point's move onto points no slider reaches,
    # up to 3 cm on some faces: an error of the old drawing the game can't make, so not held against the new one)
    raw = planner.__dict__.get("_unfilled_model")
    if raw is None:
        raw = planner._unfilled_model = face3d.FaceModel(planner.install, None)
        raw._fill = lambda cols, ref: cols
    old = raw.project(dict(spec["fit"]), 3, sex)
    was = face3d.place(href, old)   # (as 0.63 drew it: the neck ring faded)
    target = [[p[i] - h[i] for i in range(3)] for p, h in zip(was, href.v)]
    allowed = [k for k in list(gf.TEMPLATES) + list(gf.names_sliders) if k in TEMPLATES or re.fullmatch(SLIDER, k)]
    raw = gf.fit_within(target, 3, sex, limit=SLIDER_LIMIT, use=allowed)
    fit = {k: round(v, 4) for k, v in raw.items() if abs(v) >= 1e-3}
    tn, tc, sc = gf.columns(3, sex)
    moved = [any(c[3 * j + i] for c in tc + sc for i in range(3)) for j in range(len(target))]
    now = gf.project(fit, 3, sex)
    worst = max((math.dist(n, t) for n, t, m in zip(now, target, moved) if m), default=0.0) * 1000
    return fit, worst


def bench_truth(planner, charfile, sex, fit, moves=None, made=None, age=3, fit_age=None):
    """(0.67a, the ground-truth test; bench only) How close a photo fit of a drawn game Sim came to the face the game
    stored for them (resource 0xCCCEF852, their adult face of their own sex). Gives, in mm per point over the head:
    "fit_mm", the fitted face against the stored one; "best_mm", the closest the photo fit's own sliders can come
    (fitted to the stored face directly, held within -1..1, no templates: what a perfect pipeline would reach); and
    "plain_mm", the plain head against it (doing nothing). Also the Sim's own values (sliders and templates, the
    game's model fitted to the stored face) as "truth", to set beside the photo fit's. None if unreadable.
    moves ({"rows", "want"}: the head points and the moves the page saw on the drawn Sim, as fitNow sends them): the
    loss broken down. "seen": how the seen moves follow the true ones (per axis of the head, the slope of seen against
    true, its R^2, and the true moves' size in mm); "given_true_mm": the photo fit given the true moves at those
    points (perfect face points); "first_mm": the first fit from the seen moves alone, before the rounds.
    made (instead of charfile): a face made from these sliders (a photo Sim's values), for faces the sliders can make.
    age (0.67, B11): the stage compared (1 child, 2 teen, 3 adult, 4 elder): their stored face for it, and the fit's
    values drawn at it; fit_age, the age the fit was made at (the photo fit's own head)."""
    import face3d
    from ts2gen import genetics as G
    fit_age = age if fit_age is None else fit_age
    gf = planner.game_faces()
    if gf is None:
        return None
    (rig, _) = planner.rig()
    s01 = 1 if sex == "f" else 0
    if made is not None:
        y = gf.project(dict(made), age, sex)
    else:
        faces = None
        for t, g, i, i2, off, size, comp in face3d._package_index(charfile):
            if t == face3d.T_LXNR:
                faces = G.parent_faces(face3d.read_res(charfile, off, size, comp), rig)
                break
        if not faces or (age, s01) not in faces:
            return None
        base = rig["vertexBase"]["%d|%d|0|0" % (age, s01)]
        y = [[a - b for a, b in zip(v, h)] for v, h in zip(faces[(age, s01)], base)]
    rms = lambda P: 1000 * math.sqrt(sum(math.dist(p, q) ** 2 for p, q in zip(P, y)) / len(y))
    allowed = [k for k in gf.names_sliders if re.fullmatch(SLIDER, k) and k not in NOT_FITTED]
    best = gf.fit_within(y, age, sex, limit=1.0, use=allowed)
    truth = gf.fit(y, age, sex)
    out = {"fit_mm": round(rms(gf.project(dict(fit), age, sex)), 3), "best_mm": round(rms(gf.project(best, age, sex)), 3),
           "plain_mm": round(rms([[0.0, 0.0, 0.0]] * len(y)), 3),
           "truth": {k: round(v, 3) for k, v in truth.items() if abs(v) >= 0.01}}
    rows, want = (moves or {}).get("rows"), (moves or {}).get("want")
    if fit_age == age and isinstance(rows, list) and isinstance(want, list) and 10 <= len(rows) == len(want) <= 600             and all(isinstance(v, int) and 0 <= v < len(y) for v in rows) and all(isinstance(d, list) and len(d) == 3 for d in want):
        want = [[_num(x, -1, 1) for x in d] for d in want]
        yr = [y[v] for v in rows]
        seen = []
        for i in range(3):   # (seen = slope x true, per axis, through 0)
            st = sum(t[i] * t[i] for t in yr) or 1e-12
            k = sum(w[i] * t[i] for w, t in zip(want, yr)) / st
            sw = sum(w[i] * w[i] for w in want) or 1e-12
            r2 = 1 - sum((w[i] - k * t[i]) ** 2 for w, t in zip(want, yr)) / sw
            seen.append({"slope": round(k, 3), "r2": round(r2, 3), "true_mm": round(1000 * math.sqrt(st / len(yr)), 3),
                         "seen_mm": round(1000 * math.sqrt(sw / len(yr)), 3)})
        out["seen"] = seen
        out["given_true_mm"] = round(rms(gf.project(photo_fit(planner, sex, rows, yr, age=fit_age), age, sex)), 3)
        out["given_true_wz1_mm"] = round(rms(gf.project(photo_fit(planner, sex, rows, yr, wz=1.0, age=fit_age), age, sex)), 3)
        out["first_mm"] = round(rms(gf.project(photo_fit(planner, sex, rows, want, strength=1.5, age=fit_age), age, sex)), 3)
    return out


