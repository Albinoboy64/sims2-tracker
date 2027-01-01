# Sims 2 Tracker Studio's server: a lot's objects in 3D: their pieces, moving parts and what Sims do with them.
# One of the files studio/studio_server.py runs into its own namespace, in the order of SERVER_PARTS, so every
# name here is still studio_server.<name>, as it was before the server was split into parts (8.30).

# (1.05, C) Things on a lot that move, each played with the game's own clip on its own scene-graph nodes (the clip's
# channels are named for them: a ceiling fan's fan_rot, a door's r_door_rot). Each mesh hangs on its node (mesh_joint,
# as on_joint draws it), so a node the clip moves carries its meshes with it. LOT_LOOPS run all the time, as the game
# plays them on an idle lot; a door opens as a Sim stands in it and swings away from them (the game has two clips,
# o-door-open-cw and -ccw, one for each way), then closes again. Those clips key only the right-hand leaf, so (8.47) a
# door with two has them mirrored for its left one (LEFT_LEAF): each leaf opens for whoever stands at its half. A sliding
# door slides, by the game's own clip for those. Meshes with joint lists of their own (bone-weighted) are drawn still: the grandfather clock
# is one (its pendulum's points are weighted to a joint by number, and nothing found names which node that is).
LOT_LOOPS = ((re.compile(r"ceilingfan.*"), "o-ceilingfan-spinlow-loop"), (re.compile(r"windmill"), "o-windmillloopslow"))
LOT_DOORS = ("o-door-open-cw", "o-door-open-ccw")
LOT_SLIDING = ("o-slidingdooropen", "o-slidingdoordiagonalopen")
LEFT_LEAF = "|left"   # (after a clip's name: played mirrored, on the left-hand leaf)
LOT_MOVE_BONES = 255    # (moving nodes on one lot at most: the page's bone numbers are bytes; any more are drawn still)
LOT_MOVES_FORMAT = 2


def _lot_move_files(planner):
    """{animation name: where it is} of LOT_LOOPS' and LOT_DOORS' clips (_anim_index, kept in lotmoves.json)."""
    names = [c for _, c in LOT_LOOPS] + list(LOT_DOORS + LOT_SLIDING)
    return _anim_index(planner, re.compile("|".join(re.escape(n) for n in names)), "_lot_moves", "lotmoves.json", LOT_MOVES_FORMAT)


def lot_move_kind(model, nodes):
    """("loop", [clip]) for one of LOT_LOOPS, ("door", [clip, clip]) for a door (its scene graph has r_door_rot), one clip for a sliding one,
    or None for a piece that keeps still. A door with an l_door_rot too has those clips mirrored for its left leaf (_lot_moving)."""
    for rx, clip in LOT_LOOPS:
        if rx.fullmatch(model):
            return "loop", [clip]
    if model.startswith("door") and "r_door_rot" in nodes:
        return "door", [LOT_SLIDING[model.endswith("diagonal")]] if model.startswith("doorsliding") else list(LOT_DOORS)
    return None


def _node_track(planner, model, clip):
    """How a clip moves a piece's nodes from where they're drawn at rest (their "turn" and "at"): (frames,
    {node: [(q, t) per frame]}) in the piece's own space, only the nodes it moves; None if it can't be had. Cached."""
    import face3d
    cache = planner.__dict__.setdefault("_lot_tracks", {})
    if (model, clip) in cache:
        return cache[model, clip]
    out = None
    nodes = planner.object_nodes(model) if hasattr(planner, "object_nodes") else {}
    if clip.endswith(LEFT_LEAF):
        got = _node_track(planner, model, clip[:-len(LEFT_LEAF)])
        out = _left_track(nodes, got) if got else None
        cache[model, clip] = out
        return out
    loc = _lot_move_files(planner).get(clip + "_anim") if nodes else None
    an = None
    if loc:
        try:
            an = face3d.read_anim(face3d.read_res(*loc))
        except (OSError, ValueError, struct.error, IndexError):
            an = None
    if an and any(b in nodes for b in an["bones"]):
        osk = face3d.node_skeleton(nodes)
        frames = max(1, face3d.anim_frame_count(an["ticks"]))
        moves = {n: [] for n in nodes}
        for f in range(frames):
            W = {}
            face3d.pose_skeleton(osk, an, f * 1000 / face3d.ANIM_FPS, world_out=W)
            for n, v in nodes.items():
                qf, tf = W.get(n, (v["turn"], v["at"]))
                qd = face3d._qmul(qf, face3d._qconj(tuple(v["turn"])))
                r = face3d._qrot(qd, v["at"])
                moves[n].append((tuple(qd), tuple(a - b for a, b in zip(tf, r))))
        kept = {n: ts for n, ts in moves.items()
                if any(abs(abs(q[3]) - 1) > 1e-5 or max(abs(c) for c in t) > 1e-4 for q, t in ts)}
        out = (frames, kept) if kept else None
    while len(cache) >= 200:
        cache.pop(next(iter(cache)))
    cache[model, clip] = out
    return out


def _left_track(nodes, track):
    """(8.47) A door's right leaf's movement (_node_track's) mirrored onto its left one: across the upright plane halfway between their hinges."""
    import face3d
    r, l_ = nodes["r_door_rot"]["at"], nodes["l_door_rot"]["at"]
    u = [b - a for a, b in zip(r, l_)]
    ln = math.sqrt(sum(c * c for c in u))
    if ln < 1e-6:
        return None
    u, mid = [c / ln for c in u], [(a + b) / 2 for a, b in zip(r, l_)]

    def mirror(p):
        d = 2 * sum((p[c] - mid[c]) * u[c] for c in range(3))
        return tuple(p[c] - d * u[c] for c in range(3))
    kept = {}
    for n, ts in track[1].items():
        left = "l_" + n[2:]
        if not n.startswith("r_") or left not in nodes:
            continue
        kept[left] = []
        for q, t in ts:   # (a turn's axis mirrors the other way round to a point)
            d = 2 * sum(q[c] * u[c] for c in range(3))
            q2 = tuple(d * u[c] - q[c] for c in range(3)) + (q[3],)
            o = face3d._qrot(q, mirror((0.0, 0.0, 0.0)))
            kept[left].append((q2, mirror(tuple(o[c] + t[c] for c in range(3)))))
    return (track[0], kept) if kept else None


def _object_node_pieces(planner, model, mats, lit=False):
    """_object_pieces' pieces kept apart by the node each mesh hangs on: {node or None: [(tid, blended, alpha, V, uv,
    T, N)]}, for the pieces that move (lot_move_kind)."""
    import face3d
    nodes = planner.object_nodes(model) if hasattr(planner, "object_nodes") else {}
    out = {}
    for tid, blended, alpha, mesh, used, tris in _object_meshes(planner, model, mats, lit):
        if getattr(mesh, "placed", None) is None:
            mesh.placed = face3d.on_joint(mesh, nodes, getattr(mesh, "joint", None))
        mv, mn = mesh.placed
        joint = getattr(mesh, "joint", None)
        if joint not in nodes or (getattr(mesh, "_g", None) or {}).get("joints"):
            joint = None   # (in the piece's own space, or bone-weighted: kept still)
        new = {j: i for i, j in enumerate(used)}
        N = [mn[j] for j in used] if len(mn) == len(mv) else [(0.0, 0.0, 1.0)] * len(used)
        out.setdefault(joint, []).append((tid, blended, alpha, [mv[j] for j in used], [mesh.uv[j] for j in used],
                                          [(new[a], new[b], new[c]) for a, b, c in tris], N))
    return out


def _quat_of(m):
    """The unit quaternion (x, y, z, w) of a 3x3 rotation, rows m[0..2]."""
    tr = m[0][0] + m[1][1] + m[2][2]
    if tr > 0:
        s = 2 * math.sqrt(tr + 1)
        q = ((m[2][1] - m[1][2]) / s, (m[0][2] - m[2][0]) / s, (m[1][0] - m[0][1]) / s, s / 4)
    elif m[0][0] > m[1][1] and m[0][0] > m[2][2]:
        s = 2 * math.sqrt(1 + m[0][0] - m[1][1] - m[2][2])
        q = (s / 4, (m[0][1] + m[1][0]) / s, (m[0][2] + m[2][0]) / s, (m[2][1] - m[1][2]) / s)
    elif m[1][1] > m[2][2]:
        s = 2 * math.sqrt(1 + m[1][1] - m[0][0] - m[2][2])
        q = ((m[0][1] + m[1][0]) / s, s / 4, (m[1][2] + m[2][1]) / s, (m[0][2] - m[2][0]) / s)
    else:
        s = 2 * math.sqrt(1 + m[2][2] - m[0][0] - m[1][1])
        q = ((m[0][2] + m[2][0]) / s, (m[1][2] + m[2][1]) / s, s / 4, (m[1][0] - m[0][1]) / s)
    ln = math.sqrt(sum(c * c for c in q)) or 1.0
    return tuple(c / ln for c in q)


def _scene_track(ts, qL, o):
    """A node's frames (q, t) in a piece's own space as the page's bones in the scene: the piece placed by P(u) = L u +
    o (L the rotation qL), each frame D becomes P D P^-1 (base64 float32, per frame qx, qy, qz, qw, x, y, z)."""
    import face3d
    data = []
    cL = face3d._qconj(qL)
    for qd, td in ts:
        qs = face3d._qmul(face3d._qmul(qL, qd), cL)
        a = face3d._qrot(qL, td)
        b = face3d._qrot(qs, o)
        data += list(qs) + [a[i] + o[i] - b[i] for i in range(3)]
    return data


def lot_thing_key(model):
    """(13e) Which of the photo studio's kinds of furniture (OBJ_FAMILY) a game piece is, so Sims can sit or lie on
    it as on those, or "" for anything else."""
    return next((k for k, fam in sorted(OBJ_FAMILY.items(), key=lambda kv: -len(kv[1])) if model.startswith(fam)), "")


