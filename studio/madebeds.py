"""(29 Dec 2026) Beds from their sizes, beside madeshapes.py's furniture: a single and a double, each a copy of one of the game's own.

A bed's bedding moves as a Sim gets in, turns over and gets out, by bones and blend shapes the game's animations know, and it's the same mesh on
all four of the base game's single beds and on six of its seven doubles. Only one still group, "frame", differs from bed to bed. So a made bed's
mesh is the game's own, byte for byte, with that one group taken out and two of the tracker's put in its place: the boards (head and foot) and the
base with its legs. The mattress, pillows, slots, routes and movement stay the game's, and so does the mattress's size.

The game's wall and floor shadows are a mesh of their own, copied with their heights stretched to the new headboard.

measured.make() and measured.check() call make() and check() here for a kind of the "bed" family; everything else about a bed (its object files,
names, GUIDs, materials, record and Undo) is as for any made piece."""
import re
import struct

import ccscan
from studio import cc_check
from studio import dbpf_write as w

T = cc_check.T
TOP, FRAME = "top", "frame"
UNDER, DECK = 0.2, 0.395        # (the bottom and top of the base the mattress lies on; the mattress starts at 0.4)
RAIL = 0.5                      # (its sides stand higher, inside the covers, as the game's do: the mattress is off the base under the pillows)
HEAD, FOOT = -0.275, 2.01       # (where the boards' inner faces are, clear of the pillows and the bedding, as on the game's beds)
NO_FOOT = 0.4                   # (a footboard no higher than the base is none)
POS, NORM, UV = 0x5B830781, 0x3B83078B, 0xBB8307AB
BLENDS = 0x5CF2CFE1              # (how far a blend shape moves each point)
SIZES = {"width": ("Headboard height", 60, 180, 110), "depth": ("Footboard height", 40, 110, 65), "top": ("Board thickness", 3, 9, 5), "leg": ("Leg and post width", 4, 10, 7)}
_BED = {"family": "bed", "shape": "bed", "sizes": SIZES, "finishes": ("Boards", "Base and legs"), "deep": 3,
        "bases": {"plain": "Plain boards", "posts": "Corner posts", "slats": "Slatted boards", "padded": "Padded headboard"}}
# middle, half: the middle and half width of its boards along x; base: half the width of its base; rail: how far from
# the middle its base's raised sides start and stop; high: the game's own headboard, which its shadows are made for
KINDS = {
    "singlebed": dict(_BED, label="Single bed", source="Bed - Single - Cheap", model="bedsinglecheap", objds=4, tiles=1, middle=0.0, half=0.455, base=0.44, rail=(0.416, 0.434), high=0.927, sides=1),
    "doublebed": dict(_BED, label="Double bed", source="Bed - Double - Moderate", model="beddoublebasic", objds=7, tiles=2, middle=0.5, half=0.855, base=0.83, rail=(0.803, 0.826), high=1.173, sides=2),
}
LEGS = {"four": "Four legs", "solid": "Solid base"}
# the base game's bedding, by its material (the same for a single and a double), and what the page calls each; not its "stripes" and "template"
# (2299), which are its makers' own layout pictures: slanting lines over the parts of the sheet. Its "squares" are only on the pillowcases (2313)
BEDDING = {"blue": "Blue", "gray": "Grey", "offwhite": "Off-white", "yellow": "Yellow", "pink": "Pink", "pinkflowers": "Pink flowers", "bstripes": "Blue stripes",
           "squares": "Dark brown", "bsquares": "Blue squares", "circles": "Circles", "circlesred": "Red circles", "circlespurple": "Purple circles", "asianblue": "Blue pattern",
           "asianred": "Red pattern", "boys": "Children's", "leopard": "Leopard print"}
BEDDING_NAME = "beddoublecolonial_bedding_%s"


def _error(text):
    from studio.measured import MeasuredError
    return MeasuredError(text)


