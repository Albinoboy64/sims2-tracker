"""Studio, Phase 4b group 4: hairstyles of the player's own, made by reshaping one of the game's.

A hairstyle in the game is a chain (research note r3_custom_hairstyles.md): each colour's Create-a-Sim part (GZPS)
and its list of parts (3IDR) name a model (CRES: a copy of the skeleton with the hair bones' adjustments), a shape
(SHPE) and one material a mesh group. The shape names a mesh node (GMND), which links to the mesh (GMDC): three groups,
an opaque cap ("hair", SimSkin) and two see-through strand shells drawn in layers 3 and 5, every vertex skinned to the
head and hair bones. A second shape, mesh node and mesh, named the same with "LOD15", is drawn from far away.

A made hairstyle copies all of that from the game's style the photo Sim wears, byte for byte, and changes only:
- the names of the copied scene-graph resources (s2t_..., in the tracker's group) and the links between them;
- the mesh's points (positions and its bounding shape), moved by the shape made to the photo's outlines
  (studio_server.hairstyle_steps): bone numbers, weights, groups, layers and both shaders stay the game's;
- each colour's part: its name, a family of its own, no creator or pack, pointing at the new model and shape and
  keeping the game's materials, with the game's catalogue entry for it.
cc_check holds the copies to that: a model or mesh node must be one of the game's own apart from its names and links
(World.add_copied), the meshes are read to their last byte.

Switched on in 8.07 (ON, studio_server.HAIRSTYLES_IN_GAME, CRES and GMND out of cc_check.AWAITING_GAME_TEST) after
Sitting B on the Legacy copy (16 Dec 2026): made hairstyles for a woman and a man listed with a star in every colour,
stayed on the head walking, dancing and lying down, drew right from far away, gave way to a game style at elder and
came back at adult in Create-a-Sim, and Undo took them out.
"""
import math
import re
import struct
import uuid
import zlib

import ccscan
from studio import cc_check
from studio import dbpf_write as w
from studio import recolour as rc

T = cc_check.T
GAME_SLIPS_IN_GAME = True   # (on in 8.11: a made crown and top hat were listed and worn right on the Legacy copy, 18 Dec
# 2026. 17 Dec 2026: the top hat and crown, whose game files have a slip each, mended in the
# copy (_mended_refs, _mended_far_shape); off until a made top hat and crown are tried on the Legacy copy, so until
# then both are refused as before)
FAMILY_NS = uuid.UUID("2d6c4e8a-1f3b-4a5c-8e7d-9b0a1c2d3e4f")
E_POS = 0x5B830781
LOD = "lod15"
MAX_COLOURS = 12          # (a game hairstyle comes in at most 8 colours at one age)


class HairstyleError(ValueError):
    """Why a hairstyle couldn't be made, as a plain phrase."""


# ---------------------------------------------------------------- the game's files

class GameSource(rc.InstallSource):
    """recolour's parts, materials and catalogue entries, and the models, shapes, mesh nodes and meshes of the game's
    own 3D packages (the Sims3D folders), found by type and instance."""

    def __init__(self, install, textures, catalogues=(), scene_files=()):
        super().__init__(install, textures, catalogues)
        self._scene_files = list(scene_files)
        self._where = None

    def catalogue(self, key):
        """The game's own entry only (1255): a new shape is made from the game's hairstyles, as the page's list has them."""
        entry = self._entry(key)
        return None if entry and entry[1] >= self.ins.idx.get("cc_from", 1 << 30) else super().catalogue(key)

    def family(self, fam):
        """The game's own styles in a family (2231): recolours in Downloads join the game's family, and a new shape made of one has no
        entry of the game's, so the whole style was refused."""
        start = self.ins.idx.get("cc_from", 1 << 30)
        return [k for k in super().family(fam) if not (e := self._entry(k)) or e[1] < start]

    def scene(self, t, i):
        """The game's own resource of type t (CRES, SHPE, GMND or GMDC) and instance i, or None."""
        if self._where is None:
            import face3d
            where = {}
            for path in self._scene_files:
                try:
                    for e in face3d._package_index(path):
                        if e[0] in (T["CRES"], T["SHPE"], T["GMND"], T["GMDC"]):
                            where.setdefault((e[0], e[2]), (path,) + tuple(e[4:7]))
                except (OSError, ValueError):
                    continue
            self._where = where
        loc = self._where.get((t, i))
        if loc is None:
            return None
        import face3d
        try:
            return face3d.read_res(*loc)
        except (OSError, ValueError):
            return None