def _yaw(q):
    """The turn about up of a quaternion (x, y, z, w), in radians."""
    x, y, z, w = q
    return math.atan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z))


# (8.47) what lights the room round it when it's on: the game's lights by their own names ("lightingfloorquaint"), and candles and lanterns.
# Ovens, clocks and signs glow too, but don't light a room.
LAMP_MODEL = re.compile(r"light(?:ing)?|lamp|lantern|candle|chandelier|sconce|torch|tiki", re.I)
MOST_LAMPS = 60


def _lamp_at(planner, model, pieces):
    """The middle of a lit lamp's glowing parts, in its own space, or None for what doesn't light a room."""
    if not LAMP_MODEL.search(model):
        return None
    glowing = planner.__dict__.get("_glowing", ())
    pts = [v for pc in pieces if pc[0] in glowing for v in pc[3]]
    return tuple((min(p[c] for p in pts) + max(p[c] for p in pts)) / 2 for c in range(3)) if pts else None


# (8.47) A fireplace in use burns with the game's own fire (its "firegeomfront" shape, whose picture slides up it), made small and stood
# where the fireplace says its fire is ("slot_..._firensmoke_fx"). The game adds a fire's picture to what's behind it, so a copy whose
# see-through follows its brightness is drawn here.
FIRE_MODEL, FIRE_TEXTURE, FIRE_ID, FIRE_SIZE = "firegeomfront", "firegeom", "ob-s2t-fire", 0.2


def _fire_pieces(planner, model):
    """(where a fireplace burns in its own space, _object_pieces' piece of its flames) or None."""
    import face3d
    if not model.startswith("fireplace") or not hasattr(planner, "object_nodes"):
        return None
    at = next((n["at"] for k, n in sorted(planner.object_nodes(model).items()) if k.endswith("_firensmoke_fx")), None)
    flames = _object_pieces(planner, FIRE_MODEL, {}) if at else None
    if not flames:
        return None

    def picture():
        w, h, px = planner.tex._load(FIRE_TEXTURE, 256, get=lambda key: planner._obj_res("txtr", key))
        out = bytearray(px)
        out[3::4] = bytes(max(out[k:k + 3]) for k in range(0, len(out), 4))
        return w, h, 0, bytes(out)
    if not planner._png(FIRE_ID, picture):
        return None
    tid, _b, _a, V, uv, T, N = flames[0]
    uvanim = planner.__dict__.setdefault("_uvanim", {})
    if tid in uvanim:
        uvanim[FIRE_ID] = uvanim[tid]
    # (its picture lights itself: every point facing up and lit in full, as a fire is)
    return at, (FIRE_ID, True, 0, [tuple(at[c] + FIRE_SIZE * v[c] for c in range(3)) for v in V], uv, T, N)


def _unseen_records(pkg, gone, slotted):
    """(8.47) The record numbers of a lot's things the game doesn't show: those left behind by things since removed (lot_leftovers: 7,100 of
    the 32,000 in the Legacy copy's lots; doors and stairs keep theirs, as there), and all but one where a thing on several tiles has a
    record for each, saying the same thing stands in the same place: its lead's, or the first. One of those taken off the lot (gone) takes the rest."""
    from studio import lotthings
    recs = {}
    for n, e in enumerate(pkg.of_type(0xFA1C39F7)):
        rec = lot_object_record(pkg.data(e))
        if rec:
            recs[n] = (e[2] & 0xFFFF, rec[0], (rec[0], *(round(c, 2) for c in (*rec[2], *rec[3]))))
    try:
        left = lot_leftovers(pkg, {oid: model for oid, model, _ in recs.values()})
    except (struct.error, IndexError):
        left = set()
    out = {n for n, (oid, model, _) in recs.items() if oid in left and not re.match(r"door|stair|gate", model)}
    spots = {}
    for n, (oid, _model, spot) in recs.items():
        if n not in out and n not in slotted:
            spots.setdefault(spot, []).append((n, oid))
    several = [v for v in spots.values() if len(v) > 1]
    if not several:
        return out
    by, version = {}, None
    for e in pkg.entries:
        if e[0] in lotthings.STATES:
            by[e[0], e[2] & 0xFFFF] = pkg.data(e)
        elif e[0] == lotthings.T_OBJM and e[2] == 1:
            try:
                version = lotthings.read_objm(pkg.data(e))["version"]
            except lotthings.Bad:
                pass

    def leads(oid):
        got = lotthings._state_of(by, oid)
        return bool(got) and version is not None and lotthings._lead_of(*got, version, oid) == oid
    for v in several:
        keep = next((n for n, oid in v if leads(oid)), v[0][0])
        out |= {n for n, _ in v if n != keep or any(m in gone for m, _ in v)}
    return out


def lot_gone_heights(planner, pkg, place, gone):
    """(1112) {record number: how high it stands on the lot, in the scene} of the things taken off it (gone), as
    lot_objects lists the others': a scene keeps that with each, and one saved by 8.77 or earlier can have it wrong."""
    gone, slotted, out = set(gone), lot_slotted(planner, pkg), {}
    for n, e in enumerate(pkg.of_type(0xFA1C39F7)):
        rec = lot_object_record(pkg.data(e)) if n in gone else None
        at = rec and (slotted[n] if n in slotted else rec[2:4])
        if at:
            out[n] = round(place(*at[0])[2], 3)
    return out


def lot_objects(planner, pkg, place, turn, gone=(), lit=False):
    """The things on a lot as page parts: {"parts": solid [{mesh, tex}], "more": see-through ones, "counts": {"drawn",
    "custom", "hidden"}, "things": [[record number, model, kind (lot_thing_key), label, x, y, z, turn]]}, merged by
    texture. place(X, Y, Z) and turn(nx, ny, nz): the lot's own space to the scene's (lot_stage's half turn about
    the spot), for points and for normals. gone: record numbers left out (13f: taken into the scene or removed).
    lit (1.05): the lights on (_lit_material). "moves" (1.05): the things that move (lot_move_kind), each {"n": its
    record number, "kind": "loop" or "door", "bones": the page's bone numbers of its moving nodes, "clips": [{"frames",
    "data": per frame per bone (qx, qy, qz, qw, x, y, z) in the scene, base64 float32}], "fps"}; a door also has "at"
    (where a Sim stands in it), "north" (which way is its first side) and "swing" (per clip, 1 if it opens towards
    north, else -1). Their moving meshes are in the parts with a "rig" binding each point to its node's bone."""
    import base64 as b64
    import face3d
    have = planner._objects()["shpe"]
    known = {n.split("_", 1)[0] for n in have}
    # lit 2 (8.47), or 3 with the lights: televisions, computers and fires on. "lamps" (8.47, the lights on): where each light shines from, [x, y, z] in the scene
    merged, counts, tris, listed = {}, {"drawn": 0, "custom": 0, "hidden": 0}, 0, []
    moving, moves, doorways, lamps, whose = {}, [], set(), [], {}
    gone = set(gone)
    slotted = lot_slotted(planner, pkg)
    unseen = _unseen_records(pkg, gone, slotted)
    for n_rec, e in enumerate(pkg.of_type(0xFA1C39F7)):
        rec = lot_object_record(pkg.data(e))
        if not rec:
            continue
        model, mats, pos, q = rec
        if n_rec in gone or n_rec in unseen:
            continue
        if n_rec in slotted:   # (Phase 3.5: on its container's slot; one that can't be placed is left out)
            if slotted[n_rec] is None:
                continue
            pos, q = slotted[n_rec]
        if LOT_OBJ_SKIP.match(model):
            continue
        if model not in known:
            counts["custom"] += 1
            continue
        way = _doorway(planner, model, pos, q)
        if way in doorways:
            continue   # (1.05: a doorway's second record, drawn once: see _doorway)
        if way:
            doorways.add(way)
        pieces = _object_pieces(planner, model, mats, lit)
        if not pieces:
            counts["custom"] += 1
            continue
        size = sum(len(pc[5]) for pc in pieces)
        if tris + size > LOT_TRIS:
            counts["hidden"] += 1
            continue
        tris += size
        counts["drawn"] += 1
        sp = place(*pos)   # (where it stands, as the page places a piece: a half turn more, for lot_stage's)
        listed.append([n_rec, model, lot_thing_key(model) or station_use(model), (_words(model)[:60] if model != "placeholder" else "") or "A thing on the lot",
                       round(sp[0], 3), round(sp[1], 3), round(sp[2], 3), round(_yaw(q) + math.pi, 4)])
        fire = _fire_pieces(planner, model) if lit & 2 else None
        if fire:
            pieces = pieces + [fire[1]]
        at = (fire[0] if fire and lit & 1 else _lamp_at(planner, model, pieces) if lit & 1 else None) if len(lamps) < MOST_LAMPS else None
        if at:   # (8.47)
            w = _qturn(q, at)
            lamps.append([round(c, 2) for c in place(*(w[c] + pos[c] for c in range(3)))])
        bone_of, got = {}, _lot_moving(planner, model, mats, lit, pos, q, place, len(moves), 1 + max((b for m in moves for b in m["bones"]), default=-1))
        if got:
            pieces, bone_of, entries = got
            for k, entry in enumerate(entries):
                entry["n"] = n_rec if not k else "%d-%d" % (n_rec, k)   # (each leaf of a door opens on its own)
                moves.append(entry)
        for node, (tid, blended, alpha, V, uv, T, N) in ((pc[7] if len(pc) > 7 else None, pc[:7]) for pc in pieces):
            bone = bone_of.get(node)
            m = (merged if bone is None else moving).setdefault((tid, blended, alpha), ([], [], [], []) if bone is None else ([], [], [], [], []))
            if bone is not None:
                m[4].extend([bone] * len(V))
            base = len(m[0])
            for v in V:
                w = _qturn(q, v)
                m[0].append(place(w[0] + pos[0], w[1] + pos[1], w[2] + pos[2]))
            m[1].extend(uv)
            m[2].extend((a + base, b + base, c + base) for a, b, c in T)
            m[3].extend(turn(*_qturn(q, nv)) for nv in N)
            if T:   # (1278: whose each triangle is, so what's in the way of someone can be named)
                of = whose.setdefault((bone is not None, tid, blended, alpha), [])
                if of and of[-2] == n_rec:
                    of[-1] += len(T)
                else:
                    of += [n_rec, len(T)]
    parts, more = [], []
    uvanim, clamped = planner.__dict__.get("_uvanim", {}), planner.__dict__.get("_clamped", ())
    for (tid, blended, alpha), (V, uv, T, N) in merged.items():
        piece = dict(face3d.mesh_json(V, uv, T, N), of=whose.get((False, tid, blended, alpha), []))
        if tid in uvanim:
            piece["uvanim"] = uvanim[tid]
        if blended:
            more.append({"mesh": dict(piece, solid=0, **({"tested": [[0, len(T) * 3, alpha]]} if alpha else {})), "tex": tid})
        else:
            parts.append({"mesh": dict(piece, **face3d.cut_at(alpha, tid in getattr(planner, "_both", ())), **face3d._run_on(tid in clamped, uv)), "tex": tid})
    for (tid, blended, alpha), (V, uv, T, N, B) in moving.items():
        top = max(B) + 1
        rig = {"idx": b64.b64encode(bytes(c for b in B for c in (b, 0, 0, 0))).decode(),
               "w": face3d._b64("f", [1.0, 0.0, 0.0, 0.0] * len(B)), "joints": face3d._b64("f", [0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0] * top)}
        piece = dict(face3d.mesh_json(V, uv, T, N), rig=rig, of=whose.get((True, tid, blended, alpha), []), **({"uvanim": uvanim[tid]} if tid in uvanim else {}))
        if blended:
            more.append({"mesh": dict(piece, solid=0, **({"tested": [[0, len(T) * 3, alpha]]} if alpha else {})), "tex": tid})
        else:
            parts.append({"mesh": dict(piece, **face3d.cut_at(alpha, tid in getattr(planner, "_both", ())), **face3d._run_on(tid in clamped, uv)), "tex": tid})
    if not counts["drawn"]:
        return None
    flicker = any("uvanim" in pt["mesh"] for pt in parts + more)
    return {"parts": parts, "more": more, "counts": counts, "things": listed, **({"moves": moves} if moves else {}), **({"flicker": True} if flicker else {}), **({"lamps": lamps} if lamps else {})}


