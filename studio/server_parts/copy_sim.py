# Sims 2 Tracker Studio's server: a copy of a Sim in the player's game, to change (N2; 2 Jan 2027): their face, colours, make-up, glasses,
# hair and clothes read from their character file into a photo Sim's record. Only ever reads; the original isn't touched.
# One of the files studio/studio_server.py runs into its own namespace, in the order of SERVER_PARTS.

# ---------------------------------------------------------------- a face the sliders can't make
# About one face in five in the game isn't made of sliders and templates (premade families such as the Goths, and Sims born in the game). Theirs is
# kept as the closest the sliders come, which the record holds as any photo Sim's, and the rest: how far each point of each of the game's 24
# stored faces (six ages, both sexes, near and far) is from what those sliders make. The rest is a file of its own,
# <data>/studio/shapes/<id>.face, named by what's in it, and the record has only its ID ("shape"). It's laid out as the game's own face record (ts2gen.lxnr), packed.
SHAPE_ROOTS = []          # (each Scenes' folder: a shape is the same whichever folder it's read from, as its ID says what's in it)
SHAPE_MOST = 1_200_000    # a packed shape's most bytes (a real one is about a tenth of it), and unpacked below
SHAPE_OPEN = 4_000_000
SHAPE_FAR = 0.1           # metres: the furthest the checker lets any point of a face go (cc_check.MAX_FACE_OFFSET)
SHAPE_NEAR = 0.00015      # metres: a face this close at every point is the sliders' own (the game itself rounds stored faces to 0.1 mm)
SHAPE_STEP = 2.0 ** -15   # metres (0.03 mm): what the rest is rounded to, so it packs well
SHAPE_KEYS = frozenset(a | s << 8 | lod << 16 for a in range(6) for s in (0, 1) for lod in (0, 15))


def shape_id(raw):
    return hashlib.sha256(raw).hexdigest()[:16]


def read_shape(packed, want=None):
    """The rest of a face from a shape file's bytes: {key: {texture place: offset}}, checked. Raises Bad."""
    import zlib
    import face3d
    from ts2gen import lxnr
    bad = Bad("that Sim's own face shape is damaged")
    if len(packed) > SHAPE_MOST:
        raise bad
    try:
        z = zlib.decompressobj()
        raw = z.decompress(packed, SHAPE_OPEN)
        if not z.eof or z.unused_data:
            raise bad
        shapes = lxnr.parse(raw)["shapes"]
    except (zlib.error, ValueError):
        raise bad from None
    if want and shape_id(raw) != want or set(shapes) - SHAPE_KEYS or not shapes:
        raise bad
    out = {}
    for key, vec in shapes.items():
        if len(vec) % 2 or any(not abs(x) <= SHAPE_FAR for o in vec[0::2] for x in o) or any(not abs(x) <= 16 for uv in vec[1::2] for x in uv):
            raise bad
        out[key] = {face3d._key(uv[0], uv[1]): o for o, uv in zip(vec[0::2], vec[1::2])}
    return out


_SHAPES_READ = {}


def own_shape(sid):
    """A kept shape by its ID (read_shape's answer), or None when it's gone or damaged."""
    if not isinstance(sid, str) or not re.fullmatch(r"[0-9a-f]{16}", sid):
        return None
    if sid not in _SHAPES_READ:
        for root in reversed(SHAPE_ROOTS):
            try:
                with open(os.path.join(root, "shapes", sid + ".face"), "rb") as f:
                    got = read_shape(f.read(SHAPE_MOST + 1), sid)
            except (OSError, Bad):
                continue
            while len(_SHAPES_READ) >= 8:
                _SHAPES_READ.pop(next(iter(_SHAPES_READ)), None)
            _SHAPES_READ[sid] = got
            break
    return _SHAPES_READ.get(sid)


