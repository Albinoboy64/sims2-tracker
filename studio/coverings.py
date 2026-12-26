"""Make for the game (Phase 6 extra): walls and floors of the player's own, from a picture or in new colours.

The game keeps a wall or floor covering as three things (docs/research/build-mode-formats.md section 1, research r11):
- a catalogue entry: a property set (0xCCA8E925) with "type" wall or floor, its name, price, GUID, material, sort,
  footstep sound and the keys naming itself (resource...) and its text list (stringset...);
- a material (TXMT) named after the entry's "material" plus _txmt: "Wallpaper", "StandardMaterial", "WallpaperBump" or
  "BaseTextureMaterial" for walls, "Floor" for floors, naming one texture;
- a texture (TXTR): walls 256 by 512 on most (1,479 of 1,517), floors square from 256 to 1,024, DXT1.
The game draws and keeps each covering's catalogue picture itself (r11 Q3), so none is made here.

A covering made here starts from one of the game's own of the same kind:
- the texture: the game's, painted by a recipe (paint.py) as other colours are, or the player's picture laid over it
  as a layer (the page fits it to the texture's size), at a size the player picks: walls 256 by 512 or 512 by 1,024,
  floors 256, 512 or 1,024 square (r11 Q10), always DXT1 with every smaller size;
- the material: the game's, the same in every way but its texture;
- the catalogue entry: the game's keys and values in the game's order, but its own name, description, price, GUID,
  material, file name and the keys naming itself and its text list;
- a text list (STR#) with the name, the description and the price, as the game's (one language: English).
The GUID is new: the owner said yes to new GUIDs for made walls, floors and copied furniture (13 Dec 2026, r11 Q1),
each checked against every covering and object GUID in the game and Downloads, recorded, and removed by Undo.
cc_check.check_covering refuses any other form. Coverings wait for their in-game test (Phase 6's sitting: listed in
Build mode, priced, drawn, picture made) before Put in the game is switched on (studio_server.COVERINGS_IN_GAME)."""
import os
import re
import struct
import zlib
from xml.sax.saxutils import escape

from studio import cc_check
from studio import dbpf_write as w
from studio import fences, outdoors
from studio import paint
from studio import recolour

T = cc_check.T
COVER = cc_check.T["COVER"]
KINDS = ("wall", "floor")
SIZES = {"wall": ((256, 512), (512, 1024)), "floor": ((256, 256), (512, 512), (1024, 1024))}
MATERIAL_KINDS = {"wall": ("Wallpaper", "StandardMaterial", "WallpaperBump", "BaseTextureMaterial"), "floor": ("Floor",)}
COST = (1, 500)           # (Simoleons a wall section or floor tile: the game's are 1 to 30, a few more)
STRINGSET = 0x53545223
TEXT_MAX = 200            # (letters in a made covering's name or description)
GUID_TRIES = 64
NAME = re.compile(r"[a-z0-9_]{1,80}")
# The keys of the game's version-2 catalogue entries, in the game's own order (2,128 of its 2,329 coverings; the 201
# older version-1 ones lack the last two, and a made one is always version 2)
ENTRY_KEYS = ("type", "name", "description", "guid", "cost", "deprecated", "showincatalog", "version",
              "nicenessmultiplier", "crapscore", "resourcerestypeid", "resourcegroupid", "resourceid",
              "stringsetrestypeid", "stringsetgroupid", "stringsetid", "material", "subsort", "surfacetype",
              "routingcost", "brightness", "filename")
UINT, FLOAT, TEXT = "AnyUint32", "AnyFloat32", "AnyString"
ENTRY_KIND = {"type": TEXT, "name": TEXT, "description": TEXT, "guid": UINT, "cost": UINT, "deprecated": UINT,
              "showincatalog": UINT, "version": UINT, "nicenessmultiplier": FLOAT, "crapscore": FLOAT,
              "resourcerestypeid": UINT, "resourcegroupid": UINT, "resourceid": UINT, "stringsetrestypeid": UINT,
              "stringsetgroupid": UINT, "stringsetid": UINT, "material": TEXT, "subsort": TEXT, "surfacetype": TEXT,
              "routingcost": FLOAT, "brightness": UINT, "filename": TEXT}
