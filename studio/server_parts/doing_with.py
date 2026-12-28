# Sims 2 Tracker Studio's server: doing one thing with another (E8): reading the paper on the sofa, painting at an
# easel, playing the piano, and the game's own movement for what a Sim holds.
# One of the files studio/studio_server.py runs into its own namespace, in the order of SERVER_PARTS, so every
# name here is still studio_server.<name>.

# How the game says which thing goes with which: an animation's own events (clip_events) name the thing, the point on
# the Sim it's put on and the animation it's posed by. The tables below were made from those with
# tools/studio_doings.py, which lists them for any clip; the game's behaviour code isn't read. Nothing of the game's
# is kept here but the names, and what a game hasn't got is left out of the lists.

# ---- more ways to use a seat, with a thing in their hands. As USES (lot_objects.py); each plays over the seat's own idle.
_HELD_USES = [("u-paper", "Reading the newspaper", "sit", ["{a}2o-newspaper-read-loopbreathe"], ("lap", "lap")),
              ("u-magazine", "Reading a magazine", "sit", ["{a}2o-magazine-read-loopbreathe"], ("lap", "lap")),
              ("u-crisps", "Eating crisps", "sit", ["{a}2o-snackbag-eat-loop"], ("lap", "lap")),
              ("u-mug", "Drinking from a mug", "sit", ["{a}2o-coffeemug-drink-loopsip"], ("lap", "lap")),
              ("u-meal", "Eating a meal", "dine", ["{a}2o-plate-eat-loopspear-table"], ("lap", "lap")),
              ("u-dinepaper", "Reading the newspaper at the table", "dine", ["{a}2o-newspaper-read-loopbreathe"], ("lap", "lap")),
              ("u-dinemug", "Having a drink at the table", "dine", ["{a}2o-coffeemug-drink-loopsip"], ("lap", "lap")),
              # ---- pieces to stand, sit or lie at that aren't seats (STATIONS says where)
              ("u-easel", "Painting", "easel", ["{a}2o-easel-practicepainting-loopbigstrokes"], ("", "")),
              ("u-piano", "Playing the piano", "piano", ["{a}2o-piano-play-loopmiddle"], ("", "")),
              ("u-drums", "Playing the drums", "drums", ["{a}2o-drums-play-mediumskill-loop1"], ("", "")),
              ("u-bike", "Riding the exercise bike", "bike", ["{a}2o-exercisebike-midskill-loop"], ("", "")),
              ("u-treadmill", "Running on the treadmill", "treadmill", ["{a}2o-treadmill-run-lowskill-runloop"], ("", "")),
              ("u-punchbag", "Hitting the punch bag", "punchbag", ["{a}2o-punchingbag-punch-loopjab"], ("", "")),
              ("u-telescope", "Looking through the telescope", "telescope", ["{a}2o-telescopecheap-lookthrough-breatheloop"], ("", "")),
              ("u-decks", "Playing records", "decks", ["{a}2o-djbooth-spin-loopmix"], ("", "")),
              ("u-pottery", "Making a pot", "pottery", ["{a}2o-potterywheel-build-stage1-loop"], ("", "")),
              ("u-hammock", "Lying in the hammock", "hammock", ["{a}2o-hammock-relax-loop1"], ("belly", "belly"))]
USES.extend(_HELD_USES)
USE_KEYS.extend(k for k, *_ in _HELD_USES)

# {use: [(the thing, the animation it's posed by or "", the moment (a share of it), the Sim's point)]}
USE_HELD = {"u-paper": [("newspaperreading", "o2a-newspaper-read-loopbreathe", 0.0, "r_hand_grip")],
            "u-magazine": [("magazine", "o2a-magazine-read-loopbreathe", 0.0, "r_hand_grip")],
            "u-crisps": [("foodchipbag", "o2a-snackbag-dn-eat-loop", 0.0, "r_hand_grip")],
            "u-mug": [("tikimug", "o2a-coffeemug-carry-coffeemug-pose", 0.0, "r_hand_grip")],
            "u-easel": [("easelpaintbrush", "o2a-easel-practicepainting-start", 1.0, "r_hand_grip"),
                        ("easelpalette", "o2a-newpalletepose", 0.0, "l_hand_grip")],
            "u-drums": [("accessorydrumstick", "", 0.0, "r_hand_grip"), ("accessorydrumstick", "", 0.0, "l_hand_grip")]}