def shape_points(planner, sid):
    """own_shape as face3d draws it: {(age, sex 0/1): an offset for each point of that stage's head}, or None."""
    import face3d
    rest, gf = own_shape(sid) if sid else None, planner.game_faces() if sid else None
    if not rest or gf is None:
        return None
    cache = planner.__dict__.setdefault("_shape_points", {})
    if sid not in cache:
        while len(cache) >= 8:
            cache.pop(next(iter(cache)), None)
        out = {}
        for age in range(5):   # (babies are all drawn as the plain head, as the game's are)
            for s01 in (0, 1):
                st, mine = gf.stages.get("%d|%d|0|0" % (age, s01)), rest.get(age | s01 << 8)
                if st and mine:
                    out[(age, s01)] = [mine.get(face3d._key(u, v), (0.0, 0.0, 0.0)) for u, v in st["uv"]]
        cache[sid] = out
    return cache[sid]


def save_shape(sc, raw):
    """A shape (ts2gen.lxnr's bytes) kept in this Scenes' folder; its ID. Ones nothing has named for a day are tidied away."""
    import zlib
    sid, packed, folder = shape_id(raw), zlib.compress(raw, 9), os.path.join(sc.root, "shapes")
    read_shape(packed, sid)
    with _lock:
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, sid + ".face")
        try:
            with open(path, "rb") as f:
                read_shape(f.read(SHAPE_MOST + 1), sid)
            os.utime(path)
        except (OSError, Bad):
            safefile.write_bytes(path, packed)
        used = sc._pictures_named(folder)   # (every ID in anything Studio keeps, removed Sims' too while Undo can bring them back)
        for f in os.listdir(folder) if used is not None else ():
            try:
                if re.fullmatch(r"[0-9a-f]{16}\.face", f) and f[:16] not in used and os.path.getmtime(os.path.join(folder, f)) < time.time() - 86400:
                    os.remove(os.path.join(folder, f))
            except OSError:
                pass   # (in use: next time)
    return sid


# ---------------------------------------------------------------- reading a Sim
def face_rest(planner, stored, fit):
    """(what's left of a Sim's stored faces once the sliders' are taken away, as ts2gen.lxnr's shapes; the furthest any point of them is, in
    metres; the ages whose stored face is the plain head though they have a grown one). stored: lxnr.parse's shapes."""
    import face3d
    from studio import savedsim
    gf, rest, worst, plain = planner.game_faces(), {}, 0.0, set()
    for key in sorted(SHAPE_KEYS & set(stored)):
        age, s01, lod = key & 255, key >> 8 & 255, key >> 16
        vec = stored[key]
        if age != 5 and max((abs(x) for o in vec[0::2] for x in o), default=0) < 1e-5:
            plain.add(age)   # (the game never filled it in: their sliders' own face there, not a plain one)
            continue
        if lod:
            got = savedsim._far_offsets(planner, gf, fit, age, s01)
            uvs, offs = (got[0].uv, got[1]) if got else ([], [])
        else:
            uvs, offs = gf.stages["%d|%d|0|0" % (age, s01)]["uv"], gf.project(fit, age, s01)
        lut, out = {}, []
        for uv, o in zip(uvs, offs):
            lut.setdefault(face3d._key(uv[0], uv[1]), o)
        for o, uv in zip(vec[0::2], vec[1::2]):
            d = tuple(a - b for a, b in zip(o, lut.get(face3d._key(uv[0], uv[1]), (0.0, 0.0, 0.0))))
            worst = max(worst, *(abs(x) for x in d)) if not lod else worst   # (the far heads' own formula is a little out: savedsim._far_offsets)
            out += [tuple(round(x / SHAPE_STEP) * SHAPE_STEP for x in d), uv]
        rest[key] = out
    return rest, worst, plain


