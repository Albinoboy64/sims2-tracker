"""Make for the game (stage 2): new colours of the game's own make-up, eyebrows, facial hair and eye colours.

The game keeps each of them as a texture overlay (XTOL, 0x2C1FD8A1: a property set of type "textureoverlay") in its
Catalog\\Skins packages, with a list of parts (3IDR, the same ID) naming one material (TXMT, in its Sims3D packages)
one to four times, and materialkeyidx pointing into that list. The material is a "SimSkin" one naming one texture,
painted over the face in the overlay's layer (blush 20, eyeshadow 30, eyeliner 40, stubble 60, facial hair 70,
eyebrows 80, lipstick 90). The packs' items also have a catalogue entry (BINX in a globalcatbin package) naming
them, with the game's own picture of each as its icon; the base game's 18 eyeshadows, blushes and eyeliner have none:
Create-a-Sim lists those through the text list of their collection (eye make-up, blush, ...), which names them. A
made item needs a catalogue entry of its own to be listed (tried on the Legacy copy, 12 Dec 2026: the made lipstick,
brows and beard with one were listed, an eyeshadow and an eyeliner without one weren't). Measured on the Legacy
copy, 12 Dec 2026 (1,476 overlays: 78 lipsticks, 11 blushes, 20 eyeshadows, 2 eyeliners, 15 eyebrows, 30 beards,
20 stubbles, 6 eye colours; the rest are pets' coats and eyes and the game's own marks such as zits).

Eye colours are genes: children inherit them by the overlay's family GUID and its "genetic" strength (the lower
shows), so a made one keeps its game item's strength, and only its iris moves (iris_weights). They're made and
put in the game since their game test (12 Dec 2026: listed, drawn and inherited) and the owner's yes to rule C, with
an Undo that first names the Sims who carry one.

A colour made here, from one of the game's shown items:
- a texture (TXTR): the item's texture moved to the new colour (its see-through shape untouched), 32-bit or the
  smaller format;
- a material (TXMT): the game's, the same in every way but the texture;
- the overlay (XTOL): the game's every value, but its own name, a new family, no creator, and no pack number;
- its list of parts: the new material, as many times as the game's lists it;
- a catalogue entry and its list of parts: the game's entry for the item (its text list, collection and picture; for a
  lipstick or an eyeshadow, the game's picture nearest the new colour: square_for) naming the new overlay; for an item without one, the entry of another item of the same kind, or else of the same
  subtype (the eyeliner shares the eye make-up collection with the eyeshadows), with no picture, as the other item's
  picture would show the wrong thing.
cc_check.check_xtol refuses any other form. Nothing of the game's is copied over or replaced."""
import glob
import math
import os
import re
import struct
import uuid
import zlib
from xml.etree import ElementTree

from studio import cc_check
from studio import dbpf_write as w
from studio import paint
from studio import recolour

T = cc_check.T
FAMILY_NS = uuid.UUID("2d7c4b1e-9a3f-4e6d-8b2c-5f1a0e9d7c3b")   # (a made colour's family, from its name)
GAME_GROUP = 0x2C17B74A   # (the group the game's overlays are in)
DROP = ("product", "version")   # (the pack an item came with: a made one is the player's own, as the base game's are)
SEEN = 8                  # (alpha from which a texel counts towards the item's colour: make-up is mostly see-through)