def scene_files(install_dir):
    """The game's own packages that hold Sims' 3D parts: every pack's folder for them in the install (TSData\\Res\\Sims3D,
    or Res\\3D in the later packs), at any depth under Res."""
    import glob
    import os
    out = []
    for top in sorted(glob.glob(os.path.join(glob.escape(install_dir), "*"))):
        for p in sorted(glob.glob(os.path.join(glob.escape(top), "TSData", "Res", "**", "*.package"), recursive=True)):
            if os.path.basename(os.path.dirname(p)).lower() in ("sims3d", "3d"):
                out.append(p)
    return out


def _rcol_name(d):
    """A scene-graph resource's own name (its cSGResource's)."""
    k = d.find(cc_check.s7_bytes("cSGResource"))
    if k < 0:
        raise HairstyleError("one of its files isn't laid out as the game's are")
    o = k + len(cc_check.s7_bytes("cSGResource")) + 8
    n = d[o]
    return d[o + 1:o + 1 + n].decode("latin1")


def _links(d):
    n = struct.unpack_from("<I", d, 4)[0]
    return [struct.unpack_from("<4I", d, 8 + 16 * k) for k in range(n)]   # (group, instance, instance2, type)


def chain(src, key, outfits=(1,)):
    """The game's files a hairstyle part `key` draws with: {"part": (items, refs), "cres", "shapes": [the part's, and
    the far one where the style keeps it apart], "nodes", "meshes": [one a mesh node, in order]} (each a resource's
    bytes), "base": the style's own name (the model's, without "_cres")}. The later packs' shapes list both levels of
    detail themselves; the earlier ones have a second shape named with "LOD15". HairstyleError if any is missing."""
    items = src.part(key)
    if items is None:
        raise HairstyleError("the tracker can't find that hairstyle in the game")
    props = rc.props_of(items)
    if props.get("outfit") not in outfits:   # (8.47: clothes too, for reshape.py)
        raise HairstyleError("that isn't a hairstyle" if outfits == (1,) else "that isn't a piece of clothing")
    refs = [tuple(r) for r in src.parts_list(key)]
    ci, si = props.get("resourcekeyidx"), props.get("shapekeyidx")
    if not (isinstance(ci, int) and isinstance(si, int) and 0 <= ci < len(refs) and 0 <= si < len(refs)
            and refs[ci][0] == T["CRES"] and refs[si][0] == T["SHPE"]):
        raise HairstyleError("that hairstyle's list of parts doesn't name its model and shape")
    return dict(files_of(src, refs[ci], refs[si]), part=(items, refs))


