"""(8.47) cc_check's reading of a made roof covering or ground paint (studio/outdoors.py), on its own terms: nothing here calls the maker."""
import re
import struct

ROOF, GROUND = 0xACA8EA06, 0x4DCADB7E
WHAT = {ROOF: "roof covering entry", GROUND: "ground paint entry"}
BOTH = {"name": str, "description": str, "guid": int, "cost": int, "deprecated": int, "showincatalog": int, "version": int, "nicenessmultiplier": float,
        "crapscore": float, "resourcerestypeid": int, "resourcegroupid": int, "resourceid": int, "stringsetrestypeid": int, "stringsetgroupid": int,
        "stringsetid": int, "type": str}
FIELDS = {ROOF: dict(BOTH, texturetop=str, texturetopbump=str, textureunder=str, textureedges=str, texturetrim=str, mayusebump=int),
          GROUND: dict(BOTH, texturetname=str, soundsuffix=str, brushwidth=int)}
FIXED = {"deprecated": 0, "showincatalog": 1, "version": 2, "nicenessmultiplier": 1.0, "crapscore": 0.0}
ONLY = {ROOF: {"type": {"roof"}, "cost": {0, 1, 5}, "mayusebump": {0}},
        GROUND: {"type": {"terrainPaint"}, "cost": {0}, "brushwidth": {3}, "soundsuffix": {"", "grass", "dirt", "beach", "gravel"}}}
OWN = {ROOF: {"texturetop": {(512, 512)}, "textureunder": {(64, 64)}, "textureedges": {(64, 64)}, "texturetrim": {(64, 64)}},
       GROUND: {"texturetname": {(256, 256), (512, 512)}}}
GAME_BUMP = re.compile(r"roof-[a-z0-9-]{1,60}-bump")