# (1284) the average colour of the game's own little square for each lipstick and plain eyeshadow that has one, by the overlay's instance (its group is
# GAME_GROUP), measured on the Legacy copy, 28 Dec 2026. The patterned ones are left out: their squares are mostly skin.
# (1581: eight of the eyeshadows, the greens and a purple among them, are listed in the game's older way: GameSource.square)
SQUARES = {0x0C249108: (83, 44, 44), 0x0C24911F: (141, 57, 53), 0x0C63A5BB: (153, 92, 69), 0x2C2490C8: (61, 48, 49), 0x2C63A5B2: (166, 107, 109),
    0x4C24A0A3: (86, 98, 76), 0x4C24A0CA: (98, 56, 70), 0x4C63A6EF: (92, 77, 79), 0x6C24A0E6: (108, 90, 52), 0xAC63A69F: (106, 118, 97),
    0xAC63A6C5: (109, 94, 95), 0xAC63A6E0: (98, 57, 50), 0xCC24A108: (124, 107, 104),
    0x2DA97C98: (153, 111, 63), 0x2DA97CCD: (65, 16, 27), 0x2DA97D4B: (138, 71, 62), 0x30A981D5: (207, 27, 68), 0x4C24910E: (117, 52, 85),
    0x6C63A5A7: (223, 170, 195), 0x6DA97C5D: (74, 44, 30), 0x8C249102: (163, 86, 109), 0x8C63A5C5: (146, 108, 99), 0x8DA97E94: (83, 91, 129),
    0x90A96D77: (207, 27, 118), 0x90A96D7A: (211, 143, 96), 0x90A96D7B: (144, 200, 123), 0x90A96D7D: (186, 110, 87), 0x90A96D7F: (118, 118, 118),
    0x90A96D80: (169, 103, 136), 0x90A96D81: (129, 128, 134), 0x90A96D82: (86, 76, 107), 0x90A96D83: (113, 63, 70), 0x90A96D84: (111, 125, 76),
    0x90A96D85: (93, 42, 43), 0xAC63A224: (105, 60, 60), 0xCDA977E1: (151, 181, 223), 0xCDA97C25: (93, 35, 26), 0xCDA97CFD: (126, 24, 27),
    0xEC249114: (112, 73, 76), 0xEC63A596: (66, 33, 57)}
# (1581) and one lent by a blush: the base game's only orange. Colours made from the blush itself keep its own square, as every blush's do
LENT = {0x4DA97FFB: (217, 158, 116)}


HAIR_GREY = "00000005-0000-0000-0000-000000000000"


class MakeupError(Exception):
    """Why a make-up colour couldn't be made, in the player's words."""


def game_refs(d):
    """A game list of parts, either version (the packs' own are often version 1, with no second instances), as
    [(type, group, instance, instance2 or 0)]. ValueError if it isn't one."""
    if len(d) < 12 or struct.unpack_from("<I", d)[0] != 0xDEADBEEF or struct.unpack_from("<I", d, 4)[0] not in (1, 2):
        raise ValueError("not a list of parts")
    import ccscan
    return [(t, g, i, i2 or 0) for t, g, i, i2 in ccscan.idr_refs(d)]


def kind_of(props):
    """MAKEUP_KINDS' entry for a game overlay's values when it's one the tracker makes and Create-a-Sim shows (every
    value the kind allows, a Sim's, not a pet's), or None."""
    kind = cc_check.MAKEUP_KINDS.get((props.get("subtype"), props.get("bin")))
    if kind is None or props.get("type") != "textureoverlay" or props.get("species") != 1:
        return None
    if any(props.get(k) not in kind[k] for k in ("layer", "age", "gender", "category", "flags", "hairtone", "skintone", "genetic")):
        return None
    return kind


def skins_files(install):
    """The game's Catalog\\Skins packages, the base game first (a later pack's copy of an item wins)."""
    return sorted(glob.glob(os.path.join(install, "*", "TSData", "Res", "Catalog", "Skins", "*.package")))


def sims3d_files(install):
    """The game's 3D packages, where the make-up's materials are (Res/Sims3D, or Res/3D in some packs)."""
    return sorted(glob.glob(os.path.join(install, "*", "TSData", "Res", "Sims3D", "*.package"))
                  + glob.glob(os.path.join(install, "*", "TSData", "Res", "3D", "*.package")))