def files_of(src, cres_key, shape_key):
    """chain's files (all but "part") of what's drawn with this model and shape ((type, group, instance...) keys)."""
    cres = src.scene(T["CRES"], cres_key[2])
    shape = src.scene(T["SHPE"], shape_key[2])
    if cres is None or shape is None:
        raise HairstyleError("that hairstyle's model or shape isn't in the game's 3D files")
    base = _rcol_name(cres)
    if not base.lower().endswith("_cres"):
        raise HairstyleError("that hairstyle's model isn't named as the game's are")
    base = base[:-len("_cres")]
    shapes, nodes, meshes, seen = [shape], [], [], set()
    m = re.fullmatch(r"(.*?)(_untagged\d+_shpe)", _rcol_name(shape), re.I)
    if m:   # (an earlier pack's far shape: the part's own name with "LOD15" before "_untagged")
        g, i, i2 = cc_check.name_key(m.group(1) + "LOD15" + m.group(2), T["SHPE"])
        far = src.scene(T["SHPE"], i)
        if far is not None:
            shapes.append(far)
    for sd in shapes:
        try:
            block = cc_check.read_rcol(sd, T["SHPE"])["block"]
        except cc_check.Bad:
            raise HairstyleError("that hairstyle's shape can't be read") from None
        if not 1 <= len(block["items"]) <= 4:
            raise HairstyleError("that hairstyle's shape isn't one the tracker copies")
        for item in block["items"]:
            if item.lower() in seen:
                continue
            seen.add(item.lower())
            g, i, i2 = cc_check.name_key(item, T["GMND"])
            nd = src.scene(T["GMND"], i)
            if nd is None:
                raise HairstyleError("that hairstyle's mesh node isn't in the game's 3D files")
            ml = [x for x in _links(nd) if x[3] == T["GMDC"]]
            md = src.scene(T["GMDC"], ml[0][1]) if len(ml) == 1 else None
            if md is None:
                raise HairstyleError("that hairstyle's mesh isn't in the game's 3D files")
            nodes.append(nd); meshes.append(md)
    if any(_rcol_name(x)[:len(base)].lower() != base.lower() for x in shapes + nodes + meshes):
        raise HairstyleError("that hairstyle's files aren't named after its model, so they can't be copied")
    return {"cres": cres, "shapes": shapes, "nodes": nodes, "meshes": meshes, "base": base}


def colours(src, key, the_chain):
    """[(part key, items, refs)]: the style in each of its colours at this age (shown parts with the same model and
    shape as `key`), `key` first."""
    items, refs = the_chain["part"]
    props = rc.props_of(items)
    want = (refs[props["resourcekeyidx"]], refs[props["shapekeyidx"]])
    out = [(key, items, refs)]
    fam = str(props.get("family", "")).strip()
    for other in src.family(fam) if fam.strip("0-") else ():
        if other == key or len(out) >= MAX_COLOURS:
            continue
        o = src.part(other)
        op = rc.props_of(o) if o else {}
        if not o or op.get("outfit") != props.get("outfit") or op.get("flags", 0) & 1:
            continue
        orefs = [tuple(r) for r in src.parts_list(other)]
        ci, si = op.get("resourcekeyidx"), op.get("shapekeyidx")
        if isinstance(ci, int) and isinstance(si, int) and 0 <= ci < len(orefs) and 0 <= si < len(orefs) and (orefs[ci], orefs[si]) == want:
            out.append((other, o, orefs))
    return out


# ---------------------------------------------------------------- the mesh's points

def _gmdc_places(d):
    """Where a GMDC's points are: ([(offset, count)] of each linkage's positions, (offset, count) of the bounding
    shape's points or None). Walked as cc_check.read_mesh reads it."""
    o = [0]

    def u32():
        v = struct.unpack_from("<I", d, o[0])[0]; o[0] += 4; return v

    def s7():
        n = d[o[0]]; o[0] += 1 + n

    def skip(unit):   # (a count, then that many items: not "o[0] += unit * u32()", which loses u32's own step)
        n = u32(); o[0] += unit * n

    if u32() != 0xFFFF0001:
        raise HairstyleError("its mesh isn't laid out as the game's are")
    skip(16)
    skip(4)
    s7(); u32(); ver = u32(); s7(); u32(); u32(); s7()
    if ver != 4:
        raise HairstyleError("its mesh is a version the tracker doesn't make")
    els = []
    for _ in range(u32()):
        number, ident, rep, fmt, _set, size = struct.unpack_from("<6I", d, o[0]); o[0] += 24
        els.append((ident, rep, o[0], size))
        o[0] += size
        skip(2)
    pos = []
    for _ in range(u32()):
        idx = list(struct.unpack_from("<%dH" % u32(), d, o[0])); o[0] += 2 * len(idx)
        verts = u32(); u32()
        for _a in range(3):
            skip(2)
        e = next((els[k] for k in idx if els[k][0] == E_POS and els[k][1] == 0 and els[k][3]), None)
        if e is None or e[3] != 12 * verts:
            raise HairstyleError("a part of its mesh has no positions")
        pos.append((e[2], verts))
    for _ in range(u32()):
        u32(); u32(); s7()
        skip(2)
        u32()
        skip(2)
    skip(28)
    for _ in range(u32()):
        s7(); s7()
    n = u32()
    hull = None
    if n:
        nf = u32()
        hull = (o[0], n)
        o[0] += 12 * n + 2 * nf
    return pos, hull


