"""(8.47, OUTSTANDING 19) Make for the game: roof coverings and ground paints of the player's own, beside coverings.py's walls and floors,
which passes them here by their kind.

The game keeps each as a catalogue entry that names its textures itself, with no material between (its 26 roofs and 37 ground paints,
22 Dec 2026):
- a roof (0xACA8EA06): a top (512 by 512, all 26), a bump for it (never used: mayusebump is 0 on all 26, so the game's own is named
  again), and an edge, a trim and an underside of 64 by 64, all but the bump DXT1 with every smaller size. Its price is 0, 1 or 5;
- a ground paint (0x4DCADB7E, type terrainPaint): one texture, 256 or 512 square on 56 of 63, DXT1; a brush 3 wide, no price, and what it
  sounds like to walk on. Beside it is another of the same name ending _detail, which the entry doesn't name: the same picture again,
  every point 221 of 255 solid, DXT3 (all 37 have one, 22 Dec 2026). The game lays it over the ground close to, and without one writes
  the missing name on the ground instead.
A made one is the game's entry with its own name, description, GUID and keys, its textures painted by the recipe: a roof's small ones
in the top's own mean colour, so a picture laid on the roof has edges to match. cc_outdoors.check refuses any other form."""
import re

from studio import dbpf_write as w
from studio import paint, recolour

ROOF, GROUND = 0xACA8EA06, 0x4DCADB7E
TYPES = {"roof": ROOF, "terrain": GROUND}
ENTRY_TYPE = {"roof": "roof", "terrain": "terrainPaint"}   # (the entry's own "type")
KINDS = tuple(TYPES)
WORDS = {"roof": "roof covering", "terrain": "ground paint"}
SIZES = {"roof": ((512, 512),), "terrain": ((256, 256), (512, 512))}
SMALL = (64, 64)
DETAIL, SEEN = "_detail", b"\xdd" * 8   # (a DXT3 block's sixteen transparencies, 13 of 15 each)
SMALL_KEYS = ("textureunder", "textureedges", "texturetrim")
MAIN = {"roof": "texturetop", "terrain": "texturetname"}
SOUNDS = ("", "grass", "dirt", "beach", "gravel")
COMMON = ("type", "name", "description", "guid", "cost", "deprecated", "showincatalog", "version", "nicenessmultiplier", "crapscore",
          "resourcerestypeid", "resourcegroupid", "resourceid", "stringsetrestypeid", "stringsetgroupid", "stringsetid")
# The keys of the game's version-2 entries in the game's own order (15 of its roofs, 23 of its ground paints)
KEYS = {"roof": COMMON + ("texturetop", "texturetopbump", "textureunder", "textureedges", "texturetrim", "mayusebump"),
        "terrain": COMMON + ("texturetname", "soundsuffix", "brushwidth")}
NAME = re.compile(r"[a-z0-9_-]{1,80}")


def entry_props(d, t, made=False):
    """{key: value} of a roof or ground paint entry (keys in lower case, "type" as KINDS has it), or None if it isn't one. made: one the
    tracker made, whose texture has its prefix."""
    from studio import cc_check
    try:
        props = {k.lower(): v for k, v in cc_check.read_cpf(d, "catalogue entry").items()}
    except cc_check.Bad:
        return None
    kind = next((k for k, v in TYPES.items() if v == t), None)
    if kind is None or str(props.get("type", "")).lower() != ENTRY_TYPE[kind].lower() or not isinstance(props.get("guid"), int) \
            or not NAME.fullmatch(str(props.get(MAIN[kind], "")).lower().removeprefix(w.PREFIX if made else "")):
        return None
    return dict(props, type=kind)


def _source(src, props, key, size):
    """One of the entry's textures as RGBA at `size`; CoveringError if the game hasn't it."""
    from studio.coverings import CoveringError, _opaque, resample
    name = str(props.get(key, "")).lower()
    got = src.texture(name, max(size)) if NAME.fullmatch(name) else None
    if got is None:
        raise CoveringError("its texture can't be read from the game")
    return _opaque(resample(*got, *size))


def size_of(kind, size):
    from studio.coverings import CoveringError
    if size is None:
        return SIZES[kind][-1]
    size = tuple(size) if isinstance(size, (list, tuple)) else None
    if size not in SIZES[kind]:
        raise CoveringError("that size isn't one the game's %ss use" % WORDS[kind])
    return size


def plan(props, size=None):
    kind = props["type"]
    return {"what": kind, "label": str(props.get("name", "")), "cost": props.get("cost", 0), "subsort": "", "surface": "",
            "size": list(size_of(kind, size)), "sizes": [list(s) for s in SIZES[kind]], "texture": str(props[MAIN[kind]]).lower()}


def _recipe(target):
    from studio.coverings import CoveringError
    try:
        return paint.recipe_from(target, 1)[0]
    except paint.PaintError as e:
        raise CoveringError(str(e)) from None