class GameSource:
    """The game's make-up: overlays and their lists from its Skins packages, materials from its Sims3D packages,
    catalogue entries from its globalcatbin packages, textures from 3D faces' texture index (face3d.Textures)."""

    def __init__(self, install, textures, catalogues=()):
        self.install, self.tex = install, textures
        self._catalogue_files = list(catalogues)
        self._colls = None
        self._items = self._mats = self._cat = self._all = None

    def items(self):
        """{key "gggggggg:iiiiiiii": (property items, props, list of parts)} of the game's make-up the tracker makes
        colours of (shown ones only)."""
        if self._items is None:
            import dbpf
            out, every = {}, {}
            for path in skins_files(self.install):
                try:
                    pk = dbpf.Package(path)
                except (OSError, ValueError):
                    continue
                lists = {e[1:3]: e for e in pk.entries if e[0] == T["3IDR"]}
                for e in pk.entries:
                    if e[0] != T["XTOL"] or e[1:3] not in lists:
                        continue
                    try:
                        items = recolour.cpf_items(pk.data(e))
                        refs = game_refs(pk.data(lists[e[1:3]]))
                    except (recolour.RecolourError, cc_check.Bad, struct.error, ValueError, UnicodeDecodeError, ElementTree.ParseError):
                        continue
                    props = recolour.props_of(items)
                    every[("%08x:%08x" % e[1:3])] = props
                    if set(props) - set(DROP) != cc_check.XTOL_FIELDS or kind_of(props) is None or not refs or len(set(refs)) != 1 or refs[0][0] != T["TXMT"]:
                        continue
                    out["%08x:%08x" % e[1:3]] = (items, props, refs)
            self._items, self._all = out, every
        return self._items

    def overlays(self):
        """{key: props} of every overlay the game's Skins packages hold (hidden ones too), for borrowing a catalogue
        entry."""
        self.items()
        return self._all

    def item(self, key):
        return self.items().get(key)

    def material(self, ref):
        """The game's material (read_rcol's block) a list of parts names, or None."""
        if self._mats is None:
            import dbpf
            mats = {}
            for path in sims3d_files(self.install):
                try:
                    pk = dbpf.Package(path)
                except (OSError, ValueError):
                    continue
                for e in pk.entries:
                    if e[0] == T["TXMT"]:
                        mats[(e[1], e[2])] = path
            self._mats = mats
        path = self._mats.get((ref[1], ref[2]))
        if path is None:
            return None
        import dbpf
        try:
            pk = dbpf.open_cached(path)
            e = next(e for e in pk.entries if e[:3] == (T["TXMT"], ref[1], ref[2]))
            return cc_check.read_rcol(pk.data(e), T["TXMT"])["block"]
        except (OSError, ValueError, StopIteration, cc_check.Bad, struct.error):
            return None

    def collections(self):
        """{(group, instance): (type, its text list's ref, [the list's English lines])} of the game's catalogue
        collections (COLL, 0x6C4F359D), each with its text list (STR#): the first line is the collection's own name,
        the rest name what it lists. A catalogue entry's stringindex is the line of the thing it's for."""
        if self._colls is None:
            import dbpf
            colls, texts = {}, {}
            for path in self._catalogue_files:
                try:
                    pk = dbpf.Package(path)
                except (OSError, ValueError):
                    continue
                lists = {e[1:3]: e for e in pk.entries if e[0] == T["3IDR"]}
                for e in pk.entries:
                    try:
                        if e[0] == T["STR#"]:
                            texts.setdefault(e[:3], [t for lang, t, _ in cc_check.read_str(pk.data(e), "text list") if lang == 1])
                        elif e[0] == T["COLL"] and e[1:3] in lists:
                            p = recolour.props_of(recolour.cpf_items(pk.data(e)))
                            refs = game_refs(pk.data(lists[e[1:3]]))
                            n = p.get("stringsetidx")
                            if isinstance(p.get("type"), str) and type(n) is int and 0 <= n < len(refs) and refs[n][0] == T["STR#"]:
                                colls.setdefault(e[1:3], (p["type"], refs[n]))
                    except (recolour.RecolourError, cc_check.Bad, struct.error, ValueError, UnicodeDecodeError, ElementTree.ParseError):
                        continue
            self._colls = {k: (typ, ref, texts.get(ref[:3], [])) for k, (typ, ref) in colls.items()}
        return self._colls

    def catalogue(self, key):
        """(property items, list of parts) of the game's catalogue entry for the overlay `key`, or None."""
        if self._cat is None:
            import dbpf
            cat, old = {}, {}
            for path in self._catalogue_files:
                try:
                    pk = dbpf.Package(path)
                except (OSError, ValueError):
                    continue
                lists = {e[1:3]: e for e in pk.entries if e[0] == T["3IDR"]}
                for e in pk.entries:
                    if e[0] != T["BINX"]:
                        continue
                    try:
                        items = recolour.cpf_items(pk.data(e))
                        if e[1:3] not in lists:   # (1581: the older way: everything it names is written in the entry itself)
                            q = recolour.props_of(items)
                            if q.get("objectrestypeid") == T["XTOL"] and q.get("iconrestypeid") == T["IMG"]:
                                old.setdefault("%08x:%08x" % (q["objectgroupid"], q["objectid"]), (T["IMG"], q["icongroupid"], q["iconid"], 0))
                            continue
                        refs = game_refs(pk.data(lists[e[1:3]]))
                    except (recolour.RecolourError, cc_check.Bad, struct.error, ValueError, KeyError, TypeError, UnicodeDecodeError, ElementTree.ParseError):
                        continue
                    p = recolour.props_of(items)
                    nums = all(type(v) is int for k, v in p.items() if k != "creatorid")
                    n = p.get("objectidx")
                    if set(p) == cc_check.BINX_KEYS and nums and 0 <= n < len(refs) and refs[n][0] == T["XTOL"]:
                        cat.setdefault("%08x:%08x" % refs[n][1:3], (items, refs))
            self._old, self._cat = old, cat   # (_cat last: another request never sees _old missing)
        return self._cat.get(key)

    def square(self, key):
        """The game's own little square for the overlay `key` in Create-a-Sim, as (type, group, instance, 0), or None."""
        cat = self.catalogue(key)
        if cat is None:
            return self._old.get(key)
        n = recolour.props_of(cat[0])["iconidx"]
        return tuple(cat[1][n]) if 0 <= n < len(cat[1]) and cat[1][n][0] == T["IMG"] else None

    def texture(self, name, want=1024):
        got = self.tex.rgba(name, want)
        return got if got and got[0] * got[1] * 4 == len(got[2]) else None