def _doorway(planner, model, pos, q):
    """(1.05, C) Where a door stands in its wall, to the centimetre ((x, y, z) of its slot_door_0 on the lot), or None
    for anything else. The game keeps two records of a door for each doorway (one on each side's tile, turned to face
    each other, or two the same), each the whole door: drawn shut they lay one on the other, but opened both would
    show two leaves hinged at opposite ends, so lot_objects draws the first."""
    if not model.startswith("door") or not hasattr(planner, "object_nodes"):
        return None
    slot = planner.object_nodes(model).get("slot_door_0")
    if not slot:
        return None
    w = _qturn(q, slot["at"])
    return tuple(round(pos[i] + w[i], 2) for i in range(3))


def _lot_moving(planner, model, mats, lit, pos, q, place, count, first_bone):
    """(1.05, C) A thing on a lot that moves (lot_move_kind), for lot_objects: (its pieces, each with the node it hangs on
    as an eighth value, {moving node: bone number}, its "moves" entries without "n": one, or a door's one a leaf), or None if it keeps still (it
    doesn't move, its clips can't be read, or the lot has no bone numbers left)."""
    import face3d
    nodes = planner.object_nodes(model) if hasattr(planner, "object_nodes") else {}
    kind = lot_move_kind(model, nodes) if nodes and count < LOT_MOVE_BONES else None
    if not kind:
        return None
    leaves = [("slot_door_0", "route_door_0_%s[ew]?", [_node_track(planner, model, c) for c in kind[1]])]
    if kind[0] == "door" and "l_door_rot" in nodes:   # (8.47)
        leaves.append(("slot_door_1", "route_door_1_%s[ew]?", [_node_track(planner, model, c + LEFT_LEAF) for c in kind[1]]))
    if not all(all(tr) for *_, tr in leaves):
        return None
    by_node = _object_node_pieces(planner, model, mats, lit)
    moving = [sorted(n for n in by_node if n is not None and any(n in tr[1] for tr in tracks)) for *_, tracks in leaves]
    if not any(moving) or first_bone + sum(map(len, moving)) > LOT_MOVE_BONES:
        return None
    bone_of = {n: first_bone + i for i, n in enumerate(n for ns in moving for n in ns)}
    pieces = [pc + (n if n in bone_of else None,) for n, pcs in by_node.items() for pc in pcs]
    o = place(*pos)
    cols = []
    for e in ((1, 0, 0), (0, 1, 0), (0, 0, 1)):
        w = _qturn(q, e)
        pt = place(pos[0] + w[0], pos[1] + w[1], pos[2] + w[2])
        cols.append([pt[i] - o[i] for i in range(3)])
    m = [[cols[c][r] for c in range(3)] for r in range(3)]
    det = (m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1]) - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0])
           + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0]))
    if not 0.99 < det < 1.01:
        return None   # (mirrored or scaled: not a turn the page's bones can carry)
    qL = _quat_of(m)
    ident = ((0.0, 0.0, 0.0, 1.0), (0.0, 0.0, 0.0))
    entries = [_leaf_moves(nodes, kind[0], slot_name, route, tracks, moved, by_node, bone_of, pos, q, place, qL, o, m, ident)
               for (slot_name, route, tracks), moved in zip(leaves, moving) if moved]
    return pieces, bone_of, entries


def _leaf_moves(nodes, kind, slot_name, route, tracks, moved, by_node, bone_of, pos, q, place, qL, o, m, ident):
    """One "moves" entry of _lot_moving's: what moves together (a fan, or one leaf of a door)."""
    import face3d
    clips = []
    for frames, kept in tracks:
        data = []
        per = [_scene_track(kept.get(n, [ident] * frames), qL, o) for n in moved]
        for f in range(frames):
            for d in per:
                data += d[7 * f:7 * f + 7]
        clips.append({"frames": frames, "data": face3d._b64("f", data)})
    entry = {"kind": kind, "bones": [bone_of[n] for n in moved], "clips": clips, "fps": face3d.ANIM_FPS}
    if kind == "door":
        slot = nodes.get(slot_name) or nodes.get("root_trans") or {"at": (0.0, 0.0, 0.0)}
        at = place(*[pos[i] + _qturn(q, slot["at"])[i] for i in range(3)])
        # (its first side: from its south route spot to its north one, so a diagonal door's is diagonal too)
        rn, rs = (next((nodes[k] for k in sorted(nodes) if re.fullmatch(route % d, k)), None) for d in "ns")   # (a diagonal door's: _nw and _se)
        side = [a - b for a, b in zip(rn["at"], rs["at"])] if rn and rs else [0.0, 1.0, 0.0]
        ln = math.sqrt(side[0] ** 2 + side[1] ** 2) or 1.0
        side = [side[0] / ln, side[1] / ln, 0.0]
        north = [sum(m[r][c] * side[c] for c in range(3)) for r in range(3)]
        swing = []
        for frames, kept in tracks:   # (which way each clip swings the leaf: its points' middle, rest to the last frame)
            dy = n_pts = 0
            for n in moved:
                qd, td = kept[n][-1] if n in kept else ident
                for pc in by_node[n]:
                    for v in pc[3]:
                        w = face3d._qrot(qd, v)
                        dy += (w[0] + td[0] - v[0]) * side[0] + (w[1] + td[1] - v[1]) * side[1]
                        n_pts += 1
            swing.append(1 if n_pts and dy > 0 else -1)
        entry.update(at=[round(c, 3) for c in at], north=[round(c, 4) for c in north], swing=swing)
    return entry


def lot_thing_colours(planner, install, hood_dir, lot_id, n):
    """(8.47) {"parts": [{"subset", "label", "now", "colours": [[material, name]]}]}: the colours the game (and Downloads) has for each part
    of a thing on a lot that has more than one, as Buy mode offers them."""
    from dbpf import Package
    from studio import furniture
    path = _lot_files(hood_dir).get(lot_id)
    recs = Package(path).of_type(0xFA1C39F7) if path else []
    rec = lot_object_record(Package(path).data(recs[n])) if 0 <= n < len(recs) else None
    if not rec:
        return {"parts": []}
    model, mats, _, _ = rec
    parts = furniture.parts(_furniture_source(planner, install), model + "_cres")
    return {"parts": [{"subset": p["subset"], "label": _words(p["subset"]), "now": mats.get(p["subset"]) or p["default"],
                       "colours": [[c, _colour_name(c, model, p["subset"])] for c in p["colours"]]} for p in parts if len(p["colours"]) > 1]}