TYPE_CODE = {TEXT: "0x0b8bea18", UINT: "0xeb61e4f7", FLOAT: "0xabc78708"}
SUBSORTS = {"wall": ("wallpaper", "paint", "paneling", "poured", "siding", "brick", "tile", "masonry", "other"),
            "floor": ("carpet", "tile", "stone", "lino", "brick", "wood", "other", "poured")}
SURFACES = ("", "cpet", "marble", "cment", "lino", "wood", "grass", "gravel", "wdeck")


class CoveringError(Exception):
    """Why a wall or floor couldn't be made, in the player's words."""


def entry_props(d):
    """{key: value} of a catalogue entry (XML or binary), keys in lower case, or None if it isn't a wall or floor."""
    try:
        props = cc_check.read_cpf(d, "catalogue entry")
    except cc_check.Bad:
        return None
    props = {k.lower(): v for k, v in props.items()}
    if str(props.get("type", "")).lower() not in KINDS or not isinstance(props.get("guid"), int):
        return None
    return props


def catalogue_files(install):
    """The packages of an install that hold the game's catalogue entries (each pack's Catalog folders), in order."""
    import glob
    out = []
    for pack in sorted(os.listdir(install)) if os.path.isdir(install) else ():
        cat = os.path.join(install, pack, "TSData", "Res", "Catalog")
        out += sorted(glob.glob(os.path.join(glob.escape(cat), "*", "*.package")))
    return out


class GameSource:
    """The game's walls and floors: catalogue entries from its Catalog packages, materials and textures from 3D
    faces' index (face3d.Planner._obj_res and its texture store), as furniture.GameSource reads them."""

    def __init__(self, planner, files):
        self.planner = planner
        self._files = list(files)
        self._items = None

    def items(self):
        """{key ("%08x" of its GUID): props} of every wall and floor the game shows in its catalogue."""
        if self._items is None:
            import dbpf
            out = {}
            for path in self._files:
                try:
                    pk = dbpf.Package(path)
                except (OSError, ValueError):
                    continue
                for e in [e for t in (COVER, outdoors.ROOF, outdoors.GROUND, fences.FENCE) for e in pk.of_type(t)]:
                    try:
                        props = entry_props(pk.data(e)) if e[0] == COVER else fences.entry_props(pk.data(e)) if e[0] == fences.FENCE else outdoors.entry_props(pk.data(e), e[0])
                    except (ValueError, struct.error):
                        continue
                    if props and props.get("showincatalog", 1) and not props.get("deprecated", 0) \
                            and (e[0] != COVER or NAME.fullmatch(str(props.get("material", "")).lower())):
                        out.setdefault("%08x" % props["guid"], props)
            self._items = out
        return self._items

    def material(self, name):
        return self.planner._obj_res("txmt", name.lower() + "_txmt")

    def _ground(self, key):
        """(8.47) A ground texture's bytes by its name: the game keeps them in Textures.package beside the 3D files, which the 3D faces'
        index doesn't read."""
        import ccscan
        import dbpf
        import glob
        if self.__dict__.get("_grounds") is None:
            found = {}
            for res in sorted({os.path.dirname(os.path.dirname(os.path.dirname(f))) for f in self._files}):
                for path in sorted(glob.glob(os.path.join(glob.escape(res), "*3D", "Textures.package"))):
                    try:
                        pk = dbpf.Package(path)
                        found.update({(e[0], e[2], e[3]): (pk, e) for t in (T["TXTR"], T["LIFO"]) for e in pk.of_type(t)})   # (LIFO: its largest size)
                    except (OSError, ValueError):
                        continue
            self._grounds = found
        name = key.lower().encode("latin1", "replace")   # (a largest size is numbered by its name as a texture is)
        at = self._grounds.get((T["LIFO"] if name.endswith(b"_lifo") else T["TXTR"], ccscan.crc24(name) | 0xFF000000, ccscan.crc32_mpeg2(name)))
        try:
            return at[0].data(at[1]) if at else None
        except (OSError, ValueError, dbpf.Damaged):
            return None

    def model(self, name):   # (8.47: a fence's)
        return self.planner._obj_res("cres", name.lower() + "_cres")

    def linked(self, kind, key):   # (what a model's link names)
        have = self.planner._objects()[kind]
        got = self.__dict__.get("_by_key")
        if got is None or got[0] is not have:
            import ccscan
            got = self._by_key = (have, {ccscan.name_key(n, key[0])[1:]: n for n in have})
        name = got[1].get(tuple(key[2:]))
        return self.planner._obj_res(kind, name) if name else None

    def texture(self, name, want=1024):
        got = self.planner.tex._load(name, want, decode=True, get=lambda key: self.planner._obj_res("txtr", key) or self._ground(key))
        return got if got and got[0] * got[1] * 4 == len(got[2]) else None


