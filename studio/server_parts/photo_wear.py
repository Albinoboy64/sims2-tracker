# Sims 2 Tracker Studio's server: photo Sims: clothes, hairstyles and hair shape from a photo.
# One of the files studio/studio_server.py runs into its own namespace, in the order of SERVER_PARTS, so every
# name here is still studio_server.<name>, as it was before the server was split into parts (8.30).

# ---------------------------------------------------------------- your mod collection (step 12a, read only)
# Every outfit and hairstyle the tracker's 3D index knows (the game's and the Downloads folder's), for one age and
# sex, to try on a Sim in Scene: worn by the same code that dresses Sims (face3d's body and hair), under its lock.
WEAR_KEY = r"[0-9a-f]{8}:[0-9a-f]{8}"


def _is_cc(planner, pi):
    return isinstance(pi, int) and pi >= planner.install.idx.get("cc_from", 1 << 30)


def _cc_file(planner, pi, downloads=None):
    """A custom content file's name inside the Downloads folder, as the custom content checker names it (the game's
    files: "")."""
    pkgs = planner.install.idx.get("pkgs") or []
    if not _is_cc(planner, pi) or not 0 <= pi < len(pkgs):
        return ""
    p = os.path.normpath(pkgs[pi])
    if downloads:
        try:
            rel = os.path.relpath(p, os.path.normpath(downloads))
            if not rel.startswith(".."):
                return rel.replace("/", "\\")
        except ValueError:   # (another drive)
            pass
    return os.path.basename(p)


def studio_outfits(planner, age, sex, cat):
    """(Phase 2, 2.6) The outfits Studio offers (its wardrobe, so Find the closest and photo Sims' clothes): the game's
    choice (face3d.Planner.outfit_choices, which the Baby planner also uses and keeps as it is) and also custom content
    and Studio's own clothes recolours ("s2t_...") whatever their names, by the same fields: the age, sex and
    category, not hidden (flags 1), a top or a whole outfit. outfit_choices asks for names starting with the age's
    letter, which left made recolours out. (1156) Names starting "casie_" are the game's own Create-a-Sim copies, but in Downloads they're
    only what Body Shop called a piece it made from one, so those are offered."""
    import face3d
    idx = planner.install.idx
    cache = _cache(planner).setdefault("_studio_outfits", {})
    if cache.get("idx") is not idx:
        cache.clear(); cache["idx"] = idx
    key = (age, sex, cat)
    if key not in cache:   # (a photo Sim with no clothes chosen gets one of these by number: any more would change them)
        out = list(planner.outfit_choices(age, sex, cat))
        have, cc_from, bit = set(out), idx.get("cc_from", 1 << 30), face3d.OUTFIT_CATS.get(cat, 1)
        extra = []
        for k, v in idx.get("outfits", {}).items():
            if k in have or len(v) < 7 or not isinstance(v[1], int) or v[1] < cc_from or v[5] not in (4, 8):
                continue
            name, ages, gender, category, flags = v[0] or "", v[2] or 0, v[3] or 0, v[4] or 0, v[6] or 0
            if (ages & (8 if age == 3 else face3d.AGE_BITS[age]) and (not gender or gender & face3d.GENDER_BITS[sex]) and category & bit
                    and not flags & 1 and not face3d.OUTFIT_BAD.search(name)):
                extra.append((name, k))
        cache[key] = out + [k for _, k in sorted(extra)]
    return cache[key]


def other_everyday(planner, age, sex):
    """(1130) Downloads' tops and outfits that are for every day by one of the game's other two marks (2 and 4) only, which no
    list had. The game's own all have the first."""
    import face3d
    idx = planner.install.idx
    cc_from = idx.get("cc_from", 1 << 30)
    return [k for k, v in sorted(idx.get("outfits", {}).items(), key=lambda x: (x[1][0] or "", x[0]))
            if len(v) > 6 and isinstance(v[1], int) and v[1] >= cc_from and v[5] in (4, 8) and (v[4] or 0) & 6 and not (v[4] or 0) & sum(face3d.OUTFIT_CATS.values())
            and (v[2] or 0) & (8 if age == 3 else face3d.AGE_BITS[age]) and (not v[3] or v[3] & face3d.GENDER_BITS[sex])
            and not (v[6] or 0) & 1 and not face3d.OUTFIT_BAD.search(v[0] or "")]


def studio_bottoms(planner, age, sex):
    """(O1) The bottoms (trousers, skirts; their shoes are part of them) to choose for a Sim of this age and sex, by
    the rules studio_outfits has for tops: the game's as Create-a-Sim would offer them (face3d.Planner.bottom_for),
    custom content and made recolours whatever their names. The game itself puts any bottom with any top."""
    import face3d
    idx = planner.install.idx
    cache = _cache(planner).setdefault("_studio_bottoms", {})
    if cache.get("idx") is not idx:
        cache.clear(); cache["idx"] = idx
    if (age, sex) not in cache:
        out, cc_from, cats = [], idx.get("cc_from", 1 << 30), sum(face3d.OUTFIT_CATS.values()) | face3d.EVERYDAY_CATS
        for k, v in idx.get("outfits", {}).items():
            if len(v) < 7 or v[5] != 16:
                continue
            name, ages, gender, category, flags = v[0] or "", v[2] or 0, v[3] or 0, v[4] or 0, v[6] or 0
            cc = isinstance(v[1], int) and v[1] >= cc_from
            if (ages & (8 if age == 3 else face3d.AGE_BITS.get(age, 0)) and (not gender or gender & face3d.GENDER_BITS[sex]) and category & cats
                    and not flags & 1 and (cc or not name.startswith("casie_")) and not face3d.OUTFIT_BAD.search(name)
                    and (cc or name[:1] == "pctaeb"[age])):
                out.append((name, k))
        cache[(age, sex)] = [k for _, k in sorted(out)]
    return cache[(age, sex)]


_HAT_SUBSETS = re.compile(r"hat|mask|earmuff|bandana")
_HAT_NAMES = re.compile(r"bandana|hatsafari")   # (research E1's gaps: head coverings without the hat flag or a hat subset)
_HAIR_COLOURS = {"0000000%d-0000-0000-0000-000000000000" % n: c for n, c in enumerate(("black", "brown", "blond", "red", "grey"), 1)}


