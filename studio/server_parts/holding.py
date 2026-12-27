# Sims 2 Tracker Studio's server: how a Sim holds things, from the game's own animations.
# One of the files studio/studio_server.py runs into its own namespace, in the order of SERVER_PARTS, so every
# name here is still studio_server.<name>.

# (E2, first step) Each of HELD's things held as the game has it: a moment of its own clip for the arms (the carrying
# poses are one still each), and the thing put where that clip's events snap it (the Sim's hand grip, or for the
# guitar the belly and for the violin the shoulder), posed by the clip of its own that the same events name. Read from
# the player's game each time it's asked for; nothing of the game's is kept here but the names.
# {thing: [(key, label, the Sim's clip, the moment (a share of its length), the side that holds it ("l", "r", or "b"
# for both, which can't be swapped), other bones that go with it, [(model, its clip or "", the Sim's point, True where
# the model stands the other way up from the one the clip was made for: the microphone)])]}; the
# first is used when the thing is chosen. No pieces: drawn at HELD's own grip on a closed hand (the wands, for which
# the game has no carrying pose: held as a flower is).
_GRIP, _HEAD, _BACK = "r_hand_grip", ("neck", "head"), ("spine0", "spine1", "spine2")
HOLD_WAYS = {
    "phone": [("ear", "On the phone", "{a}2o-phone-call-loopbreathe", 0.5, "r", _HEAD, [("accessorycellphone", "o2a-cellphone-carry", _GRIP)]),
              ("look", "Looking at it", "{a}2o-cellphone-message-breathe", 0.5, "b", _HEAD, [("accessorycellphone", "o-cellphone-messaging-pose", _GRIP)]),
              ("carry", "Just holding it", "{a}2o-cellphone-carry", 0, "r", (), [("accessorycellphone", "o2a-cellphone-carry", _GRIP)])],
    "rose": [("carry", "Holding it out", "{a}2o-flower-carry", 0, "r", (), [("accessoryrose", "o2a-hobby-smoothtalk-talker-rose-pose", _GRIP)])],
    "bouquet": [("carry", "Holding it out", "{a}2o-bouquet-carry", 0, "r", (), [("daterewardbouquet", "o2a-bouquet-handpose", _GRIP)])],
    "mic": [("sing", "Singing into it", "{a}2o-karaoke-singsolo-loop01-med", 0.5, "b", _HEAD, [("accessorymicrophone", "o2a-karaoke-singsolo-micrighthand", _GRIP, True)])],
    "guitar": [("play", "Playing it", "{a}2o-guitar-play-medskill-loop1", 0.3, "b", _HEAD + _BACK, [("accessoryguitar", "o2a-guitar-play-medskill-loop1", "bellytarget_surface")])],
    "violin": [("play", "Playing it", "{a}2o-violin-loopmed1", 0.3, "b", _HEAD + _BACK, [("accessoryviolin", "o-violin-loopmed1", "l_shouldertarget_surface"),
                                                                                       ("accessoryviolinbow", "o-violinn-bow-med1", _GRIP)])],
    "wand": [("carry", "Holding it out", "{a}2o-flower-carry", 0, "r", (), [])],
    "bubbles": [("carry", "Holding it out", "{a}2o-flower-carry", 0, "r", (), [])],
    "game": [("play", "Playing it", "{a}2a-soc-play-handheld-loop1", 0.5, "b", _HEAD, [("accessoryhandheldgame", "o2a-soc-play-handheld-play-start", _GRIP)]),
             ("carry", "Just holding it", "{a}2o-handheldgame-carry", 0, "r", (), [("accessoryhandheldgame", "o2a-handheldgame-carry", _GRIP)])],
    "bag": [("carry", "Carrying it", "{a}2o-shppingbag-carry", 0, "r", (), [("accessoryshoppingbag", "o2a-shoppingbag-carry", _GRIP)])],
    "book": [("read", "Reading it", "{a}2o-book-read-scan", 0.5, "b", _HEAD, [("bookromance", "o2a-book-read-scan", _GRIP)]),
             ("carry", "Just holding it", "{a}2o-book-carryupperarm", 0, "r", (), [("bookromance", "o2a-book-carry", _GRIP)])],
    "juice": [("carry", "Just holding it", "{a}2o-drink-carry", 0, "r", (), [("foodjuicedrink", "o2a-juice-carry", _GRIP)])],
    "mug": [("carry", "Just holding it", "{a}2o-coffeemug-carry", 0, "r", (), [("tikimug", "o2a-coffeemug-carry-coffeemug-pose", _GRIP)]),
            ("sip", "Drinking", "{a}2o-coffeemug-drink-loopsip", 0.5, "r", _HEAD, [("tikimug", "o2a-coffeemug-carry-coffeemug-pose", _GRIP)])],
    "remote": [("use", "Pointing it", "{a}2o-remote-use-standing", 0.5, "l", _HEAD, [("tvaccessoryremote", "o-tvaccessoryremote-remote-use", "l_hand_grip")])],
    "bottle": [("carry", "Just holding it", "{a}2o-babybottle-carry", 0, "r", (), [("babybottle", "o2a-babybottle-carry", _GRIP)])]}