def lot_thing(planner, hood_dir, lot_id, n, dz=0.0, dress=None):
    """(13e, 13f) One thing on a lot as a piece of the scene's own: the page draws, moves and turns it like the
    furniture (in its own space, its recolour on the lot kept, any tilt it has on the lot kept too; dz: its height
    above the scene's floor), with the seat or bed spots of its kind (lot_thing_key) where it's one Sims can use.
    None if it can't be had. dress (8.47): {mesh group: material}, colours chosen in place of the lot's."""
    import face3d
    from dbpf import Package
    path = _lot_files(hood_dir).get(lot_id)
    if not path:
        return None
    planner = lot_planner(planner, _hood_downloads(hood_dir))
    pkg = Package(path)
    recs = pkg.of_type(0xFA1C39F7)
    if not 0 <= n < len(recs):
        return None
    rec = lot_object_record(pkg.data(recs[n]))
    if not rec or LOT_OBJ_SKIP.match(rec[0]):
        return None
    model, mats, _, q = rec
    placed = lot_slotted(planner, pkg).get(n)   # (Phase 3.5: a thing in a slot turns with its container)
    if placed:
        q = placed[1]
    pieces = _object_pieces(planner, model, {**mats, **(dress or {})})
    if not pieces:
        return None
    a = -_yaw(q)
    back = (0.0, 0.0, math.sin(a / 2), math.cos(a / 2))   # (its turn about up taken off: the page's place turns it)
    parts, more = [], []
    for tid, blended, alpha, V, uv, T, N in pieces:
        P2 = [_qturn(back, _qturn(q, v)) for v in V]
        piece = face3d.mesh_json([(x, y, z + dz) for x, y, z in P2], uv, T, [_qturn(back, _qturn(q, nv)) for nv in N])
        if blended:
            more.append({"mesh": dict(piece, solid=0, **({"tested": [[0, len(T) * 3, alpha]]} if alpha else {})), "tex": tid})
        else:
            parts.append({"mesh": dict(piece, **face3d.cut_at(alpha, tid in getattr(planner, "_both", ())), **face3d._run_on(tid in getattr(planner, "_clamped", ()), uv)), "tex": tid})
    key = lot_thing_key(model)
    slots, use, tub = [], "", {}
    if key and model in {b for b, _ in object_models(planner, key)}:
        try:
            st = planner.object_stage(key, model)
        except Exception:  # noqa: BLE001 - drawn without seats
            st = None
        if st:
            slots, use = [[x, y, z + dz, t] for x, y, z, t in st["slots"]], st["use"]
            tub = {k: v for k, v in sunken_tub(planner, model, st, dz).items() if k in ("sink", "holes")}
    out = as_station(planner, model, {"body": {"parts": parts}, "hair": {"more": more} if more else None, "slots": slots, "use": use,
                                      "label": (_words(model)[:60] if model != "placeholder" else "") or "A thing on the lot", "item": key or "thing", **tub}, dz)
    return lot_thing_moving(planner, model, out, {**mats, **(dress or {})}, lambda v: _qturn(back, _qturn(q, v)), dz)


# ---------------------------------------------------------------- Sims using furniture (step 4b)
# More things a Sim can do on a piece, from the game's own object animations ("a2o-...", adults; "c2o-..." where the
# game has a child's), posed at a moment of the loop as the photo studio's body poses are (face3d.pose_skeleton).
# Each says which pieces it's for (face3d.OBJECTS' uses: "sit" living-room seats, "dine" dining chairs, "bed", "tub"),
# or "" for a body pose anywhere. Things held (a bowl, knitting) are pieces the game hands over: USE_PROPS and
# USE_EATING (0.91).
# The game holds most of these hands by a second target ("l_handcontrol1", "r_handcontrol1", a few centimetres of
# offset in the animation) bound to a point; the arms have no keys of their own. (0.93) The clip names that point
# in its IK chains (by CRC-32 hash, the point and its mirror image before the target's channels: _hand_binds), and
# for every use here it's a point on the Sim's own skeleton: the front of each thigh on chairs and sofas, the belly
# in bed, the head and a hip lounging, the other wrist by the fire. Those hands go there as the game puts them. Ours,
# only where a hand's point isn't one of the Sim's (none of these today): it rests on a point on the Sim's own body
# (HOLD: "lap" on its thigh, "together" in front of the lap, "belly", "head" behind it), the arm bent to reach it
# (face3d._two_bone), the elbow out and back.
USES = [("u-crossleg", "Sitting, legs crossed", "sit", ["{a}2o-chairliving-idle-crossedlegs-breathe"], ("together", "together")),
        ("u-doze", "Dozing", "sit", ["{a}2o-chairliving-idle-snoozeloop"], ("lap", "lap")),
        ("u-knit", "Knitting", "sit", ["{a}-idle-knit-sittingliving-loop"], ("together", "together")),
        ("u-lounge", "Lounging along it", "sit", ["{a}2o-sofa-lounge-idle-loopbreathe"], ("head", "belly")),
        ("u-nap", "Napping on it", "sit", ["{a}2o-sofa-nap-loopbreathe"], ("belly", "belly")),
        ("u-dinecross", "At the table, legs crossed", "dine", ["{a}2o-chairdining-idle-crossedlegs-breathe"], ("together", "together")),
        ("u-dineknit", "Knitting at the table", "dine", ["{a}-idle-knit-sittingdining-loop"], ("together", "together")),
        ("u-eat", "Eating from a bowl", "dine", ["{a}2o-bowl-eat-loopnormal-table"], ("lap", "lap")),
        ("u-relax", "Relaxing in bed", "bed", ["{a}2o-bed-relax-loop-breathe"], ("belly", "head")),
        ("u-bedtv", "Watching TV in bed", "bed", ["{a}2o-bed-relax-tv-loopneutral"], ("belly", "belly")),
        ("u-bedmusic", "Listening to music in bed", "bed", ["{a}2o-bed-relax-listenmusic-headbob"], ("head", "belly")),
        ("u-sleepside", "Asleep on their side", "bed", ["{a}2o-bed-sleep-side-loop"], ("belly", "belly")),
        ("u-bounce", "Bouncing on it", "sit", ["{a}2o-sofa-playful-bounce-loop1"], ("lap", "lap")),
        ("u-remote", "Lounging with the remote", "sit", ["{a}2o-sofa-lounge-idle-loopremoteuse"], ("head", "belly")),
        ("u-bedlaugh", "Laughing at TV in bed", "bed", ["{a}2o-bed-relax-tv-looplaugh"], ("belly", "belly")),
        ("u-warmhands", "Warming hands by the fire", "", ["{a}2o-fireplace-warmhands"], ("together", "together")),
        # (1.04, part D, R5) a baby in a crib, the game's own crib loops (babies only: no other age has them)
        ("u-cribawake", "Lying awake in the crib", "crib", ["{a}2o-crib-idle-loopbreathe"], ("", "")),
        ("u-cribsleep", "Asleep in the crib", "crib", ["{a}2o-crib-sleep-loopbreathe"], ("", "")),
        ("u-cribcry", "Crying in the crib", "crib", ["{a}2o-crib-cry-loopfastsquall"], ("", "")),
        # (1.05) the hot tub's soaks, each played from a corner seat's slot (adults' clips only: children can't use
        # one, and teens and elders take the adults')
        ("u-tubsoak", "Soaking in the hot tub", "tub", ["{a}2o-hottub-soak-loop1"], ("lap", "lap")),
        ("u-tubtalk", "Chatting in the hot tub", "tub", ["{a}2o-hottub-soak-loop-talkidle"], ("lap", "lap")),
        ("u-tubback", "Leaning back in the hot tub", "tub", ["{a}2o-hottub-soak-loop2"], ("lap", "lap")),
        ("u-tubfloat", "Floating in the hot tub", "tub", ["{a}2o-hottub-soak-loop3"], ("lap", "lap")),
        # (1.05) sitting on the floor itself, as at a campfire or hanging out: the game's cross-legged idle, its hips
        # 0.083 m up with the Sim on the floor (research list D 1a; no seat object)
        ("u-floorsit", "Sitting on the floor, legs crossed", "", ["{a}-idle-crosslegged-breathe"], ("lap", "lap"))]
USE_KEYS = [k for k, *_ in USES]
# (1.04, part D, R5) The crib's slot is 0.5 m up in every crib (cribCheap and templateCrib: slot_crib_0 at z 0.500),
# and the baby's crib loops key the root from it (0.121 m along, 0.053 m up, lying down); the scene puts a Sim at a
# slot's place on the floor, so the baby is raised by the slot's height.
CRIB_SLOT_Z = 0.5
# Each use is placed where the game's plain pose for that piece puts the Sim (the photo studio's seat and bed spots
# are measured with these): its hips moved across the floor to where that pose has them. The game's own seated
# idles ("a-idle-knit-sittingliving...") start from another place on the seat (behind the sofa's back, unmoved).
USE_BASE = {"sit": "a-idle-outdoor-chairliving-deepbreath_anim", "dine": "a-idle-outdoor-chairdining-deepbreath_anim",
            "bed": "a2o-bed-relax-loop-breathe_anim"}   # (a bed's: for a clip of the upper body only; none is moved, 2379)
# (0.36) and a child's: the game's own child idles on the same pieces, so a child's poses land on the seat as an
# adult's do (found in _use_files' index, as they aren't among face3d's body poses)
USE_BASE_CHILD = {"sit": "c-idle-outdoor-chairliving-deepbreath_anim", "dine": "c-idle-outdoor-chairdining-deepbreath_anim",
                  "bed": "c2o-bed-relax-loopbreathe_anim"}


def _crc32_mpeg2(data):
    """CRC-32/MPEG-2 of some bytes (dbpf's, the tracker's one table)."""
    import dbpf
    return dbpf.crc32_mpeg2(data)


def _hand_binds(d, sk):
    """(0.93) {"l_handcontrol1" or "r_handcontrol1": the node of the Sim's skeleton sk it's bound to} from a clip's
    IK chains (d, the clip as stored). Each target there is the CRC-32/MPEG-2 hash of its point, of that point's
    mirror image (left and right swapped), then its channels, five bytes apart; a point that isn't one of the Sim's
    (on the piece) is left out."""
    names = {struct.pack("<I", _crc32_mpeg2(n.encode())): n for n in sk}
    flip = lambda n: n[0].translate(str.maketrans("lr", "rl")) + n[1:] if n[:2] in ("l_", "r_") else n
    out = {}
    for goal in ("l_handcontrol1", "r_handcontrol1"):
        h = struct.pack("<I", _crc32_mpeg2(goal.encode()))
        at = d.find(h)
        while at >= 0:
            a, b = names.get(d[at - 10:at - 6]), names.get(d[at - 5:at - 1])
            if a and b and flip(a) == b and "handcontrol" not in a:
                out[goal] = a
            at = d.find(h, at + 1)
    return out