def plan(src, key):
    """What a colour of the game's item `key` is made from: {"props", "items", "refs", "material", "texture" (name),
    "kind" (MAKEUP_KINDS' entry), "catalogue" (or None)}. MakeupError if it can't be made."""
    got = src.item(key)
    if got is None:
        raise MakeupError("the tracker can't find that make-up in the game")
    items, props, refs = got
    kind = kind_of(props)
    mat = src.material(refs[0])
    if mat is None:
        raise MakeupError("its material isn't in the game")
    names = recolour._source_textures(mat)
    if not names or mat["textures"] and [x.lower() for x in mat["textures"]] != names:
        raise MakeupError("its material isn't one the tracker recolours")
    cat, own = src.catalogue(key), True
    if cat is None:      # (the base game's own eyeshadows, blushes and eyeliner: another's entry, without its picture)
        cat, own = borrowed_catalogue(src, props), False
        if cat is None:
            raise MakeupError("the game has no catalogue entry for that kind of make-up")
    return {"props": props, "items": items, "refs": refs, "material": mat, "texture": names[0], "kind": kind, "catalogue": cat,
            "own_catalogue": own}


HIDDEN_LIST = "hidden in cas"     # (the first line of the text list of the game's collection of things Create-a-Sim hides)


def borrowed_catalogue(src, props):
    """A catalogue entry for a game item that has none: the first (by key) other game item's of the same kind, or else
    of the same subtype (the game's collections hold one subtype each: 0 and 1 facial hair, 2 lipstick, 3 eye colours,
    6 blush, 7 eye make-up), a Sim's not a pet's, in a collection Create-a-Sim shows. Failing that, one made from the
    shown collection whose text list names the item, as the game lists it: the base game's eye colours have no entry,
    and the only eye colour with one, the alien eyes', is in the game's collection of things Create-a-Sim hides (tried
    on the Legacy copy, 12 Dec 2026: eye colours with it weren't listed). None if there's neither."""
    every = src.overlays() if hasattr(src, "overlays") else {k: v[1] for k, v in src.items().items()}
    shown = src.items()
    colls = src.collections() if hasattr(src, "collections") else {}
    same = sorted(every.items(), key=lambda kv: (kv[0] not in shown, kv[0]))   # (shown items' entries first)
    for match in (lambda p: (p.get("subtype"), p.get("bin")) == (props["subtype"], props["bin"]),
                  lambda p: p.get("subtype") == props["subtype"]):
        for k, p in same:
            if p.get("species") == 1 and match(p):
                cat = src.catalogue(k)
                if cat is None:
                    continue
                n = recolour.props_of(cat[0]).get("binidx")
                coll = colls.get(tuple(cat[1][n][1:3])) if type(n) is int and 0 <= n < len(cat[1]) else None
                if coll is None or coll[0] != "cosmetics" or coll[2][:1] == [HIDDEN_LIST]:
                    continue
                return cat
    name = str(props.get("name", "")).lower()
    for ckey, (typ, sref, lines) in sorted(colls.items()):
        low = [x.lower() for x in lines]
        if typ == "cosmetics" and low[:1] != [HIDDEN_LIST] and name in low[1:]:
            U, S = recolour.CPF_TYPES["AnyUint32"], recolour.CPF_TYPES["AnyString"]
            items = [(U, "binidx", 1), (S, "creatorid", cc_check.ZERO_GUID), (U, "iconidx", 3), (U, "objectidx", 2),
                     (U, "sortindex", 1000 + low.index(name)), (U, "stringindex", low.index(name) + 1), (U, "stringsetidx", 0)]
            return items, [tuple(sref), (T["COLL"],) + ckey + (0,), (0, 0, 0, 0), (0, 0, 0, 0)]
    return None