def photo_hair_db(planner):
    """(Phase 2, 2.2) The hairstyles Studio offers (its wardrobe, so photo matching and Find the closest), chosen by
    each part's own fields as the game reads them (research E1, the notes' end_e1_hair_fields.md), not by its name, so
    differently named Downloads hair and Studio's own recolours ("s2t_...") count:
    - a hair part (the index's), not hidden from Create-a-Sim (flags 1), not a hat (flags 2, or a mesh group named hat,
      mask, earmuff or bandana), worn every day (category 1, where it has one);
    - its ages from its own age bits, adults with a family getting young adults too, as the game adds on load;
    - its sex from gender (1 female, 2 male, 3 both), else the name's letter; its colour from hairtone, else the name.
    The Baby planner keeps face3d.Planner._hair_db (by name), so the children it draws are unchanged. Remade whenever the
    index is read again (new Downloads, a made recolour)."""
    import face3d
    idx = planner.install.idx
    got = planner.__dict__.get("_photo_hdb")
    if got and got["idx"] is idx:
        return got
    parts = []
    cc_from = idx.get("cc_from", 1 << 30)
    for key, v in idx.get("gzps", {}).items():
        name = v[0] or ""
        cc = isinstance(v[1], int) and v[1] >= cc_from
        if name.startswith("casie_") and not cc:   # (the game's Create-a-Sim copies; custom hair is often named so too, 2c)
            continue
        v = list(v) + [None] * (9 - len(v))   # (a part read without the fields is told by its name alone)
        flags, category, gender, tone = v[5] or 0, v[6] or 0, v[7] or 0, v[8] or ""
        ovr = v[4] if isinstance(v[4], list) else []
        if flags & 3 or (category and not category & 1) or any(_HAT_SUBSETS.search(str(x[0] if isinstance(x, list) and x else "")) for x in ovr) \
                or _HAT_NAMES.search(name):
            continue
        m = re.match(r"^(?:casie_)?([a-z])([mfu])hair", name)
        if not m and v[5] is None:   # (no fields and not named as hair: not one the index read as hair by its fields)
            continue
        sex = {1: "f", 2: "m", 3: "u"}.get(gender & 3) or (m.group(2) if m else "u")
        ages = v[3] or 0
        if not ages and m:
            ages = {"p": 1, "c": 2, "t": 4, "y": 64, "a": 8 | 64, "e": 16, "u": 1 | 2 | 4 | 8 | 16 | 64}.get(m.group(1), 0)
        fam = v[2] if v[2] and v[2].strip("0-") else ""
        if ages & 8 and fam:
            ages |= 64
        if not ages:
            continue
        cm = re.search(r"_(black|brown|blond|red|grey)(?:_clone)?$", name)
        colour = _HAIR_COLOURS.get(tone) or (cm.group(1) if cm else "")
        parts.append({"key": key, "name": name, "sex": sex, "ages": ages, "colour": colour, "tone": tone, "fam": fam or "n:" + name, "cc": cc})
    got = {"idx": idx, "parts": parts, "by_key": {p["key"]: p for p in parts}}
    planner._photo_hdb = got
    return got


def wardrobe(planner, age, sex, kind, downloads=None):
    """[[key, name, file]] of what a Sim of this age and sex can wear: kind "outfit" (whole outfits and tops, every
    category, as Create-a-Sim offers them), "bottom", "hair" or "underwear" (N3: underwear_parts). file: the custom content file it's in ("" for the
    game's). Clothes also have which part they are (4 top, 8 whole, 16 bottom) and their categories (OUTFIT_CATS' bits)."""
    import face3d
    idx = planner.install.idx
    out = []
    if kind == "outfit":
        seen = set()
        for cat in (*face3d.OUTFIT_CATS, "everyday marks"):
            for k in studio_outfits(planner, age, sex, cat) if cat in face3d.OUTFIT_CATS else other_everyday(planner, age, sex):
                if k not in seen:
                    seen.add(k)
                    v = idx["outfits"][k]
                    out.append([k, v[0], _cc_file(planner, v[1], downloads), v[5], v[4] or 0])
    elif kind in ("bottom", "underwear"):
        for k in studio_bottoms(planner, age, sex) if kind == "bottom" else underwear_parts(planner, age, sex):
            v = idx["outfits"][k]
            out.append([k, v[0], _cc_file(planner, v[1], downloads), v[5], v[4] or 0])
    else:
        bit = face3d.AGE_BITS.get(age, 8)
        from studio import savedsim
        hats = savedsim.hat_families(idx["gzps"])
        for p in sorted(photo_hair_db(planner)["parts"], key=lambda p: p["fam"] in hats):   # (Phase 2: by the parts' fields; the Baby planner keeps _hair_db. 2432: of a name's sets, the one without a hat)
            if p["sex"] in (sex, "u") and p["ages"] & bit:
                out.append([p["key"], p["name"], _cc_file(planner, idx["gzps"][p["key"]][1], downloads)])
    once, tones = {}, {p["key"]: p["tone"] for p in photo_hair_db(planner)["parts"] if p["cc"]} if kind == "hair" else {}   # (2203: a file's colours can share a name)
    for x in out:   # (the same part in several packs: listed once, from the first)
        once.setdefault((x[1], x[2], tones.get(x[0], "")), x)
    return sorted(once.values(), key=lambda x: (not x[2], x[1]))   # (custom content first)


def hair_told(planner, age, sex, items):
    """(2202, 2203) For wardrobe's hair items, {key: (the name to show, its colour, the hair colour of its own or "")}. A creator often leaves
    every colour's name as the first's ("..._black" on a blond), so a Downloads one's name ends in its real colour: the game's by its hairtone,
    or what its own colour is called. One in a colour of its own counts as the game's nearest."""
    db = photo_hair_db(planner)["by_key"]
    own = {x[0]: tone for x in items if (tone := _own_tone(db.get(x[0]) or {}))}
    theirs = {h["id"]: h for h in photo_custom_items(planner, sex, age)["hair"]} if own else {}
    out = {}
    for x in items:
        p, h = db.get(x[0]) or {}, theirs.get(own.get(x[0])) or {}
        colour, name = (h.get("hair", "") if x[0] in own else p.get("colour", "")), x[1]
        said = re.sub(r"[^a-z0-9]+", " ", (h.get("name") or "").lower()).strip() or "own colour" if x[0] in own else colour
        if p.get("cc") and said:
            name = re.sub(r"_(?:black|brown|blond|red|grey)(_clone)?$", lambda m: "_" + said + (m[1] or ""), name)
        out[x[0]] = (name, colour, own.get(x[0], ""))
    return out


def hair_colours(planner, age, sex, key, downloads=None):
    """(B) [[key, name, file, colour, its own hair colour or ""], ...]: the same hairstyle as key in each colour there is of it, for a Sim of this
    age and sex (from wardrobe, so custom content counts), key's own first, then the game's. Colours of one style share a family, in whichever
    file they are (2202), or else a name but for the colour (`afhairbob_black`, `..._brown`) and the file. [] if key isn't a hair part the game lists."""
    items = wardrobe(planner, age, sex, "hair", downloads)
    me = next((x for x in items if x[0] == key), None)
    stem = lambda nm: re.sub(r"_(?:black|brown|blond|red|grey)(_clone)?$", r"_*\1", (nm or "").lower())
    db = photo_hair_db(planner)["by_key"]
    if not me:
        return []

    def told(found):
        said = hair_told(planner, age, sex, found)
        return [[x[0], said[x[0]][0], x[2], *said[x[0]][1:]] for x in found]
    fam = (db.get(me[0]) or {}).get("fam", "")
    if fam and not fam.startswith("n:"):   # (Phase 2: a style's colours share its family, whatever their names)
        same = [x for x in items if x is not me and (db.get(x[0]) or {}).get("fam") == fam]
        if same:
            return told([me] + sorted(same, key=lambda x: bool(x[2])))
    if stem(me[1]) == (me[1] or "").lower():
        return told([me])
    return told([me] + [x for x in items if x is not me and x[2] == me[2] and stem(x[1]) == stem(me[1])])


def has_picture(planner, name):
    """(2428) Whether this player's game has the texture: twelve pieces of make-up came with Open for Business."""
    tex = planner.install.idx.get("tex") or {}
    return name + "_txtr" in tex or name in tex


