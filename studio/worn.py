"""(656) A photo Sim's glasses and jewellery in the game: the extra face pieces a saved Sim carries for them.

How the game keeps them (read from its own files, 25 Dec 2026): 45 of its premade Sims wear glasses or a beard with a
mesh, and each piece k (1, 2, ...) is six more records in the Sim's file beside the face's own:
- the piece's mesh (GMDC age<stage>_<k>_gmdc): the game's own, byte for byte, but for its name and its points, which
  are moved with the Sim's face (the normals aren't);
- its mesh node (GMND age<stage>_<k>_gmnd): the game's own, renamed and linked to that mesh (the
  original's name stays inside it);
- its shape (SHPE age<stage>_<k>0_shpe): that node, with the game's own material for each mesh group;
- its model (CRES age<stage>_<k>_cres): the same for everyone of one age, linked to that shape;
- a skin part (GZPS, instance k + 1), the face's own but for its outfit categories, which are the item's;
- that part's list (3IDR, instance k + 1), naming the model.
The Sim's description lists the parts beside the face (ls 2 or more under its key), and the item's family goes in the
face material's list, which is how the game knows to make the piece again at another age. Jewellery (outfit 32) is
listed under a key of its own too (K_JEWEL), as on the game's Sims who were given theirs in Create-a-Sim.

The points: photo_likeness.acc_bind, the game's rule. Against 14 Sims fitted by the current game it is exact (median
0.000 mm, each of glasses, earrings and nose pieces); the premades above were fitted by an older one, about 2 mm off it.

A necklace (P7, 30 Dec 2026) hangs from the neck and chest, not the face, so the Sim's file holds no piece of it: only its key, last in the
jewellery's own place, and its family in the face material's list, as the one premade Sim who wears one has it (EP6's V001_User00000).

A solid beard (P9, 30 Dec 2026) is a piece like a pair of glasses, its points in the photo's outline too (studio/beardshape.py).

Nothing here writes a file. check() is the strict half, for cc_check's saved Sims: every piece must be one of the
game's own items, as add_worn noted them from the game's files, with nothing changed but the above."""
import hashlib
import logging
import math
import re
import struct

import dbpf
import face3d

log = logging.getLogger("tracker")
T_AGED, T_IDR, T_GZPS, T_XMOL = 0xAC598EAC, 0xAC506764, 0xEBCF3E27, 0x0C1FE246
T_GMDC, T_GMND, T_CRES, T_SHPE, T_TXMT = 0xAC4F8687, 0x7BA3838C, 0xE519C933, 0xFC6EB1F7, 0x49596978
GROUP = 0xFFFFFFFF
K_JEWEL = 0x10020
JEWELLERY = 32                     # a jewellery record's outfit (glasses have none, 0, or this with subtype 5)
MAX_PIECES = 5                     # glasses, a pair of earrings, a nose piece and a solid beard
RECORDS = (T_CRES, T_SHPE, T_GMND, T_GMDC, T_GZPS, T_IDR)   # of one piece
NECKLACE = "necklace"              # the menu of the one kind with no piece of its own
BEARD = "beard"                    # a solid beard's (P9: photo_likeness.SOLID_MENU), a piece as glasses are
MAX_MOVE = 0.1                     # metres a point may be from where the game's own mesh has it (cc_check.MAX_FACE_OFFSET)
E_POS = face3d.E_POS
STAGE_AGES = {1: 2, 2: 4, 3: 8, 4: 16}
_FOUND = {}                        # {install: {"sig", "where": {(type, instance, instance2): (path, entry)}, "items": {name: ...}, "models": {stage: bytes}}}


class Cannot(ValueError):
    """Why a piece can't be made, as a plain phrase."""


def _name(d, marker=b"\x0bcSGResource"):
    """(start, end) of a scene-graph record's own name, its length byte left out."""
    k = d.find(marker)
    if k < 0:
        raise Cannot("one of the game's pieces isn't laid out as the tracker expects")
    o = k + len(marker) + 8
    if d[o] > 0x7F or o + 1 + d[o] > len(d):
        raise Cannot("one of the game's pieces isn't laid out as the tracker expects")
    return o + 1, o + 1 + d[o]