def _bound_hands(sk, an, tick, local, binds, where=None):
    """(0.93) The Sim posed with each hand in binds on its point (pose_skeleton's attach), as the game holds it:
    the target's turn from its own channel, its place from its "_noxyzoffset" channel where the clip keys it there,
    both in the point's space. local is filled. Returns the sides done. where: points that aren't the Sim's own, on a
    thing they hold ({name: (q, t)}, in the same room)."""
    import face3d as F
    binds = {g: n for g, n in binds.items() if an["ik"].get(g + "_a") is not None and F._key_at(an["ik"][g + "_a"], tick) >= 0.5}
    if not binds:   # (none held by its point now)
        F.pose_skeleton(sk, an, tick, None, local)
        return set()
    bones = dict(an["bones"])
    for g in binds:
        off = bones.get(g + "_noxyzoffset", {}).get("pos")
        if off and "pos" not in bones.get(g, {}):
            bones[g] = dict(bones.get(g, {}), pos=off)
        if g[:-1] + "0" not in bones:   # (an arm goes to its second target only where the clip keys its first)
            bones[g[:-1] + "0"] = {}
    a2 = dict(an, bones=bones)
    W = dict(where or {})
    F.pose_skeleton(sk, a2, tick, None, {}, world_out=W)   # (where the points are: the arms they're on don't move them)
    attach = {g: W[n] for g, n in binds.items() if n in W}
    F.pose_skeleton(sk, a2, tick, None, local, attach=attach)
    return {g[0] for g in attach}


def _rest_hands(sk, an, tick, local, holds, done=()):
    """Ours (see USES): each hand the game holds to the piece (its second target on, its arm unkeyed) bent to rest
    on a point on the Sim's own body instead. local: pose_skeleton's locals, changed in place. done: the sides
    already on the game's own points (0.93)."""
    import face3d as F
    W = F._skeleton_world(sk, local)
    need = [s for s in "lr" if (s not in done and an["ik"].get(s + "_handcontrol1_a") is not None and F._key_at(an["ik"][s + "_handcontrol1_a"], tick) >= 0.5
                                and "rot" not in an["bones"].get(s + "_upperarm", {}))]
    if not need or not all(n in W for n in ("l_thigh", "r_thigh", "l_calf", "r_calf", "spine0", "head")):
        return
    unit = lambda v: (lambda n: [c / n for c in v])(math.sqrt(sum(c * c for c in v)) or 1.0)
    # the body's own directions, from its bones (so lying down works too): its left (in these skeletons the Sim
    # faces +y with its left at -x), up its back, and the way its front faces
    lr = unit([a - b for a, b in zip(W["l_thigh"][1], W["r_thigh"][1])])
    back = unit([a - b for a, b in zip(W["spine2"][1] if "spine2" in W else W["head"][1], W["pelvis"][1] if "pelvis" in W else W["spine0"][1])])
    cross = lambda a, b: [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]
    fwd = unit(cross(lr, back))
    # "up" from the lap: the sky when sitting up, the way the front faces when lying down
    up = [0.0, 0.0, 1.0] if abs(back[2]) >= 0.5 else fwd
    at = lambda p, *moves: [p[k] + sum(m * d[k] for m, d in moves) for k in range(3)]
    knee = lambda s, f: [a + f * (b - a) for a, b in zip(W[s + "_thigh"][1], W[s + "_calf"][1])]
    for s, hold in zip("lr", holds):
        if s not in need:
            continue
        side = 1.0 if s == "l" else -1.0
        if hold == "lap":
            goal = at(knee(s, 0.6), (0.07, up), (0.03 * side, lr))
        elif hold == "together":
            mid = [(a + b) / 2 for a, b in zip(knee("l", 0.6), knee("r", 0.6))]
            goal = at(mid, (0.14, up), (0.05, fwd), (0.05 * side, lr))
        elif hold == "head":
            goal = at(W["head"][1], (-0.1, fwd), (0.02, back), (0.08 * side, lr))
        else:   # "belly"
            goal = at(W["spine0"][1], (0.16, fwd), (0.03, back), (0.07 * side, lr))
        sh = W[s + "_upperarm"][1]
        pole = at(sh, (0.35 * side, lr), (-0.3, fwd), (-0.25, back))
        F._two_bone(sk, local, W, s + "_upperarm", s + "_forearm", s + "_hand", goal, pole, W[s + "_hand"][0])
        local[s + "_hand"] = ((0.0, 0.0, 0.0, 1.0), local[s + "_hand"][1])   # (the wrist straight)
        W = F._skeleton_world(sk, local)
# (0.91) What the game hands a Sim for some of these: a piece with a skeleton of its own and its own clip, made to play
# beside the Sim's (the knitting needles and yarn, accessoryknitting, with "o-idle-knit-knitting-<seat>-loop" beside
# the Sim's "a-idle-knit-<seat>-loop"; the same length). The piece's root is the Sim clip's own origin: at the same
# moment its hand points (slot_left_ik, slot_right_ik, at the ends of its handleft and handright bones) are where the
# Sim's second hand targets are held (l_handcontrol1, r_handcontrol1, keyed a few centimetres off them, which the
# game attaches there while it plays). Checked on the living-room loop: the needles 23 cm in front of the chest at
# shoulder height, the yarn hanging to the lap. Each: the piece, its clip, which hand target goes to which point,
# and the bone it's drawn on (it moves with that hand if the pose is changed after).
USE_PROPS = {"u-knit": ("accessoryknitting", "o-idle-knit-knitting-sittingliving-loop",
                        {"l_handcontrol1": "slot_left_ik", "r_handcontrol1": "slot_right_ik"}, "l_hand", "Knitting"),
             "u-dineknit": ("accessoryknitting", "o-idle-knit-knitting-sittingdining-loop",
                            {"l_handcontrol1": "slot_left_ik", "r_handcontrol1": "slot_right_ik"}, "l_hand", "Knitting")}
_OBJ_BLOCKS = {0x65246462: b"cTransformNode", 0x65245517: b"cShapeRefNode", 0xE9075BC5: b"cBoneDataExtension",
               0x6A836D56: b"cDataListExtension", 0xE519C933: b"cResourceNode"}


def object_skeleton(d):
    """(0.91) A held piece's own skeleton from its scene graph (CRES), in face3d.read_skeleton's form ({name:
    {"parent", "t", "q", "bone", "orient": None}}): its transform nodes, and the transform inside each shape
    reference (where its mesh hangs). The bone numbers are the ones its mesh's weights use. ValueError if it can't be
    read whole (a block of another kind, a broken tree)."""
    tag = bytes([14]) + b"cTransformNode" + struct.pack("<I", 0x65246462)
    try:
        links = struct.unpack_from("<I", d, 4)[0] if struct.unpack_from("<I", d, 0)[0] == 0xFFFF0001 else None
        o = 8 + 16 * links if links is not None else 4 + 12 * struct.unpack_from("<I", d, 0)[0]
        nb = struct.unpack_from("<I", d, o)[0]
        if not 0 < nb <= 500:
            raise ValueError("block count")
        types = struct.unpack_from("<%dI" % nb, d, o + 4)
        o += 4 + 4 * nb
        info = {}
        for bi, t in enumerate(types):
            nm = _OBJ_BLOCKS.get(t)
            if nm is None:
                raise ValueError("block type %08x" % t)
            j = d.find(bytes([len(nm)]) + nm + struct.pack("<I", t), o)
            if j < 0:
                raise ValueError("block not found")
            o = j + 1
            if t not in (0x65246462, 0x65245517):
                continue
            k = d.find(tag, j)
            if k < 0 or (t == 0x65246462 and k != j):
                raise ValueError("no transform")
            o = k + 1 + 14 + 8
            for nm2 in (b"cCompositionTreeNode", b"cObjectGraphNode"):
                if d[o + 1:o + 1 + len(nm2)] != nm2:
                    raise ValueError("transform layout")
                o += 1 + len(nm2) + 8
            ne = struct.unpack_from("<I", d, o)[0]
            if ne > 50:
                raise ValueError("extension count")
            o += 4 + 6 * ne
            n = d[o]
            name = d[o + 1:o + 1 + n].decode("latin1").lower() or "shape%d" % bi
            o += 1 + n
            nk = struct.unpack_from("<I", d, o)[0]
            if nk > 200:
                raise ValueError("child count")
            kids = [struct.unpack_from("<I", d, o + 4 + 6 * c + 2)[0] for c in range(nk)]
            o += 4 + 6 * nk
            tx, q = struct.unpack_from("<3f", d, o), struct.unpack_from("<4f", d, o + 12)
            bone = struct.unpack_from("<I", d, o + 28)[0]
            o += 32
            if not all(math.isfinite(c) for c in tx + q) or name in {v["name"] for v in info.values()}:
                raise ValueError("bad transform")
            info[bi] = {"name": name, "kids": kids, "t": tx, "q": q, "bone": bone if bone < 1000 else None, "shape": t == 0x65245517}
    except (struct.error, IndexError, UnicodeDecodeError) as e:
        raise ValueError("unreadable scene graph: %s" % e)
    for v in info.values():
        for c in v["kids"]:
            if c in info:
                info[c]["parent"] = v["name"]
    out = {v["name"]: {"parent": v.get("parent"), "t": v["t"], "q": v["q"], "bone": v["bone"], "orient": None, "shape": v["shape"]}
           for v in info.values()}
    if sum(1 for v in out.values() if v["parent"] is None) != 1:
        raise ValueError("not one tree")
    return out