def _tex_mean(planner, name, alpha_min=8, inner=None, colourful=0.0):
    """(Phase 2) A texture's mean colour (sRGB 0-255) over texels at least alpha_min opaque, and their mean alpha (0-1),
    read small (64 wide); inner: (x0, y0, x1, y1) as parts of the width and height, to read only there (a face's
    cheeks); colourful: only that share of the texels furthest from grey (an eye texture's iris, not its white). None
    if it can't be read."""
    look = planner._texname(name) if name.startswith("##") else name
    try:
        got = planner.tex._load(look, 64, decode=True)
    except Exception:  # noqa: BLE001 - an odd custom texture is passed over
        got = None
    if not got:
        return None
    w, h, px = got
    x0, y0, x1, y1 = inner or (0, 0, 1, 1)
    keep = []
    for y in range(int(y0 * h), max(int(y0 * h) + 1, int(y1 * h))):
        for x in range(int(x0 * w), max(int(x0 * w) + 1, int(x1 * w))):
            o = 4 * (y * w + x)
            if o + 3 < len(px) and px[o + 3] >= alpha_min:
                keep.append(px[o:o + 4])
    if colourful and keep:
        keep.sort(key=lambda c: max(c[:3]) - min(c[:3]), reverse=True)
        keep = keep[:max(1, int(len(keep) * colourful))]
    if not keep:
        return None
    n = len(keep)
    return {"rgb": [round(sum(c[k] for c in keep) / n, 1) for k in range(3)], "alpha": round(sum(c[3] for c in keep) / n / 255, 3)}


_FACE_INNER = (0.3, 0.45, 0.7, 0.75)
# (Phase 4b) Where facial hair shows on a face texture, as the page's upper lip, chin and jaw readings (makeupColours)
_BEARD_AREAS = ([(0.34, 0.57, 0.66, 0.68)], [(0.34, 0.78, 0.66, 0.93)], [(0.12, 0.45, 0.26, 0.80), (0.74, 0.45, 0.88, 0.80)])


def _tex_areas(planner, name, areas=_BEARD_AREAS):
    """(Phase 4b) A face overlay's colour in each area, for facial hair: [[r, g, b, alpha], ...] with the colour weighted
    by alpha (sRGB 0-255, 0s where it's bare) and the alpha the mean over every texel in the area, so a sparse stubble
    reads fainter than a full beard. None if it can't be read."""
    look = planner._texname(name) if name.startswith("##") else name
    try:
        got = planner.tex._load(look, 64, decode=True)
    except Exception:  # noqa: BLE001 - an odd custom texture is passed over
        got = None
    if not got:
        return None
    w, h, px = got
    out = []
    for boxes in areas:
        n, sa, sc = 0, 0.0, [0.0, 0.0, 0.0]
        for x0, y0, x1, y1 in boxes:
            for y in range(int(y0 * h), max(int(y0 * h) + 1, int(y1 * h))):
                for x in range(int(x0 * w), max(int(x0 * w) + 1, int(x1 * w))):
                    o = 4 * (y * w + x)
                    if o + 3 < len(px):
                        a = px[o + 3] / 255
                        n += 1; sa += a
                        for k in range(3):
                            sc[k] += a * px[o + k]
        out.append([round(c / sa, 1) if sa else 0 for c in sc] + [round(sa / n, 3) if n else 0])
    return out   # (where a face texture holds the cheeks and nose: the skin's own colour)


def _rgb_near(rgb, table):
    """The key of table ({key: [r, g, b]}) nearest rgb, by plain distance."""
    return min(table, key=lambda k: sum((a - b) ** 2 for a, b in zip(rgb, table[k])))


_TONE_NAMES = {"", "custom", "light", "medium", "medium-dark", "medium dark", "dark", "s1", "s2", "s3", "s4"}


def custom_skin_name(name, pkg_path=""):
    """A custom skin's name for the photo menus: its own, unless that's only one of the game's tone names (makers
    often leave "Light"), when its package's file name reads better ("SleepyTabby_Imperfection_Ebony.package" ->
    "SleepyTabby Imperfection Ebony")."""
    name = str(name or "").strip()
    if name.lower() not in _TONE_NAMES or not pkg_path:
        return (name or "Custom")[:60]
    stem = os.path.splitext(os.path.basename(str(pkg_path)))[0]
    stem = re.sub(r"[_\s]+", " ", stem).strip()
    return (stem or name or "Custom")[:60]


def made_item_name(pkg_path):
    """(Phase 4b) The name a player gave something made in Make for the game, from its file ("Sims 2 Tracker Anna's
    green eyes.package" -> "Anna's green"), or "" for anything else: the game knows it only by an inner name such as
    "s2t_annasgreen_eyegray_rc9a911_s"."""
    m = re.fullmatch(r"Sims 2 Tracker (.+?) (?:facial hair|\S+)(?: \d+)?\.package", os.path.basename(str(pkg_path or "")), re.I)
    return m.group(1).strip()[:60] if m else ""


def _told_apart(items):
    """(2218) Custom hair colours of the same name (a set's purple, pink and blue were all "Brown") get what colour they are after it, then a number.
    (2271) One named after a game colour it plainly isn't, alone or not, is named by its own: a set's silver was "Brown", its white "Brown, white"."""
    often = {}
    for it in items:
        often[it["name"]] = often.get(it["name"], 0) + 1
    seen = {}
    for it in items:
        theirs = it["name"].strip().lower() in ("black", "brown", "blond", "blonde", "red")   # (the game's names for hair, but its grey)
        if often[it["name"]] > 1 or theirs:
            h, light, sat = colorsys.rgb_to_hls(*(c / 255 for c in it["rgb"][:3]))
            plain = sat < 0.16 or light > 0.35 and max(it["rgb"][:3]) - min(it["rgb"][:3]) < 23   # (pale hair: a slight tint isn't a colour, whatever share of its lightness it is)
            word = ("black" if light < 0.12 else "white" if light > 0.7 else "grey") if plain or light < 0.12 or light > 0.85 else \
                next(w for top, w in ((15, "red"), (45, "orange"), (70, "yellow"), (165, "green"), (255, "blue"), (290, "purple"), (345, "pink"), (361, "red")) if h * 360 < top)
            word = "brown" if word == "orange" and light < 0.45 else ("red" if h * 360 > 320 else "purple") if word == "pink" and light < 0.36 else word   # (2285: a dark one isn't pink)
            if theirs and it["name"].strip().lower() != "red" and word == "grey" and light < (0.26 if it["name"].strip().lower() == "brown" else 0.22):   # (2285: the game's own black hair is as light as this, and a dull brown: a child's formal one is 0.24)
                continue
            if theirs and word in ("white", "grey", "green", "blue", "purple", "pink"):
                it["name"] = word.capitalize()
            elif often[it["name"]] > 1 and word != it["name"].lower():
                it["name"] = "%s, %s" % (it["name"], word)
    for it in items:
        n = seen[it["name"]] = seen.get(it["name"], 0) + 1
        if n > 1:
            it["name"] = "%s %d" % (it["name"], n)