def renamed(d, span, name):
    a, b = span
    raw = name.encode("latin1")
    return d[:a - 1] + bytes([len(raw)]) + raw + d[b:]


def linked(d, key):
    """A record with its one link pointing to key (group, instance, instance2); the link's type stays."""
    if struct.unpack_from("<2I", d) != (0xFFFF0001, 1):
        raise Cannot("one of the game's pieces isn't laid out as the tracker expects")
    return d[:8] + struct.pack("<3I", *key) + d[20:]


def positions(d):
    """[(offset, corners)] of every set of points in a mesh (one a mesh group; none a blend shape)."""
    o = [0]

    def u32():
        v = struct.unpack_from("<I", d, o[0])[0]
        o[0] += 4
        return v

    def s7():
        n = d[o[0]]
        if n > 0x7F:
            raise Cannot("one of the game's pieces isn't laid out as the tracker expects")
        o[0] += 1 + n
    if u32() != 0xFFFF0001:
        raise Cannot("one of the game's pieces isn't laid out as the tracker expects")
    n = u32()
    o[0] += 16 * n
    n = u32()
    o[0] += 4 * n
    s7(); u32(); ver = u32(); s7(); u32(); u32(); s7()
    found = []
    for _ in range(u32()):
        u32(); ident = u32(); rep = u32(); u32(); u32(); size = u32()
        at = o[0]
        o[0] += size
        ic = u32()
        o[0] += ic * (2 if ver == 4 else 4)
        if ident == E_POS and size:
            if rep or ic or size % 12:
                raise Cannot("one of the game's pieces isn't laid out as the tracker expects")
            found.append((at, size // 12))
    if not found or o[0] > len(d):
        raise Cannot("one of the game's pieces isn't laid out as the tracker expects")
    return found


def points(d):
    return [struct.unpack_from("<3f", d, at + 12 * j) for at, n in positions(d) for j in range(n)]


def with_points(d, pts):
    out, k = bytearray(d), 0
    for at, n in positions(d):
        for j in range(n):
            struct.pack_into("<3f", out, at + 12 * j, *pts[k])
            k += 1
    if k != len(pts):
        raise Cannot("one of the game's pieces isn't laid out as the tracker expects")
    return bytes(out)


def shape_bytes(name, node, parts):
    """A piece's shape (cShape version 8), as every premade's: one mesh node, a material a mesh group."""
    from studio.cc_check import s7_bytes as s
    out = struct.pack("<4I", 0xFFFF0001, 0, 1, T_SHPE) + s("cShape") + struct.pack("<2I", T_SHPE, 8)
    out += s("cSGResource") + struct.pack("<2I", 0, 2) + s(name) + s("cReferentNode") + struct.pack("<2I", 0, 1)
    out += s("cObjectGraphNode") + struct.pack("<3I", 0, 4, 0) + s("") + struct.pack("<I", 0)
    out += struct.pack("<I", 1) + bytes([0, 0, 0, 0, 1]) + s(node) + struct.pack("<I", len(parts))
    return out + b"".join(s(g) + s(m) + bytes(9) for g, m in parts)


def _key(name, t):
    import ccscan
    return ccscan.name_key(name, t)[1:]


def piece_names(stage, k):
    """The names of piece k's four scene-graph records at a life stage, without their group."""
    at = "age%d_%d" % (stage, k)
    return {T_CRES: at + "_cres", T_SHPE: at + "0_shpe", T_GMND: at + "_gmnd", T_GMDC: at + "_gmdc"}


# ---------------------------------------------------------------- the game's own
def _files(install):
    from studio import makeup
    return makeup.skins_files(install), makeup.sims3d_files(install)


def _game(install):
    """What's read of an install, kept until its packages change: where its scene-graph records are, its mesh overlays
    by name and the models its own Sims' pieces have."""
    import os

    from studio import savedsim
    skins, scene = _files(install)
    bins = savedsim.bins_files(install)
    sig = []
    for p in skins + scene + bins:
        try:
            st = os.stat(p)
            sig.append((p, st.st_size, st.st_mtime_ns))
        except OSError:
            continue
    got = _FOUND.get(install)
    if got and got["sig"] == sig:
        return got
    where, items, models = {}, {}, {}
    for p in scene:
        try:
            for e in face3d._package_index(p):
                if e[0] in (T_SHPE, T_GMND, T_GMDC, T_TXMT):
                    where[(e[0], e[2], e[3])] = (p,) + tuple(e[4:7])
        except (OSError, ValueError):
            continue
    for p in skins:
        try:
            pk = dbpf.Package(p)
        except (OSError, ValueError):
            continue
        lists = {tuple(e[1:4]): e for e in pk.entries if e[0] == T_IDR}
        for e in pk.entries:
            if e[0] != T_XMOL or tuple(e[1:4]) not in lists:
                continue
            try:
                q = savedsim.props(pk.data(e))
                if q.get("species", 1) == 1 and q.get("type") == "meshoverlay":
                    items.setdefault(str(q["name"]).lower(), []).append((tuple(e[:4]), q, savedsim.read_parts(pk.data(lists[tuple(e[1:4])]))[1]))
            except (savedsim.Cannot, struct.error, ValueError, KeyError, IndexError, UnicodeError):
                continue
    for p in bins:   # (the last pack's: those are the ones the game writes today; the first ones differ in the last digits)
        try:
            pk = dbpf.Package(p)
        except (OSError, ValueError):
            continue
        for stage in STAGE_AGES:
            want = _key("age%d_1_cres" % stage, T_CRES)
            for e in pk.entries:
                if e[0] == T_CRES and tuple(e[2:4]) == want:
                    d = pk.data(e)
                    if d[:8] == struct.pack("<2I", 0xFFFF0001, 1):
                        models[stage] = d
    got = _FOUND[install] = {"sig": sig, "where": where, "items": items, "models": models}
    return got


def model_for(install, stage):
    d = _game(install)["models"].get(stage)
    if d is None:
        raise Cannot("the game's own Sims of that age wear none to go by")
    return d


def _read(found, t, key):
    loc = found["where"].get((t,) + tuple(key))
    if not loc:
        raise Cannot("one of its pieces isn't in the game")
    return face3d.read_res(*loc)


def item(install, name, stage, s01, found=None, made=None):
    """One of the game's items (accessories.json's name) for a life stage and sex: {"key", "family", "category",
    "jewellery", "node", "mesh" (bytes), "parts": [(mesh group, material)]}. Cannot if the game has none for them.
    found: _game()'s, where several are asked for (finding the game's packages again takes a quarter of a second). made (P3, 30 Dec 2026): the same
    in a colour made in Make for the game ({"family", "items": [names it's for], "mats": {mesh group: material}}), worn by its own materials and family."""
    from studio import cc_check
    found = found or _game(install)
    fits = [x for x in found["items"].get(name.lower(), []) if (x[1].get("age") or 0) & STAGE_AGES[stage] and (x[1].get("gender") or 0) & (1 if s01 else 2)]
    if not fits:
        raise Cannot("the game hasn't got it for their age")
    key, q, refs = fits[-1]
    try:
        shape = cc_check.read_rcol(_read(found, T_SHPE, refs[q["shapekeyidx"]][2:4]), T_SHPE)["block"]
        node = _read(found, T_GMND, _key(shape["items"][0], T_GMND))
        link = struct.unpack_from("<4I", node, 8)
        if struct.unpack_from("<2I", node) != (0xFFFF0001, 1) or link[3] != T_GMDC:
            raise Cannot("its mesh isn't laid out as the tracker expects")
        mesh = _read(found, T_GMDC, link[1:3])
        own = dict(shape["parts"])
        over = {}
        for n in range(q.get("numoverrides", 0)):
            t, g, i, i2 = refs[q["override%dresourcekeyidx" % n]]
            m = cc_check.read_rcol(_read(found, T_TXMT, (i, i2)), T_TXMT)["name"]
            m = m[:-5] if m.lower().endswith("_txmt") else m
            if t != T_TXMT or _key(m, T_TXMT) != (i, i2):
                raise Cannot("its material isn't laid out as the tracker expects")
            over[q["override%dsubset" % n].lower()] = m
    except (cc_check.Bad, struct.error, IndexError, KeyError, ValueError) as e:
        raise e if isinstance(e, Cannot) else Cannot("its records aren't laid out as the tracker expects") from None
    made = made if made and name.lower() in made["items"] else None
    parts = [(g, (made or {"mats": {}})["mats"].get(g.lower()) or over.get(g.lower(), m)) for g, m in own.items()]
    return {"key": key, "family": made["family"] if made else str(q["family"]).lower(), "made": sorted(set(made["mats"].values()) & {m for _, m in parts}) if made else [], "category": q["category"], "jewellery": q.get("outfit") == JEWELLERY,
            "node": node, "mesh": mesh, "parts": parts}


# ---------------------------------------------------------------- the records
def make_piece(got, model, skin, stage, k, moved):
    """The six records of piece k: [(type, GROUP, instance, instance2, bytes)]. got: item()'s; model: a premade's
    first piece's model for the stage; skin: the Sim's own skin part's bytes; moved: the mesh's points on their face."""
    from studio import savedsim
    names = piece_names(stage, k)
    at = {t: (GROUP,) + tuple(_key(n, t)) for t, n in names.items()}
    full = {t: "#0xffffffff!" + n for t, n in names.items()}
    mesh = renamed(got["mesh"], _name(got["mesh"]), full[T_GMDC])
    out = {T_GMDC: with_points(mesh, moved),
           T_GMND: linked(renamed(got["node"], _name(got["node"]), full[T_GMND]), at[T_GMDC]),
           T_SHPE: shape_bytes(full[T_SHPE], full[T_GMND], got["parts"]),
           T_CRES: linked(renamed(model, _name(model), full[T_CRES]), at[T_SHPE])}
    res = [(t,) + at[t] + (d,) for t, d in out.items()]
    res.append((T_GZPS, GROUP, k + 1, 0, savedsim.with_values(skin, {"category": (savedsim.U32, got["category"])})))
    res.append((T_IDR, GROUP, k + 1, 0, savedsim.part_list([(T_CRES,) + at[T_CRES], (0, 0, 0, 0)])))
    return res


def chosen(acc, table, stage, s01, menus):
    """[(menu, [item names])] of a photo Sim's glasses and jewellery for a life stage, and the menus left out: not in
    `menus` (those let into the game), or a look the game hasn't got at that age."""
    at, out, left = "%d%s" % (stage, "f" if s01 else "m"), [], []
    for menu, look in sorted((acc or {}).items(), key=lambda kv: ("glasses", "earrings", "nose", BEARD, NECKLACE).index(kv[0])):
        names = (table["looks"][menu].get(look) or {}).get("at", {}).get(at)
        if menu in menus and names:
            out.append((menu, names))
        else:
            left.append(menu)
    return out, left


def necklaces(install, wanted, stage, s01):
    """([item()] of the necklaces in chosen()'s list, at most one, [the menu if the game's own can't be read])."""
    out = []
    for name in [n for menu, names in wanted if menu == NECKLACE for n in names][:1]:
        try:
            out.append(necklace(install, name, stage, s01))
        except Cannot as e:
            log.info("Studio: a photo Sim's necklace left off: %s", e)
            return [], [NECKLACE]
    return out, []


def necklace(install, name, stage, s01, found=None):
    """item() for a necklace. Cannot for anything that isn't jewellery every body bone may move."""
    got = item(install, name, stage, s01, found)
    if not got["jewellery"]:
        raise Cannot("it isn't jewellery")
    return {**got, "necklace": True, "fits": (STAGE_AGES[stage], 1 if s01 else 2)}


def pieces(planner, install, wanted, stage, s01, offsets, fit, made=None):
    """([(item(), its points on the Sim's face)], [the menus that couldn't be fitted]) for savedsim.make. wanted: chosen()'s; offsets: {texture place: offset}
    of the Sim's near face from the plain head (savedsim.face_shapes); fit(name, points, rest, now): the points moved
    (photo_likeness.acc_on_face); made: {menu: item()'s made}."""
    from studio import savedsim
    head = planner.model.mesh(savedsim._head_name(stage, s01))
    if not head:
        raise Cannot("the game's head for their age isn't read")
    rest = [list(v) for v in head.v]
    now = [[a + b for a, b in zip(v, offsets.get(face3d._key(uv[0], uv[1]), (0.0, 0.0, 0.0)))] for v, uv in zip(head.v, head.uv)]
    model_for(install, stage)   # (Cannot now, not after the rest is made)
    out, left, found = [], [], _game(install)
    for menu, names in wanted:   # (1004: one that can't be fitted is left off by itself, both of a pair of earrings together)
        try:
            these = []
            for name in names:
                got = item(install, name, stage, s01, found, (made or {}).get(menu))
                was = points(got["mesh"])
                put = fit(name, was, rest, now)
                if any(math.dist(a, b) > MAX_MOVE for a, b in zip(put, was)):
                    raise Cannot("their face is too far from the plain one for it")   # (check() would refuse the whole Sim)
                these.append((got, put))
            out += these
        except Cannot as e:
            log.info("Studio: a photo Sim's %s left off: %s", menu, e)
            left.append(menu)
    if len(out) > MAX_PIECES:
        raise Cannot("that's more than a Sim in the game can wear")
    return out, left


# ---------------------------------------------------------------- the check
def _bare_mesh(d):
    """A mesh's digest with its name and its points taken out."""
    a, b = _name(d)
    out = bytearray(d)
    for at, n in positions(d):
        out[at:at + 12 * n] = bytes(12 * n)
    return hashlib.sha256(bytes(out[:a - 1] + out[b:])).hexdigest()


def bare_model(d):
    """A model's, or a mesh node's, digest with its name and its link's address taken out."""
    a, b = _name(d)
    return hashlib.sha256(d[:8] + bytes(12) + d[20:a - 1] + d[b:]).hexdigest()


def note(got):
    """What check() needs of one of the game's items (item()'s answer, read from the game's files)."""
    return {"key": tuple(got["key"]), "family": got["family"], "category": got["category"], "jewellery": bool(got["jewellery"]),
            "made": [m.lower() for m in got.get("made") or ()], "node": bare_model(got["node"]), "mesh": _bare_mesh(got["mesh"]), "points": points(got["mesh"]), **({"necklace": True, "fits": got["fits"]} if got.get("necklace") else {}),
            "parts": [(g, m.lower()) for g, m in got["parts"]]}


def notes_for(install, table, raw, made=()):
    """(1001) note()s of the game's items a saved Sim's file may be wearing, read again from the game's files: every look in the
    photo window's table at the life stages the file has pieces for. [] for a Sim who wears none. What the Sim's own list of parts names
    comes first: a girl's earrings are a boy's too, point for point, and check() takes the first that's the same. made: the made ones they may be in."""
    from studio import savedsim
    pkg = dbpf.Package("saved Sim", raw)
    has, out, seen, found = {(e[0], e[2], e[3]) for e in pkg.entries}, [], set(), None
    named = [tuple(r) for e in pkg.entries if e[0] == T_IDR for r in savedsim.read_parts(pkg.data(e))[1]]
    for stage in STAGE_AGES:
        if (T_CRES,) + tuple(_key(piece_names(stage, 1)[T_CRES], T_CRES)) not in has:
            continue
        found = found or _game(install)
        for at in ("%dm" % stage, "%df" % stage):
            for name in [n for kind, menu in table["looks"].items() if kind != NECKLACE for look in menu.values() for n in look["at"].get(at, ())]:
                if (name, at) in seen:
                    continue
                seen.add((name, at))
                try:
                    for own in [None] + [m for m in made if name.lower() in m["items"]]:
                        out.append(note(item(install, name, stage, 1 if at[1] == "f" else 0, found, own)))
                except Cannot:
                    continue   # (gone from the game: a Sim wearing it is refused, as they should be)
    if any(r[0] == T_XMOL for r in named):   # (P7: a necklace's key is all there is of it; earrings name theirs too)
        found = found or _game(install)
        for at, name in dict.fromkeys((at, n) for look in table["looks"].get(NECKLACE, {}).values() for at, names in look["at"].items() for n in names):
            if any(x[0] in named for x in found["items"].get(name.lower(), [])):
                try:
                    out.append(note(necklace(install, name, int(at[0]), 1 if at[1] == "f" else 0, found)))
                except Cannot:
                    continue
    return sorted(out, key=lambda n: named.index(n["key"]) if n["key"] in named else len(named))


def check(data, k, stage, world, skin):
    """Piece k of a saved Sim against the game's own items the world knows (World.add_worn) and its premades' models.
    data: {(type, instance, instance2): bytes}; skin: the props of the Sim's own skin part. Returns the item it is (note());
    raises cc_check.Bad for anything else."""
    from studio import cc_check, savedsim
    names = piece_names(stage, k)
    at = {t: tuple(_key(n, t)) for t, n in names.items()}
    full = {t: "#0xffffffff!" + n for t, n in names.items()}
    got = {t: data.get((t,) + at[t]) for t in names}
    if any(d is None for d in got.values()):
        raise cc_check.Bad("The Sim's glasses or jewellery don't have the pieces the game's own have.")
    try:
        cres, node, mesh = got[T_CRES], got[T_GMND], got[T_GMDC]
        if cres[slice(*_name(cres))] != full[T_CRES].encode() or bare_model(cres) not in world.worn_models \
                or struct.unpack_from("<2I", cres) != (0xFFFF0001, 1) or struct.unpack_from("<4I", cres, 8) != (GROUP,) + at[T_SHPE] + (T_SHPE,):
            raise cc_check.Bad("The model of the Sim's glasses or jewellery isn't one of the game's own Sims'.")
        if node[slice(*_name(node))] != full[T_GMND].encode() or struct.unpack_from("<2I", node) != (0xFFFF0001, 1) \
                or struct.unpack_from("<4I", node, 8) != (GROUP,) + at[T_GMDC] + (T_GMDC,):
            raise cc_check.Bad("The Sim's glasses or jewellery link to something outside the file.")
        if mesh[slice(*_name(mesh))] != full[T_GMDC].encode():
            raise cc_check.Bad("The mesh of the Sim's glasses or jewellery isn't named the way the game's own are.")
        part = data.get((T_GZPS, k + 1, 0))
        q = cc_check._binary_props(part or b"", "part for their glasses or jewellery", cc_check.SKIN_FIELDS)
        if any(q[x] != v or type(q[x]) is not type(v) for x, v in skin.items() if x != "category") or type(q["category"]) is not int:
            raise cc_check.Bad("The part for the Sim's glasses or jewellery has settings the game's own don't.")
        if data.get((T_IDR, k + 1, 0)) != savedsim.part_list([(T_CRES, GROUP) + at[T_CRES], (0, 0, 0, 0)]):
            raise cc_check.Bad("The part for the Sim's glasses or jewellery doesn't name its own model.")
        bn, bm, pts = bare_model(node), _bare_mesh(mesh), points(mesh)
    except (Cannot, struct.error, IndexError):
        raise cc_check.Bad("The Sim's glasses or jewellery aren't laid out as the game's own are.") from None
    if not all(math.isfinite(x) for p in pts for x in p):
        raise cc_check.Bad("The Sim's glasses or jewellery have a point that isn't a number.")
    for it in world.worn:
        if not it.get("necklace") and (it["node"], it["mesh"], it["category"], len(it["points"])) == (bn, bm, q["category"], len(pts)) \
                and got[T_SHPE].lower() == shape_bytes(full[T_SHPE], full[T_GMND], it["parts"]).lower() and world.has(*it["key"]) == "game":
            if any(math.dist(a, b) > MAX_MOVE for a, b in zip(pts, it["points"])):
                raise cc_check.Bad("The Sim's glasses or jewellery have a point far from where the game's own is.")
            return it
    raise cc_check.Bad("The Sim's glasses or jewellery aren't one of the game's own, unchanged.")


def necklace_worn(rest, aged, world):
    """The necklace a saved Sim's list of parts names (rest: what's left of the jewellery's own place once the pieces' own are taken off), or
    None. aged: the props of the Sim's description. Raises cc_check.Bad for anything but one of the game's, as noted, for their age and sex."""
    from studio import cc_check
    if not rest:
        return None
    for it in world.worn:
        if len(rest) == 1 and it.get("necklace") and it["key"] == tuple(rest[0]) and it["fits"] == (aged["age"], aged["gender"]) and it["jewellery"] \
                and world.has(*it["key"]) == "game":
            return it
    raise cc_check.Bad("The Sim's description doesn't list the jewellery they wear.")