def _posed_prop(planner, model, osk, W, bone_frame):
    """(0.91) A held piece's meshes posed by its own skeleton W (pose_skeleton's world_out for osk), each point
    blended by its bone weights as the game skins it, then put in bone_frame's space ((q, t) in the same room: the
    Sim's bone it's drawn on). {"parts": [...], "more": [...] or None}, or None if the piece can't be had."""
    import face3d
    by_num = {b["bone"]: n for n, b in osk.items() if b["bone"] is not None}
    bq, bt = bone_frame
    back = face3d._qconj(bq)
    parts, more, seen = [], [], {}
    for tid, blended, alpha, mesh, used, tris in _object_meshes(planner, model, {}):
        if id(mesh) not in seen:
            sk = face3d.skin(mesh)
            g = mesh.__dict__.get("_g") or {}
            seen[id(mesh)] = (sk, g.get("joints") or [])
        sk, joints = seen[id(mesh)]
        V, N = [], []
        for j in used:
            v = mesh.v[j]
            nv = mesh.n[j] if len(mesh.n) == len(mesh.v) else (0.0, 0.0, 1.0)
            ws = sk[0][j] if sk else []
            p, nn, tot = [0.0, 0.0, 0.0], [0.0, 0.0, 0.0], 0.0
            for num, w in ws:
                name = by_num.get(num)
                if name is None or name not in W or num >= len(joints):
                    continue
                jq, jt = joints[num]
                wq, wt = W[name]
                inb = [a + b for a, b in zip(face3d._qrot(jq, v), jt)]   # (into the bone's space as bound, then out as posed)
                at = [a + b for a, b in zip(face3d._qrot(wq, inb), wt)]
                rn = face3d._qrot(wq, face3d._qrot(jq, nv))
                p = [a + w * b for a, b in zip(p, at)]
                nn = [a + w * b for a, b in zip(nn, rn)]
                tot += w
            if tot < 1e-6:   # (no weights: where its one shape hangs as posed, else the piece's root)
                shapes = [n for n, b in osk.items() if b.get("shape")]
                wq, wt = W[shapes[0] if len(shapes) == 1 else next(n for n, b in osk.items() if b["parent"] is None)]
                p, nn, tot = [a + b for a, b in zip(face3d._qrot(wq, v), wt)], face3d._qrot(wq, nv), 1.0
            p = [c / tot for c in p]
            V.append(tuple(face3d._qrot(back, [a - b for a, b in zip(p, bt)])))
            N.append(tuple(face3d._unit(face3d._qrot(back, nn))))
        new = {j: i for i, j in enumerate(used)}
        piece = face3d.mesh_json(V, [mesh.uv[j] for j in used], [(new[a], new[b], new[c]) for a, b, c in tris], N)
        if blended:
            more.append({"mesh": dict(piece, solid=0, **({"tested": [[0, len(tris) * 3, alpha]]} if alpha else {})), "tex": tid})
        else:
            parts.append({"mesh": dict(piece, **face3d.cut_at(alpha, tid in getattr(planner, "_both", ())), **face3d._run_on(tid in getattr(planner, "_clamped", ()), [mesh.uv[j] for j in used])), "tex": tid})
    return {"parts": parts, "more": more or None} if parts or more else None


def _held_targets(planner, files, entry, k, tick):
    """(0.91) For a use with a piece (USE_PROPS): (its skeleton, its pose's world_out, {hand target: its point's
    (q, t)}) at this moment of its clip, in the Sim clip's room, sized by k as the Sim's hand targets are
    (face3d.scaled_anim); None if the game hasn't got it."""
    import face3d
    model, clip, points = entry[0], entry[1], entry[2]
    loc = files.get(clip + "_anim")
    d = planner._obj_res("cres", model + "_cres")
    if not loc or not d:
        return None
    try:
        osk = object_skeleton(d)
        oan = face3d.read_anim(face3d.read_res(*loc))
    except (OSError, ValueError):
        return None
    if abs(k - 1.0) > 1e-9:   # (its root up and forward by the Sim's size, across as it is: as the hand targets are)
        ch = oan["bones"].get("root_trans")
        if ch and "pos" in ch:
            ch = dict(ch, pos=[ch["pos"][0], face3d.keys_mapped(ch["pos"][1], k), face3d.keys_resampled(ch["pos"][2], lambda v: v * k if v > 0 else v)])
            oan = dict(oan, bones=dict(oan["bones"], root_trans=ch))
    W = {}
    face3d.pose_skeleton(osk, oan, tick, world_out=W)
    if not all(p in W for p in points.values()):
        return None
    return osk, W, {goal: W[p] for goal, p in points.items()}


# (0.91) Eating from a bowl: the game snaps a spoon to the Sim's right hand grip, turned by a pose clip of its own
# (the clip's events: "show spoon", utensilSpoon on R_Hand_grip with o2a-bowl-eat-loopSlurp-table-spoon-in-LHand-pose),
# and sets the bowl (with its food on the bowl's slot_bowl_0) on the table's eating slot, which is 0.8 m up on every
# dining table the game has (slot_table_eat_*, checked on all of them, 10 Dec 2026). Studio doesn't know which table
# place is the Sim's, so the bowl goes at that height under where the spoon dips lowest in the clip's loop; (1.05) the
# page then moves it onto the nearest eating slot of the table in front of the Sim, when the table's file has them.
# Each: the spoon, its pose, the grip and the bone it's drawn on; the bowl's pieces and the bone it's drawn on; the
# label.
USE_EATING = {"u-eat": ("utensilspoon", "o2a-bowl-eat-loopslurp-table-spoon-in-lhand-pose", "r_hand_grip", "r_hand",
                        ("bowl", "foodeatbowl"), "pelvis", "Bowl and spoon")}
_TABLE_EAT_HEIGHT = 0.8   # (metres above the floor: the game's dining tables' eating slots)


def _rest_world(osk, at):
    """A piece's skeleton at rest, every node's (q, t) in the room with its root at the point at."""
    import face3d
    W = face3d._skeleton_world(osk, {n: (b["q"], list(b["t"])) for n, b in osk.items()})
    return {n: (q, [a + b for a, b in zip(t, at)]) for n, (q, t) in W.items()}


def _eat_props(planner, files, entry, sk, an, local):
    """(0.91) The spoon in the Sim's hand and the bowl in front of them for an eating use (USE_EATING), as
    {"pieces": [...], "label"}; None if the game hasn't got them. local: the Sim as posed."""
    import face3d
    spoon, clip, grip, hand, bowl, bowl_bone, label = entry
    d, loc = planner._obj_res("cres", spoon + "_cres"), files.get(clip + "_anim")
    world = face3d._skeleton_world(sk, local)
    if not d or not loc or grip not in world or hand not in world or bowl_bone not in world:
        return None
    try:
        ssk = object_skeleton(d)
        Wsp = {}
        face3d.pose_skeleton(ssk, face3d.read_anim(face3d.read_res(*loc)), 0.0, world_out=Wsp)
    except (OSError, ValueError, KeyError):
        return None

    def in_hand(W):   # (the spoon as posed, at the grip of the Sim posed as W)
        gq, gt = W[grip]
        return {n: (face3d._qmul(gq, q), [a + b for a, b in zip(face3d._qrot(gq, t), gt)]) for n, (q, t) in Wsp.items()}
    pieces = []
    got = _posed_prop(planner, spoon, ssk, in_hand(world), world[hand])
    if got:
        pieces.append(dict(got, bone=hand))
    # where the spoon's food dips lowest over the loop: its centre, carried by the node its mesh hangs on
    shapes = [n for n, b in ssk.items() if b.get("shape")]
    food = []
    for x in _object_meshes(planner, spoon, {}):
        m = x[3]
        at = 0
        for g, n in zip(m.groups, m.group_sizes):
            if g.lower() in ("food", "cakebite"):   # (E8: the bite on the fork)
                food = sorted({j for t in m.t[at:at + n] for j in t})
            at += n
        if food:
            break
    if len(shapes) != 1 or not food:
        return {"pieces": pieces, "label": label} if pieces else None
    fc = [sum(m.v[j][i] for j in food) / len(food) for i in range(3)]
    low = None
    steps = 40
    for s in range(steps):
        W = {}
        face3d.pose_skeleton(sk, an, an["ticks"] * s / steps, world_out=W)
        q, t = in_hand(W)[shapes[0]]
        p = [a + b for a, b in zip(face3d._qrot(q, fc), t)]
        if p[2] < (low[2] if low else 1e9):
            low = p
    # in the room of the Sim as posed now: the loop's Sim root (root_trans) to this pose's
    W = {}
    face3d.pose_skeleton(sk, an, 0.0, world_out=W)
    base = [low[0] - W["root_trans"][1][0] + world["root_trans"][1][0], low[1] - W["root_trans"][1][1] + world["root_trans"][1][1],
            _TABLE_EAT_HEIGHT]
    slot = None
    for model in bowl:
        bd = planner._obj_res("cres", model + "_cres")
        try:
            bsk = object_skeleton(bd) if bd else None
        except ValueError:
            bsk = None
        if not bsk:
            continue
        root = slot or base
        Wb = _rest_world(bsk, root)
        slot = slot or next((Wb[n][1] for n in ("slot_bowl_0", "slot_platedinner_0") if n in Wb), None)
        got = _posed_prop(planner, model, bsk, Wb, world[bowl_bone])
        if got:
            # (1.05) where this piece stands, in its bone's space: the page moves it from there onto the eating slot
            # of the table in front of the Sim (slot_table_eat_*, object_stage's points)
            bq, bt = world[bowl_bone]
            at = face3d._qrot(face3d._qconj(bq), [a - b for a, b in zip(root, bt)])
            pieces.append(dict(got, bone=bowl_bone, table=True, at=[round(x, 5) for x in at]))   # (0.93: only at a table)
    return {"pieces": pieces, "label": label} if pieces else None


USES_FORMAT = 1   # (raise when what the saved index keeps changes)