def copied_face(planner, charfile, sex):
    """{"fit", "raw" (the shape's bytes, None where the sliders make the face), "plain" (ages with no stored face), "mm"} from the faces the game
    stored for a Sim, or None without them."""
    import face3d
    from studio import savedsim
    from ts2gen import lxnr
    gf, s01 = planner.game_faces(), 1 if sex == "f" else 0
    if gf is None:
        raise Bad("the game's face sliders aren't read yet")
    got = None
    for t, g, i, i2, off, size, comp in face3d._package_index(charfile):
        if t == face3d.T_LXNR:
            try:
                got = lxnr.parse(face3d.read_res(charfile, off, size, comp))
            except (ValueError, struct.error):
                return None
            break
    if not got:
        return None
    flat = lambda key: {face3d._key(uv[0], uv[1]): o for o, uv in zip(got["shapes"][key][0::2], got["shapes"][key][1::2])}
    grown = [k for k in (3 | s01 << 8, 3 | (1 - s01) << 8, 2 | s01 << 8, 1 | s01 << 8, 4 | s01 << 8)
             if any(abs(x) > 1e-5 for o in got["shapes"].get(k, ())[0::2] for x in o)]
    use = [k for k in list(TEMPLATES) + gf.names_sliders if k in TEMPLATES or re.fullmatch(SLIDER, k)]
    tidy = lambda w: {k: round(v, 4) for k, v in w.items() if abs(v) >= (0.01 if k in TEMPLATES else savedsim.DEAD_ZONE)}
    fit = {}
    if grown:
        age, s = grown[0] & 255, grown[0] >> 8
        here = flat(grown[0])
        y = [here.get(face3d._key(u, v), (0.0, 0.0, 0.0)) for u, v in gf.stages["%d|%d|0|0" % (age, s)]["uv"]]
        # the sliders' own face, as far as a record goes; where that isn't it, the nearest ordinary one, with the rest beside it
        fit = tidy(gf.fit_within(y, age, s, limit=SLIDER_LIMIT, use=use))
        rest, worst, plain = face_rest(planner, got["shapes"], fit)
        if worst <= SHAPE_NEAR:
            return {"fit": fit, "raw": None, "plain": plain, "mm": worst * 1000}
        fit = tidy(gf.fit_within(y, age, s, limit=1.0, ridge=1e-3, use=use))
    rest, worst, plain = face_rest(planner, got["shapes"], fit)
    if worst <= SHAPE_NEAR:
        return {"fit": fit, "raw": None, "plain": plain, "mm": worst * 1000}
    return {"fit": fit, "raw": lxnr.build(got["version"], sorted(rest), rest, tol=SHAPE_STEP / 2), "plain": plain, "mm": worst * 1000}


def _mat_value(raw, name):
    """A game material's own value, as text ("" without one)."""
    m = re.search(re.escape(name) + rb"([\x01-\x7f])", raw or b"")
    return raw[m.end():m.end() + m.group(1)[0]].decode("latin-1").strip().lower() if m else ""


def _unlike(groups, item):
    """How unlike a worn piece's materials ({mesh group: bytes}) are one of the table's item's: 0 the same, 1 or more another colour."""
    off = 0.0
    for g, look in item["mats"].items():
        raw = groups.get(g)
        if raw is None:
            off += 0.5
            continue
        tex = _mat_value(raw, b"stdMatBaseTextureName")
        tint = [float(x) for x in re.findall(r"[\d.]+", _mat_value(raw, b"stdMatDiffCoef"))[:3]]
        off += bool(look[0]) and re.sub(r"^.*!", "", tex) != look[0]
        off += bool(tex) and not look[0]
        if len(tint) == 3 and len(look) > 3:
            off += max(abs(a - b) for a, b in zip(tint, look[3])) * 2
    return off


def worn_looks(planner, pieces, stage, sex):
    """({menu: look}, how many pieces aren't one of the table's) for the glasses and jewellery in a Sim's file (face3d.stored_pieces at their age).
    The game keeps a piece fitted to their face, without its name, so it's known by its mesh (as many points and triangles,
    on the same side of the face) and then its materials."""
    acc, at = photo_accessories(), "%d%s" % (stage, sex)
    pieces = [p for p in pieces if not any(re.search("beard|mustache|brow", g.lower()) for g in p[0].groups)]   # (facial hair: in the face's own layers)
    middle = lambda m: sum(v[0] for v in m.v) / max(1, len(m.v))
    out, used = {}, set()
    for menu in ACC_MENUS:
        best = None
        for look, x in acc["looks"][menu].items():
            hits, off = [], 0.0
            for name in x["at"].get(at) or []:
                item = acc["items"].get(name)
                mesh = _acc_mesh(planner, item["mesh"]) if item else None
                got = [(_unlike(g, item) + 20 * abs(middle(m) - middle(mesh)), n) for n, (m, g) in enumerate(pieces)
                       if n not in hits and n not in used and len(m.v) == len(mesh.v) and len(m.t) == len(mesh.t)] if mesh else []
                if not got:
                    break
                d, n = min(got)
                hits.append(n)
                off += d
            else:
                if hits and off < 0.75 * len(hits) and (best is None or (-len(hits), off) < best[0]):
                    best = ((-len(hits), off), look, hits)
        if best:
            out[menu] = best[1]
            used |= set(best[2])
    return out, len(pieces) - len(used)