USE_HELD["u-dinepaper"], USE_HELD["u-dinemug"] = USE_HELD["u-paper"], USE_HELD["u-mug"]
HELD_LABELS = {"u-paper": "Newspaper", "u-dinepaper": "Newspaper", "u-magazine": "Magazine", "u-crisps": "Crisps", "u-mug": "Mug",
               "u-dinemug": "Mug", "u-easel": "Paintbrush and palette", "u-drums": "Drumsticks"}
USE_EATING["u-meal"] = ("utensilfork", "o2a-plate-transeat-table-utensilfork-rhand-pose", "r_hand_grip", "r_hand",
                        ("platedinner", "foodeatspaghetti"), "pelvis", "Dinner plate and fork")

# {what it's used as (a use's third value): (the models' names begin with, the piece's own places Sims play it from
# (the first it has), a turn to add, its clips' height above the floor)}. The clips play from those places as they do
# in the game: a "route" place on the floor beside the piece, or the seat it holds the Sim at.
STATIONS = {"easel": (("easel",), ("route_easel_0_n",), 0.0, 0.0),
            "piano": (("pianogrand", "pianoupright"), ("slot_piano_0",), 0.0, 0.0),
            "drums": (("musicdrumkit",), ("",), 0.0, 0.0),   # ("": the piece's own origin)
            "bike": (("exercisebike",), ("containment_exercisebike_0",), -math.pi / 2, 0.0),
            "treadmill": (("exercisetreadmill",), ("route_exercisetreadmill_n",), 0.0, 0.0),
            "punchbag": (("punchingbag",), ("route_punchingbag_0_se",), 0.0, 0.0),
            "telescope": (("telescopecheap", "telescopeexpensive"), ("route_0_s",), 0.0, 0.0),
            "decks": (("djbooth",), ("route_djbooth_0_s",), 0.0, 0.0),
            "pottery": (("potterywheel",), ("route_table_std_0_n_0",), 0.0, 0.0),
            "hammock": (("tropicalhammock",), ("sim_containment_anim_0_trans",), 0.0, 0.79)}
_NOT_STATION = re.compile(r"paintbrush|palette|painting|blur|lod\d|light$")
# what stands on a piece while it's used, which the game puts there: {what it's used as: (the thing, the animation it's posed by, the piece's place)}
STATION_WITH = {"easel": ("easelpainting", "o-easel-paintingpose", "slot_easel_painting")}
# a part of the piece itself the game shows only then, in a plain colour of its own: {what it's used as: (mesh, group, material)}
STATION_PART = {"pottery": ("potterywheel_tslocator_gmdc", "clay", "potterywheel_clay")}
# a piece whose cloth is cut out by its picture (a hammock's ropes): its pixels under the material's limit are left out
STATION_CUT = {"hammock": ("fabric", 127)}
# the pieces Scene can add for a Sim to use at once, one of each (the first the game has: 1534, only a pack has the grand piano): [model, its name on the list, what it's used as]
STATION_ADDS = [["easel", "An easel", "easel"], ["pianogrand", "A grand piano", "piano"], ["pianouprightsaloon", "An upright piano", "piano"], ["musicdrumkit", "A drum kit", "drums"],
                ["exercisebike", "An exercise bike", "bike"], ["exercisetreadmill", "A treadmill", "treadmill"],
                ["punchingbag", "A punch bag", "punchbag"], ["telescopecheap", "A telescope", "telescope"], ["telescopeexpensive", "A telescope", "telescope"], ["djbooth", "A DJ booth", "decks"],
                ["potterywheel", "A pottery wheel", "pottery"], ["tropicalhammock", "A hammock", "hammock"]]


def station_use(model):
    """What a piece that isn't a seat is used as (STATIONS), or ""."""
    return "" if _NOT_STATION.search(model) else next((u for u, (names, *_) in STATIONS.items() if model.startswith(names)), "")