_USE_LOCK = threading.Lock()   # (one Sim's pose worked out at a time: two requests at once never see a half-made one)


def _use_files(planner):
    """{animation name: (package, offset, size, compressed)} of USES' animations, found once in the same packages as
    face3d's body poses (about half a minute the first time), then kept in <data>/studio/anims.json with the
    packages' sizes and times, so it's read again only when they change."""
    cache = _cache(planner)
    if "_anims" in cache:
        return cache["_anims"]
    import face3d
    want = ({pat.format(a=a) + "_anim" for _, _, use, pats, _ in USES for pat in pats for a in ("b" if use == "crib" else "pctae")} | set(USE_BASE_CHILD.values())
            | hold_clips() | doing_clips() | {p[1] + "_anim" for p in USE_PROPS.values()} | {p[1] + "_anim" for p in USE_EATING.values()})
    idx = planner.install.idx
    pkgs = [p for p in idx["pkgs"][:idx.get("cc_from", len(idx["pkgs"]))] if re.match(r"(sims0|objects\d)", os.path.basename(p).lower())]
    sig = [USES_FORMAT, hashlib.sha256(" ".join(sorted(want)).encode()).hexdigest()[:16], face3d.Install._sig(pkgs)]   # (a new pose in USES: read again)
    obj = getattr(planner, "objects_file", None)   # (the planner's data folder, as face3d keeps its furniture index there)
    path = os.path.join(os.path.dirname(obj), "studio", "anims.json") if obj else None
    try:
        with open(path, encoding="utf-8") as f:
            saved = json.load(f)
        if isinstance(saved, dict) and saved.get("sig") == sig and isinstance(saved.get("index"), dict):
            out = {}
            for n, v in saved["index"].items():
                if (n not in want or not isinstance(v, list) or len(v) != 4 or not all(type(x) is int for x in v[:3])
                        or not 0 <= v[0] < len(pkgs) or v[1] < 0 or not 0 < v[2] <= 1 << 21):
                    raise ValueError("bad entry")
                out[n] = (pkgs[v[0]], *v[1:])
            cache["_anims"] = out
            return out
    except (OSError, TypeError, ValueError, AttributeError):
        pass
    out, whole = {}, True
    for p in pkgs:
        try:
            with safefile.open_shared(p) as fh:
                total = os.fstat(fh.fileno()).st_size
                for t, g, i, i2, off, size, comp in face3d._package_index(p):
                    if t != face3d.T_ANIM or size > 1 << 21:
                        continue
                    name = face3d._sgname(face3d._read_from(fh, off, size, comp, limit=200, total=total))
                    if name in want:
                        out.setdefault(name, (p, off, size, comp))
        except (OSError, ValueError, struct.error):
            whole = False   # (a package that couldn't be read now: the index isn't saved, so it's read again next time)
            continue
    cache["_anims"] = out
    if path and whole:
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            at = {p: k for k, p in enumerate(pkgs)}
            safefile.write_json(path, {"sig": sig, "index": {n: [at[v[0]]] + list(v[1:]) for n, v in out.items()}})
        except OSError:
            pass
    return out


def use_pose(planner, age, sex, key, shape=(0.0, 0.0)):
    """{"studio": the Sim's skeleton in that use's pose (face3d.studio_json), "use": its kind} for an age (face3d's
    stage numbers) and sex ("f"/"m"), or None if the game has no animation for it that reads. shape (0.99): the
    Sim's fat and pregnancy weights (face3d.body_shape's first two), which move the body points hands rest on."""
    import face3d
    entry = next((u for u in USES if u[0] == key), None)
    if not entry or age not in face3d.SKELETONS or (age == 5) != (entry[2] == "crib") or sex not in ("f", "m"):
        return None   # (a baby only in the crib, and only a baby there)
    with _USE_LOCK:
        return _use_pose(planner, age, sex, key, entry, tuple(shape))


def _seat_lift(planner, use):
    """(1.05) How far above the floor a use's clips play from (metres), for pieces whose seat slots aren't on the
    floor: a hot tub's four corner seats, slot0-3_grip, which the game's soak clips play from (research list D 1b;
    the raised tub's at 0.911 m, its seat 0.457 m below each). 0 for every other piece: their clips play from the
    floor. The page puts the Sim on the slot's x, y and turn (seatPlace) but has no height of its own."""
    if use != "tub":
        return STATIONS[use][3] if use in STATIONS else 0.0   # (E8: a hammock's own place is where they lie, off the floor)
    try:
        st = planner.object_stage("hottub")
    except Exception:  # noqa: BLE001 - an unreadable tub: its clips from the floor, as the page would have them
        return 0.0
    zs = {round(s[2], 3) for s in (st or {}).get("slots") or []}
    return zs.pop() if len(zs) == 1 else 0.0


# A sunken hot tub (the game's "Hot Tub - Sunken") is 3 by 3 tiles: its rim and its own slab lie on the ground, its basin and
# water below it, and the game leaves the ground out inside it. So whatever floor it stands on is left open under it, just inside its edge.
SUNKEN_TUB = "hottubsunken"
# (1592) then how wide its deck is round the basin (-0.07 to 2.07): ground lower than the deck is kept under it, and higher over it, or a slope showed the opening
SUNKEN_HOLE = (-0.49, -0.49, 2.49, 2.49, 0.42)   # (x0, y0, x1, y1 in its own space: its mesh is -0.5 to 2.5 each way)


def sunken_tub(planner, model, stage, dz=0.0):
    """A hot tub's stage with, where it's a sunken one, "sink": how far its seats are below the raised tub's (metres, below 0), whose
    height the soaks and the interactions are made at (_seat_lift), so the page puts the Sims in it that much lower; and "holes":
    [[x, y, z, turn, x0, y0, x1, y1, deck]], the floor to leave out under it. Any other piece as it is. dz: how high its points were moved."""
    if not stage or model != SUNKEN_TUB:
        return stage
    zs = {round(s[2], 3) for s in stage.get("slots") or []}
    sink = round(zs.pop() - _seat_lift(planner, "tub"), 3) if len(zs) == 1 else 0.0
    return _tub_sides(dict(stage, holes=[[0, 0, dz, 0, *SUNKEN_HOLE]], **({"sink": sink} if sink else {})))


