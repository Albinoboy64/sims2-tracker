# Sims 2 Tracker Studio's server: furniture that moves with the Sims on it: a seat's cushions, a hot tub's water.
# Run by studio_server.py into its own namespace (SERVER_PARTS); it isn't imported by itself, and its names stay studio_server.<name>.

# A living-room seat's file carries a dent for each of its places ("slot_0_indent", about 8 cm deep), and the game's clips set it: full as a Sim
# sits down (o2a-chairliving-getin-*), both places' while they lounge or nap along it, and in time with them as they bounce
# (o2a-sofa-playful-bounce-*). A hot tub's water carries its ripples, moved by a loop of its own. All are blend shapes, as a face's
# expressions are. (A tub in use also has other surfaces: the game's "Water - Start Bubbling" gives its water and foam BUBBLY's materials,
# where an empty one has still water and foam that can't be seen.) The other seats' and beds' clips move nothing a Sim's own loop would show (measured on every loop, 28 Dec 2026).
PIECE_SHAPES = {"sit": ("chairlivingindents",), "tub": ("blend_waterripple", "foamblendshapes")}
BOUNCE_CLIPS = ("o2a-sofa-playful-bounce-loop1", "o2a-sofa-playful-bounce-middle-loop1", "o2a-sofa-playful-bounce-left-loop1")   # (by place: slot_0, 1 and 2)
WATER_CLIP = "o-hottubsunken-water-loop"   # (both tubs' own: their water has the same shapes)
PIECE_MOVES_FORMAT = 1
BUBBLY = {"water": "hottubsunken_waterbubbly", "foam": "hottubsunken_waterfoamyedge"}   # {mesh group: its material in use}, for both tubs


def _morph_normals(mesh):
    """What each of a mesh's blend shapes does to the way its points face, laid out as face3d.pet_morphs' "d" (base64), or None if a part
    with blend shapes has none: the light on a dent or a ripple changes by these far more than its points move."""
    import face3d
    g, out, seen = mesh._g, bytearray(), []
    for li, *_ in g["groups"]:
        if li in seen or li >= len(g["links"]):
            continue
        seen.append(li)
        n, els = g["links"][li][1], [g["els"][k] for k in g["links"][li][0]]
        have = {e[1]: e[2] for e in els if e[0] == face3d.E_MORPH_NORMS and len(e[2]) == 12 * n}
        if not have and any(e[0] == face3d.E_MORPH_SLOTS and e[2] for e in els):
            return None
        rows = [have.get(k) or bytes(12 * n) for k in range(4)]
        for v in range(n):
            for r in rows:
                out += r[12 * v:12 * v + 12]
    return base64.b64encode(bytes(out)).decode() if len(out) == 48 * len(mesh.v) else None


def piece_morphs(planner, model, use, mats=None, turn=None):
    """[a piece's blend shapes (face3d.pet_morphs') or None, one for each of _object_meshes' in order], only those the game moves for this
    use, and only for a part with points they move. turn: the moves turned as the piece's points were (a thing from a lot)."""
    import array
    import face3d
    cache, ck = _cache(planner).setdefault("_piece_morphs", {}), (model, use, tuple(sorted((mats or {}).items())))
    if turn is None and ck in cache:
        return cache[ck]
    nodes, whole, out = planner.object_nodes(model) if hasattr(planner, "object_nodes") else {}, {}, []
    for tid, _, _, mesh, used, _ in _object_meshes(planner, model, mats or {}):
        if id(mesh) not in whole:
            got = face3d.pet_morphs(mesh)
            whole[id(mesh)] = (mesh, got, got and _morph_normals(mesh))   # (the mesh kept, so its id stays its own)
        _, got, normals = whole[id(mesh)]
        want = {k for k, g in enumerate(got["groups"]) if g in PIECE_SHAPES.get(use, ())} if got else set()
        if not want:
            out.append((tid, len(used), None))
            continue
        m = face3d._morph_points(got, used)
        idx, d = base64.b64decode(m["idx"]), array.array("f", base64.b64decode(m["d"]))
        moved = [v for v, k in enumerate(idx) if k in want and any(abs(c) > 1e-5 for c in d[3 * v:3 * v + 3])]
        if not moved:
            out.append((tid, len(used), None))
            continue
        node = nodes.get(getattr(mesh, "joint", None)) if not mesh._g.get("joints") else None   # (drawn on its node: face3d.on_joint)

        def turned(d):
            for v in moved if node or turn else ():
                p = tuple(d[3 * v:3 * v + 3])
                p = face3d._qrot(node["turn"], p) if node else p
                d[3 * v:3 * v + 3] = array.array("f", turn(p) if turn else p)
            return base64.b64encode(d.tobytes()).decode()
        one = {"names": m["names"], "groups": m["groups"], "idx": m["idx"], "d": turned(d)}
        if normals:
            one["n"] = turned(array.array("f", base64.b64decode(face3d._morph_points(dict(got, d=normals), used)["d"])))
        out.append((tid, len(used), one))
    if turn is None:
        while len(cache) >= 100:
            cache.pop(next(iter(cache)))
        cache[ck] = out
    return out