# what a scene may say a Sim holds: "<thing>|<hand>", and how where that's one of the thing's own ways
HOLD_WORDS = "|".join(r"%s\|[lr](?:\|(?:%s))?" % (k, "|".join(w[0] for w in ws)) for k, ws in HOLD_WAYS.items())
_ARM = ("clavicle", "upperarm", "bicep", "forearm", "wrist", "hand", "thumb0", "thumb1", "thumb2", "index0", "index1", "mid0", "mid1", "pinky0", "pinky1")


def hold_clips():
    """Every clip HOLD_WAYS names, for each age's letter (_use_files looks them up with the rest)."""
    ways = [w for ws in HOLD_WAYS.values() for w in ws]
    return ({w[2].format(a=a) + "_anim" for w in ways for a in "pctae"}
            | {clip + "_anim" for w in ways for _, clip, *_ in w[6] if clip})


def hold_pose(planner, age, sex, item, way, hand="r"):
    """{"q": {bone: its turn on the bone it hangs from}, "side", "pieces": [{"bone", "parts", "more"}]} for one of
    HOLD_WAYS at this age, or None if the game hasn't got it. The turns are for the clip's own side; the page mirrors
    them when the other hand was chosen, and the pieces come already made for that hand."""
    import face3d as F
    entry = next((w for w in HOLD_WAYS.get(item, []) if w[0] == way), None)
    skn = F.SKELETONS.get(age)
    sk = planner._body_res(skn, F.read_skeleton) if entry and skn and age != 5 else None
    if not sk or sex not in ("f", "m"):
        return None
    _, _, clip, share, side, extra, props = entry
    cache = _cache(planner).setdefault("_holds", {})
    ck = (age, sex, item, way, hand)
    if ck in cache:
        return cache[ck]
    with _USE_LOCK:
        files = _use_files(planner)
    out = None
    for name in F.anim_names([clip], age, sex) + [clip.format(a="a") + "_anim"]:   # (a child without one of their own: the adults')
        loc = files.get(name)
        if not loc:
            continue
        try:
            raw = F.read_res(*loc)
            an = F.read_anim(raw)
            k = F.anim_scale(an, sk, lambda tag: planner._body_res(tag + "_cres", F.read_skeleton), skn[:-5])
            an = F.scaled_anim(an, k) if k else an
            tick, local = an["ticks"] * share, {}
            _bound_hands(sk, an, tick, local, _hand_binds(raw, sk))
            things = []
            for model, oclip, point, *over in props:
                d = planner._obj_res("cres", model + "_cres")
                osk = d and object_skeleton(d)
                if osk:
                    rel = _thing_pose(files, osk, oclip, share)
                    if over:
                        rel = {n: (F._qmul(q, (1.0, 0.0, 0.0, 0.0)), t) if n == "root_rot" else (q, t) for n, (q, t) in rel.items()}
                    things.append((model, osk, rel, point))
            # a hand the game holds to the thing itself (the guitar's neck, the game's side): the thing placed, then
            # the arm bent to it
            W = F._skeleton_world(sk, local)
            where = {}
            for _, osk, rel, point in things:
                if point in W:
                    where.update({n: _on(W[point], x) for n, x in rel.items()})
            if where:
                _bound_hands(sk, an, tick, local, {**_hand_binds(raw, where), **_hand_binds(raw, sk)}, where)
                W = F._skeleton_world(sk, local)
            pieces, flip = [], side in "lr" and hand != side
            for model, osk, rel, point in things:
                bone = point
                while bone and sk[bone]["bone"] is None:
                    bone = sk[bone]["parent"]
                if not bone or point not in W:
                    continue
                if bone in ("root_rot", "root_trans", "pelvis"):   # (the guitar: on the back's lowest bone, so it stays in the hands however they stand)
                    bone = "spine0"
                nodes = {n: _in(W[bone], _on(W[point], x)) for n, x in rel.items()}
                if flip:
                    # (mirrored as the thing stands, its own left and right swapped: its top stays its top)
                    at = nodes["root_rot"] if "root_rot" in nodes else nodes[next(n for n, b in osk.items() if b["parent"] is None)]
                    rest = F._skeleton_world(osk, {n: (b["q"], list(b["t"])) for n, b in osk.items()})
                    stands = _on(at, _in(rest.get("root_rot", ((0.0, 0.0, 0.0, 1.0), (0.0, 0.0, 0.0))), ((0.0, 0.0, 0.0, 1.0), (0.0, 0.0, 0.0))))
                    turned = _mirrored(stands)
                    nodes = {n: _on(turned, _in(stands, x)) for n, x in nodes.items()}
                    bone = ("l" if bone[0] == "r" else "r") + bone[1:]
                got = _posed_prop(planner, model, osk, nodes, ((0.0, 0.0, 0.0, 1.0), (0.0, 0.0, 0.0)))
                if got:
                    pieces.append(dict(got, bone=bone))
            sides = "lr" if side == "b" else side
            names = [s + "_" + b for s in sides for b in _ARM] + list(extra)
            out = {"q": {n: [round(c, 5) for c in local[n][0]] for n in names if n in local}, "side": side, "pieces": pieces}
            break
        except (OSError, ValueError, KeyError, TypeError, IndexError, ZeroDivisionError, StopIteration, struct.error):
            log.info("Studio: %s couldn't be read to hold the %s", name, item, exc_info=True)
    cache[ck] = out
    return out


def _thing_pose(files, osk, clip, share):
    """Where a held thing's own nodes are, from the point it's snapped to: {node: (q, t)} in that point's space, posed
    by its clip at the same share of its length (at rest without one)."""
    import face3d as F
    loc = files.get(clip + "_anim") if clip else None
    if not loc:
        return F._skeleton_world(osk, {n: (b["q"], list(b["t"])) for n, b in osk.items()})
    an, W = F.read_anim(F.read_res(*loc)), {}
    F.pose_skeleton(osk, an, an["ticks"] * share, world_out=W)
    return W


def _on(at, x):
    """x, a place and turn in at's space, in the space at itself is in."""
    import face3d as F
    return F._qmul(at[0], x[0]), [a + b for a, b in zip(F._qrot(at[0], x[1]), at[1])]


def _in(at, x):
    """x in at's space (_on undone)."""
    import face3d as F
    back = F._qconj(at[0])
    return F._qmul(back, x[0]), F._qrot(back, [a - b for a, b in zip(x[1], at[1])])


def _mirrored(x):
    """A place in one hand's space as the other hand has it (the left hand's bone has its x axis the other way)."""
    (a, b, c, w), (px, py, pz) = x
    return (a, -b, -c, w), [-px, py, pz]