# ---------------------------------------------------------------- the shape
def _board(x0, x1, y0, y1, high, post, style, padded):
    """One board's boxes from the base's bottom up, its padding on the inner side (padded: +1 or -1 along y, 0 for none)."""
    if style == "slats":
        out = [(x0, y0, UNDER, x0 + post, y1, high), (x1 - post, y0, UNDER, x1, y1, high), (x0 + post, y0, UNDER, x1 - post, y1, 0.3), (x0 + post, y0, high - 0.06, x1 - post, y1, high)]
        room = x1 - x0 - 2 * post
        n, inset = max(2, round(room / 0.11)), (y1 - y0) * 0.25
        step = room / n
        if high - 0.06 > 0.32:
            out += [(x0 + post + step * (k + 0.5) - 0.015, y0 + inset, 0.3, x0 + post + step * (k + 0.5) + 0.015, y1 - inset, high - 0.06) for k in range(n)]
        return out
    if style == "posts":
        inset = (y1 - y0) * 0.2
        return [(x0, y0, UNDER, x0 + post, y1, high), (x1 - post, y0, UNDER, x1, y1, high), (x0 + post, y0 + inset, UNDER, x1 - post, y1 - inset, high - 0.07)]
    if style == "padded" and padded and high - 0.05 > 0.5:
        deep, n = 0.02, max(2, round((x1 - x0) / 0.45))
        back = (x0, y0, UNDER, x1, y1 - deep, high) if padded > 0 else (x0, y0 + deep, UNDER, x1, y1, high)
        a, b = (y1 - deep, y1) if padded > 0 else (y0, y0 + deep)
        step = (x1 - x0 - 0.04) / n
        return [back] + [(x0 + 0.02 + step * k + 0.004, a, 0.42, x0 + 0.02 + step * (k + 1) - 0.004, b, high - 0.03) for k in range(n)]
    return [(x0, y0, UNDER, x1, y1, high)]


def boxes(k, sizes, base, legs):
    """([the boards' boxes], [the base's and legs']) of a bed, each (x0, y0, z0, x1, y1, z1) in metres. sizes: the headboard's height, the
    footboard's, the boards' thickness and the legs' width."""
    head, foot, thick, leg = sizes
    x0, x1, b0, b1 = k["middle"] - k["half"], k["middle"] + k["half"], k["middle"] - k["base"], k["middle"] + k["base"]
    post = leg
    tops = _board(x0, x1, HEAD - thick, HEAD, head, post, base, 1)
    end = FOOT
    if foot > NO_FOOT + 1e-9:
        tops += _board(x0, x1, FOOT, FOOT + thick, foot, post, "plain" if base == "padded" else base, 0)
        end = FOOT + thick
    m, (r0, r1) = k["middle"], k["rail"]
    frame = [(b0, HEAD, UNDER, b1, FOOT, DECK), (m - r1, HEAD, DECK, m - r0, 1.9, RAIL), (m + r0, HEAD, DECK, m + r1, 1.9, RAIL)]
    y0, y1 = HEAD - thick, end
    if legs == "four":
        frame += [(x, y, 0, x + leg, y + leg, UNDER) for x in (b0, b1 - leg) for y in (y0, y1 - leg)]
    else:
        frame.append((b0 + 0.03, y0 + 0.02, 0, b1 - 0.03, y1 - 0.03, UNDER))
    return tops, frame


def bedding(k):
    """Boxes for the page's drawing of what the game's own bedding takes up: the mattress and its covers, and a pillow for each Sim."""
    m, half = k["middle"], k["base"] + 0.005
    pillows = [m] if k["sides"] == 1 else [0.1, 0.9]
    return [(m - half, -0.27, 0.4, m + half, 2.0, 0.7)] + [(x - 0.28, -0.24, 0.7, x + 0.28, 0.11, 0.82) for x in pillows]