def kind_of(props):
    return str(props.get("type", "")).lower()


def _outdoors(src, key):
    """(8.47) Whether `key` is a roof covering or a ground paint, which outdoors.py makes."""
    return isinstance(key, str) and kind_of(src.items().get(key) or {}) in outdoors.KINDS


def _fence(src, key):
    return isinstance(key, str) and kind_of(src.items().get(key) or {}) == "fence"


def _start(src, key):
    """(props, material block, texture name) of the game's covering `key`."""
    if not isinstance(key, str) or not re.fullmatch(r"[0-9a-f]{8}", key):
        raise CoveringError("the tracker can't find that wall or floor in the game")
    props = src.items().get(key)
    if props is None or kind_of(props) not in MATERIAL_KINDS or not props.get("material"):   # (plan 203: items() has roofs, fences and ground paints too)
        raise CoveringError("the tracker can't find that wall or floor in the game")
    d = src.material(str(props["material"]))
    if not d:
        raise CoveringError("its material isn't in the game")
    try:
        mat = cc_check.read_rcol(d, T["TXMT"])["block"]
    except cc_check.Bad:
        raise CoveringError("its material is a kind the tracker doesn't make") from None
    if mat["kind"] not in MATERIAL_KINDS[kind_of(props)]:
        raise CoveringError("its material is a kind the tracker doesn't make")
    tex = str(mat["props"].get("stdMatBaseTextureName", "")).lower()
    if not tex or tex in ("null", "none"):
        raise CoveringError("it has no texture to start from")
    return props, mat, tex


def colour_of(src, key, want=16):
    """(Phase 6 stage 7) The covering's mean colour in L*a*b*, from its texture's smallest picture of at least `want`
    pixels a side; None when it can't be read."""
    from studio import recolour
    try:
        _, _, tex = _start(src, key)
    except CoveringError:
        return None
    got = src.texture(tex, want)
    if got is None:
        return None
    return recolour.mean_lab(*got)


def nearest(labs, colour, most=5):
    """The keys of `labs` ({key: L*a*b*}) nearest an sRGB colour, nearest first (plain distance in L*a*b*)."""
    from studio import recolour
    want = recolour.lab(colour)
    return sorted(labs, key=lambda k: (sum((p - q) ** 2 for p, q in zip(labs[k], want)), k))[:most]


def _size(kind, size):
    sizes = SIZES[kind]
    if size is None:
        return sizes[0]
    size = tuple(size) if isinstance(size, (list, tuple)) else None
    if size not in sizes:
        raise CoveringError("that size isn't one the game's %ss use" % kind)
    return size


def plan(src, key, size=None):
    """What the page needs: {"what", "label", "cost", "subsort", "surface", "size", "sizes", "texture"}."""
    if _fence(src, key):
        return fences.plan(src, key)
    if _outdoors(src, key):
        return outdoors.plan(src.items()[key], size)
    props, mat, tex = _start(src, key)
    kind = kind_of(props)
    sz = _size(kind, size)
    return {"what": kind, "label": str(props.get("name", "")), "cost": props.get("cost", 0),
            "subsort": str(props.get("subsort", "")), "surface": str(props.get("surfacetype", "")),
            "size": list(sz), "sizes": [list(s) for s in SIZES[kind]], "texture": tex}