def _tub_sides(stage):
    """(2265) A sunken tub's stage with its deck's four sides carried on down, in the colour of their lowest edge: on a slope the ground is
    lower at one side, and the basin's outside showed there. Out of sight in level ground. As it is where there's no such edge."""
    x0, y0, x1, y1 = -0.5, -0.5, 2.5, 2.5
    for part in (stage.get("body") or {}).get("parts") or []:
        pos, uv = (struct.unpack(f"<{len(b) // 4}f", b) for b in (base64.b64decode(part["mesh"][k]) for k in ("pos", "uv")))
        side = [k for k in range(len(pos) // 3) if abs(pos[3 * k] - x0) < 0.02 and abs(pos[3 * k + 2]) < 0.05]
        if not side:
            continue
        k = min(side, key=lambda n: pos[3 * n + 2])
        ring, top, V, N, T = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], pos[3 * k + 2] + 0.01, [], [], []
        for n, (ax, ay) in enumerate(ring):
            bx, by = ring[(n + 1) % 4]
            V += [(ax, ay, top), (bx, by, top), (bx, by, -1.0), (ax, ay, -1.0)]
            N += [((by - ay) / 3, (ax - bx) / 3, 0.0)] * 4
            T += [(4 * n, 4 * n + 3, 4 * n + 2), (4 * n, 4 * n + 2, 4 * n + 1)]
        import face3d
        more = {"mesh": face3d.mesh_json(V, [uv[2 * k:2 * k + 2]] * len(V), T, N), "tex": part["tex"]}
        return dict(stage, body={**stage["body"], "parts": [*stage["body"]["parts"], more]})
    return stage


def lot_holes(things):
    """"holes" (sunken_tub) for a lot's own sunken tubs, from lot_objects' "things"."""
    return [[x, y, z, turn, *SUNKEN_HOLE] for _, model, _, _, x, y, z, turn in things or () if model == SUNKEN_TUB]


def _shaped_points(sk, fat, preg):
    """(0.99) The skeleton with its body points moved for a fat or pregnant Sim, as the game does: it sets two body
    weights by name, "_fat" (Body Flags' fat bit, 0 or 1) and "_pregnant" (0, 0.5 or 1), from the same flags as
    the outfits' fat and pregnancy shapes (FUN_007ad9e0), and the skeleton has a twin of each point a hand can rest
    on, named with that ending, on the same bone (the belly 2.9 cm further forward fat, 8 cm pregnant; the hips
    3-4 cm further out fat). Each point moves towards its twin by its weight (both together: both moves added, as
    only the belly has two, ours). The skeleton itself when neither applies."""
    if not fat and not preg:
        return sk
    out = dict(sk)
    for n, b in sk.items():
        t = list(b["t"])
        for end, w in (("_fat", fat), ("_pregnant", preg)):
            twin = sk.get(n + end)
            if w and twin and twin.get("parent") == b.get("parent"):
                t = [a + w * (c - o) for a, c, o in zip(t, twin["t"], b["t"])]
        if t != list(b["t"]):
            out[n] = dict(b, t=t)
    return out


def _use_pose(planner, age, sex, key, entry, shape=(0.0, 0.0)):
    import face3d
    cache = _cache(planner).setdefault("_uses", {})
    ck = (age, sex, key) + ((shape,) if any(shape) else ())
    if ck in cache:
        return cache[ck]
    cache[ck] = None
    skn = face3d.SKELETONS[age]
    sk = planner._body_res(skn, face3d.read_skeleton)
    sk = sk and _shaped_points(sk, *shape)
    files = _use_files(planner)
    for name in face3d.anim_names(entry[3], age, sex) if sk else []:
        loc = files.get(name)
        if not loc:
            continue
        try:
            raw = face3d.read_res(*loc)
            an = face3d.read_anim(raw)
            k = face3d.anim_scale(an, sk, lambda tag: planner._body_res(tag + "_cres", face3d.read_skeleton), skn[:-5])
            if not k:
                continue
            an = face3d.scaled_anim(an, k)
            if entry[2] == "crib":
                an = _lifted(an, CRIB_SLOT_Z, sk)
            tick = face3d._stance_moment(an)
            local, tick = {}, 0.0 if tick is None else tick
            base = planner._body_res(USE_BASE[entry[2]], face3d.read_anim) if entry[2] in USE_BASE and age in (2, 3, 4) else None
            if age == 1 and files.get(USE_BASE_CHILD.get(entry[2], "")):   # (0.36: a child, against a child's own idle there)
                try:
                    base = face3d.read_anim(face3d.read_res(*files[USE_BASE_CHILD[entry[2]]]))
                except (OSError, ValueError, KeyError, TypeError, struct.error):
                    base = None   # (unreadable: the pose as it comes, as before 0.36)
            kb = base and face3d.anim_scale(base, sk, lambda tag: planner._body_res(tag + "_cres", face3d.read_skeleton), skn[:-5])
            b0 = face3d.scaled_anim(base, kb) if kb else None
            if entry[2] in ("sit", "dine"):   # (1.04, part D: a child's chair clips key a half turn the game doesn't draw)
                an = face3d.faced_forward(sk, an, tick)
                b0 = b0 and face3d.faced_forward(sk, b0, face3d._stance_moment(b0) or 0.0)
            if b0 and "root_trans" not in an["bones"]:
                # (0.91) a clip that moves only the upper body (eating from a bowl, dozing: the game plays it over the
                # seat's own idle): the hips and legs from that idle, the clip's bones over them
                bl = {}
                face3d.pose_skeleton(sk, b0, face3d._stance_moment(b0) or 0.0, None, bl)
                psk = {n: dict(b, q=bl[n][0], t=bl[n][1]) for n, b in sk.items()}
            else:
                psk = sk
            held = _held_targets(planner, files, USE_PROPS[key], k, tick) if key in USE_PROPS else None
            if held:   # (0.91) the hands on the piece the game hands them, where its own clip has it now
                # (pose_skeleton bends an arm to its second target only where the clip keys its first: keyed here as
                # nothing, so the arm goes to the piece)
                firsts = {g[:-1] + "0": {} for g in held[2] if g[:-1] + "0" not in an["bones"]}
                face3d.pose_skeleton(psk, dict(an, bones=dict(an["bones"], **firsts)), tick, None, local, attach=held[2])
                world = face3d._skeleton_world(psk, local)
                bone = USE_PROPS[key][3]
                got = _posed_prop(planner, USE_PROPS[key][0], held[0], held[1], world[bone]) if bone in world else None
                prop = got and {"pieces": [dict(got, bone=bone)], "label": USE_PROPS[key][4]}
            else:
                binds = _hand_binds(raw, psk)
                done = _bound_hands(psk, an, tick, local, binds)
                _rest_hands(psk, an, tick, local, entry[4], done)
                prop = _eat_props(planner, files, USE_EATING[key], psk, an, local) if key in USE_EATING else None
                if key in USE_HELD:   # (E8)
                    pieces = held_things(planner, files, USE_HELD[key], psk, local)
                    prop = {"pieces": pieces, "label": HELD_LABELS[key]} if pieces else None
            # (2379) not in a bed: the game plays every one of a bed's clips from the same place, and asleep on their side the hips
            # are 0.35 m further down it than sitting up, so moved to those hips the head went through the headboard
            if b0 and entry[2] != "bed" and "pelvis" in sk and "root_trans" in local:
                bl = {}
                face3d.pose_skeleton(psk, b0, face3d._stance_moment(b0) or 0.0, None, bl)
                want, got = face3d._skeleton_world(psk, bl)["pelvis"][1], face3d._skeleton_world(psk, local)["pelvis"][1]
                q, t = local["root_trans"]
                local["root_trans"] = (q, [t[0] + want[0] - got[0], t[1] + want[1] - got[1], t[2]])
            lift = _seat_lift(planner, entry[2])
            if lift and "root_trans" in local:   # (1.05) played from a seat slot above the floor: the Sim lifted to it
                q, t = local["root_trans"]
                local["root_trans"] = (q, [t[0], t[1], t[2] + lift])
        except (OSError, ValueError, KeyError, TypeError, ZeroDivisionError, IndexError, AttributeError, struct.error):
            continue   # (IndexError and AttributeError too: an odd pack's file is one use left out, never the list, audit 20 Dec)
        cache[ck] = {"studio": face3d.studio_json(psk, local), "use": entry[2], "key": key}
        if prop:   # (0.91) {"pieces": [{"bone", "parts", "more"}], "label", "key"}: each piece posed in its bone's space
            cache[ck]["prop"] = dict(prop, key=key)
        break
    return cache[ck]


def use_anim(planner, age, sex, key, shape=(0.0, 0.0), tick=None):
    """(E7) The game's own loop of a way of sitting or lying (one of USES, or face3d.OBJECT_POSES' "o-..."), as
    move_anim gives a standing move: {"anim": frames as face3d.anim_frames, "ticks"} or, with tick (milliseconds),
    {"studio": the skeleton then}. Every frame is moved as one so that its held moment sits exactly where the still
    pose does (the hips on the seat, facing the way the still does). None if the game hasn't got it."""
    import face3d as F
    entry = next((u for u in USES if u[0] == key), None)
    files, binds, held, raw = {}, {}, None, None
    if entry:
        got = use_pose(planner, age, sex, key, shape)
        if not got:
            return None
        still = {r[0]: (tuple(r[3:7]), list(r[7:10])) for r in got["studio"]}
        skn = F.SKELETONS[age]
        sk = _shaped_points(planner._body_res(skn, F.read_skeleton), *shape)
        with _USE_LOCK:
            files = _use_files(planner)
        names = F.anim_names(entry[3], age, sex)
    elif key in F.OBJECT_POSE_KEYS:
        got = planner._stance(age, sex, key)
        if not got:
            return None
        sk, an0, t0 = got.made
        still = {}
        F.pose_skeleton(sk, an0, t0, None, still)
        skn, names = F.SKELETONS[age], [got.key.split("/")[0]]
    else:
        return None
    for name in names:
        loc = files.get(name)
        try:
            if entry:
                raw = loc and F.read_res(*loc)
                an = raw and F.read_anim(raw)
            else:
                an = planner._body_res(name, F.read_anim)
            k = an and F.anim_scale(an, sk, lambda tag: planner._body_res(tag + "_cres", F.read_skeleton), skn[:-5])
            if not k:
                continue
            an = F.scaled_anim(an, k)
            # (a clip that moves only the upper body goes over the still's own hips and legs, as _use_pose has it)
            psk = sk if "root_trans" in an["bones"] else {n: dict(b, q=still[n][0], t=still[n][1]) for n, b in sk.items()}
            prop = USE_PROPS.get(key)
            binds = _hand_binds(raw, psk) if entry and not prop else {}
            if entry:
                t0 = F._stance_moment(an) or 0.0

            def at(ms):
                local = {}
                held = _held_targets(planner, files, prop, k, ms) if prop else None
                if held:
                    firsts = {g[:-1] + "0": {} for g in held[2] if g[:-1] + "0" not in an["bones"]}
                    F.pose_skeleton(psk, dict(an, bones=dict(an["bones"], **firsts)), ms, None, local, attach=held[2])
                elif entry:
                    done = _bound_hands(psk, an, ms, local, binds)
                    _rest_hands(psk, an, ms, local, entry[4], done)
                else:
                    F.pose_skeleton(psk, an, ms, None, local)
                return local
            # where the still has the hips, less where the clip has them at that moment: the same move for every frame
            a, b = F._skeleton_world(sk, still)["pelvis"], F._skeleton_world(psk, at(t0))["pelvis"]
            turn = F._qmul(a[0], F._qconj(b[0]))
            shift = [x - y for x, y in zip(a[1], F._qrot(turn, b[1]))]
            tops = [n for n in psk if psk[n]["parent"] is None]

            def moved(ms):
                local = at(ms)
                for n in tops:
                    q, t = local[n]
                    local[n] = (F._qmul(turn, q), [x + y for x, y in zip(F._qrot(turn, t), shift)])
                return local
            if tick is not None:
                return {"studio": F.studio_json(sk, moved(max(0.0, min(float(an["ticks"]), tick))))}
            nums = sorted(b["bone"] for b in sk.values() if b["bone"] is not None)
            by = {b["bone"]: n for n, b in sk.items() if b["bone"] is not None}
            frames, loop, data = F.anim_frame_count(an["ticks"]), F.clip_loops(name), []
            for ms in F.frame_times(an["ticks"], frames, loop):
                W = F._skeleton_world(sk, moved(ms))
                for n in nums:
                    q, t = W[by[n]]
                    data += list(q) + list(t)
            return {"anim": {"fps": F.ANIM_FPS, "frames": frames, "bones": nums, "data": F._b64("f", data), "morph": F.morph_frames(an, frames, loop),
                             "parents": F.drawn_parents(sk, nums), "loop": bool(loop)}, "ticks": an["ticks"]}
        except (OSError, ValueError, KeyError, TypeError, IndexError, AttributeError, ZeroDivisionError, struct.error):
            continue
    return None


def uses_for(planner, age, sex):
    """[[key, label, use], ...] of USES the game has an animation for at this age and sex."""
    with _USE_LOCK:
        files = _use_files(planner)
    import face3d
    return [[k, lab, use] for k, lab, use, pats, _ in USES
            if any(n in files for n in face3d.anim_names(pats, age, sex)) and use_pose(planner, age, sex, k)]