def photo_custom_items(planner, sex="f", age=3):
    """(Phase 2, 2.1) What photo Sims can wear from custom content and Studio's own made items, beside the game's:
    {"skin": [{"id", "name", "tone", "rgb"}], "eye": [{"id", "name", "eye", "rgb"}], "hair": [{"id", "name", "hair",
    "rgb"}], "makeup": {kind: [{"id", "name", "rgb", "alpha", "layer"}]}, "game": {"skin": {tone: rgb}, "eye": {...},
    "hair": {...}}}. Each custom item's colour is its texture's, and the game's are read the same way, so the page can
    set one against the other (its drawn colours are known only for the game's). "tone", "eye", "hair": the game's
    nearest, kept beside it in the photo Sim. Worked out once for each reading of the index."""
    import face3d
    cache = _cache(planner).setdefault("_photo_custom", {})
    if cache.get("idx") is not planner.install.idx:
        cache.clear(); cache["idx"] = planner.install.idx
    key = (sex, age)
    if key in cache:
        return cache[key]
    idx = planner.install.idx
    cat = face3d.genetics_catalog(idx)
    names = {k: {it["id"].lower(): it.get("name") or "Custom" for it in v} for k, v in cat.items()}
    fp = face3d.HEAD_PFX[age] + sex if age not in (0, 1, 5) else face3d.HEAD_PFX[age]
    fp = "af" if fp == "tf" else fp
    game = {"skin": {}, "eye": {}, "hair": {}}
    for t in (1, 2, 3, 4):
        got = _tex_mean(planner, "%sface-s%d" % (fp, t), inner=_FACE_INNER)
        if got:
            game["skin"][t] = got["rgb"]
    for e in PHOTO_EYES:
        got = _tex_mean(planner, "uuface-eye-" + e, alpha_min=128, colourful=0.15)
        if got:
            game["eye"][e] = got["rgb"]
    hair_parts = {}   # hairtone -> a hair part key in it, for its colour
    for k, v in sorted(idx.get("gzps", {}).items()):
        if len(v) > 8 and v[8] and not (v[5] or 0) & 3 and v[1] < idx.get("cc_from", 1 << 30):   # (2269: the game's own, or its colours were read off made hair)
            hair_parts.setdefault(v[8], k)
    tones = {"0000000%d-0000-0000-0000-000000000000" % n: c for n, c in enumerate(PHOTO_HAIR, 1)}

    def hair_rgb(k):
        try:
            tex = planner._hair_materials(k)[1]
        except Exception:  # noqa: BLE001
            tex = None
        got = _tex_mean(planner, tex, alpha_min=128) if tex else None
        return got and got["rgb"]
    for guid, c in tones.items():
        if guid in hair_parts:
            got = hair_rgb(hair_parts[guid])
            if got:
                game["hair"][c] = got
    # (Phase 4b) the game's lipsticks and facial hair read the same way as custom ones, so the page can learn how a
    # texture's colour shows on the face from the game's items and judge Downloads and Studio-made ones by it
    game["lipstick"] = {t: m for t in sorted(photo_makeup().get("lipstick", {})) if (m := _tex_mean(planner, t))}
    game["makeup"] = [t for kind in photo_makeup().values() for t in kind if has_picture(planner, t)]   # (2428: the page offers and suggests only these)
    if sex == "m" and age in (3, 4):
        game["beard"] = {"%s-%s" % (b, c): a for b in PHOTO_BEARDS if b for c in ("black", "brown", "blond", "red", "grey")
                         if (a := _tex_areas(planner, "%s-%s" % (b, c)))}
    out = {"skin": [], "eye": [], "hair": [], "makeup": {k: [] for k in PHOTO_CUSTOM_KINDS}, "game": game}
    pkgs, skin_pkg = idx.get("pkgs") or [], {}
    for v in (idx.get("skinfaces") or {}).values():
        if len(v) > 2 and isinstance(v[1], int) and 0 <= v[1] < len(pkgs):
            skin_pkg.setdefault(v[2], pkgs[v[1]])
    for guid in sorted({v[2] for v in (idx.get("skinfaces") or {}).values() if len(v) > 2}):
        layer = planner.skin_face(guid, age, sex)
        got = _tex_mean(planner, layer, inner=_FACE_INNER) if layer else None
        if got and game["skin"]:
            name = custom_skin_name(names["skin"].get(guid, ""), skin_pkg.get(guid, ""))
            out["skin"].append({"id": guid, "name": name, "tone": _rgb_near(got["rgb"], game["skin"]), "rgb": got["rgb"]})
    seen = set()
    for k, v in sorted((idx.get("overlays") or {}).items()):
        if len(v) < 8 or v[2] in seen or v[7] & 1:   # (flags 1: hidden from Create-a-Sim)
            continue
        seen.add(v[2])
        got = planner.overlay_layer(v[2], age, sex, hair="0000000%d-0000-0000-0000-000000000000" % (5 if age == 4 else 2))   # (2352: a made beard or brow comes in five hair colours; an elder's is the grey)
        if not got:
            continue
        if v[3] == "eye":
            m = _tex_mean(planner, got[0], alpha_min=128, colourful=0.15)
            if m and game["eye"]:
                made_name = made_item_name(pkgs[v[1]]) if isinstance(v[1], int) and 0 <= v[1] < len(pkgs) else ""
                out["eye"].append({"id": v[2], "name": made_name or (names["eye"].get(v[2]) or v[0] or "Custom")[:60], "eye": _rgb_near(m["rgb"], game["eye"]), "rgb": m["rgb"]})
        elif v[3] in out["makeup"]:
            m = _tex_mean(planner, got[0])
            if m:
                made_name = made_item_name(pkgs[v[1]]) if isinstance(v[1], int) and 0 <= v[1] < len(pkgs) else ""
                out["makeup"][v[3]].append({"id": v[2], "name": made_name or (v[0] or "Custom")[:60], "rgb": m["rgb"], "alpha": m["alpha"], "layer": got[2],
                                            **({"areas": a} if v[3] in ("beard", "stubble") and (a := _tex_areas(planner, got[0])) else {})})
    own, bit = {}, face3d.AGE_BITS[3 if age == 4 else age]   # (2270: only the colours that come in a hairstyle for them; an elder's, in one for when they're younger)
    for p in sorted(photo_hair_db(planner)["parts"], key=lambda p: p["key"]):
        if _own_tone(p) and p["ages"] & bit and p["sex"] in (sex, "u"):
            own.setdefault(_own_tone(p), p["key"])
    for guid, part in sorted(own.items()):
        if guid in tones or re.fullmatch(_GAME_GUID, guid) or not re.fullmatch(_GUID, guid):
            continue
        rgb = hair_rgb(part)
        if rgb and game["hair"]:
            out["hair"].append({"id": guid, "name": names["hair"].get(guid, "Custom")[:60], "hair": _rgb_near(rgb, game["hair"]), "rgb": rgb})
    _told_apart(out["hair"])
    out["acc"] = [{"id": f, "name": x["name"], "menu": x["menu"], "look": x["look"]} for f, x in sorted(made_accessories(planner).items()) if "%d%s" % (age, sex) in x["at"]]   # (P3)
    cache[key] = out
    return out


HAIR_GRID = 64   # (0.48) a hairstyle's outline, front on, as 64 x 64 cells
HAIR_HEAD = True   # (0.67, D1) hair behind the face and bald scalp left out of the outline (hair exam: top five 10 -> 15 of 17)