COPY_AGES = {"Child": 1, "Teen": 2, "Young Adult": 3, "Adult": 3, "Elder": 4}
_NUMBERED = {"0000000%d-0000-0000-0000-000000000000" % n: n for n in range(1, 6)}


def _listed(planner, kind, key):
    """A part's own one where the Sim wears the game's Create-a-Sim copy of it ("casie_<name>", made for Sims the game comes with), which no list
    offers; the same key otherwise. kind: "gzps" (hair) or "outfits"."""
    idx = planner.install.idx
    v = (idx.get(kind) or {}).get(key)
    if not v or not str(v[0]).startswith("casie_") or _is_cc(planner, v[1]):
        return key
    kept = planner.__dict__.get("_listed_twins")
    if not kept or kept[0] is not idx:
        # (one Create-a-Sim lists: a hidden one may be some other Sim's, so the copy stays)
        kept = planner._listed_twins = (idx, {k: {x[0]: n for n, x in (idx.get(k) or {}).items() if x[0] and not _is_cc(planner, x[1]) and not (len(x) > at and (x[at] or 0) & 1)}
                                              for k, at in (("gzps", 5), ("outfits", 6))})
    return kept[1][kind].get(v[0][6:], key)


def _aged(charfile, bits):
    """A Sim's own description in their file, for this life stage (the one the game made for it, else any): its fields."""
    import face3d
    found = []
    for t, g, i, i2, off, size, comp in face3d._package_index(charfile):
        if t == face3d.T_AGED:
            try:
                found.append(face3d.gz_props(face3d.read_res(charfile, off, size, comp)))
            except (ValueError, struct.error, IndexError):
                continue
    return next((a for a in found if (_int_of(a.get("age")) & bits)), found[0] if found else {})


def _int_of(v):
    try:
        return int(v)
    except (TypeError, ValueError):
        return 0


def unread_pieces(charfile, ages):
    """(a beard or moustache, glasses or jewellery named the older way): what a Sim wears on their face at these ages (digits) that a copy can't.
    The game makes its full beards and handlebar moustaches as shapes, often with nothing in the face's layers (Albany Capp, Joe Graham). About a
    dozen of Maxis's own elders have glasses from before the packs (Cornelia and Gunther Goth), in a shape named "0x<id>_age<N>_<k>", which
    stored_pieces doesn't read."""
    import face3d
    beard = older = False
    for t, g, i, i2, off, size, comp in face3d._package_index(charfile):
        if t == face3d.T_SHPE:
            try:
                d = face3d.read_res(charfile, off, size, comp)
            except (OSError, ValueError, struct.error, IndexError):
                continue
            m = re.search(rb"(0x[0-9a-f]{6,8}_|!)age[%s]_[1-9]\d*_(?:shpe|gmnd)" % ages.encode(), d)
            if m and re.search(rb"beard|mustache", d):
                beard = True
            elif m and m.group(1) != b"!":
                older = True
    return beard, older


def has_body(charfile):
    """(2434) Whether the game ever made a body for this Sim: the dead ancestors in its own family trees have only a name and a picture."""
    import face3d
    return any(e[0] == face3d.T_AGED for e in face3d._package_index(charfile))