def seat_dents(planner, model, stage, morphs):
    """["slot_0_indent", ...]: the dent for each of a seat's places, in its "slots" order; [] if they can't be matched up."""
    have = {n for *_, m in morphs if m for n in m["names"]}
    nodes = planner.object_nodes(model) if hasattr(planner, "object_nodes") else {}
    places = sorted(int(m.group(1)) for n in nodes for m in [re.fullmatch(r"slot_(\d+)", n)] if m)
    names = ["slot_%d_indent" % n for n in places]
    return names if len(names) == len(stage.get("slots") or []) and any(n in have for n in names) else []


def piece_shapes(planner, model, stage):
    """What a piece's stage needs to move with the Sims on it, or {}: "shapes": [blend shapes or None, for its body's parts then its see-through
    ones], and "dents" (seat_dents) for a seat, or for a hot tub "ripples": True and "bubbles" (bubbling), drawn in place of its still water."""
    use = (stage or {}).get("use")
    if use not in PIECE_SHAPES:
        return {}
    left, shapes = list(piece_morphs(planner, model, use)), []
    for p in [*stage["body"]["parts"], *((stage.get("hair") or {}).get("more") or [])]:
        n = len(p["mesh"]["pos"]) // 16   # (12 bytes a point, in base64)
        k = next((k for k, (tid, m, _) in enumerate(left) if tid == p["tex"] and m == n), None)
        shapes.append(left.pop(k)[2] if k is not None else None)
    return shape_marks(planner, model, stage, shapes)


def bubbling(planner, model, mats=None, turn=None, up=0.0):
    """A tub's see-through parts while it's in use (BUBBLY), foam last, as the page draws them: [{"mesh" with its "morph", "tex"}]. mats, turn
    and up: a lot's own tub's colours, its turn and how far it's raised."""
    import face3d
    dress, out = {**(mats or {}), **BUBBLY}, []
    still = {t for t, _, m in piece_morphs(planner, model, "tub", mats, turn) if m}
    for (tid, _, m), (_, blended, alpha, V, uv, T, N) in zip(piece_morphs(planner, model, "tub", dress, turn), _object_pieces(planner, model, dress)):
        if not m or tid in still or not blended:
            continue
        if turn:
            V, N = [turn(v) for v in V], [turn(n) for n in N]
        piece = face3d.mesh_json([(x, y, z + up) for x, y, z in V], uv, T, N)
        out.append((max(z for *_, z in V), {"mesh": dict(piece, solid=0, morph=m, when="used", **({"tested": [[0, len(T) * 3, alpha]]} if alpha else {})), "tex": tid}))
    return [p for _, p in sorted(out, key=lambda x: x[0])]


def shape_marks(planner, model, stage, shapes, mats=None, turn=None, up=0.0):
    """piece_shapes' answer for shapes already in the stage's order."""
    if not any(shapes):
        return {}
    if stage["use"] == "tub":
        return {"shapes": shapes, "ripples": True, "bubbles": bubbling(planner, model, mats, turn, up)}
    dents = seat_dents(planner, model, stage, [(0, 0, m) for m in shapes])
    return {"shapes": shapes, "dents": dents} if dents else {}