def _front_depths(V, T, box, grid):
    """For each cell of the grid over box (as hair_outline), the front-most depth (y, the head's forward axis) of the
    mesh there, or None where it doesn't reach."""
    x0, x1, z0, z1 = box
    cw, ch = (x1 - x0) / grid, (z1 - z0) / grid
    depth = [None] * (grid * grid)
    if cw <= 0 or ch <= 0:
        return depth
    P = [((v[0] - x0) / cw, (z1 - v[2]) / ch, v[1]) for v in V]
    for t in T:
        (ax, ay, ad), (bx, by, bd), (qx, qy, qd) = P[t[0]], P[t[1]], P[t[2]]
        area = (bx - ax) * (qy - ay) - (by - ay) * (qx - ax)
        if abs(area) < 1e-9:
            continue
        lx, hx = max(0, int(min(ax, bx, qx))), min(grid - 1, int(max(ax, bx, qx)))
        ly, hy = max(0, int(min(ay, by, qy))), min(grid - 1, int(max(ay, by, qy)))
        for y in range(ly, hy + 1):
            py = y + 0.5
            for x in range(lx, hx + 1):
                px = x + 0.5
                w0 = ((bx - px) * (qy - py) - (by - py) * (qx - px)) / area
                w1 = ((qx - px) * (ay - py) - (qy - py) * (ax - px)) / area
                if w0 >= 0 and w1 >= 0 and w0 + w1 <= 1:
                    i = y * grid + x
                    d = w0 * ad + w1 * bd + (1 - w0 - w1) * qd
                    if depth[i] is None or d > depth[i]:
                        depth[i] = d
    return depth


def _turned(V, turn, mid=(0.0, 0.0)):
    """(13 Dec 2026) The mesh's points turned round an upright axis (z) through mid (x, y) by turn radians, as a photo
    taken from that side sees them: x across, y depth. The same turn as the page's drawHead (round the head's middle)."""
    if not turn:
        return V
    c, s, mx, my = math.cos(turn), math.sin(turn), mid[0], mid[1]
    return [((v[0] - mx) * c - (v[1] - my) * s + mx, (v[0] - mx) * s + (v[1] - my) * c + my, v[2]) for v in V]


def hair_outline(V, T, box, grid=HAIR_GRID, head=None, turn=0.0, mid=(0.0, 0.0)):
    """Which cells of a grid laid over box (x0, x1, z0, z1, in the head's own space: x across, z up; row 0 at the
    top, column 0 at x0) the mesh covers seen front on, as bytes (a bit a cell, row by row). head (0.67, D1): the
    head's own meshes [(V, T), ...] (face and bald scalp); hair behind them doesn't count, as a photo can't show it.
    turn: seen from a photo taken that far round (0 is face on), round mid (the head's middle, x and y)."""
    depth = _front_depths(_turned(V, turn, mid), T, box, grid)
    shade = [None] * (grid * grid)
    for hv, ht in head or ():
        for i, d in enumerate(_front_depths(_turned(hv, turn, mid), ht, box, grid)):
            if d is not None and (shade[i] is None or d > shade[i]):
                shade[i] = d
    on = bytearray(grid * grid // 8)
    for i, d in enumerate(depth):
        if d is not None and (shade[i] is None or d >= shade[i] - 0.002):   # (within 2 mm of the skin: lying on it)
            on[i >> 3] |= 1 << (i & 7)
    return bytes(on)


def hair_outlines(planner, age, sex, box, start=0, count=40, downloads=None, head=False, turn=0.0, mid=(0.0, 0.0), only=None):
    """(0.48) {"total", "items": [[key, name, file, outline (base64 of hair_outline, "" if it can't be read), colour, its file's size and time,
    its own hair colour or "", 1 if Put in the game can't write it yet (2272: _hair_cant)], ...]}
    for the hairstyles a Sim of this age and sex can wear (wardrobe's, custom content first), count of them from
    start; each worked out once (meshes only, no textures). downloads: that game folder's Downloads, readied first, as
    the wardrobe route does (the cache goes with each reading of the install)."""
    box = tuple(round(float(b), 4) for b in box)
    out = []
    with planner.__dict__.setdefault("_work", threading.Lock()):
        if downloads:
            planner.install.ready(downloads)
        items = wardrobe(planner, age, sex, "hair", downloads)
        if only is not None:   # (Phase 4b, 2c: only the items being tried on)
            items = [x for x in items if x[0] in only]
        cache = _cache(planner).setdefault("_hair_outlines", {})
        if cache.get("idx") is not planner.install.idx:
            cache.clear(); cache["idx"] = planner.install.idx
        shade = _head_meshes(planner, age, sex) if head else None   # (0.67, D1: the head and bald scalp hide the hair behind them)
        said = hair_told(planner, age, sex, items[start:start + count])
        for key, _, file in items[start:start + count]:
            name, colour, own = said[key]
            got = cache.get((key, box, bool(head), age, sex, turn, mid))   # (0.72c: the head and scalp depend on the age and sex)
            if got is None:
                got = ""
                try:
                    mname = planner._hair_materials(key)[0]
                    hm = planner._mesh(mname[:-len("_tslocator_gmdc")]) if mname else None
                    if hm and hm.v and hm.t:
                        got = base64.b64encode(hair_outline(hm.v, hm.t, box, head=shade, turn=turn, mid=mid)).decode()
                except Exception as e:  # noqa: BLE001 - one odd custom hair shouldn't stop the rest
                    log.info("Studio: the outline of hairstyle %s couldn't be made: %s", key, e)
                    got = ""
                if len(cache) > 4000:
                    cache.clear(); cache["idx"] = planner.install.idx
                cache[(key, box, bool(head), age, sex, turn, mid)] = got
            out.append([key, name, file, got, colour, hair_stamp(planner, planner.install.idx["gzps"][key][1]), own, int(_hair_cant(planner, key, age, sex))])   # (Phase 2: its colour by hairtone; 637: its file's size and time)
    return {"total": len(items), "items": out, "labels": wear_labels((x[1] for x in out), {x[1]: x[2] for x in out})}


# (0.67, D3) A hairstyle made to a photo (Make for the game's Hairstyles): the hair outside the head's own outline (seen front on)
# moved in or out from the head by a smooth factor round the head, so the hairstyle's outline comes closer to the
# hair in the photo. The roots and everything inside the head's outline stay where they are, the depth is kept (the
# back stays the style's own), and the factor is held to HAIR_SHAPE_RANGE so it never becomes something the game
# wouldn't draw. Kept as the factor's logarithm as a short Fourier series round the
# head (1 + 2 * HAIR_SHAPE_K numbers).
HAIR_SHAPE_K = 4
HAIR_SHAPE_RANGE = (0.9, 1.4)   # (shrinking further followed the photo's hair finder, which misses the soft edges of short hair)
HAIR_SHAPE_BINS = 72


def _head_meshes(planner, age, sex):
    """[(V, T), ...]: the plain head of that age and sex and its bald scalp (elders wear the adult one)."""
    rig, _why = planner.rig()
    hm0 = (rig or {}).get("heads", {}).get((age, sex))
    pfx = {5: "bu", 0: "pu", 1: "cu", 2: "t" + sex, 3: "a" + sex, 4: "a" + sex}.get(age, "a" + sex)   # (0.72c: 0 is a toddler, "pu"; 5 a baby)
    sc = planner._mesh(pfx + "hairbald")
    return [(m.v, m.t) for m in (hm0, sc) if m and m.v and m.t]


def head_profile(meshes, bins=HAIR_SHAPE_BINS):
    """(cx, cz, radii): the head seen front on, as a centre (across, up; a little above the middle, so rays reach
    the sides, top and chin) and its outline's distance from there in each of `bins` directions round it (bin 0
    pointing left of centre, at -180 degrees, then anticlockwise)."""
    pts = [(v[0], v[2]) for V, _t in meshes for v in V]
    if not pts:
        return None
    xs, zs = [p[0] for p in pts], [p[1] for p in pts]
    cx, cz = (min(xs) + max(xs)) / 2, min(zs) + 0.6 * (max(zs) - min(zs))
    R = [None] * bins
    gap = 0.25 * min(max(xs) - min(xs), max(zs) - min(zs)) * math.pi / bins   # (a quarter of a direction's width near the outline)
    for V, T in meshes:   # (along every triangle edge, so a direction between two points still gets its reach)
        for t in T:
            for a, b in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])):
                steps = max(1, min(400, math.ceil(math.hypot(V[b][0] - V[a][0], V[b][2] - V[a][2]) / max(gap, 1e-6))))
                for q in range(steps):
                    f = q / steps
                    x, z = V[a][0] + f * (V[b][0] - V[a][0]), V[a][2] + f * (V[b][2] - V[a][2])
                    r = math.hypot(x - cx, z - cz)
                    k = int((math.atan2(z - cz, x - cx) + math.pi) / (2 * math.pi) * bins) % bins
                    if R[k] is None or r > R[k]:
                        R[k] = r
    if all(r is None for r in R):
        return None
    for k in range(bins):   # (a direction nothing reached: between its nearest neighbours')
        if R[k] is None:
            lo = next((R[(k - d) % bins] for d in range(1, bins) if R[(k - d) % bins] is not None), 0.0)
            hi = next((R[(k + d) % bins] for d in range(1, bins) if R[(k + d) % bins] is not None), 0.0)
            R[k] = (lo + hi) / 2
    return cx, cz, R