# ---------------------------------------------------------------- the game's mesh with its frame changed
def _spans(d):
    """A game mesh (GMDC version 4) taken apart: {"head", "els": [(ident, header, data, rest)], "links": [([elements], verts, rest)],
    "groups": [(primitive, link, name, [corners], opacity, [bones])], "joints", "middle" (bones and blend shapes as they are),
    "shapes": [each bone's], "end"}. put_together() gives the same bytes back."""
    r = cc_check.R(d, "mesh")
    r.expect(r.u32(), 0xFFFF0001)
    r.raw(16 * r.u32())
    r.expect(r.u32(), 1)
    r.expect(r.u32(), T["GMDC"])
    r.s7(64)
    r.u32()
    if r.u32() != 4:
        raise _error("the game bed's mesh is a version the tracker doesn't copy")
    cc_check.sg_resource(r)
    out = {"head": d[:r.o], "els": [], "links": [], "groups": [], "joints": [], "shapes": []}
    for _ in range(r.count(128, "vertex elements")):
        header = r.raw(20)
        data = r.raw(r.u32())
        at = r.o
        r.raw(2 * r.u32())
        out["els"].append((struct.unpack_from("<I", header, 4)[0], header, data, d[at:r.o]))
    for _ in range(r.count(64, "linkages")):
        idx = [r.u16() for _ in range(r.count(64, "linkage elements"))]
        verts, at = r.u32(), r.o
        r.u32()
        for _ in range(3):
            r.raw(2 * r.u32())
        out["links"].append((idx, verts, d[at:r.o]))
    for _ in range(r.count(64, "groups")):
        prim, li = r.take("2I")
        name = r.s7()
        faces = [r.u16() for _ in range(r.count(cc_check.MAX_VERTICES, "corners"))]
        opacity = r.u32()
        out["groups"].append((prim, li, name, faces, opacity, [r.u16() for _ in range(r.count(512, "bones"))]))
    at = r.o
    out["joints"] = [r.floats(7) for _ in range(r.count(512, "bones"))]
    for _ in range(r.count(64, "blend shapes")):
        r.s7()
        r.s7()
    whole = r.o
    cc_check.hull(r, "The game bed's shape")
    r.u32()
    out["middle"], out["whole"] = d[at:whole], d[whole:r.o - 4]
    for _ in out["joints"]:
        at = r.o
        cc_check.hull(r, "The game bed's shape")
        out["shapes"].append(d[at:r.o])
    out["end"] = d[r.o:]
    return out


def put_together(m):
    b = [m["head"], struct.pack("<I", len(m["els"]))]
    for _, header, data, rest in m["els"]:
        b += [header, struct.pack("<I", len(data)), data, rest]
    b.append(struct.pack("<I", len(m["links"])))
    for idx, verts, rest in m["links"]:
        b += [struct.pack("<I%dHI" % len(idx), len(idx), *idx, verts), rest]
    b.append(struct.pack("<I", len(m["groups"])))
    for prim, li, name, faces, opacity, bones in m["groups"]:
        b += [struct.pack("<2I", prim, li), w.s7(name), struct.pack("<I%dH" % len(faces), len(faces), *faces), struct.pack("<2I%dH" % len(bones), opacity, len(bones), *bones)]
    b += [m["middle"], m["whole"], struct.pack("<I", len(m["shapes"])), *m["shapes"], m["end"]]
    return b"".join(b)


def _frame_of(m):
    """(the frame group's place, its link, the one bone of its list it moves with, that bone's own number) of the game's mesh."""
    at = [n for n, g in enumerate(m["groups"]) if g[2].lower() == FRAME]
    if len(at) != 1:
        raise _error("the game bed's mesh isn't laid out as the tracker reads it")
    _, li, _, _, _, bones = m["groups"][at[0]]
    idents = [m["els"][e][0] for e in m["links"][li][0]]
    if idents != [POS, NORM, UV, cc_check.E_BONES, cc_check.E_WEIGHTS] or sum(li == g[1] for g in m["groups"]) != 1:
        raise _error("the game bed's frame isn't laid out as the tracker reads it")
    if any(set(m["links"][li][0]) & set(idx) for n, (idx, _, _) in enumerate(m["links"]) if n != li):
        raise _error("the game bed's frame shares its points with its bedding")
    q = m["joints"][bones[0]] if bones else (1,) * 7
    if tuple(q[:4]) != (0.0, 0.0, 0.0, 1.0):
        raise _error("the game bed's frame isn't laid out as the tracker reads it")
    data = m["els"][m["links"][li][0][3]][2]
    if set(data[k:k + 4] for k in range(0, len(data), 4)) != {bytes((0, 0xFF, 0xFF, 0xFF))}:   # (the still bone alone: the game's own frames never move)
        raise _error("the game bed's frame isn't laid out as the tracker reads it")
    return at[0], li, bones