def previews(src, props, target, size=None, most=256):
    """(width, height, RGBA) of its main texture painted by `target`, at most `most` on a side."""
    from studio.coverings import _opaque
    sz = size_of(props["type"], size)
    f = max(1, max(sz) // most)
    tw, th = sz[0] // f, sz[1] // f
    px, r = _source(src, props, MAIN[props["type"]], (tw, th)), _recipe(target)
    return tw, th, px if r == "keep" else _opaque(recolour.painted(tw, th, px, r, None))


def _mean(px):
    n = len(px) // 4
    return tuple(int(sum(px[k::4]) / n + 0.5) for k in range(3))


def entry_xml(keys, values):
    """A catalogue entry as the game writes one, its keys in this order."""
    from xml.sax.saxutils import escape
    from studio.coverings import TYPE_CODE
    lines = ['<?xml version="1.0" encoding="UTF-8"?>', "<cGZPropertySetString>"]
    for k in keys:
        v = values[k]
        t = "AnyString" if isinstance(v, str) else "AnyFloat32" if isinstance(v, float) else "AnyUint32"
        text = escape(v, {'"': "&quot;", "'": "&apos;"}) if isinstance(v, str) else "%g" % v if isinstance(v, float) else "%d" % v
        lines.append('  <%s key="%s" type="%s">%s</%s>' % (t, k, TYPE_CODE[t], text, t))
    lines.append("</cGZPropertySetString>")
    return ("\n".join(lines) + "\n").encode("utf-8")


def make(src, key, props, target, label, taken, size=None, description="", clash=None):
    """The resources of a new roof covering or ground paint from the game's one with these props, as coverings.make gives them."""
    from studio import coverings
    from studio.coverings import CoveringError
    kind = props["type"]
    sz = size_of(kind, size)
    label, description = coverings._text(label, "name"), coverings._text(description or "", "description", empty=True)
    r = _recipe(target)
    if r == "keep":
        raise CoveringError("there's nothing new to make")
    tag = "%02x%02x%02x" % tuple(target) if isinstance(target, (list, tuple)) else "r" + paint.recipe_key([r])
    parts = [MAIN[kind]] + (list(SMALL_KEYS) if kind == "roof" else [])
    base = _free_name("s2t_%s_%s_%s%s_%d" % (recolour.slug(label), kind, key, tag, sz[0]), [""] + ["_%s" % k[7:] for k in parts[1:]] + ([DETAIL] if kind == "terrain" else []), clash, TYPES[kind])
    res, names, tint = [], {}, None
    for n, k in enumerate(parts):
        at = sz if not n else SMALL
        px = _source(src, props, k, at)
        px = coverings._opaque(recolour.painted(*at, px, r if not n else {"style": "even", "colour": tint, "second": tint, "amount": 50, "layer": None}, None))
        tint = _mean(px) if not n else tint
        fmt, levels = paint.dxt_levels(*at, recolour.mip_levels(*at, px))
        if fmt != 4:
            raise CoveringError("its texture couldn't be made solid")
        tname = base + ("_%s" % k[7:] if n else "")
        names[k] = w.PREFIX + tname
        res.append(w.texture(tname, *at, fmt, levels))
        if kind == "terrain":
            res.append(w.texture(tname + DETAIL, *at, 5, [b"".join(SEEN + lv[k:k + 8] for k in range(0, len(lv), 8)) for lv in levels]))
    guid, inst = coverings.free_guid(base, taken), coverings.entry_instance(base)
    cost = props.get("cost", 0) if kind == "roof" and props.get("cost", 0) in (0, 1, 5) else 0
    sound = str(props.get("soundsuffix", "")).lower()
    values = {"type": ENTRY_TYPE[kind], "name": label, "description": description, "guid": guid, "cost": cost, "deprecated": 0, "showincatalog": 1, "version": 2,
              "nicenessmultiplier": 1.0, "crapscore": 0.0, "resourcerestypeid": TYPES[kind], "resourcegroupid": w.GROUP, "resourceid": inst,
              "stringsetrestypeid": coverings.STRINGSET, "stringsetgroupid": w.GROUP, "stringsetid": inst, "texturetopbump": str(props.get("texturetopbump", "")),
              "mayusebump": 0, "soundsuffix": sound if sound in SOUNDS else "grass", "brushwidth": 3, **names}
    res.append((TYPES[kind], w.GROUP, inst, 0, entry_xml(KEYS[kind], values)))
    res.append((coverings.STRINGSET, w.GROUP, inst, 0, w.text_list([(1, label, ""), (1, description, ""), (1, str(cost), "")])))
    return {"resources": res, "name": base, "guid": guid, "what": kind}


def _free_name(base, ends, clash, kind):
    """coverings.free_name for a name with several textures and an entry of type `kind`."""
    from studio import cc_check, coverings
    t = cc_check.T["TXTR"]
    for n in range(1, coverings.NAME_TRIES + 1):
        b = base if n == 1 else "%s_%d" % (base, n)
        if clash is None or not any(clash(t, w.key(b + e + "_txtr", t)[2]) for e in ends) and not coverings.entry_taken(b, kind, clash):
            return b
    raise coverings.CoveringError("its names clash with things already in your game or Downloads folder")