def _head_profile_of(planner, age, sex):
    """head_profile of that age and sex's plain head and scalp, worked out once per reading of the game's files."""
    cache = _cache(planner).setdefault("_head_profiles", {})
    rig = (planner.rig()[0] or {}).get("heads")
    if cache.get("rig") is not rig:
        cache.clear(); cache["rig"] = rig
    if (age, sex) not in cache:
        cache[(age, sex)] = head_profile(_head_meshes(planner, age, sex))
    return cache[(age, sex)]


def _profile_at(R, a):
    bins = len(R)
    u = (a + math.pi) / (2 * math.pi) * bins - 0.5
    k = math.floor(u)
    f = u - k
    return R[k % bins] * (1 - f) + R[(k + 1) % bins] * f


def hair_shape_factor(shape, a, rng=HAIR_SHAPE_RANGE):
    """The reshape's factor in direction a (radians, as head_profile's), held to HAIR_SHAPE_RANGE."""
    v = shape[0] if shape else 0.0
    for k in range(1, (len(shape) - 1) // 2 + 1):
        v += shape[2 * k - 1] * math.cos(k * a) + shape[2 * k] * math.sin(k * a)
    lo, hi = rng
    return min(hi, max(lo, math.exp(v)))


def hair_reshape(shape, prof, rng=HAIR_SHAPE_RANGE):
    """A function giving a hair mesh's points (x across, y forward, z up) moved by this shape (see above), or None
    for no change."""
    if not shape or not prof or not any(abs(x) > 1e-4 for x in shape):
        return None
    cx, cz, R = prof

    def move(V):
        out = []
        for v in V:
            dx, dz = v[0] - cx, v[2] - cz
            r = math.hypot(dx, dz)
            a = math.atan2(dz, dx)
            rs = _profile_at(R, a)
            if r <= rs or r < 1e-9:
                out.append((v[0], v[1], v[2]))
                continue
            k = (rs + hair_shape_factor(shape, a, rng) * (r - rs)) / r
            out.append((cx + dx * k, v[1], cz + dz * k))
        return out
    return move


def _hair_reach(bits, known, box, prof, grid=HAIR_GRID):
    """For each direction round the head: (how far the hair reaches past the head's outline, in metres, or 0 if none;
    whether that reach is certain: False where the photo stops before the hair does). bits, known: bytes of a grid as
    hair_outline's (known None: the whole grid)."""
    cx, cz, R = prof
    x0, x1, z0, z1 = box
    cw, ch = (x1 - x0) / grid, (z1 - z0) / grid
    bins = len(R)
    hit = [[] for _ in range(bins)]
    edge = [None] * bins   # (the nearest unknown cell past the head in each direction)
    on = lambda b, i: (b[i >> 3] >> (i & 7)) & 1   # noqa: E731
    for j in range(grid):
        for i in range(grid):
            n = j * grid + i
            x, z = x0 + (i + 0.5) * cw, z1 - (j + 0.5) * ch
            a = math.atan2(z - cz, x - cx)
            k = int((a + math.pi) / (2 * math.pi) * bins) % bins
            out = math.hypot(x - cx, z - cz) - R[k]
            if out <= 0:
                continue
            if known is not None and not on(known, n):
                edge[k] = out if edge[k] is None else min(edge[k], out)
            elif on(bits, n):
                hit[k].append(out)
    step = 1.6 * max(cw, ch)
    res = []
    for k in range(bins):
        reach = 0.0
        for d in sorted(hit[k]):   # (outwards from the head while the hair carries on: a stray patch further out doesn't count)
            if d - reach > step:
                break
            reach = d
        res.append((reach, edge[k] is None or edge[k] > reach + step))
    return res


def _solve(A, b):
    """x for A x = b (a small square system, Gaussian elimination with pivoting); None if it's singular."""
    n = len(b)
    M = [list(A[i]) + [b[i]] for i in range(n)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(M[r][c]))
        if abs(M[p][c]) < 1e-12:
            return None
        M[c], M[p] = M[p], M[c]
        for r in range(n):
            if r != c:
                f = M[r][c] / M[c][c]
                M[r] = [M[r][q] - f * M[c][q] for q in range(n + 1)]
    return [M[i][n] / M[i][i] for i in range(n)]


def _iou(a, b, known, grid=HAIR_GRID):
    both = any_ = 0
    for n in range(grid * grid):
        if known is not None and not (known[n >> 3] >> (n & 7)) & 1:
            continue
        p, q = (a[n >> 3] >> (n & 7)) & 1, (b[n >> 3] >> (n & 7)) & 1
        both += p & q
        any_ += p | q
    return both / any_ if any_ else 0.0


def turned_reshape(shape, prof, turn=0.0, mid=(0.0, 0.0), rng=HAIR_SHAPE_RANGE):
    """(Phase 4b group 4) hair_reshape's move made in a view turned by turn round mid (prof: the head seen from that
    side), as a function of the mesh's own points; None for no change."""
    move = hair_reshape(shape, prof, rng)
    if move is None or not turn:
        return move
    return lambda V: _turned(move(_turned(V, turn, mid)), -turn, mid)


def _turned_profile(planner, age, sex, turn, mid):
    """head_profile of the head seen from a photo turned by turn round mid."""
    if not turn:
        return _head_profile_of(planner, age, sex)
    return head_profile([(_turned(V, turn, mid), T) for V, T in _head_meshes(planner, age, sex)])


def hair_shape_fit(planner, age, sex, key, box, photo, known, downloads=None, truth=None, rng=HAIR_SHAPE_RANGE, k=HAIR_SHAPE_K,
                   turn=0.0, mid=(0.0, 0.0), start=None):
    """(0.67, D3) {"shape": [...] (as hair_reshape's; [] when it doesn't help), "before", "after": how closely the
    hairstyle's outline matches the photo's hair (shared cells over all, 0-1) before and after}. photo, known: the
    photo's hair and which cells the photo covers, as hair_outline's bytes over box. truth (the bench's hairstyle
    exam): the key of the style really worn; adds "truth": [overlap with its outline before, after]. rng, k: the
    factor's range and the number of waves (the bench's measuring only: stored shapes use the defaults).
    (Phase 4b group 4) turn, mid: a photo taken that far round (as hair_outline's), the shape then made in that view
    (turned_reshape); start: a move made first (the face-on photo's, for a turned one); adds "move": the two as one
    function of the mesh's points, or None."""
    box = tuple(float(b) for b in box)
    with planner.__dict__.setdefault("_work", threading.Lock()):
        if downloads:
            planner.install.ready(downloads)
        if key not in planner.install.idx.get("gzps", {}):
            raise Bad("that hairstyle isn't in the game or its Downloads folder")
        mname = planner._hair_materials(key)[0]
        hm = planner._mesh(mname[:-len("_tslocator_gmdc")]) if mname else None
        if not (hm and hm.v and hm.t):
            raise Bad("that hairstyle's mesh couldn't be read")
        head = _head_meshes(planner, age, sex)
        prof = _turned_profile(planner, age, sex, turn, mid)
        if not prof:
            raise Bad("the head's mesh couldn't be read")
        V0 = start(hm.v) if start else hm.v
        ours = hair_outline(V0, hm.t, box, head=head, turn=turn, mid=mid)
        before = _iou(ours, photo, known)
        want, have = _hair_reach(photo, known, box, prof), _hair_reach(ours, None, box, prof)
        lo, hi = rng
        cell = max(box[1] - box[0], box[3] - box[2]) / HAIR_GRID
        rows = []
        bins = len(prof[2])
        for d in range(bins):
            (wp, sure), (hp, _s) = want[d], have[d]
            if not sure or hp < 1.5 * cell:   # (the photo doesn't show the end, or the style has no hair there to move)
                continue
            rows.append(((d + 0.5) / bins * 2 * math.pi - math.pi, math.log(min(hi, max(lo, wp / hp)))))
        n = 1 + 2 * k
        shape = []
        if len(rows) >= n:
            A = [[0.0] * n for _ in range(n)]
            b = [0.0] * n
            for a, y in rows:
                f = [1.0] + [g for w in range(1, k + 1) for g in (math.cos(w * a), math.sin(w * a))]
                for i in range(n):
                    b[i] += f[i] * y
                    for j in range(n):
                        A[i][j] += f[i] * f[j]
            for i in range(n):   # (a gentle hold on each wave, firmer on the finer ones: smooth shapes only)
                A[i][i] += 0.05 * len(rows) / bins * (1 + (i + 1) // 2) ** 2
            shape = [round(max(-0.5, min(0.5, v)), 4) for v in _solve(A, b) or []]
        move = turned_reshape(shape, prof, turn, mid, rng)
        made = hair_outline(move(V0), hm.t, box, head=head, turn=turn, mid=mid) if move else ours
        after = _iou(made, photo, known)
        if after <= before:   # (kept only when the outline comes closer to the photo's hair)
            shape, made, after, move = [], ours, before, None
        out = {"shape": shape, "before": round(before, 4), "after": round(after, 4)}
        if start or turn:
            out["move"] = (lambda V, a=start, b=move: b(a(V))) if start and move else move or start
        tname = planner._hair_materials(truth)[0] if truth and truth in planner.install.idx.get("gzps", {}) else None
        tm = planner._mesh(tname[:-len("_tslocator_gmdc")]) if tname else None
        if tm and tm.v and tm.t:
            real = hair_outline(tm.v, tm.t, box, head=head)
            out["truth"] = [round(_iou(ours, real, None), 4), round(_iou(made, real, None), 4)]
        return out


# (0.50) What an outfit looks like, for the closest to a photo: its main colours and how much of each limb it
# covers, from its own mesh (arms down, as Sims stand), bone weights and texture. Each point goes with its strongest
# bone: these are the skeleton's bone numbers (as face3d.ARM_BONES), checked on an adult's skeleton.
LOOK_PARTS = {"top": {2, 3, 4, 5, 9, 24, 40}, "up": {10, 11, 51, 25, 26, 53}, "fore": {12, 13, 27, 28, 50, 52},
              "thigh": {41, 45}, "shin": {42, 46}}


class _WithBones(dict):
    """An empty pose (nothing turned) that asks _body_mesh for each part's bone weights ("rig")."""
    skin = True


def outfit_look(planner, okey, head):
    """{"top": [r, g, b] or None, "low": [r, g, b] or None, "cover": [upper arm, forearm, thigh, shin], each 0-1 or
    -1 where the outfit has no points}, or None if it can't be read. Cloth is what isn't see-through over the skin."""
    v = planner.install.idx.get("outfits", {}).get(okey)
    parts = planner._body_mesh(v, okey, -1e9, _WithBones(), head) if v else None
    if not parts:
        return None
    acc = {r: [0, 0, 0, 0, 0] for r in LOOK_PARTS}   # (red, green, blue, cloth, all)
    for mesh, cloth, skin in parts:
        rig, img = mesh.get("rig"), planner.tex._load(cloth, 64)
        if not rig or not img:
            continue
        w, h, px = img
        uvb, idx = base64.b64decode(mesh["uv"]), base64.b64decode(rig["idx"])
        uv = struct.unpack("<%df" % (len(uvb) // 4), uvb)
        for j in range(min(mesh["n"], len(idx) // 4, len(uv) // 2)):
            part = next((r for r, bones in LOOK_PARTS.items() if idx[4 * j] in bones), None)
            if not part:
                continue
            x, y = min(w - 1, max(0, int(uv[2 * j] * w))), min(h - 1, max(0, int(uv[2 * j + 1] * h)))
            o, a = 4 * (y * w + x), acc[part]
            a[4] += 1
            if not skin or px[o + 3] >= 128:
                a[0] += px[o]; a[1] += px[o + 1]; a[2] += px[o + 2]; a[3] += 1
    colour = lambda r: [round(acc[r][i] / acc[r][3]) for i in range(3)] if acc[r][3] else None
    return {"top": colour("top"), "low": colour("thigh") or colour("shin"),
            "cover": [round(acc[r][3] / acc[r][4], 2) if acc[r][4] else -1 for r in ("up", "fore", "thigh", "shin")]}


def outfit_looks(planner, age, sex, start=0, count=25, downloads=None, only=None, bottoms=False):
    """(0.50) {"total", "items": [[key, name, file, look (outfit_look's, or None), 4 a top or 8 a full outfit, hair_stamp's], ...]} for the everyday outfits a
    Sim of this age and sex can wear (wardrobe's, as a photo Sim's own clothes are their everyday ones), count of them
    from start; each worked out once per reading of the install. The lock is let go between outfits, so Sims waiting
    to be drawn don't wait for the whole batch. bottoms (637): the everyday bottoms worn with a top instead (16)."""
    work = planner.__dict__.setdefault("_work", threading.Lock())
    with work:
        if downloads:
            planner.install.ready(downloads)
        every = set(studio_bottoms(planner, age, sex) if bottoms else studio_outfits(planner, age, sex, "everyday"))
        items = [x for x in wardrobe(planner, age, sex, "bottom" if bottoms else "outfit", downloads) if x[0] in every and (only is None or x[0] in only)]
        cache = _cache(planner).setdefault("_outfit_looks", {})
        if cache.get("idx") is not planner.install.idx or len(cache) > 4000:
            cache.clear(); cache["idx"] = planner.install.idx
        head = planner.model.head(age, sex)
    out = []
    for key, name, file, part in (x[:4] for x in items[start:start + count]):
        if (key, age, sex) not in cache:
            with work:
                try:
                    look = outfit_look(planner, key, head) if head and head.v else None
                except Exception as e:  # noqa: BLE001 - one odd custom outfit shouldn't stop the rest
                    log.info("Studio: the look of outfit %s couldn't be read: %s", key, e)
                    look = None
            cache[(key, age, sex)] = look
        v = planner.install.idx["outfits"].get(key)
        out.append([key, name, file, cache[(key, age, sex)], part, hair_stamp(planner, v[1]) if v else ""])
    return {"total": len(items), "items": out, "labels": wear_labels((x[1] for x in out), {x[1]: x[2] for x in out})}


def hat_hair(planner, key):
    """(974) A hairstyle with a hat, which neither hair list has, as they'd have it: Make for the game lists these too. None for any other."""
    v = planner.install.idx.get("gzps", {}).get(key)
    ovr = v[4] if v and len(v) > 7 and isinstance(v[4], list) else []
    if v and not HAT_HAIR.match(v[0] or "") and len(v) > 7 and v[5] is not None and v[3] and (
            v[5] & 2 or any(_HAT_SUBSETS.search(str(x[0] if isinstance(x, list) and x else "")) for x in ovr)):   # (1273: one made here, or a maker's: by its own fields)
        return {"sex": {1: "f", 2: "m"}.get(v[7], "u"), "ages": v[3], "name": v[0] or "", "cc": True}
    m = HAT_HAIR.match(v[0] or "") if v else None
    ages = m and (v[3] or {"p": 1, "c": 2, "t": 4, "y": 64, "a": 8 | 64, "e": 16}.get(m.group(1), 0))
    return {"sex": m.group(2), "ages": ages, "name": v[0], "cc": True} if ages else None


def part_made_for(planner, key, part, age, sex):
    """Whether the game or Downloads has this top (4) or bottom (16), made for this age and sex."""
    import face3d
    v = planner.install.idx.get("outfits", {}).get(key)
    return bool(v and v[5] == part and (v[2] or 0) & (8 if age == 3 else face3d.AGE_BITS.get(age, 8)) and (not v[3] or v[3] & face3d.GENDER_BITS[sex]))


def wear_on(planner, game, out, age, sex, stance, outfit=None, hair=None, tone=None, skin_guid="", shape=None, bottom=None, making=False, partner=None, theirs=False):
    """The Sim in out (sim_face's or photo_face's) wearing this outfit or hairstyle instead (keys from wardrobe).
    tone, skin_guid: their skin, as sim_face had it (a custom skin's body under the clothes). shape (0.72): face3d.body_shape's,
    for a fat or fit Sim.
    bottom: the bottom worn with a top outfit (chosen in Try on, or one being recoloured in Make for the game);
    without one, the tracker picks it (bottom_for). making: shown in Make for the game, whoever it's for (1282: a
    young adult's own clothes are on no grown-up's list, so they were never drawn). theirs (N2): what a photo Sim's record says they wear, which a
    copied Sim may have from the game though no list offers it; only made for their age and sex."""
    import face3d
    face = out.get("face") or {}
    if tone is None:
        m = re.search(r"face-s(\d)", (face.get("tex") or [""])[0] or "")
        tone = int(m.group(1)) if m else 2
    bit = face3d.AGE_BITS.get(age, 8)
    with planner.__dict__.setdefault("_work", threading.Lock()):
        def made_for(key, part):
            return part_made_for(planner, key, part, age, sex)
        if outfit and not making and not (theirs and any(made_for(outfit, part) for part in (4, 8))) and not any(outfit in studio_outfits(planner, age, sex, c) for c in face3d.OUTFIT_CATS) and outfit not in other_everyday(planner, age, sex) \
                and not (bottom and made_for(outfit, 4)):   # (O1: the top they came in, which Create-a-Sim may not list, as Bella Goth's)
            raise Bad("it isn't made for their age and sex")
        if bottom and not making and not (outfit and made_for(bottom, 16)):
            raise Bad("it isn't made for their age and sex")
        if hair:
            p = photo_hair_db(planner)["by_key"].get(hair) or planner._hair_db()["by_key"].get(hair) or hat_hair(planner, hair)   # (Phase 2: either list's)
            if not p or p["sex"] not in (sex, "u") or not p["ages"] & bit or (p["name"].startswith("casie_") and not p.get("cc") and not theirs):
                raise Bad("it isn't made for their age and sex")
        try:
            planner._whole, planner._studio, planner._anim_key, planner._partner_age = True, True, "", partner if partner in (2, 3, 4) else None
            planner._stance_key = stance if stance in face3d.STANCE_KEYS + face3d.COUPLE_STANCE_KEYS + face3d.OBJECT_POSE_KEYS else ""
            planner._turns = planner._head_turns = None
            planner._turns = planner._pose_turns(age, sex, None)
            rig, _ = planner.rig(game)
            href = ((rig or {}).get("heads") or {}).get((age, sex)) or planner.model.head(age, sex)
            if outfit:
                body = planner.body(outfit, age, sex, tone, href, skin_guid or "", shape=shape if shape and (any(shape[:2]) or shape[2]) else None,
                                    **({"bottom": bottom} if bottom else {}))
                if not body:
                    raise Bad("its file couldn't be read")
                body["own"] = False
                face["body"] = body
            if hair:
                # (941: only the beard, glasses and jewellery stay: the old hairstyle's own base showed through a thin new one)
                was = [m for m in (face.get("hair") or {}).get("more") or [] if m.get("beard") or m.get("acc")]
                got = planner._hair_entry(hair, planner.install.idx["gzps"][hair][0], scalp=face3d.scalp_texture(age, sex, tone), own=True)   # (the part's key, then its name, as _parent_face asks)
                if not got:
                    raise Bad("its file couldn't be read")
                if was:
                    got.setdefault("more", []).extend(was)   # (a beard or moustache stays)
                face["hair"] = got
        finally:
            planner._whole, planner._studio, planner._anim_key, planner._partner_age = False, False, "", None
            planner._turns = planner._head_turns = None
    return face3d._drop_private(out)


def _wear_args(qs):
    """(outfit key or None, hair key or None, bottom key or None) from a request; Bad if they aren't keys."""
    o, hk, low = (qs.get(k, [""])[0] for k in ("wear", "whair", "wbottom"))
    if any(k and not re.fullmatch(WEAR_KEY, k) for k in (o, hk, low)) or low and not o:
        raise Bad("bad request")
    return o or None, hk or None, low or None


