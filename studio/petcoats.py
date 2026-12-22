"""(8.47, OUTSTANDING 20) New coat colours for dogs and cats, for Make for the game.

A pet's coat, from the game's own files (22 Dec 2026): its description holds up to 16 layers, each a colour (coattexN), a marking (coatmaskN)
and how strongly it shows (coatmaskamtN). Both are families of texture overlays (XTOL), one for each part of the body and kind of fur: 21 for a
dog's coat, 10 for a cat's. A marking (subtype 12) is a grey mask, and takes whichever colour it's given; a colour (subtype 10) is a picture of
fur. So a new colour is what's worth making: it's offered for the whole coat and for every marking.

One is the game's own coat colour with every picture painted, made as makeup.py makes a make-up: the overlays keep all the game's values but
their names, family and maker, each has a material of its own and a copy of its catalogue entry. cc_pets.py is the checker's side."""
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
ANIMALS = {6: "dogs", 8: "cats"}
COAT = 10                 # (the overlays' subtype for a coat colour)
FAMILY_NS = uuid.UUID("5b1f5b8e-6f0e-4b0c-9a35-7f3c0f0a9d21")


class PetError(ValueError):
    """Why a coat couldn't be made, as a plain phrase."""


class GameSource(makeup.GameSource):
    """The game's coat colours, from the same packages as its make-up."""

    def coats(self):
        """{key (the body's overlay with smooth fur): {"name", "animal", "parts": [(key, property items, props, list of parts)]}} of the coat colours
        Create-a-Pet shows, every overlay of each listed there."""
        if getattr(self, "_coats", None) is None:
            import dbpf
            got = {}
            for path in makeup.skins_files(self.install):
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
                        refs = makeup.game_refs(pk.data(lists[e[1:3]]))
                    except (recolour.RecolourError, cc_check.Bad, struct.error, ValueError, UnicodeDecodeError, ElementTree.ParseError):
                        continue
                    p = recolour.props_of(items)
                    if p.get("species") in ANIMALS and p.get("subtype") == COAT and p.get("flags") == 0 and len(set(refs)) == 1 and refs[0][0] == T["TXMT"]:
                        got.setdefault((p["species"], p["family"]), {})["%08x:%08x" % e[1:3]] = (items, p, refs)
            out = {}
            for (species, _family), parts in got.items():
                first = next((k for k, v in sorted(parts.items()) if re.match(r"[df]ubodysm_c", str(v[1]["name"]).lower())), None)
                if first and all(self.catalogue(k) for k in parts):
                    out[first] = {"name": str(parts[first][1]["name"]).lower().split("_c", 1)[1], "animal": ANIMALS[species],
                                  "parts": [(k, *parts[k]) for k in sorted(parts, key=lambda k: (k != first, parts[k][1]["name"]))]}
            self._coats = out
        return self._coats


def _pictures(src, coat):
    """[(overlay's key, items, list of parts, material, texture name)] of a coat, or PetError."""
    out = []
    for key, items, _props, refs in coat["parts"]:
        mat = src.material(refs[0])
        names = recolour._source_textures(mat) if mat else []
        if not names or mat["textures"] and [x.lower() for x in mat["textures"]] != names:
            raise PetError("one of its materials isn't one the tracker recolours")
        out.append((key, items, refs, mat, names[0]))
    return out


def plan(src, key):
    coat = src.coats().get(key)
    if coat is None:
        raise PetError("the tracker can't find that coat in the game")
    return dict(coat, pictures=_pictures(src, coat))


def fur(src, animal, part, width, height):
    """How much of each texel of a part's picture is fur (0 to 255), or None when the game's coats can't be compared: their pictures of one part
    differ only in the fur, and hold the same tongue, teeth, paw pads and eyes. part: an overlay's name without its colour ("dubodysm")."""
    cache = src.__dict__.setdefault("_fur", {})
    if (animal, part, width, height) not in cache:
        pics = []
        for coat in src.coats().values():
            if coat["animal"] == animal and len(pics) < 6:   # (six are plenty: black, white and red among them or not)
                for _key, _items, p, refs in coat["parts"]:
                    if str(p["name"]).lower().rsplit("_c", 1)[0] == part:
                        mat = src.material(refs[0])
                        names = recolour._source_textures(mat) if mat else []
                        got = src.texture(names[0], max(width, height)) if names else None
                        if got and got[:2] == (width, height):
                            pics.append(got[2])
        out = None
        if len(pics) >= 3:
            out = bytearray(width * height)
            for q in range(width * height):
                spread = sum(max(c[4 * q + k] for c in pics) - min(c[4 * q + k] for c in pics) for k in range(3))
                out[q] = 255 if spread >= 60 else 0 if spread <= 15 else int((spread - 15) * 255 / 45)
            out = bytes(out)
        cache[(animal, part, width, height)] = out
    return cache[(animal, part, width, height)]


def _part(items):
    return str(recolour.props_of(items)["name"]).lower().rsplit("_c", 1)[0]