def _blocks(d, w, h):
    """Every colour block of a picture record's levels, smallest level first: 8 bytes each (DXT1), or 16 (DXT3)."""
    counts = []
    while True:
        counts.append(((w + 3) // 4) * ((h + 3) // 4))
        if w == h == 1:
            break
        w, h = max(1, w // 2), max(1, h // 2)
    size = 8 if len(d) < 16 * sum(counts) else 16
    o, out = len(d) - 8 - sum(5 + size * n for n in counts), []   # (the levels are last but for eight bytes, each with five before it)
    for n in reversed(counts):
        out += [d[o + 5 + size * k:o + 5 + size * (k + 1)] for k in range(n)]
        o += 5 + size * n
    return out


def check(t, props, raw, entries, g, i, world):
    """Raises cc_check.Bad unless the entry has exactly the game's own fields with values its own use, names itself, its own text list, a GUID nothing
    has, the game's bump (which the game never draws) and textures of this package in the game's sizes, with nothing else in the package."""
    from studio import cc_check as c
    what = WHAT[t]
    bad = lambda why: c.Bad("The %s %s." % (what, why))
    if set(props) != set(FIELDS[t]):
        raise bad("doesn't have exactly the values the game's own have")
    for k, kind in FIELDS[t].items():
        if type(props[k]) is not kind and not (kind is float and type(props[k]) is int):
            raise bad("holds a “%s” of a kind the game's own don't" % k)
    if any(props[k] != v for k, v in FIXED.items()) or any(props[k] not in v for k, v in ONLY[t].items()):
        raise bad("has a setting the game's own never use")
    if (props["resourcerestypeid"], props["resourcegroupid"], props["resourceid"]) != (t, g, i):
        raise bad("doesn't name itself")
    strs = [e for e in entries if e[:3] == (c.T["STR#"], g, props["stringsetid"])]
    if (props["stringsetrestypeid"], props["stringsetgroupid"], len(strs)) != (c.T["STR#"], g, 1):
        raise bad("has no text list in the package")
    lines = c.read_str(raw[strs[0][4]:strs[0][4] + strs[0][5]], c.WHAT[c.T["STR#"]])
    if [(x[0], x[1]) for x in lines] != [(1, props["name"]), (1, props["description"]), (1, str(props["cost"]))]:
        raise bad("has a text list that doesn't say its name, description and price")
    for k in ("name", "description"):
        c.shown_text(props[k], what, empty=k == "description")
        if len(props[k]) > 200:
            raise bad("has a name or description that's too long")
    guid = props["guid"]
    if guid in (0, 0xFFFFFFFF) or guid in world.covering_guids or guid in world.object_guids:
        raise bad("has a GUID that's already used in the game or Downloads")
    if t == ROOF and props["texturetopbump"] and not GAME_BUMP.fullmatch(props["texturetopbump"].lower()):
        raise bad("names a bump that isn't one of the game's roofs'")
    seen = set()
    for k, sizes in OWN[t].items():
        name = props[k]
        if not name.lower().startswith(c.PREFIX + "s2t_"):
            raise bad("names a texture that isn't the tracker's own")
        tg, ti, ti2 = c.name_key(name + "_txtr", c.T["TXTR"])
        found = [e for e in entries if e[:4] == (c.T["TXTR"], tg, ti, ti2)]
        if len(found) != 1 or found[0] in seen:
            raise bad("names a texture that isn't in the package")
        seen.add(found[0])
        tex = c.read_rcol(raw[found[0][4]:found[0][4] + found[0][5]], c.T["TXTR"])["block"]
        if (tex["width"], tex["height"]) not in sizes or tex["format"] != 4 or tex["levels"] != max(tex["width"], tex["height"]).bit_length():
            raise bad("has a texture that isn't a size and format the game's own use")
    if t == GROUND:   # (its other picture, which the entry doesn't name: the same size, a level more see-through, or the game writes on the ground)
        tg, ti, ti2 = c.name_key(props["texturetname"] + "_detail_txtr", c.T["TXTR"])
        found = [e for e in entries if e[:4] == (c.T["TXTR"], tg, ti, ti2)]
        over = c.read_rcol(raw[found[0][4]:found[0][4] + found[0][5]], c.T["TXTR"])["block"] if len(found) == 1 else {}
        if [over.get(k) for k in ("width", "height", "format", "levels")] != [tex["width"], tex["height"], 5, tex["levels"]]:
            raise bad("has no detail picture to go over it")
        whole = lambda e: _blocks(raw[e[4]:e[4] + e[5]], tex["width"], tex["height"])
        first = next(e for e in entries if e[:4] == (c.T["TXTR"],) + tuple(c.name_key(props["texturetname"] + "_txtr", c.T["TXTR"])))
        if whole(found[0]) != [b"\xdd" * 8 + x for x in whole(first)]:
            raise bad("has a detail picture that isn't its own again")
        seen.add(found[0])
    if len(entries) != 2 + len(seen):
        raise bad("shares its package with something it doesn't need")


# ---------------------------------------------------------------- fences (studio/fences.py)
FENCE = 0x2CB230B8
WHAT[FENCE] = "fence entry"
FENCE_FIELDS = dict(BOTH, rail=str, diagrail=str, post=str, height=float, maywalkover=int, posttilespacing=int, ishalfwall=int, bearsload=int, noshadow=int, isgreenhouse=int)
CS = b"\x0bcSGResource"


def _s7(n):
    return (bytes([len(n)]) if len(n) < 128 else bytes([len(n) & 0x7F | 0x80, len(n) >> 7])) + n.encode("latin1")


def _names_and_rest(c, d, what):
    """(the record's own name, the record without it) of a model or shape."""
    at = d.find(CS)
    if at < 0 or d.count(CS) != 1:
        raise c.Bad("A fence's %s isn't laid out as the game's own are." % what)
    r = c.R(d, what)
    r.o = at + len(CS) + 8
    start = r.o
    name = r.s7()
    return name, d[:start], d[r.o:]


def _parts(c, d):
    """(everything before its parts, [(subset, nine bytes, material)], everything after) of a shape without its name."""
    block = c.read_rcol(d, c.T["SHPE"])["block"]
    first = block["parts"][0][0].encode("latin1")
    at = d.find(struct.pack("<I", len(block["parts"])) + bytes([len(first)]) + first)
    r, rows = c.R(d, "shape"), []
    if at < 0:
        raise c.Bad("A fence's shape isn't laid out as the game's own are.")
    r.o = at + 4
    for _ in block["parts"]:
        rows.append((r.s7(), r.s7(), r.raw(9)))
    return d[:at], rows, d[r.o:]


def check_fence(raw, entries, world, rep):
    """The whole package of a made fence: the entry (check's rules, and every number the game's own fence's it's a copy of), three or two models that
    are the game's own but for their names, link and materials, and materials that are the game's own but for the texture they name. Raises cc_check.Bad."""
    from studio import cc_check as c
    T, bad = c.T, c.Bad
    game = getattr(world, "made_fences", None)
    if game is None:
        raise bad("The game's own fences couldn't be read to check this one against.")
    by = {e[:4]: raw[e[4]:e[4] + e[5]] for e in entries}
    if len({(t, i) for t, _, i, _ in by}) != len(entries) or any(e[1] != c.GROUP for e in entries):
        raise bad("A fence's package holds two resources with one ID, or one outside the tracker's own group.")
    for t, _, i, _ in by:
        if t not in (FENCE, T["STR#"], T["CRES"], T["SHPE"], T["TXMT"], T["TXTR"]):
            raise bad("A fence's package holds something more than it needs.")
        where = world.clash(t, i)
        if where:
            raise bad("%s has the same ID as %s." % (c.label(t).capitalize(), "one of the game's own" if where == "game" else "one in “%s” in Downloads" % where))
    ent = [k for k in by if k[0] == FENCE]
    strs = [k for k in by if k[0] == T["STR#"]]
    if len(ent) != 1 or len(strs) != 1 or ent[0][3] or strs[0][3]:
        raise bad("A fence's package doesn't hold one entry and its text list.")
    p = c.read_cpf(by[ent[0]], WHAT[FENCE])
    if set(p) != set(FENCE_FIELDS) or any(type(p[k]) is not v and not (v is float and type(p[k]) is int) for k, v in FENCE_FIELDS.items()):
        raise bad("A fence entry doesn't have exactly the values the game's own have.")
    if any(p[k] != v for k, v in FIXED.items()) or p["type"] != "fence" or not 0 <= p["cost"] <= 1000:
        raise bad("A fence entry has a setting the game's own never use.")
    if (p["resourcerestypeid"], p["resourcegroupid"], p["resourceid"]) != ent[0][:3] or (p["stringsetrestypeid"], p["stringsetgroupid"], p["stringsetid"]) != strs[0][:3]:
        raise bad("A fence entry doesn't name itself and its text list.")
    if [(x[0], x[1]) for x in c.read_str(by[strs[0]], c.WHAT[T["STR#"]])] != [(1, p["name"]), (1, p["description"]), (1, str(p["cost"]))]:
        raise bad("A fence's text list doesn't say its name, description and price.")
    for k in ("name", "description"):
        c.shown_text(p[k], "fence", empty=k == "description")
        if len(p[k]) > 200:
            raise bad("A fence's name or description is too long.")
    if p["guid"] in (0, 0xFFFFFFFF) or p["guid"] in world.covering_guids or p["guid"] in world.object_guids:
        raise bad("A fence's GUID is already used in the game or Downloads.")
    used, sources, texs = {ent[0], strs[0]}, {}, set()

    def own(name, t, ending):
        if not name.lower().startswith(c.PREFIX + "s2t_"):
            raise bad("A fence names something that isn't the tracker's own.")
        g, i, i2 = c.name_key(name + ending, t)
        if (t, g, i, i2) not in by:
            raise bad("A fence names something that isn't in the package.")
        used.add((t, g, i, i2))
        return (t, g, i, i2)
    mats = {}
    for k in ("rail", "diagrail", "post"):
        if not p[k]:
            continue
        ck = own(p[k], T["CRES"], "_cres")
        name, a, b = _names_and_rest(c, by[ck], "model")
        sk = own(p[k], T["SHPE"], "_fence_shpe")
        sname, sa, sb = _names_and_rest(c, by[sk], "shape")
        if (name.lower(), sname.lower()) != (p[k].lower() + "_cres", p[k].lower() + "_fence_shpe"):
            raise bad("A fence's model isn't named as its entry says.")
        items = c.read_rcol(by[sk], T["SHPE"])["block"]["items"]
        if len(items) != 1 or not items[0].lower().endswith("_tslocator_gmnd") or items[0].startswith("##"):
            raise bad("A fence's shape names a mesh that isn't the game's.")
        src = sources[k] = items[0].lower()[:-len("_tslocator_gmnd")]
        theirs = game.model(src)
        if not theirs:
            raise bad("A fence's model isn't one of the game's.")
        _, ga, gb = _names_and_rest(c, theirs, "model")
        link = struct.unpack_from("<4I", theirs, 8)
        if a[8:24] != struct.pack("<4I", sk[1], sk[2], sk[3], sk[0]) or a[:8] + a[24:] != ga[:8] + ga[24:] or b != gb:
            raise bad("A fence's model isn't the game's own but for its name and link.")
        shape = game.linked("shpe", (link[3], link[0], link[1], link[2]))
        if not shape:
            raise bad("A fence's shape isn't one of the game's.")
        gname, _, _ = _names_and_rest(c, shape, "shape")
        (x0, rows, x1), (y0, grows, y1) = _parts(c, by[sk]), _parts(c, shape)
        blank = lambda d, n: d.replace(_s7(n), b"\0", 1)
        if blank(x0, sname) != blank(y0, gname) or x1 != y1 or [(r[0], r[2]) for r in rows] != [(r[0], r[2]) for r in grows]:
            raise bad("A fence's shape isn't the game's own but for its name and materials.")
        for (part, m, _), (_, gm, _) in zip(rows, grows):
            if m.lower() == gm.lower():
                continue
            mk = own(m, T["TXMT"], "_txmt")
            if mats.setdefault(mk, gm.lower()) != gm.lower():
                raise bad("A fence's material stands for two of the game's.")
    names = [str(game.items().get(g, {}).get("name", "")) for g, q in game.items().items()
             if q.get("type") == "fence" and all(str(q.get(k) or "").lower() == sources.get(k, "") for k in ("rail", "diagrail", "post"))
             and all(int(q.get(k, d)) == p[k] for k, d in (("maywalkover", 0), ("posttilespacing", 1), ("ishalfwall", 0), ("bearsload", 0), ("noshadow", 0), ("isgreenhouse", 0)))
             and abs(float(q.get("height") or 0) - p["height"]) < 1e-3]
    if not names:
        raise bad("A fence's height, posts and models aren't those of one of the game's own fences.")
    for mk, gm in mats.items():
        mine, theirs = c.read_rcol(by[mk], T["TXMT"])["block"], c.read_rcol(game.material(gm) or b"", T["TXMT"])["block"]
        was = str(theirs["props"].get("stdMatBaseTextureName", "")).lower()
        now = str(mine["props"].get("stdMatBaseTextureName", ""))
        texs.add(own(now, T["TXTR"], "_txtr"))
        back = {k: was if str(v) == now else v for k, v in mine["props"].items()}
        same = lambda q: {k: str(v).lower() if k.startswith("stdMatBase") and k.endswith("TextureName") else v for k, v in q.items()}
        if mine["kind"] != theirs["kind"] or same(back) != same(theirs["props"]) or \
                [was if x == now else x.lower() for x in mine["textures"]] != [x.lower() for x in theirs["textures"]]:
            raise bad("A fence's material isn't the game's own but for its texture.")
    for tk in texs:
        c.read_rcol(by[tk], T["TXTR"])
    if not texs or used != set(by):
        raise bad("A fence's package holds something nothing in it uses.")
    for t, g, i, i2 in by:
        rep.resources.append({"type": t, "group": g, "instance": i, "instance2": i2, "name": None, "kind": "FENCE" if t == FENCE else c.NAMES[t]})