def moved_mesh(d, move):
    """The mesh d with every position (and its bounding shape's points) moved by move ([(x, y, z)] -> [(x, y, z)])."""
    out = bytearray(d)
    pos, hull = _gmdc_places(d)
    for off, n in pos + ([hull] if hull else []):
        V = [struct.unpack_from("<3f", d, off + 12 * k) for k in range(n)]
        for k, v in enumerate(move(V)):
            if not all(math.isfinite(x) and abs(x) < 10 for x in v):
                raise HairstyleError("its shape moved the hair somewhere the game can't draw")
            struct.pack_into("<3f", out, off + 12 * k, *v)
    return bytes(out)


def points(d):
    """[(x, y, z)] of every linkage's positions, in order (for drawing a made hairstyle's outline)."""
    pos, _hull = _gmdc_places(d)
    return [struct.unpack_from("<3f", d, off + 12 * k) for off, n in pos for k in range(n)]


# ---------------------------------------------------------------- making it

def _renamed(d, names, keys):
    """d with each scene-graph name in `names` ({old in lower case: new}) and each link in `keys` ({(type, group,
    instance, instance2): new key}) changed; HairstyleError if a name isn't in `names`."""
    out, at = bytearray(), 0
    if struct.unpack_from("<I", d)[0] == 0xFFFF0001:
        n = struct.unpack_from("<I", d, 4)[0]
        out += d[:8]
        for k in range(n):
            g, i, i2, t = struct.unpack_from("<4I", d, 8 + 16 * k)
            nt, ng, ni, ni2 = keys.get((t, g, i, i2), (t, g, i, i2))
            out += struct.pack("<4I", ng, ni, ni2, nt)
        at = 8 + 16 * n
    for start, end, text in cc_check.scene_names(d):
        new = names.get(text.lower())
        if new is None:
            raise HairstyleError("one of its files names something the tracker doesn't copy")
        out += d[at:start - 1] + cc_check.s7_bytes(new)
        at = end
    return bytes(out + d[at:])


def _mended_refs(refs):
    """(17 Dec 2026) A colour's list of parts with a material named twice, once with the second instance number 0 and
    once with the one the game's file has (the grey top hat's), pointing both at the second: the game's own file is
    found by the full key, and the stale one names nothing. Other lists come back as they are."""
    full = {}
    for r in refs:
        if r[0] == T["TXMT"] and len(r) > 3 and r[3]:
            full.setdefault(tuple(r[:3]), r[3])
    return [tuple(r[:3]) + (full[tuple(r[:3])],) if r[0] == T["TXMT"] and len(r) > 3 and not r[3] and tuple(r[:3]) in full
            else r for r in refs]


def _mended_far_shape(src, near, far):
    """(17 Dec 2026) The far shape with each mesh group's material that the game doesn't have (the crown's far "hat",
    afhaircrown_crown_crown) named as the near shape names that group's: the near one is the material the game draws
    it with up close. A far shape whose materials are all there comes back as it is."""
    if not hasattr(src, "ref"):
        return far
    try:
        nparts = dict(cc_check.read_rcol(near, T["SHPE"])["block"]["parts"])
        fparts = cc_check.read_rcol(far, T["SHPE"])["block"]["parts"]
    except cc_check.Bad:
        return far
    for group, mat in fparts:
        if not mat or ccscan.RUNTIME_MATERIAL.search(mat):
            continue
        g, i, _i2 = cc_check.name_key(mat, T["TXMT"])
        if src.ref(T["TXMT"], 0x1C0532FA if g is None else g, i) is not None:
            continue
        good = nparts.get(group)
        if not good or good == mat:
            continue
        old = cc_check.s7_bytes(group) + cc_check.s7_bytes(mat)
        if far.count(old) != 1:
            continue
        far = far.replace(old, cc_check.s7_bytes(group) + cc_check.s7_bytes(good))
    return far


AGE_CODE = {1: "p", 2: "c", 4: "t", 8: "a", 16: "e", 64: "y"}   # (r3: toddler, child, teen, adult, elder; young adult)