def resample(width, height, rgba, w_, h_):
    """A texture's RGBA at another size: box average down, bilinear up (rows top first)."""
    if (width, height) == (w_, h_):
        return rgba
    out = bytearray(w_ * h_ * 4)
    for y in range(h_):
        fy = (y + 0.5) * height / h_ - 0.5
        y0 = min(height - 1, max(0, int(fy // 1)))
        y1, ty = min(height - 1, y0 + 1), min(1.0, max(0.0, fy - y0))
        for x in range(w_):
            fx = (x + 0.5) * width / w_ - 0.5
            x0 = min(width - 1, max(0, int(fx // 1)))
            x1, tx = min(width - 1, x0 + 1), min(1.0, max(0.0, fx - x0))
            q = 4 * (y * w_ + x)
            for j in range(4):
                a = rgba[4 * (y0 * width + x0) + j] * (1 - tx) + rgba[4 * (y0 * width + x1) + j] * tx
                b = rgba[4 * (y1 * width + x0) + j] * (1 - tx) + rgba[4 * (y1 * width + x1) + j] * tx
                out[q + j] = int(a * (1 - ty) + b * ty + 0.5)
    return bytes(out)


def _texture_at(src, tex, sz):
    got = src.texture(tex, max(sz))
    if got is None:
        raise CoveringError("its texture can't be read from the game")
    tw, th, px = got
    return resample(tw, th, px, *sz)


def _opaque(px):
    b = bytearray(px)
    b[3::4] = b"\xff" * (len(b) // 4)
    return bytes(b)


def _text(v, what, empty=False):
    if not isinstance(v, str):
        raise CoveringError("its %s isn't text" % what)
    from studio.plaintext import game_text
    v = re.sub(r"\s+", " ", game_text(v)).strip()[:TEXT_MAX]
    if not v and not empty:
        raise CoveringError("it needs a %s" % what)
    return v


def free_guid(seed, taken):
    """A covering GUID not in `taken` (the game's and Downloads' covering and object GUIDs, and the tracker's own),
    from `seed` (a made covering's name): the same name gives the same GUID while it's free. CoveringError if none."""
    g = zlib.crc32(seed.encode("latin1")) & 0xFFFFFFFF
    for k in range(GUID_TRIES):
        cand = (g + k * 0x9E3779B1) & 0xFFFFFFFF
        if cand not in taken and cand not in (0, 0xFFFFFFFF) and cand & 0xFF000000 != 0xFF000000:
            return cand
    raise CoveringError("no free GUID could be found for it")


def entry_xml(values):
    """A catalogue entry as the game writes its own: XML, the keys in ENTRY_KEYS' order, each of the game's kinds."""
    lines = ['<?xml version="1.0" encoding="UTF-8"?>', "<cGZPropertySetString>"]
    for k in ENTRY_KEYS:
        kind, v = ENTRY_KIND[k], values[k]
        if kind == FLOAT:
            text = ("%g" % v) if v != int(v) else "%d" % int(v)
        elif kind == UINT:
            text = "%d" % v
        else:
            text = escape(v, {'"': "&quot;", "'": "&apos;"})
        lines.append('  <%s key="%s" type="%s">%s</%s>' % (kind, k, TYPE_CODE[kind], text, kind))
    lines.append("</cGZPropertySetString>")
    return ("\n".join(lines) + "\n").encode("utf-8")


def make(src, key, target, label, taken, size=None, cost=None, description="", subsort=None, clash=None):
    """The resources of a new wall or floor starting from the game's covering `key`, painted by `target` (a colour or
    a recipe, paint.recipe_from with one texture), named `label`. taken: the GUIDs it mustn't use; clash: the
    world's clash(type, instance), to step past a name the game or Downloads already uses (see free_name).
    {"resources", "name", "guid", "what"}; CoveringError if it can't be made."""
    if _fence(src, key):
        return fences.make(src, key, target, label, taken, description, clash)
    if _outdoors(src, key):
        return outdoors.make(src, key, src.items()[key], target, label, taken, size, description, clash)
    props, mat, tex = _start(src, key)
    kind = kind_of(props)
    sz = _size(kind, size)
    label = _text(label, "name")
    description = _text(description or "", "description", empty=True)
    price = props.get("cost", 1) if cost is None else cost
    if type(price) is not int or not COST[0] <= price <= COST[1]:
        raise CoveringError("its price must be from §%d to §%d" % COST)
    sub = str(props.get("subsort", "other")).lower() if subsort is None else subsort
    if sub not in SUBSORTS[kind]:
        raise CoveringError("that sort isn't one the game's %ss use" % kind)
    surface = str(props.get("surfacetype", "")).lower() if kind == "floor" else ""
    if surface not in SURFACES:
        surface = "" if kind == "wall" else "wood"
    try:
        recipes = paint.recipe_from(target, 1)
    except paint.PaintError as e:
        raise CoveringError(str(e)) from None
    if recipes[0] == "keep":
        raise CoveringError("there's nothing new to make")
    tag = "%02x%02x%02x" % tuple(target) if isinstance(target, (list, tuple)) else "r" + paint.recipe_key(recipes)
    base = free_name("s2t_%s_%s_%s%s_%dx%d" % (recolour.slug(label), kind, key, tag, sz[0], sz[1]), clash)
    tw, th = sz
    px = _opaque(recolour.painted(tw, th, _texture_at(src, tex, sz), recipes[0], None))
    fmt, levels = paint.dxt_levels(tw, th, recolour.mip_levels(tw, th, px))
    if fmt != 4:
        raise CoveringError("its texture couldn't be made solid")
    tname, mname = base, base + "_m"
    res = [w.texture(tname, tw, th, fmt, levels)]
    mprops = [(k, w.PREFIX + tname if k.startswith("stdMatBase") and k.endswith("TextureName") and str(v).lower() == tex else v)
              for k, v in mat["props"].items()]
    texs = [w.PREFIX + tname if str(x).lower() == tex else x for x in mat["textures"]]
    res.append(w.material(mname, mat["kind"], mprops, texs, description=w.PREFIX + mname))
    guid = free_guid(base, taken)
    inst = entry_instance(base)
    values = {"type": kind, "name": label, "description": description, "guid": guid, "cost": price,
              "deprecated": 0, "showincatalog": 1, "version": 2, "nicenessmultiplier": 1.0, "crapscore": 0.0,
              "resourcerestypeid": COVER, "resourcegroupid": w.GROUP, "resourceid": inst,
              "stringsetrestypeid": STRINGSET, "stringsetgroupid": w.GROUP, "stringsetid": inst,
              "material": w.PREFIX + mname, "subsort": sub, "surfacetype": surface,
              "routingcost": float(props.get("routingcost", 0.0 if kind == "wall" else 1.0)) if kind == "floor" else 0.0,
              "brightness": 5, "filename": base}
    res.append((COVER, w.GROUP, inst, 0, entry_xml(values)))
    res.append((STRINGSET, w.GROUP, inst, 0, w.text_list([(1, label, ""), (1, description, ""), (1, str(price), "")])))
    return {"resources": res, "name": base, "guid": guid, "what": kind}


NAME_TRIES = 9


def free_name(base, clash):
    """`base`, or the first of base_2, base_3... whose texture, material and catalogue numbers nothing in the game or
    Downloads has. The game numbers its own textures by the same 24-bit hash of the name (24,997 of them on the Legacy copy),
    so about one name in 300 lands on one. CoveringError after NAME_TRIES."""
    if clash is None:
        return base
    for n in range(1, NAME_TRIES + 1):
        b = base if n == 1 else "%s_%d" % (base, n)
        if not any(clash(t, w.key(nm + cc_check.RCOL_TYPES[t][1], t)[2])
                   for t, nm in ((cc_check.T["TXTR"], b), (cc_check.T["TXMT"], b + "_m"))) \
                and not entry_taken(b, COVER, clash):
            return b
    raise CoveringError("its names clash with things already in your game or Downloads folder")


def entry_instance(base):
    """A made covering's entry and text list instance: the CRC-24 of its name or 0xFF000000, as the tracker's other
    made instances are (never one of the game's, which are below 0xFF000000)."""
    import ccscan
    return ccscan.crc24(base.encode("latin1")) | 0xFF000000


def entry_taken(base, kind, clash):
    """Whether something in the game or Downloads has the number of its catalogue entry (of type `kind`) or text list."""
    return any(clash(t, entry_instance(base)) for t in (kind, STRINGSET))


def previews(src, key, target, size=None, most=256):
    """(width, height, RGBA) of the covering painted by `target`, at most `most` on its longer side."""
    if _outdoors(src, key):
        return outdoors.previews(src, src.items()[key], target, size, most)
    props, mat, tex = _start(src, key)
    sz = _size(kind_of(props), size)
    f = max(1, max(sz) // most)
    tw, th = sz[0] // f, sz[1] // f
    try:
        recipes = paint.recipe_from(target, 1)
    except paint.PaintError as e:
        raise CoveringError(str(e)) from None
    px = _texture_at(src, tex, (tw, th))
    return tw, th, _opaque(px if recipes[0] == "keep" else recolour.painted(tw, th, px, recipes[0], None))