def station_spots(planner, model):
    """[[x, y, z, turn]] where a Sim is put to use a STATIONS piece, in its own space, as object_stage's "slots"."""
    import face3d
    use = station_use(model)
    if not use:
        return []
    nodes = face3d.Planner.object_nodes(planner, model)
    _, places, turn, _ = STATIONS[use]
    got = next((nodes[n] for n in places if n in nodes), {"at": (0.0, 0.0, 0.0), "turn": (0.0, 0.0, 0.0, 1.0)} if "" in places and nodes else None)
    return [[round(got["at"][0], 4), round(got["at"][1], 4), 0.0, round(face3d.node_yaw(got["turn"]) + turn, 4)]] if got else []


def station_things(planner, model):
    """What the game stands on a STATIONS piece while it's used (STATION_WITH), as _posed_prop gives it in the piece's own space, or None."""
    import face3d
    model2, clip, place = STATION_WITH.get(station_use(model), ("", "", ""))
    nodes = face3d.Planner.object_nodes(planner, model) if model2 else {}
    d = planner._obj_res("cres", model2 + "_cres") if place in nodes else None
    if not d:
        return None
    try:
        with _USE_LOCK:
            files = _use_files(planner)
        osk, at = object_skeleton(d), nodes[place]
        rel = _thing_pose(files, osk, clip, 0.0)
        return _posed_prop(planner, model2, osk, {n: _on((tuple(at["turn"]), list(at["at"])), x) for n, x in rel.items()}, ((0.0, 0.0, 0.0, 1.0), (0.0, 0.0, 0.0)))
    except (OSError, ValueError, KeyError, TypeError, IndexError, StopIteration, struct.error):
        return None   # (the piece on its own)


def station_part(planner, use):
    """STATION_PART's part of a piece, as object_stage gives one, or None."""
    import face3d
    mesh, group, mat = STATION_PART.get(use, ("", "", ""))
    d, m = planner._obj_res("gmdc", mesh) if mesh else None, planner._obj_res("txmt", mat + "_txmt") if mat else None
    try:
        rgb = [max(0, min(255, round(255 * float(c)))) for c in face3d._txmt_value(m, "stdMatDiffCoef").split(",")[:3]] if d and m else []
        whole, at = face3d.Mesh(d) if len(rgb) == 3 else None, 0
        for g, n in zip(whole.groups, whole.group_sizes) if whole else ():
            if g.lower() == group:
                used = sorted({j for t in whole.t[at:at + n] for j in t})
                new, tid = {j: i for i, j in enumerate(used)}, planner._tid("ob", "plain-%02x%02x%02x" % tuple(rgb))
                if planner._png(tid, lambda: (4, 4, 0, bytes(rgb + [255]) * 16)):
                    return {"mesh": face3d.mesh_json([whole.v[j] for j in used], [(0.0, 0.0)] * len(used), [tuple(new[j] for j in t) for t in whole.t[at:at + n]],
                                                     [whole.n[j] for j in used]), "tex": tid}
            at += n
    except (ValueError, IndexError, AttributeError, TypeError, struct.error):
        pass   # (the piece without it)
    return None