def cant_copy(h, hood_key):
    """GET /api/studio/copysim/none.json?hood=: {"none": [guids]}, who the Copy a Sim window leaves out, as the game never made a body for them."""
    import face3d
    import server
    hood = hood_key if isinstance(hood_key, str) and server.HOOD_KEY_RE.fullmatch(hood_key) and h.store.stamp(hood_key) is not None else None
    folder = h.watcher.hood_path(hood) if hood else None
    if not folder:
        return {"none": []}
    files, none = face3d.hood_characters(folder), []
    for sim in (h.store.hood(hood) or {}).get("sims", []):
        if sim.get("age") in COPY_AGES and not sim.get("species") and sim["guid"] in files:
            try:
                if not has_body(files[sim["guid"]]):
                    none.append(sim["guid"])
            except OSError:   # (the game has it open: it stays in the list)
                continue
    return {"none": none}


def copied_look(planner, charfile, info, sim):
    """(a photo Sim's fields for a Sim's colours, make-up, glasses, hair and clothes, [what couldn't be copied, in words])."""
    import face3d
    stage, sex = COPY_AGES[sim["age"]], info["sex"]
    bits = face3d.AGE_BITS[stage] | (64 if stage == 3 else 0)
    lost, idx, aged = [], planner.install.idx, _aged(charfile, bits)
    faces = info["faces"]
    young = sim["age"] == "Young Adult"
    # (2433) a file with no face for their own age: the nearest it has (Maxis left BJ Ryan and Creon Nigmos, adults, only their elder ones)
    near = sorted((a for a in faces if faces[a]), key=lambda a: abs((3.5 if a == 7 else a) - stage))
    at = next((a for a in ((7, 3) if young else (3, 7) if stage == 3 else (stage,)) if faces.get(a)), near[0] if near else stage)
    layers = list(faces.get(at) or [])
    genes = sim.get("genes") or {}
    first = lambda k: ((genes.get(k) or [""])[0] or "")
    custom = lambda: photo_custom_items(planner, sex, stage)
    out = {"tone": 2, "eye": "dkbrown", "brow": "combed", "hair": "brown", "style": "", "sname": "", "outfit": "", "oname": ""}
    # skin: a tone of the game's by its number, one from Downloads by its GUID, and the game's others (aliens, vampires, witches) said
    guid, skin = str(aged.get("skincolor") or "").lower(), layers[0] if layers else ""
    shown = re.fullmatch(r"[a-z]{2}face-s(\d)", skin)
    if _NUMBERED.get(guid, 9) <= 4 and (not skin or shown and shown.group(1) in "1234"):
        out["tone"] = _NUMBERED[guid]
    else:
        near = {"Light": 1, "Medium": 2, "Medium-Dark": 3, "Dark": 4}.get(first("skin"), 2)
        mine = next((x for x in custom()["skin"] if x["id"] == guid), None) if re.fullmatch(_GUID, guid) and guid not in _NUMBERED else None
        out["tone"] = mine["tone"] if mine else _NUMBERED[guid] if _NUMBERED.get(guid, 9) <= 4 else near
        if mine:
            out["skin"] = guid
        elif not (shown and shown.group(1) in "1234"):
            lost.append("their skin")
    # hair colour: an elder's is grey, so theirs from before (their genes'), which the game greys again
    tint = str(aged.get("haircolor") or "").lower()
    if _NUMBERED.get(tint, 9) <= 4:
        out["hair"] = PHOTO_HAIR[_NUMBERED[tint] - 1]
    else:
        out["hair"] = first("hair").lower() if first("hair").lower() in PHOTO_HAIR else "brown"
        mine = next((x for x in custom()["hair"] if x["id"] == tint), None) if re.fullmatch(_GUID, tint) and tint not in _NUMBERED else None
        if mine:
            out.update(hair=mine["hair"], hairg=tint)
    # the face's own layers: eyes, brows, facial hair, make-up, age lines
    table, by_layer, makeup, cmk, odd, hairs, paint = photo_makeup(), None, {}, {}, 0, 0, 0
    eyes = False
    for x in layers[1:]:
        if x.startswith("uuface-eye-"):
            eyes = x[11:] in PHOTO_EYES
            out["eye"] = x[11:] if eyes else out["eye"]
        elif m := re.fullmatch(r"uuface-brow([a-z]+)-([a-z]+)", x):
            out["brow"] = m.group(1) if m.group(1) in PHOTO_BROWS else out["brow"]
        elif kind := next((k for k, v in table.items() if x in v), ""):   # (before facial hair: black lipstick is named the same way)
            makeup[kind] = x
        elif m := re.fullmatch(r"(uuface-[a-z]+\d?)-(black|brown|blond|red|grey)", x):
            if m.group(1) in PHOTO_BEARDS and sex == "m" and not out.get("beard", "").startswith("uuface-beard"):
                out["beard"] = m.group(1)   # (one kind: a full beard before stubble)
            hairs += 1
        elif m := re.fullmatch(r"uuface-aging(\d)", x):   # (the game's three at about 0.37, 0.71 and 1; Studio's are held to half)
            out["agel"] = {"1": 2, "2": 3, "3": 3}.get(m.group(1), 2)
        elif x.startswith("##"):
            if by_layer is None:
                by_layer = {planner._part_layer("overlays", k): v for k, v in (idx.get("overlays") or {}).items()}
            v = by_layer.get(x)
            if v and v[3] == "eye":
                mine = next((e for e in custom()["eye"] if e["id"] == v[2]), None)
                eyes = True
                out.update({"eye": mine["eye"] if mine else out["eye"], "eyeg": v[2]} if re.fullmatch(_GUID, v[2]) and v[2] not in _NUMBERED else {})
            elif v and v[3] in PHOTO_CUSTOM_KINDS:
                cmk[v[3]] = v[2]
            else:
                odd += 1
        elif re.match(r"[a-z]{2}face", x) and not x.startswith("uuface"):   # (a witch's, a statue's and the like, over the whole face)
            paint += 1
        else:
            odd += 1
    if not layers:
        lost += ["their eyes", "their brows", "their make-up"]
    elif not eyes:
        lost.append("their eyes")
    if makeup:
        out["makeup"] = makeup
    if cmk:
        out["cmk"] = cmk
    shaped, older = unread_pieces(charfile, "".join(str(a) for a in sorted({stage, at})))
    if hairs > bool(out.get("beard")) or shaped:
        lost.append("some of their facial hair" if hairs else "their facial hair")
    if paint:
        lost.append("their painted face")
    if odd:
        lost.append("some of their face paint or make-up")
    if any(k in out for k in ("skin", "eyeg", "hairg", "cmk")):
        out["fmt"] = PHOTO_FORMAT
    saved = face3d.stored_pieces(charfile)
    pieces_at = stage if at == 7 or saved.get(stage) else at   # (the ages the table has: a young adult's are an adult's)
    acc, more = worn_looks(planner, (saved.get(7) if young else None) or saved.get(stage) or saved.get(at) or [], pieces_at, sex)
    if acc:
        out["acc"] = acc
    if more or older:
        lost.append("some of their jewellery or glasses")
    # hair and clothes, by the parts they wear at this age
    own = next((v for a, v in sorted(info["outfits_by_age"].items()) if a & bits and v), {})
    db, every, known = photo_hair_db(planner), own.get(1) or {}, planner._hair_db()["by_key"]
    worn_hair = _listed(planner, "gzps", every.get(1) or "")
    part = db["by_key"].get(worn_hair) or known.get(worn_hair)
    hat = None if part else hat_hair(planner, worn_hair)
    if part:
        style = lambda q: (known.get(q["key"]) or {}).get("group") or q["fam"]   # (the game's own are grouped across ages; one from Downloads by its family)
        same = sorted((q for q in db["parts"] if style(q) == style(part) and q["colour"] == out["hair"] and q["sex"] in (sex, "u")),
                      key=lambda q: (q["fam"] != part["fam"], not q["ages"] & bits, q["key"]))
        pick = part if part["colour"] in PHOTO_HAIR or out.get("hairg") or not same else same[0]   # (an elder's grey: the style in the colour it was)
        out.update(style=pick["key"], sname=part["name"].removeprefix("casie_")[:120])
    elif hat:
        out.update(style=worn_hair, sname=hat["name"].removeprefix("casie_")[:120])
    elif every.get(1):
        lost.append("their hairstyle")
    outfits = idx.get("outfits", {})

    def pieces(kind):
        """(top or whole outfit, bottom or "") they wear for one kind of wear, where they're in the game or Downloads still."""
        w = own.get(kind) or {}
        top, low = _listed(planner, "outfits", w.get(8) or w.get(4) or ""), _listed(planner, "outfits", w.get(16) or "")
        if top not in outfits or not part_made_for(planner, top, outfits[top][5], stage, sex):
            return "", ""
        return top, low if outfits[top][5] == 4 and part_made_for(planner, low, 16, stage, sex) else ""
    top, low = pieces(1)
    if top:
        out.update(outfit=top, oname=(outfits[top][0] or "")[:120], **({"bottom": low, "bname": (outfits[low][0] or "")[:120]} if low else {}))
    dressed = lambda bit: any((own.get(bit) or {}).get(k) for k in (4, 8, 16))
    wears, gone = {}, [] if top or not dressed(1) else ["everyday"]
    for kind, bit in WEARS.items():
        top, low = pieces(bit)
        if top:
            wears[kind] = [top, low]
        elif dressed(bit):
            gone.append(kind)
    if wears:
        out["wears"] = wears
    if gone:
        lost.append("their %s clothes" % " and ".join(gone))
    flags = face3d.body_flags(sim)
    shape = "fat" if flags & 1 else "fit" if flags & 0x10 else ""
    if shape:
        out["body"] = shape
    return out, lost


