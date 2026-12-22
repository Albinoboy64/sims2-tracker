"""Make for the game (Phase 4b): new colours of the game's own glasses and jewellery.

The game keeps each as a mesh overlay (XMOL, 0x0C1FE246: a property set of type "meshoverlay") in its Catalog\\Skins
packages, with a list of parts (3IDR, the same ID) naming its model (CRES and SHPE), often a mask's model, and one
material (TXMT) per group of its meshes; overrideNsubset names the group ("frame", "lens", "earring") and
overrideNresourcekeyidx the material in the list it's drawn with. Read from the Legacy copy, 15 Dec 2026: 1,402 Sims'
mesh overlays, 142 of subtype 5 (the base game's glasses and earrings, no outfit) and 1,205 of subtype 8 (the packs'
jewellery, outfit 32), 1 to 3 overrides each.

A colour made here, from one of the game's shown items:
- a texture (TXTR) per texture its materials name, moved to the new colour (see-through shape untouched), except a
  lens's, which stays the game's;
- a material (TXMT) per material those overrides name, the same in every way but the texture;
- the overlay (XMOL): the game's every value, but its own name, a new family, no creator and no pack number;
- its list of parts: the game's, with each recoloured material swapped for the new one (the model and mask stay the
  game's own, named by their IDs, as Body Shop's recolours do);
- a catalogue entry and its list of parts: the game's entry for the item naming the new overlay.
cc_check.check_xmol refuses any other form. Nothing of the game's is copied over or replaced.

Made items are written only when ON is True: until one has been seen in Create-a-Sim and worn right on the Legacy
copy, Make for the game shows the colour but doesn't put it in the game."""
import re
import struct
import uuid
import zlib
from xml.etree import ElementTree

from studio import cc_check
from studio import dbpf_write as w
from studio import makeup
from studio import paint
from studio import recolour

T = cc_check.T
ON = True                 # (switched on in 8.06 after the Legacy copy tests: listed in Create-a-Sim, drawn and worn right)
KEEP_SUBSETS = ("lens", "glass", "lenses")   # (left the game's colour: a lens is tinted glass, not the frame)
DROP = makeup.DROP
# (Sitting A, 16 Dec 2026) Bon Voyage's catalogue collections of things sold only in its holiday shops: Create-a-Sim
# never lists them (a colour of its fan earring, in "EP6 - Far East", wasn't there, nor was the game's own), so no
# colour is offered of them. 220 of the Legacy copy's 1,017 listed glasses and jewellery.
HOLIDAY_ONLY = ("EP6 - Far East", "EP6 - Tropical", "EP6 - Mountain", "EP6 - Collectibles")
FAMILY_NS = makeup.FAMILY_NS


class AccessoryError(ValueError):
    """Why a colour of that item can't be made (shown to the player)."""


def kind_of(props):
    """"glasses" or "jewellery" for a game mesh overlay the tracker makes colours of (a Sim's, shown in
    Create-a-Sim, with its every override drawn by a material), or None."""
    if props.get("type") != "meshoverlay" or props.get("species") != 1 or props.get("subtype") not in cc_check.XMOL_SUBTYPES:
        return None
    if props.get("flags") != 8 or props.get("creator") != cc_check.ZERO_GUID or props.get("genetic") != 0.0:
        return None
    n = props.get("numoverrides")
    if type(n) is not int or not 1 <= n <= 3:
        return None
    subs = [str(props.get("override%dsubset" % k, "")).lower() for k in range(n)]
    return "glasses" if any(s in ("frame",) + KEEP_SUBSETS for s in subs) or "glasses" in str(props.get("name", "")).lower() else "jewellery"