def other_ages(src, key, the_chain):
    """[(age bits, part key)]: the same style (its family) at the game's other ages, one shown part for each model and
    shape other than `key`'s, and one for each age (the first found, by key). A made hairstyle copies each of them too,
    under its own family, so a Sim keeps it when they age up (r3: every age is its own part, model and mesh)."""
    items, refs = the_chain["part"]
    props = rc.props_of(items)
    seen = {(refs[props["resourcekeyidx"]], refs[props["shapekeyidx"]])}
    ages, out = {props.get("age", 0)}, []
    fam = str(props.get("family", "")).strip()
    for other in sorted(src.family(fam)) if fam.strip("0-") else ():
        o = src.part(other)
        op = rc.props_of(o) if o else {}
        if not o or op.get("outfit") != 1 or op.get("flags", 0) & 1 or op.get("age", 0) in ages:
            continue
        orefs = [tuple(r) for r in src.parts_list(other)]
        ci, si = op.get("resourcekeyidx"), op.get("shapekeyidx")
        if not (isinstance(ci, int) and isinstance(si, int) and 0 <= ci < len(orefs) and 0 <= si < len(orefs)):
            continue
        pair = (orefs[ci], orefs[si])
        if pair in seen:
            continue
        seen.add(pair)
        ages.add(op.get("age", 0))
        out.append((op.get("age", 0), other))
    return out


def make(src, key, move, label, tag, move_for=None, accept=None, outfits=(1,)):
    """The resources of a hairstyle made from the game's part `key` (and its other colours at that age), its mesh's
    points moved by `move` (or kept, with None), named after `label`; tag: a short code for the shape (so two shapes
    of one style are two hairstyles). {"resources", "parts", "kind": "hairstyle", "name", "family", "copied": the
    game's models and mesh nodes it copies (for cc_check.World.add_copied), "ages": the age bits it covers}.
    HairstyleError if it can't be made. move_for: with it, the style's other ages (other_ages) are made too, each
    moved by move_for(its age bits) and named base_t, base_e...; an age whose files can't be copied, or that
    move_for refuses with a HairstyleError, is left out, so a Sim of that age wears one of the game's styles.
    accept(resources, copied): whether the style with that age added may go in (the server's checker run; of the
    game's 290 adult styles, ten had an age the checker refused: a teen part naming nothing, a far shape's missing
    material, a made mesh node landing on a game one's ID); an age it turns down is left out the same way."""
    ch = chain(src, key, outfits)
    parts = colours(src, key, ch)
    first = rc.props_of(parts[0][1]).get("name", "hair")
    stem = re.sub(r"_[a-z]+$", "", str(first).lower())
    short = rc.slug(stem[2:] if len(stem) > 2 else stem) or "hair"
    base = re.sub(r"lod(\d)", r"l0d\1", "s2t_%s_%s_hs%s" % (rc.slug(label) or "hair", short, re.sub(r"[^0-9a-f]", "", tag)[:10]))
    if len(base) > 80:
        base = base[:80]
    family = str(uuid.uuid5(FAMILY_NS, base))
    res, copied = _style(src, ch, parts, move, base, family)
    count, ages = len(parts), [rc.props_of(parts[0][1]).get("age", 0)]
    for bits, other in other_ages(src, key, ch) if move_for is not None else ():
        try:
            och = chain(src, other)
            oparts = colours(src, other, och)
            ores, ocopied = _style(src, och, oparts, move_for(bits), "%s_%s" % (base[:78], AGE_CODE.get(bits & -bits, "x")), family)
        except HairstyleError:
            continue
        if accept is not None and not accept(res + ores, copied + ocopied):
            continue
        res, copied, count = res + ores, copied + ocopied, count + len(oparts)
        ages.append(bits)
    return {"resources": res, "parts": count, "kind": "hairstyle", "name": base, "family": family, "copied": copied,
            "ages": ages}