def as_station(planner, model, stage, dz=0.0):
    """A piece as Scene draws it, with where a Sim uses it and what stands on it added where it's one of STATIONS."""
    spots = stage and not stage.get("use") and station_spots(planner, model)
    if not spots:
        return stage
    more, parts, glass = station_things(planner, model), list(stage["body"]["parts"]), list((stage.get("hair") or {}).get("more") or [])
    if more and not dz:   # (off the floor of an upper storey the piece's own points are moved, and these aren't)
        parts += more["parts"]
        glass += more["more"] or []
    own = not dz and station_part(planner, station_use(model))
    if own:
        parts.append(own)
    cut, limit = STATION_CUT.get(station_use(model), ("", 0))
    for p in [p for p in parts if cut and cut in str(p["tex"])]:
        parts.remove(p)
        glass.append({"mesh": dict(p["mesh"], solid=0, tested=[[0, len(base64.b64decode(p["mesh"]["tri"])) // (4 if p["mesh"].get("tri32") else 2), limit]]), "tex": p["tex"]})
    return dict(stage, body={"parts": parts}, hair={"more": glass} if glass else None, use=station_use(model),
                slots=[[x, y, z + dz, t] for x, y, z, t in spots])


def doing_clips():
    """Every clip of a thing's own the tables above name (_use_files looks them up with the rest)."""
    return ({c + "_anim" for things in USE_HELD.values() for _, c, *_ in things if c} | {c + "_anim" for _, c, _ in STATION_WITH.values() if c})


def held_things(planner, files, things, sk, local):
    """[{"bone", "parts", "more"}] of USE_HELD's things on a Sim posed as local, each made in the space of the bone its point is on."""
    import face3d as F
    W, out = F._skeleton_world(sk, local), []
    for model, clip, share, point in things:
        d = planner._obj_res("cres", model + "_cres")
        bone = point
        while bone in sk and sk[bone]["bone"] is None:
            bone = sk[bone]["parent"]
        if not d or point not in W or bone not in W:
            continue
        try:
            osk = object_skeleton(d)
            rel = _thing_pose(files, osk, clip, share)
            got = _posed_prop(planner, model, osk, {n: _in(W[bone], _on(W[point], x)) for n, x in rel.items()}, ((0.0, 0.0, 0.0, 1.0), (0.0, 0.0, 0.0)))
        except (OSError, ValueError, KeyError, TypeError, IndexError, StopIteration, struct.error):
            continue   # (that thing left out)
        if got:
            out.append(dict(got, bone=bone))
    return out


# ---- the game's own movement for what a Sim holds, standing (HOLD_WAYS' clips that go round and round)
HOLD_PLAYS = [("phone", "ear", "Talk on the phone"), ("phone", "look", "Write a text message"), ("book", "read", "Read a book"), ("mic", "sing", "Sing"),
              ("guitar", "play", "Play the guitar"), ("violin", "play", "Play the violin"), ("game", "play", "Play a handheld game"),
              ("mug", "sip", "Drink from a mug")]


def hold_anim(planner, age, sex, item, way, tick=None):
    """The game's own loop of one of HOLD_PLAYS, played standing, as move_anim gives a move: {"anim", "ticks"} or, with tick (milliseconds),
    {"studio": the skeleton then}. A clip of the arms and head alone goes over the standing pose. None if the game hasn't got it."""
    import face3d as F
    entry = next((w for w in HOLD_WAYS.get(item, []) if w[0] == way), None)
    if not entry or not any(p[:2] == (item, way) for p in HOLD_PLAYS) or age == 5 or not hold_pose(planner, age, sex, item, way):
        return None
    clip, props, skn = entry[2], entry[6], F.SKELETONS[age]
    sk = planner._body_res(skn, F.read_skeleton)
    with _USE_LOCK:
        files = _use_files(planner)
    for name in F.anim_names([clip], age, sex) + [clip.format(a="a") + "_anim"]:
        loc = files.get(name)
        try:
            raw = loc and F.read_res(*loc)
            an = raw and F.read_anim(raw)
            k = an and F.anim_scale(an, sk, lambda tag: planner._body_res(tag + "_cres", F.read_skeleton), skn[:-5])
            if not an:
                continue
            an = F.scaled_anim(an, k) if k else an
            psk = sk
            if "root_trans" not in an["bones"]:
                still = planner._stance(age, sex, "stand")
                if not still:
                    continue
                base = {}
                F.pose_skeleton(still.made[0], still.made[1], still.made[2], None, base)
                psk = {n: dict(b, q=base[n][0], t=base[n][1]) for n, b in sk.items()}
            things = []
            for model, oclip, point, *over in props:
                d = planner._obj_res("cres", model + "_cres")
                if d and point in sk:
                    things.append((_thing_pose(files, object_skeleton(d), oclip, entry[3]), point))
            own = _hand_binds(raw, sk)

            def at(ms):
                local = {}
                _bound_hands(psk, an, ms, local, own)
                W, where = F._skeleton_world(psk, local), {}
                for rel, point in things:
                    where.update({n: _on(W[point], x) for n, x in rel.items()})
                on = _hand_binds(raw, where) if where else {}
                if on:
                    local = {}
                    _bound_hands(psk, an, ms, local, {**on, **own}, where)
                return local
            if tick is not None:
                return {"studio": F.studio_json(sk, at(max(0.0, min(float(an["ticks"]), tick))))}
            return _anim_of(sk, an, name, at)
        except (OSError, ValueError, KeyError, TypeError, IndexError, AttributeError, ZeroDivisionError, struct.error):
            log.info("Studio: %s couldn't be played", name, exc_info=True)
    return None


def _anim_of(sk, an, name, at):
    """{"anim", "ticks"} of a clip for the page, from at(ms), the Sim's bones at a moment of it."""
    import face3d as F
    nums = sorted(b["bone"] for b in sk.values() if b["bone"] is not None)
    by = {b["bone"]: n for n, b in sk.items() if b["bone"] is not None}
    frames, loop, data = F.anim_frame_count(an["ticks"]), F.clip_loops(name), []
    for ms in F.frame_times(an["ticks"], frames, loop):
        W = F._skeleton_world(sk, at(ms))
        for n in nums:
            q, t = W[by[n]]
            data += list(q) + list(t)
    return {"anim": {"fps": F.ANIM_FPS, "frames": frames, "bones": nums, "data": F._b64("f", data), "morph": F.morph_frames(an, frames, loop),
                     "parents": F.drawn_parents(sk, nums), "loop": bool(loop)}, "ticks": an["ticks"]}


# what the page's Do list says for each use worth a row there (the rest are ways of sitting and lying)
DOES = [("u-paper", "Read the newspaper"), ("u-magazine", "Read a magazine"), ("u-crisps", "Eat crisps"), ("u-knit", "Knit"),
        ("u-meal", "Eat a meal at a table"), ("u-eat", "Eat from a bowl at a table"), ("u-easel", "Paint at an easel"), ("u-piano", "Play the piano"),
        ("u-drums", "Play the drums"), ("u-decks", "Play records"), ("u-pottery", "Make a pot"), ("u-telescope", "Look through a telescope"),
        ("u-bike", "Ride an exercise bike"), ("u-treadmill", "Run on a treadmill"), ("u-punchbag", "Hit a punch bag"), ("u-hammock", "Lie in a hammock")]


def doings(planner, age, sex):
    """{"does": DOES, "plays": [[item, way, label]], "adds": STATION_ADDS the game has and this Sim can use} for the page's Do list."""
    if age in (0, 5):   # (nothing here is a toddler's or a baby's)
        return {"does": [], "plays": [], "adds": []}
    uses = {u for _, _, u in uses_for(planner, age, sex)}
    cres, adds = planner._objects()["cres"], {}
    for a in STATION_ADDS:
        if a[2] in uses and a[0] + "_cres" in cres:
            adds.setdefault(a[2], a)
    return {"does": [list(d) for d in DOES], "plays": [list(p) for p in HOLD_PLAYS if hold_pose(planner, age, sex, p[0], p[1])],
            "adds": list(adds.values())}


def clip_events(d):
    """[(moment in milliseconds, kind, {field: text})] of an animation's own events (d, the clip as stored): 1005 puts a thing somewhere or
    lets it go (snapObjectRoot, snapTargetSlot, snapObjectPose), 1014 a sound, 8 an effect. They stand at the file's end: a row each (a pad of four bytes, the
    moment, the kind, the text's length, another pad), then the texts, each ended by a nought. [] where there are none; ValueError if it can't be read."""
    import face3d as F
    head = d.find(b"cAnimResourceConst")
    if head < 0:
        raise ValueError("not an animation")
    r = F._Reader(d, head + len(b"cAnimResourceConst") + 8)
    for form in ("II", "I"):
        r.o += 1 + d[r.o]
        r.take(form)
    _, _, n = r.take("HHH")
    if not n:
        return []
    pad, row = b"\xf0\x05\xba\x11", 14
    texts = len(d)
    # the texts are found from the end back: where a whole table of rows stands whose lengths fill what's left
    for at in range(len(d) - row * n, head, -1):
        if d[at:at + 4] != pad or d[at + 10:at + 14] != pad:
            continue
        rows = [struct.unpack_from("<4sHHH4s", d, at + row * k) for k in range(n)]
        if all(a == pad and b == pad for a, *_, b in rows) and at + row * n + sum(x[3] + 1 for x in rows) == len(d):
            texts = at + row * n
            break
    else:
        raise ValueError("its events couldn't be read")
    out = []
    for _, ms, kind, size, _ in rows:
        text = d[texts:texts + size].decode("latin1")
        texts += size + 1
        out.append((ms, kind, dict(ln.split("=", 1) for ln in text.split("\n") if "=" in ln)))
    return out