def reframed(d, solids):
    """The game bed's mesh `d` with its frame group taken out and `solids` [(group name, {"pos", "norm", "uv", "faces"})] in its place, on the
    frame's own still bone, whose clickable shape is made of them too. Everything else stays byte for byte.
    Each goes in where the frame was, elements, link and group alike: the game's beds all keep the pillows' link, with its blend shapes, last, and a
    link after it is drawn from the wrong memory once a Sim gets in (Legacy sitting, 29 Dec 2026: the base flew across the lot)."""
    m = _spans(d)
    at, li, bones = _frame_of(m)
    idx, _, rest = m["links"][li]
    still, more, first = bones[0], len(solids) - 1, max(idx) + 1
    if idx != list(range(idx[0], first)):
        raise _error("the game bed's frame isn't laid out as the tracker reads it")
    m["els"][first:first] = [None] * (more * len(idx))
    m["links"] = [([e + more * len(idx) * (e >= first) for e in i], v, r) for i, v, r in m["links"]]
    m["links"][li + 1:li + 1] = [None] * more
    m["groups"] = [(g[0], g[1] + more * (g[1] > li), *g[2:]) for g in m["groups"]]
    corners, news, heads = [], [], [m["els"][e] for e in idx]
    for n, (name, g) in enumerate(solids):
        count = len(g["pos"])
        datas = [struct.pack("<%df" % (3 * count), *[c for p in g["pos"] for c in p]), struct.pack("<%df" % (3 * count), *[c for p in g["norm"] for c in p]),
                 struct.pack("<%df" % (2 * count), *[c for p in g["uv"] for c in p]), bytes((0, 0xFF, 0xFF, 0xFF)) * count, struct.pack("<3f", 1.0, 0.0, 0.0) * count]
        mine, link = [e + n * len(idx) for e in idx], li + n
        for e, (ident, header, _, tail), data in zip(mine, heads, datas):
            m["els"][e] = (ident, struct.pack("<I", count) + header[4:], data, tail)
        m["links"][link] = (mine, count, rest)
        prim, _, _, _, opacity, _ = m["groups"][at]
        news.append((prim, link, name, list(g["faces"]), opacity, [still]))
        t = m["joints"][still][4:]
        flat = struct.unpack("<%df" % (3 * count), datas[0])   # (as the file keeps them, so the checker works out the same shape from what it reads back)
        corners += [tuple(a + b for a, b in zip(flat[3 * f:3 * f + 3], t)) for f in g["faces"]]
    m["groups"][at:at + 1] = news
    m["shapes"][still] = w.click_shape([{"pos": corners, "faces": list(range(len(corners)))}])
    return put_together(m)