def _style(src, ch, parts, move, base, family):
    """(resources, copied) of one age of a made hairstyle: the chain `ch` copied under the names `base` with its mesh's
    points moved by `move`, and each of `parts` (colours') pointing at the copies, in `family`."""
    res, new_cres, new_shape, copied = copies(src, ch, move, base)
    return res + _coloured(src, parts, base, family, new_cres, new_shape), copied


def copies(src, ch, move, base):
    """(resources, the new model's key, the new shape's key, copied) of files_of's files under the names `base`, the meshes' points moved by
    `move` (one with a `whole` takes the mesh's bytes: reshape.Mover)."""
    old = ch["base"].lower()

    def new_name(text):
        low = text.lower()
        if not low.startswith(old):
            raise HairstyleError("that hairstyle's files aren't named after its model, so they can't be copied")
        return w.PREFIX + base + low[len(old):]
    res, names, keys = [], {}, {}
    shapes = ch["shapes"]
    if GAME_SLIPS_IN_GAME and len(shapes) > 1:
        shapes = shapes[:1] + [_mended_far_shape(src, shapes[0], x) for x in shapes[1:]]
    pieces = [(T["CRES"], ch["cres"])] + [(T["SHPE"], x) for x in shapes] + [(T["GMND"], x) for x in ch["nodes"]] \
        + [(T["GMDC"], x) for x in ch["meshes"]]
    for t, d in pieces:   # every name the copies use, and every game file each replaces
        for _s, _e, text in cc_check.scene_names(d):
            names.setdefault(text.lower(), new_name(text))
    for t, d in pieces:
        own = _rcol_name(d)
        g, i, i2 = cc_check.name_key(own, t)
        new = names[own.lower()]
        ng, ni, ni2 = cc_check.name_key(new, t)
        keys[(t, g if g is not None else 0x1C0532FA, i, i2)] = (t, ng, ni, ni2)
    # (links may give the game's group: the game's own files are in 0x1C0532FA)
    keys.update({(t, 0x1C0532FA, i, i2): v for (t, _g, i, i2), v in list(keys.items())})
    for t, d in pieces:
        if t == T["GMDC"] and move is not None:
            d = move.whole(d) if hasattr(move, "whole") else moved_mesh(d, move)
        d = _renamed(d, names, keys)
        g, i, i2 = cc_check.name_key(_rcol_name(d), t)
        res.append((t, g, i, i2, d))
    new_cres = next(r[:4] for r in res if r[0] == T["CRES"])
    new_shape = next(r[:4] for r in res if r[0] == T["SHPE"])   # (the part's own shape is copied first)
    return res, new_cres, new_shape, [d for t, d in pieces if t in (T["CRES"], T["GMND"])]


def _coloured(src, parts, base, family, new_cres, new_shape):
    """The Create-a-Sim part of each colour, drawn with the copied model and shape."""
    res = []
    for n, (pkey, items, refs) in enumerate(parts):
        props = rc.props_of(items)
        refs = _mended_refs(refs) if GAME_SLIPS_IN_GAME else list(refs)
        refs[props["resourcekeyidx"]] = new_cres
        refs[props["shapekeyidx"]] = new_shape
        name = "%s_%d" % (base, n)
        inst = zlib.crc32(name.encode()) | 0x80000000
        new_items = []
        for typ, k, v in items:
            if k == "product":
                continue
            v = name if k == "name" else family if k == "family" else "00000000-0000-0000-0000-000000000000" if k == "creator" \
                else v & ~1 if k == "flags" else v
            new_items.append((typ, k, v))
        res.append((T["GZPS"], w.GROUP, inst, 0, rc.cpf_bytes(new_items)))
        res.append((T["3IDR"], w.GROUP, inst, 0, w.part_list(refs)))
        cat = src.catalogue(pkey)
        if cat is None:
            raise HairstyleError("the game has no catalogue entry for it, so Create-a-Sim wouldn't list it")
        bitems, brefs = rc.catalogue_parts(cat, (T["GZPS"], w.GROUP, inst, 0))
        binst = zlib.crc32((name + "_binx").encode()) | 0x80000000
        res.append((T["BINX"], w.GROUP, binst, 0, rc.cpf_bytes(bitems)))
        res.append((T["3IDR"], w.GROUP, binst, 0, w.part_list(brefs)))
    return res