def unlike(p, q):
    """How different two colours (L*a*b*) look on a little square: hue first, as a dark plum says "purple" better than a bright pink does."""
    c, d = math.hypot(*p[1:]), math.hypot(*q[1:])
    turn = abs(math.remainder(math.atan2(p[2], p[1]) - math.atan2(q[2], q[1]), 2 * math.pi)) if d >= 6 else math.pi / 2
    return 0.4 * abs(p[0] - q[0]) + 0.4 * abs(c - d) + 2 * min(c, 60.0) * math.sin(turn / 2)


def square_for(src, key, props, icon, colour):
    """(1284) The game's own square nearest `colour` (sRGB) for a new colour of the lipstick or eyeshadow `key`, whose entry's square is `icon`: a made one can't bring a
    square of its own (cc_check takes that for skin tones only), and the one it was made from shows the old colour. From the base game or
    the item's own pack, so a shared one needs nothing more; the item's own when it isn't in SQUARES."""
    if int(key[-8:], 16) not in SQUARES:
        return icon
    near = []
    for inst, rgb in {**SQUARES, **LENT}.items():
        got = src.item("%08x:%08x" % (GAME_GROUP, inst))
        ref = src.square("%08x:%08x" % (GAME_GROUP, inst)) if got and got[1].get("product") in (None, props.get("product")) else None
        if ref:
            near.append((unlike(recolour.lab(colour), recolour.lab(rgb)) + (0 if got[1]["subtype"] == props["subtype"] else 5), inst, ref))   # (its own kind's if as near)
    return min(near)[2] if near else icon