class GameSource(makeup.GameSource):
    """The game's glasses and jewellery: overlays from its Skins packages, materials from its Sims3D packages,
    catalogue entries from its globalcatbin packages."""

    def items(self):
        """{key "gggggggg:iiiiiiii": (property items, props, list of parts)} of the game's shown glasses and jewellery
        the tracker makes colours of."""
        if self._items is None:
            import dbpf
            out = {}
            for path in makeup.skins_files(self.install):
                try:
                    pk = dbpf.Package(path)
                except (OSError, ValueError):
                    continue
                lists = {e[1:3]: e for e in pk.entries if e[0] == T["3IDR"]}
                for e in pk.entries:
                    if e[0] != T["XMOL"] or e[1:3] not in lists:
                        continue
                    try:
                        items = recolour.cpf_items(pk.data(e))
                        refs = makeup.game_refs(pk.data(lists[e[1:3]]))
                    except (recolour.RecolourError, cc_check.Bad, struct.error, ValueError, UnicodeDecodeError, ElementTree.ParseError):
                        continue
                    props = recolour.props_of(items)
                    if kind_of(props) is None or frozenset(set(props) - set(DROP) - _override_keys(props)) not in cc_check.XMOL_FIELDS:
                        continue
                    if not _overrides_ok(props, refs):
                        continue
                    out["%08x:%08x" % e[1:3]] = (items, props, refs)
            self._items, self._all = out, {}
        return self._items

    def texture(self, name, want=1024):
        """(w, h, RGBA) of one of the game's textures, read from its 3D packages (3D faces' texture index leaves
        glasses and jewellery out), the nearest size no wider than `want`; None if it can't be read."""
        import ccscan
        import dbpf
        if getattr(self, "_texs", None) is None:
            texs = {}
            for path in makeup.sims3d_files(self.install):
                try:
                    pk = dbpf.Package(path)
                except (OSError, ValueError):
                    continue
                for e in pk.entries:
                    if e[0] == T["TXTR"]:
                        texs.setdefault(e[2], path)
            self._texs = texs

        def get(key):
            i = ccscan.name_key(key, T["TXTR"])[1]
            path = self._texs.get(i)
            if path is None:
                return None
            try:
                pk = dbpf.open_cached(path)
                return pk.data(next(e for e in pk.entries if e[0] == T["TXTR"] and e[2] == i))
            except (OSError, ValueError, StopIteration):
                return None
        try:
            got = self.tex._load(name, want, get=get)
        except Exception:  # noqa: BLE001 - one odd texture of the game's is passed over
            return None
        return got if got and got[0] * got[1] * 4 == len(got[2]) else None

    def makeable(self):
        """{key: (property items, props, list of parts)} of items() a colour can be made of: a catalogue entry to be
        listed by, and a coloured texture on some part but the lenses (a metal coloured only by its reflection, as
        most of the packs' rings and studs are, has none)."""
        if getattr(self, "_makeable", None) is None:
            out = {}
            for k, v in self.items().items():
                try:
                    plan(self, k)
                except AccessoryError:
                    continue
                out[k] = v
            self._makeable = out
        return self._makeable

    def catalogue(self, key):
        """(property items, list of parts) of the game's catalogue entry for the overlay `key`, or None."""
        if self._cat is None:
            import dbpf
            cat = {}
            for path in self._catalogue_files:
                try:
                    pk = dbpf.Package(path)
                except (OSError, ValueError):
                    continue
                lists = {e[1:3]: e for e in pk.entries if e[0] == T["3IDR"]}
                for e in pk.entries:
                    if e[0] != T["BINX"] or e[1:3] not in lists:
                        continue
                    try:
                        items = recolour.cpf_items(pk.data(e))
                        refs = makeup.game_refs(pk.data(lists[e[1:3]]))
                    except (recolour.RecolourError, cc_check.Bad, struct.error, ValueError, UnicodeDecodeError, ElementTree.ParseError):
                        continue
                    p = recolour.props_of(items)
                    n = p.get("objectidx")
                    if set(p) == cc_check.BINX_KEYS and all(type(v) is int for k, v in p.items() if k != "creatorid") \
                            and 0 <= n < len(refs) and refs[n][0] == T["XMOL"]:
                        cat.setdefault("%08x:%08x" % refs[n][1:3], (items, refs))
            self._cat = cat
        return self._cat.get(key)