def with_shapes(stage, got):
    """The stage with piece_shapes' answer in its parts, as a new one (the planner keeps the old); the stage itself when there's nothing."""
    if not got:
        return stage
    left = iter(got["shapes"])
    more = (stage.get("hair") or {}).get("more")
    bubbles = (more and got.get("bubbles")) or []   # (nowhere to put them: the still water stays, in use as well)
    put = lambda parts: [dict(p, mesh=dict(p["mesh"], morph=m, **({"when": "idle"} if bubbles else {}))) if m else p for p in parts for m in [next(left, None)]]
    out = dict(stage, body=dict(stage["body"], parts=put(stage["body"]["parts"])), **{k: v for k, v in got.items() if k not in ("shapes", "bubbles")})
    if more:
        out["hair"] = dict(stage["hair"], more=put(more) + bubbles)
    return out


def moving_piece(planner, model, stage):
    """with_shapes of a piece as Scene draws it; as it was if its shapes can't be read (it's drawn still)."""
    try:
        return with_shapes(stage, piece_shapes(planner, model, stage))
    except Exception:  # noqa: BLE001 - one odd game file shouldn't lose the piece
        log.info("Studio: %s's own movement couldn't be read", model, exc_info=True)
        return stage


def lot_thing_moving(planner, model, stage, mats, turn, up=0.0):
    """moving_piece for a thing taken off a lot, in its own colours (mats), turned as it stands there and raised by up."""
    if stage.get("use") not in PIECE_SHAPES:
        return stage
    try:
        got = piece_morphs(planner, model, stage["use"], mats, turn)
        see = [p[1] for p in _object_pieces(planner, model, mats)]
        shapes = [m for (*_, m), b in zip(got, see) if not b] + [m for (*_, m), b in zip(got, see) if b]
        return with_shapes(stage, shape_marks(planner, model, stage, shapes, mats, turn, up) if len(got) == len(see) else {})
    except Exception:  # noqa: BLE001 - one odd game file shouldn't lose the piece
        log.info("Studio: %s's own movement couldn't be read", model, exc_info=True)
        return stage


def piece_moves(planner):
    """How they move, read once: {"fps", "bounce": {"seats": [[a place's dent, frame by frame]], "still": as the pose held has it},
    "water": {"names", "rows": [[each one's weight] a frame]}}; without what the game's files haven't got. {} until its files are read. One that can't be read just now is tried again the next time ("again" tells the page to ask)."""
    import face3d
    cache = _cache(planner)
    if "_piece_moves" in cache:
        return cache["_piece_moves"]
    files = _anim_index(planner, re.compile("|".join(re.escape(n) for n in (*BOUNCE_CLIPS, WATER_CLIP))), "_piece_clips", "piececlips.json", PIECE_MOVES_FORMAT)

    missed = []

    def track(clip):   # {blend shape: [its weight a frame]}, and its length
        loc = files.get(clip + "_anim")
        try:
            ticks, _, _, targets = face3d._anim_parse(face3d.read_res(*loc)) if loc else (0, "", 0, [])
        except (OSError, ValueError, struct.error, IndexError):
            missed.append(clip)
            return {}, 0
        times = face3d.frame_times(ticks, face3d.anim_frame_count(ticks))
        return {c["name"]: [round(face3d._key_at(c["keys"][0], t), 4) for t in times] for tname, chans, _ in targets
                if tname in PIECE_SHAPES["sit"] + PIECE_SHAPES["tub"] for c in chans if len(c["keys"]) == 1 and c["keys"][0]}, ticks
    out = {"fps": face3d.ANIM_FPS}
    seats = [track(c)[0].get("slot_%d_indent" % n) for n, c in enumerate(BOUNCE_CLIPS)]
    if all(seats):
        out["bounce"] = {"seats": seats, "still": seats[0][len(seats[0]) // 2]}   # (a held pose is its loop's middle: face3d._stance_moment)
    water, _ = track(WATER_CLIP)
    if water:
        names = sorted(water)
        out["water"] = {"names": names, "rows": [list(r) for r in zip(*(water[n] for n in names))]}
    if missed:
        out["again"] = True
    else:
        cache["_piece_moves"] = out
    return out