def copy_sim(h, sc, body):
    """POST /api/studio/copysim {hood, guid}: a copy of a Sim in the player's game as a photo Sim's record to change, not saved:
    {"spec", "lost": [...], "own": their face is kept beyond the sliders, "plain": the game kept only their grown-up face}."""
    import face3d
    got = _sim_in(h, body.get("hood"), body.get("guid") if isinstance(body.get("guid"), str) else "")
    if not got or not got[1]:
        raise Gone("that Sim isn't in this neighbourhood any more")
    _, folder, sim = got
    if sim.get("age") not in COPY_AGES:
        raise Bad("only children and older can be copied")
    f = face3d.character_file(folder, sim["guid"])
    if not f:
        raise Bad("the game hasn't saved a 3D face for this Sim yet")
    if not has_body(f):   # (2434: trying again can't help)
        return {"error": "the game never made a body for them", "final": True}
    planner = h._get_planner()
    if not h._planner_ready(planner):
        raise Bad("the game's 3D files aren't read yet")
    game = _game_of(h, body["hood"])
    with planner.__dict__.setdefault("_work", threading.Lock()):
        try:
            planner.job = {"pct": 10, "text": "Reading the game's 3D files"}
            planner.install.ready(discovery.downloads_of(game) if game else None)
            planner.rig(game)
            planner.job = {"pct": 40, "text": "Copying %s" % (sim.get("first") or "their face")}
            info = face3d.character_info(f)
            if info["sex"] not in ("f", "m"):
                raise Bad("their file couldn't be read")
            look, lost = copied_look(planner, f, info, sim)
            face = copied_face(planner, f, info["sex"])
        finally:
            planner.job = None
    if face is None:
        raise Bad("the game hasn't saved the whole of this Sim's face yet")
    name = ("%s %s" % (sim.get("first") or "", sim.get("last") or "")).strip()
    spec = _photo_spec({"name": name or "New Sim", "sex": info["sex"], "fit": face["fit"], "v": PHOTO_SPEC,
                        **({} if COPY_AGES[sim["age"]] == 3 else {"age": sim["age"]}),
                        **({"shape": save_shape(sc, face["raw"])} if face["raw"] else {}), **look})
    return {"spec": spec, "lost": lost, "own": bool(face["raw"]), "plain": bool(face["plain"])}