def _holiday_only(src, cat):
    """Whether a catalogue entry's collection (its binidx part) is one of Bon Voyage's holiday shop ones."""
    colls = src.collections() if hasattr(src, "collections") else {}
    n = recolour.props_of(cat[0]).get("binidx")
    ref = cat[1][n] if type(n) is int and 0 <= n < len(cat[1]) else None
    got = colls.get(tuple(ref[1:3])) if ref and ref[0] == T["COLL"] else None
    return bool(got and got[2] and got[2][0] in HOLIDAY_ONLY)


def _override_keys(props):
    return {"override%d%s" % (k, s) for k in range(props.get("numoverrides", 0) if type(props.get("numoverrides")) is int else 0)
            for s in ("subset", "shape", "resourcekeyidx")}


def _overrides_ok(props, refs):
    """Every override names a material in the list (and shape 0), and the model's slots are a model and a shape."""
    for k in range(props["numoverrides"]):
        i = props.get("override%dresourcekeyidx" % k)
        if type(i) is not int or not 0 <= i < len(refs) or refs[i][0] != T["TXMT"] or props.get("override%dshape" % k) != 0 \
                or not isinstance(props.get("override%dsubset" % k), str):
            return False
    for a, b in (("resourcekeyidx", "CRES"), ("shapekeyidx", "SHPE")):
        i = props.get(a)
        if type(i) is not int or not 0 <= i < len(refs) or refs[i][0] != T[b]:
            return False
    return True


def plan(src, key):
    """What a colour of the game's item `key` is made from: {"props", "items", "refs", "kind", "catalogue",
    "materials": {list slot: (material block, [its texture names], recoloured?)}}. AccessoryError."""
    got = src.item(key)
    if got is None:
        raise AccessoryError("the tracker can't find that item in the game")
    items, props, refs = got
    mats = {}
    for k in range(props["numoverrides"]):
        slot = props["override%dresourcekeyidx" % k]
        if slot in mats:
            continue
        mat = src.material(refs[slot])
        if mat is None:
            raise AccessoryError("one of its materials isn't in the game")
        paint_it = str(props["override%dsubset" % k]).lower() not in KEEP_SUBSETS
        names = recolour._source_textures(mat)
        if paint_it and (not names or mat["textures"] and [x.lower() for x in mat["textures"]] != names):
            raise AccessoryError("one of its materials isn't one the tracker recolours")
        mats[slot] = (mat, names, paint_it)
    if not any(r for _, _, r in mats.values()):
        raise AccessoryError("it has nothing to colour but its lenses")
    cat = src.catalogue(key)
    if cat is None:
        raise AccessoryError("the game has no catalogue entry for it")
    if _holiday_only(src, cat):
        raise AccessoryError("it's sold only in Bon Voyage's holiday shops, so Create-a-Sim doesn't list it")
    return {"props": props, "items": items, "refs": refs, "kind": kind_of(props), "catalogue": cat, "materials": mats}