def _painted(src, animal, items, tw, th, px, recipe):
    return makeup.painted(tw, th, px, recipe, fur(src, animal, _part(items), tw, th))


def _recipe(target):
    try:
        return paint.recipe_from(target, 1)[0]
    except paint.PaintError as e:
        raise PetError(str(e)) from None


def make(src, key, target, label, small=True, clash=None):
    """The resources of a new coat colour from the game's coat `key`: {"resources", "parts" (overlays), "kind": "petcoat", "name", "what",
    "family"}. target: a colour (sRGB triple) or a recipe with one texture, used on every part. clash(type, instance): whether the game or Downloads
    has it already (World.clash): the name steps to the next that has none. PetError if it can't be made."""
    pl = plan(src, key)
    recipe = _recipe(target)
    tag = "%02x%02x%02x" % tuple(target) if isinstance(target, (list, tuple)) else "r" + paint.recipe_key([recipe])
    base = "s2t_%s_%s_%s%s" % (recolour.slug(label), recolour.slug(pl["name"]), tag, "_s" if small else "")
    short = lambda items: re.sub(r"[^a-z0-9]+", "", str(recolour.props_of(items)["name"]).lower().split("_c")[0])   # noqa: E731
    if clash is not None:
        ids = lambda b: [(t, cc_check.name_key("%s%s_%s%s" % (w.PREFIX, b, short(p[1]), end), t)[1]) for p in pl["pictures"] for t, end in ((T["TXTR"], "_txtr"), (T["TXMT"], "_m_txmt"))]   # noqa: E731
        base = next((b for b in [base] + ["%sn%d" % (base, n) for n in range(2, 12)] if not any(clash(t, i) for t, i in ids(b))), base)
    family, res, made = str(uuid.uuid5(FAMILY_NS, base + pl["animal"])), [], {}
    for okey, items, refs, mat, tex in pl["pictures"]:
        name = "%s_%s" % (base, short(items))
        if tex not in made:
            got = src.texture(tex)
            if got is None:
                raise PetError("one of its pictures can't be read from the game")
            tw, th, px = got
            if tw & (tw - 1) or th & (th - 1) or max(tw, th) > cc_check.MAX_TEXTURE:
                raise PetError("one of its pictures is a size the tracker doesn't make")
            levels, fmt = recolour.mip_levels(tw, th, _painted(src, pl["animal"], items, tw, th, px, recipe)), 1
            if small:
                fmt, levels = paint.dxt_levels(tw, th, levels)
            made[tex] = name
            res.append(w.texture(name, tw, th, fmt, levels))
        mine = made[tex]
        mprops = [(k, w.PREFIX + mine if k.startswith("stdMatBase") and k.endswith("TextureName") and v.lower() == tex else v) for k, v in mat["props"].items()]
        m = w.material(name + "_m", mat["kind"], mprops, [w.PREFIX + mine if x.lower() == tex else x for x in mat["textures"]], description=w.PREFIX + name + "_m")
        res.append(m)
        inst = zlib.crc32(name.encode()) | 0x80000000
        new = [(typ, k, name if k == "name" else family if k == "family" else cc_check.ZERO_GUID if k == "creator" else v) for typ, k, v in items if k not in makeup.DROP]
        res += [(T["XTOL"], w.GROUP, inst, 0, recolour.cpf_bytes(new)), (T["3IDR"], w.GROUP, inst, 0, w.part_list([m[:4]] * len(refs)))]
        bitems, brefs = src.catalogue(okey)
        bp = recolour.props_of(bitems)
        icon = brefs[bp["iconidx"]] if 0 <= bp["iconidx"] < len(brefs) and brefs[bp["iconidx"]][0] == T["IMG"] else (0, 0, 0, 0)
        at = {"stringsetidx": 0, "binidx": 1, "objectidx": 2, "iconidx": 3}
        binst = zlib.crc32((name + "_binx").encode()) | 0x80000000
        res += [(T["BINX"], w.GROUP, binst, 0, recolour.cpf_bytes([(typ, k, cc_check.ZERO_GUID if k == "creatorid" else at.get(k, v)) for typ, k, v in bitems])),
                (T["3IDR"], w.GROUP, binst, 0, w.part_list([brefs[bp["stringsetidx"]], brefs[bp["binidx"]], (T["XTOL"], w.GROUP, inst, 0), icon]))]
    return {"resources": res, "parts": len(pl["pictures"]), "kind": "petcoat", "name": base, "what": "coat for " + pl["animal"], "family": family}


def previews(src, key, target, size=256):
    """[(0, (width, height, RGBA))]: the body's picture painted by `target`."""
    pl = plan(src, key)
    recipe = _recipe(target)
    got = src.texture(pl["pictures"][0][4], size)
    if not got:
        return []
    tw, th, px = got
    return [(0, (tw, th, px if recipe == "keep" else _painted(src, pl["animal"], pl["pictures"][0][1], tw, th, px, recipe)))]