def _average(width, height, rgba):
    """The colour of a make-up's picture where it shows, each texel by how much."""
    tot, acc = 0, [0, 0, 0]
    for k in range(0, width * height * 4, 4 * max(1, width * height // 16384)):
        a = rgba[k + 3]
        tot += a
        for j in range(3):
            acc[j] += rgba[k + j] * a
    return tuple(x // tot for x in acc) if tot else (128, 128, 128)


def iris_weights(src, props, width, height):
    """For an eye colour, how much each texel is iris, from 0 to 1, or None for other kinds. An eye texture holds the
    whole eye (white, iris, pupil, highlights) and the game's eye colours differ only in the iris, so a texel counts
    by how far the game's shown eye colours differ there in colour, not lightness (their pupils are greys of
    different shades): none up to 4 apart in a*b*, all from 16. MakeupError if fewer than two of them can be read at
    this size."""
    if kind_of(props) is None or kind_of(props)["what"] != "eye colour":
        return None
    cache = src.__dict__.setdefault("_iris", {})
    if (width, height) not in cache:
        pics = []
        for _key, (_items, p, refs) in sorted(src.items().items()):
            if kind_of(p) is kind_of(props):
                mat = src.material(refs[0])
                names = recolour._source_textures(mat) if mat else []
                got = src.texture(names[0], max(width, height)) if names else None
                if got and got[:2] == (width, height):
                    pics.append(got[2])
        if len(pics) < 2:
            raise MakeupError("the game's eye colours couldn't be read to find the iris")
        out = bytearray(width * height)
        for q in range(width * height):
            if not pics[0][4 * q + 3]:
                continue
            ab = [recolour.lab(c[4 * q:4 * q + 3])[1:] for c in pics]
            spread = max(((x[0] - y[0]) ** 2 + (x[1] - y[1]) ** 2) ** 0.5 for x in ab for y in ab)
            out[q] = int(min(1.0, max(0.0, (spread - 4.0) / 12.0)) * 255 + 0.5)
        cache[(width, height)] = bytes(out)
    return cache[(width, height)]


def recolour_pixels(width, height, rgba, target, weights=None):
    """recolour.recolour_pixels for make-up: the colour measured over the texels that show (weighted by how much),
    and lightness moved by adding, not scaling: an eyeshadow's texture holds a dark lid line beside its soft colour,
    and scaling from the line's darkness turns the colour white (as scaling black eyeliner leaves it black).
    With weights (iris_weights), only the iris is measured and moved, each texel by its weight, and its lightness
    scaled instead (an iris has no line to lose, and its pupil must stay dark).
    Transparency untouched. (RGBA bytes, the source's mean L*a*b*)."""
    if width * height > recolour.MAX_PIXELS or len(rgba) != width * height * 4:
        raise MakeupError("its texture is larger than the tracker recolours")
    n = width * height
    step = max(1, n // 65536)
    tot, acc = 0.0, [0.0, 0.0, 0.0]
    for q in range(0, n, step):
        a = rgba[4 * q + 3] * (weights[q] / 255.0 if weights is not None else 1.0)
        if rgba[4 * q + 3] >= SEEN and a:
            c = recolour.lab(rgba[4 * q:4 * q + 3])
            tot += a
            for j in range(3):
                acc[j] += c[j] * a
    src = tuple(x / tot for x in acc) if tot else (50.0, 0.0, 0.0)
    tl, ta, tb = recolour.lab(target)
    dl = tl - src[0]
    da, db = ta - src[1], tb - src[2]
    memo = {}
    out = bytearray(rgba)
    for k in range(0, len(rgba), 4):
        wt = 255 if weights is None else weights[k // 4]
        if not rgba[k + 3] or not wt:
            continue       # (a texel that never shows, or isn't iris, keeps the game's bytes)
        c = rgba[k:k + 3]
        got = memo.get(c)
        if got is None:
            L, a, b = recolour.lab(c)
            if weights is None:
                L += dl
                f = 1.0
            else:      # (an iris: lightness scaled, so the pupil and the dark rim stay dark, and less colour in the dark)
                f = min(1.0, L / src[0]) if src[0] > 0 else 1.0
                L = L * tl / src[0] if src[0] > 0 else L + dl
            got = memo[c] = bytes(recolour.rgb((min(100.0, max(0.0, L)), a + da * f, b + db * f)))
        if wt < 255:
            got = bytes((c[j] * (255 - wt) + got[j] * wt + 127) // 255 for j in range(3))
        out[k:k + 3] = got
    return bytes(out), src


def painted(width, height, rgba, recipe, weights=None):
    """The texture painted by the recipe; with weights (an eye colour's iris), only the iris changes, each texel by
    its weight, whatever the recipe lays on."""
    def moved(w_, h_, px, target):
        return recolour_pixels(w_, h_, px, target, weights)
    if recipe["style"] == "even" and not recipe["layer"]:
        return moved(width, height, rgba, recipe["colour"])[0]
    out = paint.paint(width, height, rgba, recipe, paint.rows_map(), moved)
    if weights is None:
        return out
    blend = bytearray(rgba)
    for q, wt in enumerate(weights):
        if wt and rgba[4 * q + 3]:
            k = 4 * q
            blend[k:k + 3] = bytes((rgba[k + j] * (255 - wt) + out[k + j] * wt + 127) // 255 for j in range(3))
    return bytes(blend)


def greyed(width, height, rgba):
    """(2352) A painted beard's or brow's picture as an elder's: its colour greyed as a photo Sim's facial hair is (photo_beard.py's _fhair_worn), light
    and dark kept beside each other. One that's pale and grey already stays."""
    was = _average(width, height, rgba)
    lum = 0.2126 * was[0] + 0.7152 * was[1] + 0.0722 * was[2]
    if lum >= 110 and max(was) - min(was) < 45:
        return rgba
    grey = min(190.0, 96 + 0.45 * lum)
    return recolour_pixels(width, height, rgba, tuple(round(0.15 * v * grey / max(1, max(was)) + 0.85 * grey) for v in was))[0]


def hair_set(src, key):
    """(2352) The game's brows, facial hair or stubble `key` in each hair colour it comes in, [its key first, then the rest]: the game links
    them by one family ID and puts on the one for a Sim's new hair colour, grey at the birthday that makes them an elder. With none to put on
    it takes them off. Just [key] for anything else."""
    got = src.item(key)
    if got is None or got[1].get("hairtone") not in cc_check.HAIR_GUIDS:
        return [key]
    mine, tones = got[1], {got[1]["hairtone"]: key}
    for k, (_items, p, _refs) in sorted(src.items().items()):
        if p.get("family") == mine.get("family") and (p.get("subtype"), p.get("bin")) == (mine["subtype"], mine["bin"]) and p.get("hairtone") in cc_check.HAIR_GUIDS:
            tones.setdefault(p["hairtone"], k)
    return [key] + sorted(k for k in tones.values() if k != key)


def make_all(src, key, target, label, small=False):
    """(2352) make(), in every hair colour the game's item comes in, under one family: the player's look in each, greyed on grey hair unless
    it was started from the grey one."""
    first = make(src, key, target, label, small=small)
    first["one"] = len(first["resources"])   # (a Sim wears one of them at a time)
    for k in hair_set(src, key)[1:]:
        try:
            more = make(src, k, target, label, small=small, family=first["family"], grey=src.item(k)[1]["hairtone"] == HAIR_GREY)
        except MakeupError:
            continue   # (one of the game's own can't be read: the rest are still made)
        first["resources"] += more["resources"]
    return first


def make(src, key, target, label, small=False, pixels=None, family=None, grey=False):
    """The resources of a new colour of the game's make-up `key`, named after `label`: target a colour (sRGB triple)
    or a recipe with one texture. {"resources", "parts", "kind", "name", "what"}; MakeupError if it can't be made.
    pixels (Phase 4b, 2b: a photo Sim's face details): (width, height, RGBA) laid in place of the game's texture,
    at the game texture's own size; target is then ignored. family: the family ID to give it, for one item in several hair colours (in its names too).
    grey: its look as an elder's (greyed)."""
    pl = plan(src, key)
    props = pl["props"]
    if pixels is not None:
        # (2354: with a family of several, the family's too: a set with one colour changed keeps the other pictures, whose names would clash)
        recipes, tag = None, "d%08x%s" % (zlib.crc32(bytes(pixels[2])), family[:6] if family else "")
    else:
        try:
            recipes = paint.recipe_from(target, 1)
        except paint.PaintError as e:
            raise MakeupError(str(e)) from None
        tag = "%02x%02x%02x" % tuple(target) if isinstance(target, (list, tuple)) else "r" + paint.recipe_key(recipes)
        tag += family[:6] if family else ""   # (2352: another hair colour of one made: the same look started from that one is still its own)
    part = str(props.get("name", "")).replace("uuface_", "")
    shown = recolour.slug(part)
    shown = shown if len(re.sub(r"[^a-z0-9]+", "", part.lower())) <= 24 else recolour.slug_kept(part, shown)   # (end plan 1.4)
    base = "s2t_%s_%s_%s%s" % (recolour.slug(label), shown, tag, "_s" if small else "")
    got = src.texture(pl["texture"])
    if got is None:
        raise MakeupError("its texture can't be read from the game")
    tw, th, px = got
    if tw & (tw - 1) or th & (th - 1) or max(tw, th) > cc_check.MAX_TEXTURE:
        raise MakeupError("its texture is a size the tracker doesn't make")
    res = []
    tname, mname = base, base + "_m"
    if pixels is not None:
        if (pixels[0], pixels[1]) != (tw, th) or len(pixels[2]) != tw * th * 4:
            raise MakeupError("its picture isn't the size of the game's")
        levels = recolour.mip_levels(tw, th, bytes(pixels[2]))
    else:
        shows = painted(tw, th, px, recipes[0], iris_weights(src, props, tw, th))
        shows = greyed(tw, th, shows) if grey else shows
        levels = recolour.mip_levels(tw, th, shows)
    if small:
        fmt, levels = paint.dxt_levels(tw, th, levels)
        res.append(w.texture(tname, tw, th, fmt, levels))
    else:
        res.append(w.texture(tname, tw, th, 1, levels))
    mat, tex = pl["material"], pl["texture"]
    mprops = [(k, w.PREFIX + tname if k.startswith("stdMatBase") and k.endswith("TextureName") and v.lower() == tex else v)
              for k, v in mat["props"].items()]
    m = w.material(mname, mat["kind"], mprops, [w.PREFIX + tname if x.lower() == tex else x for x in mat["textures"]],
                   description=w.PREFIX + mname)
    res.append(m)
    inst = zlib.crc32(base.encode()) | 0x80000000
    new = []
    for typ, k, v in pl["items"]:
        if k in DROP:
            continue
        if k == "name":
            v = base
        elif k == "family":
            v = family or str(uuid.uuid5(FAMILY_NS, base))
        elif k == "creator":
            v = cc_check.ZERO_GUID
        new.append((typ, k, v))
    res.append((T["XTOL"], w.GROUP, inst, 0, recolour.cpf_bytes(new)))
    res.append((T["3IDR"], w.GROUP, inst, 0, w.part_list([m[:4]] * len(pl["refs"]))))
    # the catalogue entry: the game's, its list of parts in a short order of its own (text list, collection, the new
    # overlay, the game's picture or none), as the checker wants every slot filled but the icon's
    bitems, brefs = pl["catalogue"]
    bp = recolour.props_of(bitems)
    has = pl["own_catalogue"] and 0 <= bp["iconidx"] < len(brefs) and brefs[bp["iconidx"]][0] == T["IMG"]
    icon = brefs[bp["iconidx"]] if has else (0, 0, 0, 0)
    if pixels is None:
        icon = square_for(src, key, props, icon, _average(tw, th, shows))
    refs = [brefs[bp["stringsetidx"]], brefs[bp["binidx"]], (T["XTOL"], w.GROUP, inst, 0), icon]
    at = {"stringsetidx": 0, "binidx": 1, "objectidx": 2, "iconidx": 3}
    bnew = [(typ, k, cc_check.ZERO_GUID if k == "creatorid" else at.get(k, v)) for typ, k, v in bitems]
    binst = zlib.crc32((base + "_binx").encode()) | 0x80000000
    res.append((T["BINX"], w.GROUP, binst, 0, recolour.cpf_bytes(bnew)))
    res.append((T["3IDR"], w.GROUP, binst, 0, w.part_list(refs)))
    return {"resources": res, "parts": 1, "kind": "makeup", "name": base, "what": pl["kind"]["what"],
            "family": family or str(uuid.uuid5(FAMILY_NS, base))}   # (Phase 4b: a photo Sim can then wear the eye colour made for them)


def previews(src, key, target, size=256):
    """[(0, (width, height, RGBA))]: the item's texture painted by `target`, at most `size` wide. MakeupError."""
    pl = plan(src, key)
    try:
        recipes = paint.recipe_from(target, 1)
    except paint.PaintError as e:
        raise MakeupError(str(e)) from None
    got = src.texture(pl["texture"], size)
    if not got:
        return []
    tw, th, px = got
    return [(0, (tw, th, px if recipes[0] == "keep" else painted(tw, th, px, recipes[0], iris_weights(src, pl["props"], tw, th))))]