def make(src, key, target, label, small=False):
    """The resources of a new colour of the game's glasses or jewellery `key`, named after `label`: target a colour
    (sRGB triple) or a recipe with one texture, used on every part but the lenses. {"resources", "parts", "kind",
    "name", "what", "family"}; AccessoryError if it can't be made."""
    pl = plan(src, key)
    try:
        recipes = paint.recipe_from(target, 1)
    except paint.PaintError as e:
        raise AccessoryError(str(e)) from None
    props = pl["props"]
    tag = "%02x%02x%02x" % tuple(target) if isinstance(target, (list, tuple)) else "r" + paint.recipe_key(recipes)
    part = re.sub(r"^[a-z]{2}accessory", "", str(props.get("name", "")).lower())
    shown = recolour.slug(part)
    shown = shown if len(re.sub(r"[^a-z0-9]+", "", part)) <= 24 else recolour.slug_kept(part, shown)
    base = "s2t_%s_%s_%s%s" % (recolour.slug(label), shown, tag, "_s" if small else "")
    res, new_tex, swap = [], {}, {}
    for n, (slot, (mat, names, paint_it)) in enumerate(sorted(pl["materials"].items())):
        if not paint_it:
            continue
        for tex in names:
            if tex in new_tex:
                continue
            got = src.texture(tex)
            if got is None:
                raise AccessoryError("its texture can't be read from the game")
            tw, th, px = got
            if tw & (tw - 1) or th & (th - 1) or max(tw, th) > cc_check.MAX_TEXTURE:
                raise AccessoryError("its texture is a size the tracker doesn't make")
            tname = "%s_t%d" % (base, len(new_tex))
            levels = recolour.mip_levels(tw, th, makeup.painted(tw, th, px, recipes[0]))
            if small:
                fmt, levels = paint.dxt_levels(tw, th, levels)
                res.append(w.texture(tname, tw, th, fmt, levels))
            else:
                res.append(w.texture(tname, tw, th, 1, levels))
            new_tex[tex] = tname
        mname = "%s_m%d" % (base, n)
        mprops = [(k, w.PREFIX + new_tex[v.lower()] if k.startswith("stdMatBase") and k.endswith("TextureName") and isinstance(v, str)
                   and v.lower() in new_tex else v) for k, v in mat["props"].items()]
        m = w.material(mname, mat["kind"], mprops, [w.PREFIX + new_tex[x.lower()] if x.lower() in new_tex else x for x in mat["textures"]],
                       description=w.PREFIX + mname)
        res.append(m)
        swap[slot] = m[:4]
    inst = zlib.crc32(base.encode()) | 0x80000000
    new = []
    for typ, k, v in pl["items"]:
        if k in DROP:
            continue
        if k == "name":
            v = base
        elif k == "family":
            v = str(uuid.uuid5(FAMILY_NS, base))
        elif k == "creator":
            v = cc_check.ZERO_GUID
        new.append((typ, k, v))
    res.append((T["XMOL"], w.GROUP, inst, 0, recolour.cpf_bytes(new)))
    res.append((T["3IDR"], w.GROUP, inst, 0, w.part_list([swap.get(n, r) for n, r in enumerate(pl["refs"])])))
    res += listed(pl["catalogue"], base, inst)
    return {"resources": res, "parts": 1, "kind": "accessories", "name": base, "what": pl["kind"],
            "family": str(uuid.uuid5(FAMILY_NS, base))}


def listed(cat, base, inst):
    """The catalogue entry and its list of parts for a made overlay (instance inst): the game's own (cat), naming it."""
    bitems, brefs = cat
    bp = recolour.props_of(bitems)
    has = 0 <= bp["iconidx"] < len(brefs) and brefs[bp["iconidx"]][0] == T["IMG"]
    refs = [brefs[bp["stringsetidx"]], brefs[bp["binidx"]], (T["XMOL"], w.GROUP, inst, 0), brefs[bp["iconidx"]] if has else (0, 0, 0, 0)]
    at = {"stringsetidx": 0, "binidx": 1, "objectidx": 2, "iconidx": 3}
    bnew = [(typ, k, cc_check.ZERO_GUID if k == "creatorid" else at.get(k, v)) for typ, k, v in bitems]
    binst = zlib.crc32((base + "_binx").encode()) | 0x80000000
    return [(T["BINX"], w.GROUP, binst, 0, recolour.cpf_bytes(bnew)), (T["3IDR"], w.GROUP, binst, 0, w.part_list(refs))]


def previews(src, key, target, size=256):
    """[(slot, (width, height, RGBA))]: each recoloured texture painted by `target`, at most `size` wide."""
    pl = plan(src, key)
    try:
        recipes = paint.recipe_from(target, 1)
    except paint.PaintError as e:
        raise AccessoryError(str(e)) from None
    out, seen = [], set()
    for slot, (mat, names, paint_it) in sorted(pl["materials"].items()):
        for tex in names:
            if tex in seen:
                continue
            seen.add(tex)
            got = src.texture(tex, size)
            if got:
                tw, th, px = got
                out.append((slot, (tw, th, px if recipes[0] == "keep" or not paint_it else makeup.painted(tw, th, px, recipes[0]))))
    return out