def shadows(d, high, was):
    """The game bed's shadow mesh with everything above the floor's own shadow stretched from a headboard `was` high to one `high`."""
    m = _spans(d)
    for n, (ident, header, data, rest) in enumerate(m["els"]):
        if ident == POS and data:
            v = list(struct.unpack("<%df" % (len(data) // 4), data))
            v[2::3] = [z * high / was if z > 0.05 else z for z in v[2::3]]
            m["els"][n] = (ident, header, struct.pack("<%df" % len(v), *v), rest)
    return put_together(m)


# ---------------------------------------------------------------- the game's model
def game_model(scene, model):
    """The game bed's files: its scene graph, and for its body and its shadows (shape's name, shape, mesh node's name, mesh node, mesh's name, mesh)."""
    from studio import measured
    cres = scene("cres", model + "_cres")
    out = {"cres": cres}
    for part, end in (("body", "_untagged0"), ("shadow", "_root_rot")):
        shape = scene("shpe", model + end + "_shpe")
        gm = next((t for _s, _e, t in measured.object_names(shape or b"", model) if t.lower().endswith("_gmnd")), None)
        node = gm.split("!")[-1].lower() if gm else None
        mesh = node[:-5] + "_gmdc" if node else None
        got = (model + end + "_shpe", shape, node, scene("gmnd", node) if node else None, mesh, scene("gmdc", mesh) if mesh else None)
        if cres is None or None in got:
            raise _error("the game bed's model isn't in the game's 3D files")
        out[part] = got
    return out


def _keys(model, chain, stem):
    """{the game's key: the made bed's} for its own model files, and {the game's name: the made one}."""
    keys, names = {}, {}
    for t, nm in [(T["CRES"], model + "_cres")] + [(t, chain[part][n]) for part in ("body", "shadow") for t, n in ((T["SHPE"], 0), (T["GMND"], 2), (T["GMDC"], 4))]:
        g0, i0, i20 = ccscan.name_key(nm, t)
        names[nm] = w.PREFIX + stem + nm[len(model):]
        g1, i1, i21 = ccscan.name_key(names[nm], t)
        for gg in {0x1C0532FA, g0 if g0 is not None else 0x1C0532FA}:
            keys[(t, gg, i0, i20)] = (t, g1, i1, i21)
    return keys, names


def _named(d, old, new):
    """A mesh with its own name changed (a mesh names nothing else, so renamed() would look through its numbers for nothing)."""
    raw = old.lower().encode("latin1")
    k = d.lower().find(bytes([len(raw)]) + raw, 0, 200)
    if k < 0:
        raise _error("the game bed's mesh isn't named as its node says")
    return d[:k] + w.s7(new) + d[k + 1 + len(raw):]


def parts_of(k, chain, stem, cover):
    """The body shape's [(group, material)] in the game's order: its bedding wearing `cover`, and the made boards and base for its frame."""
    from studio import measured
    out = []
    for g, mat in measured.shape_parts(chain["body"][1]):
        if g.lower() == FRAME:
            out += [(TOP, w.PREFIX + stem + "_" + TOP), (FRAME, w.PREFIX + stem + "_" + FRAME)]
        else:
            out.append((g, BEDDING_NAME % cover if g.lower() == "bedding" else mat))
    if len(out) != 4:
        raise _error("the game bed's model isn't one the tracker copies")
    return out


def model_files(k, chain, stem, cover, solids, high):
    """[(type, group, instance, i2, bytes)] of a made bed's scene graph, two shapes, two mesh nodes and two meshes. cover: BEDDING's key;
    solids: reframed()'s; high: its headboard's height."""
    from studio import measured
    model = k["model"]
    keys, names = _keys(model, chain, stem)
    name = lambda d: measured.renamed(d, model, stem, keys)
    out = [measured._keyed(T["CRES"], name(chain["cres"]))]
    for part in ("body", "shadow"):
        sname, shape, _, node, mname, mesh = chain[part]
        sd = name(shape)
        if part == "body":
            sd = measured.shape_with_parts(sd, parts_of(k, chain, stem, cover))
        else:   # (its shadows keep the game's own materials, whose names start as the bed's do)
            sd = measured.shape_with_parts(sd, measured.shape_parts(shape))
        md = reframed(mesh, solids) if part == "body" else shadows(mesh, high, k["high"])
        out += [measured._keyed(T["SHPE"], sd), measured._keyed(T["GMND"], name(node)), measured._keyed(T["GMDC"], _named(md, mname, names[mname]))]
    return out


def frame_material(chain):
    """The name of the material the game bed's frame wears, which both of a made one's are copies of."""
    from studio import measured
    return next(m for g, m in measured.shape_parts(chain["body"][1]) if g.lower() == FRAME)


def solid_groups(k, sizes, base, legs):
    from studio import madeshapes
    return [(name, madeshapes._boxes(b)) for name, b in zip((TOP, FRAME), boxes(k, sizes, base, legs))]


# ---------------------------------------------------------------- the checker's side
# (read by these numbers, not by boxes(): where the bedding, its Sims and the ways round it are, on the game's own beds)
ROOM = {"singlebed": (-0.47, 0.47), "doublebed": (-0.39, 1.39)}     # (along x: as wide as the game's own frames)
BED = {"singlebed": (-0.442, 0.442), "doublebed": (-0.332, 1.332)}  # (the bedding's sides: nothing beside it above its deck, where Sims get in)
MATTRESS = {"singlebed": (-0.415, 0.415), "doublebed": (-0.302, 1.302)}   # (and the mattress's, inside which the base stays below it)
LOW, HIGH = -0.45, 2.16                                             # (along y)


def check_shape(kind, corners):
    """Why this can't be a made bed's frame, or "". corners: [three corners a triangle]."""
    (x0, x1), (b0, b1), (m0, m1) = ROOM[kind], BED[kind], MATTRESS[kind]
    e, top, deck, under = 1e-4, 0.0, set(), {(x, y) for x in (m0 + 0.1, m1 - 0.1) for y in (0.1, 1.0, 1.8)}
    for tri in corners:
        for x, y, z in tri:
            if not (x0 - e <= x <= x1 + e and LOW - e <= y <= HIGH + e and -e <= z <= 1.8 + e):
                return "its frame goes outside its tiles or too high"
            top = max(top, z if y < 0 else 0.0)
        ys, zs = [p[1] for p in tri], [p[2] for p in tri]
        xs = [p[0] for p in tri]
        if max(zs) > 0.4 - e and min(ys) < 2.0 - e and max(ys) > -0.27 + e:   # (the bedding's own room and Sims' way into it: only low sides inside the covers)
            if max(zs) > 0.501 + e or min(xs) < b0 - e or max(xs) > b1 + e or not (max(xs) <= m0 + e or min(xs) >= m1 - e):
                return "its frame gets in the way of the bedding"
        if max(zs) <= 0.4 and (min(xs) < b0 - e or max(xs) > b1 + e) and max(ys) > 0 and min(ys) < 1.9:
            return "its base is wider than the bedding"
        if min(zs) > 0.38 and max(zs) <= 0.4:   # (which of a few places under the mattress this level piece of it covers)
            (ax, ay, _), (bx, by, _), (cx, cy, _) = tri
            deck |= {p for p in under if min((bx - ax) * (p[1] - ay) - (by - ay) * (p[0] - ax), (cx - bx) * (p[1] - by) - (cy - by) * (p[0] - bx),
                                             (ax - cx) * (p[1] - cy) - (ay - cy) * (p[0] - cx)) >= -1e-9}
    if deck != under:
        return "it has nothing for the mattress to lie on"
    return "" if top >= 0.6 - e else "it has no headboard"


def check_model(kind, k, got, scene, stem):
    """MeasuredError unless `got` [(key, bytes)] of the model kinds is a made bed's: the game's own scene graph, shapes, mesh nodes and meshes with
    only what model_files() changes. The frame is read out of the mesh and looked at on its own; the rest must be the game's to the byte.
    Gives {material name: what its texture may be a copy of} for measured.check to go on with."""
    from studio import measured
    chain = game_model(scene, k["model"])
    keys, names = _keys(k["model"], chain, stem)
    at = {key: d for key, d in got}
    want = {t: keys[(t, 0x1C0532FA) + ccscan.name_key(chain["body"][n], t)[1:]] for t, n in ((T["SHPE"], 0), (T["GMDC"], 4))}
    body, mesh = at.get(want[T["SHPE"]]), at.get(want[T["GMDC"]])
    if body is None or mesh is None:
        raise _error("its shape or mesh isn't named after its model")
    cover = next((m for g, m in measured.shape_parts(body) if g.lower() == "bedding"), "")
    cover = next((c for c in BEDDING if BEDDING_NAME % c == cover), None)
    if cover is None:
        raise _error("its bedding isn't one of the game's")
    m = _spans(mesh)
    links = [g[1] for g in m["groups"]]
    blends = [n for n, (idx, _, _) in enumerate(m["links"]) if any(m["els"][e][0] == BLENDS and m["els"][e][2] for e in idx)]
    if links != sorted(links) or any(n != len(m["links"]) - 1 for n in blends):   # (as in every one of the game's beds; else the game draws it wrong in use)
        raise _error("its mesh isn't laid out as the game's beds are")
    solids = []
    for name in (TOP, FRAME):
        g = [x for x in m["groups"] if x[2] == name]
        if len(g) != 1 or len(g[0][3]) > 3 * measured.MAX_TRIANGLES:
            raise _error("its mesh isn't one the tracker makes")
        e = {m["els"][n][0]: m["els"][n][2] for n in m["links"][g[0][1]][0]}
        read = lambda ident, n: [struct.unpack_from("<%df" % n, e[ident], o) for o in range(0, len(e[ident]), 4 * n)]
        solids.append((name, {"pos": read(POS, 3), "norm": read(NORM, 3), "uv": read(UV, 2), "faces": g[0][3]}))
    tris = [tuple(g["pos"][f] for f in g["faces"][n:n + 3]) for _, g in solids for n in range(0, len(g["faces"]), 3)]
    why = check_shape(kind, tris)
    if why:
        raise _error(why)
    # (the headboard's height as the sizes give it, in whole millimetres: a box's top is stored in four bytes)
    high = round(max(p[2] for t in tris for p in t if p[1] < 0), 3)
    for t, g, i, i2, d in model_files(k, chain, stem, cover, solids, high):
        if at.pop((t, g, i, i2), None) != d:
            raise _error("its %s isn't the game bed's, renamed" % cc_check.WHAT.get(t, "model"))
    if at:
        raise _error("it holds files the tracker doesn't make")
    return frame_material(chain)


def named(cover):
    """The bedding a request names, or None."""
    return cover if isinstance(cover, str) and re.fullmatch(r"[a-z]{1,20}", cover) and cover in BEDDING else None
