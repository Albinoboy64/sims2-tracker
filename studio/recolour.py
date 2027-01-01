"""Studio 0.77: recolours of the game's own hairstyles and clothes (plan I5 and mod tools 12b).

A recolour is the game's own part in a new colour. Nothing of the game's is copied or replaced: the new part names
the game's own model and shape (by their IDs, as Body Shop's recolours do) and brings only a new texture and the
materials that use it. Per part of the game's (STUDIO_DATA.md section 18, cc_formats.json "recolour_minimum"):
- a Create-a-Sim part (GZPS) with the game's part's every property, but its own name and a new family ID shared by
  the whole recolour, so a Sim who grows up keeps it where it has a part for the new age;
- its list of parts (3IDR, the same ID) as the game's, with each material swapped for the new one;
- a new material (TXMT) per material of the game's that the part lists, the same in every way but the texture;
- a new texture (TXTR) per texture those materials name, recoloured (32-bit, every size made here);
- a catalogue entry (BINX) and its list of parts, as the game's own entry for that part (in its globalcatbin
  package) but naming the new part: Create-a-Sim lists a part only through one (seen in the Legacy game, 10 Dec,
  where a recolour without one wasn't listed).

A hair recolour covers the picked hairstyle in its colour at every age the game gives it that colour (its family
and hair colour), and is put in the hair colour nearest the new one, so Create-a-Sim lists it with that colour
and the Sim's children inherit that colour (cc_formats.json "hair_binning"). Clothes cover the one part picked.
Everything goes through dbpf_write (names, layout) and is checked by cc_check before and after saving."""
import math
import re
import struct
import uuid
import zlib
from xml.etree import ElementTree

from studio import cc_check
from studio import dbpf_write as w
from studio import garments
from studio import paint

T = cc_check.T
CPF_MAGIC = b"\xe0\x50\xe7\xcb"
CPF_TYPES = {"AnyString": 0x0B8BEA18, "AnyUint32": 0xEB61E4F7, "AnySint32": 0x0C264712, "AnyBoolean": 0xCBA908E1,
             "AnyFloat32": 0xABC78708}
HAIRTONES = {"black": 1, "brown": 2, "blond": 3, "red": 4, "grey": 5}
# the game's five hair colours, mean lightness and colour (L*a*b*) of their textures (scene.js GAME_HAIR_LAB, from
# hair_eye_colours.json): a recolour is put in the nearest
HAIR_LAB = {"black": (5.6, 0.1, 0.0), "blond": (39.2, 4.1, 22.2), "brown": (9.6, 6.4, 6.3), "grey": (44.4, 1.9, 1.0),
            "red": (16.2, 20.5, 21.5)}
SAME_COLOUR = 6.0   # (how near a colour is to the one its hair opened with to count as the same: about what an eye can tell apart)
OUTFITS = {1: "hair", 4: "top", 8: "body", 16: "bottom"}   # (the kinds a recolour is made for: not faces or make-up)
MAX_PARTS = 12           # parts in one recolour (a hairstyle in one colour has at most 6 in the game)
MAX_PIXELS = 1024 * 1024
SOLID = 128              # alpha from which a pixel counts towards the texture's colour (hair strands fade out)
FAMILY_NS = uuid.UUID("5a3f6d1c-2b7e-4f0a-9c1d-7e2b3a4c5d6e")   # (new family IDs are made from the recolour's name)


class RecolourError(Exception):
    """Why a recolour couldn't be made, in the player's words."""


# ---------------------------------------------------------------- property sets, keeping each value's own kind

def with_outfit(items):
    """`items` with what kind of part it is under "outfit", where the game has it only under "parts" (941: three hairstyles of the later packs,
    Caesar bald among them): other hair has both, or "outfit" alone, and Make for the game goes by that."""
    props = {k: (typ, v) for typ, k, v in items}
    if "outfit" in props or "parts" not in props or props["parts"][1] not in OUTFITS:
        return items
    typ, kind = props["parts"]
    return items + [(typ, "outfit", kind)]


def cpf_items(d):
    """[(kind code, key, value)] of a game property set, binary or XML, in its own order."""
    if d[:4] == CPF_MAGIC:
        o = 6
        n = struct.unpack_from("<I", d, o)[0]; o += 4
        out = []
        for _ in range(n):
            typ, kl = struct.unpack_from("<2I", d, o); o += 8
            key = d[o:o + kl].decode("latin1"); o += kl
            if typ == 0x0B8BEA18:
                vl = struct.unpack_from("<I", d, o)[0]; o += 4
                v = d[o:o + vl].decode("latin1"); o += vl
            elif typ == 0xCBA908E1:
                v = bool(d[o]); o += 1
            elif typ in (0xEB61E4F7, 0x0C264712):
                v = struct.unpack_from("<i" if typ == 0x0C264712 else "<I", d, o)[0]; o += 4
            elif typ == 0xABC78708:
                v = struct.unpack_from("<f", d, o)[0]; o += 4
            else:
                raise RecolourError("the game's part has a value of a kind the tracker doesn't know")
            out.append((typ, key, v))
        return out
    root = ElementTree.fromstring(d.decode("utf-8"))
    out = []
    for el in root:
        tag, key = el.tag, el.get("key") or ""
        if tag not in CPF_TYPES:
            raise RecolourError("the game's part has a value of a kind the tracker doesn't know")
        out.append((CPF_TYPES[tag], key, cc_check.xml_value(tag, (el.text or "").strip(), "part")))
    return out


def cpf_bytes(items):
    """A binary property set (version 2, as Body Shop writes) from [(kind code, key, value)]."""
    out = bytearray(CPF_MAGIC) + struct.pack("<HI", 2, len(items))
    for typ, key, v in items:
        kb = key.encode("latin1")
        out += struct.pack("<2I", typ, len(kb)) + kb
        if typ == 0x0B8BEA18:
            vb = str(v).encode("latin1")
            out += struct.pack("<I", len(vb)) + vb
        elif typ == 0xCBA908E1:
            out += bytes([bool(v)])
        elif typ == 0x0C264712:
            out += struct.pack("<i", v)
        elif typ == 0xEB61E4F7:
            out += struct.pack("<I", v)
        else:
            out += struct.pack("<f", v)
    return bytes(out)


def props_of(items):
    return {k: v for _, k, v in items}


# ---------------------------------------------------------------- colours

def _lin(c):
    c /= 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _srgb(c):
    c = 12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055
    return max(0, min(255, round(c * 255)))


def _f(t):
    return t ** (1 / 3) if t > 216 / 24389 else (24389 / 27 * t + 16) / 116


def _fi(t):
    return t ** 3 if t ** 3 > 216 / 24389 else (116 * t - 16) / (24389 / 27)


def lab(rgb):
    """sRGB (0-255) to L*a*b* (D65)."""
    r, g, b = (_lin(float(c)) for c in rgb)
    x = (0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047
    y = 0.2126 * r + 0.7152 * g + 0.0722 * b
    z = (0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883
    fx, fy, fz = _f(x), _f(y), _f(z)
    return 116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)


def rgb(lab_):
    L, a, b = lab_
    fy = (L + 16) / 116
    x, y, z = _fi(fy + a / 500) * 0.95047, _fi(fy), _fi(fy - b / 200) * 1.08883
    r = 3.2406 * x - 1.5372 * y - 0.4986 * z
    g = -0.9689 * x + 1.8758 * y + 0.0415 * z
    bb = 0.0557 * x - 0.2040 * y + 1.0570 * z
    return tuple(_srgb(max(0.0, c)) for c in (r, g, bb))


def nearest_hair(lab_, elder=False):
    """The game's hair colour a colour is called by: black, brown, blond or red (Create-a-Sim's colours below elder,
    which has grey alone)."""
    if elder:
        return "grey"
    if lab_[0] < 30 and math.hypot(*lab_[1:]) < 4:   # (1149: with no colour to it, and dark: brown was said for the game's own lighter blacks)
        return "black"
    near = min((k for k in HAIR_LAB if k != "grey"), key=lambda k: sum((p - q) ** 2 for p, q in zip(HAIR_LAB[k], lab_)))
    strong, hue = math.hypot(*lab_[1:]), math.degrees(math.atan2(lab_[2], lab_[1]))
    if near == "black" or strong < 8 or not 0 < hue < 100:   # (greys, and colours no hair grows in: the nearest)
        return near
    # (1181: the game's brown is so dark that a mid brown was nearer its blond, and a strong one nearer its red. So by the colour itself: red
    # leans to red, or is a strong orange; blond is light, or yellower and not dark; the rest is brown. The game's own five come out as they are)
    if hue <= 52 and strong >= 18 or hue <= 62 and strong >= 50:
        return "red"
    return "blond" if lab_[0] >= (36 if hue >= 76 else 55) else "brown"


def own_colour(src, name):
    """(8.37, item 48) "#rrggbb": a texture's own colour, the average of its pixels that show, so Make for the game
    opens an item on its own colour and Back to the game's colour has somewhere to go; "" when it can't be read."""
    got = src.texture(name, 32)
    if not got:
        return ""
    px, total, sums = got[2], 0, [0, 0, 0]
    for i in range(0, len(px), 4):
        a = px[i + 3]
        if a > 32:
            total += a
            sums[0] += px[i] * a
            sums[1] += px[i + 1] * a
            sums[2] += px[i + 2] * a
    return "#%02x%02x%02x" % tuple(min(255, round(v / total)) for v in sums) if total else ""


def filed_under(src, the_plan, recipes):
    """(1271, 1274) The hair colour a made hairstyle is listed under: by its hair, never by the hat on it. Hair left as it is, or
    in the colour it opened with, stays under its own: a black hair's picture is a mid grey, and a made pink can sit between two."""
    code = str(props_of(the_plan["parts"][0][1]).get("hairtone", ""))[:8]
    own = next((t for t, n in HAIRTONES.items() if t != "grey" and code == "%08x" % n), None)
    labels = the_plan["labels"]
    hair = [k for k, x in enumerate(labels) if x.startswith("hair")] or [k for k, x in enumerate(labels) if not re.search("hat|muff", x)]
    k = next((k for k in hair if recipes[k] != "keep"), None)
    if k is None:
        return own or nearest_hair(lab(paint.main_colour(recipes)))
    colour = lab(recipes[k]["colour"])
    was = own and own_colour(src, the_plan["textures"][k])
    if was and math.dist(colour, lab(tuple(bytes.fromhex(was[1:])))) < SAME_COLOUR:
        return own
    return nearest_hair(colour)


def mean_lab(width, height, rgba):
    """The mean L*a*b* of a texture's solid pixels (all of them if none is solid), from a sample of at most 4,096."""
    n = width * height
    step = max(1, n // 4096)
    pts = [rgba[4 * k:4 * k + 4] for k in range(0, n, step)]
    solid = [p for p in pts if p[3] >= SOLID] or pts
    labs = [lab(p[:3]) for p in solid]
    return tuple(sum(c[j] for c in labs) / len(labs) for j in range(3))


def recolour_pixels(width, height, rgba, target):
    """The texture moved to the target colour (sRGB) the way a painter would: its mean colour becomes the target's,
    lighter and darker places staying lighter and darker in the same proportion (lightness scaled, colour shifted),
    and transparency untouched. Returns (RGBA bytes, the source's mean L*a*b*)."""
    if width * height > MAX_PIXELS or len(rgba) != width * height * 4:
        raise RecolourError("its texture is larger than the tracker recolours")
    src = mean_lab(width, height, rgba)
    tl, ta, tb = lab(target)
    scale = tl / src[0] if src[0] > 0.5 else 1.0
    da, db = ta - src[1], tb - src[2]
    memo = {}
    out = bytearray(rgba)
    for k in range(0, len(rgba), 4):
        c = rgba[k:k + 3]
        got = memo.get(c)
        if got is None:
            L, a, b = lab(c)
            got = memo[c] = bytes(rgb((min(100.0, L * scale), a + da, b + db)))
        out[k:k + 3] = got
    return bytes(out), src


# (phase 4c) Moved into core (texcore.py); kept here by name.
from texcore import mip_levels  # noqa: E402,F401


# ---------------------------------------------------------------- the recolour

def slug(text, empty="recolour"):
    """The part of a made item's names inside the game's files that says what it's called: up to 24 plain letters and digits, the last 4 of them
    hex digits of the whole when letters with no plain one (Russian) are left out, so two such names don't share a made item's IDs. (944: they came
    on top of the 24, and measured.check takes no more than that.)"""
    from studio.plaintext import plain_marks
    text = text or ""
    s = re.sub(r"[^a-z0-9]+", "", plain_marks(text).lower())[:24] or empty
    lost = any(c.isalnum() and not plain_marks(c) for c in text)
    return "%s%04x" % (s[:20], zlib.crc32(text.encode("utf-8")) & 0xFFFF) if lost else s


def slug_kept(text, shown):
    """(end plan 1.4) `shown` (a slug of part of `text`), with 4 hex digits of the whole name when the slug dropped
    any of it (an age and sex prefix, or letters past 24), so two parts never share a made item's IDs: an adult's and a
    teen's outfit, or two long names alike in their first 24 letters."""
    whole = re.sub(r"[^a-z0-9]+", "", (text or "").lower())
    if whole == shown:
        return shown
    return "%s%04x" % (shown, zlib.crc32(whole.encode()) & 0xFFFF)


def catalogue_parts(cat, part):
    """(property items, list of parts) of the game's catalogue entry (GameSource.catalogue's) for a made `part`, no creator. Many of the
    game's entries share one long list with an empty slot for each item's missing picture: those get a list of their own four (8.47; until
    then the checker refused the empty slots, and about one in ten of the game's clothes couldn't be made in a new colour)."""
    items, refs = cat
    props, slots = props_of(items), ("iconidx", "stringsetidx", "binidx", "objectidx")
    refs = list(refs[:max(props[k] for k in slots) + 1])
    refs[props["objectidx"]] = part
    at = {}
    if any(tuple(r) == (0, 0, 0, 0) and n != props["iconidx"] for n, r in enumerate(refs)):
        at = {k: n for n, k in enumerate(slots)}
        refs = [refs[props[k]] for k in slots]
    return [(typ, k, cc_check.ZERO_GUID if k == "creatorid" else at.get(k, v)) for typ, k, v in items], refs


def _source_textures(mat):
    """The colour texture a game material uses (its base texture), lower case: [name] or []. Its other textures
    (a bump map) are the game's own and stay so."""
    n = mat["props"].get("stdMatBaseTextureName", "")
    return [n.lower()] if n and n.lower() not in ("null", "none") else []


def parts_for(src, key):
    """The game's parts a recolour of part `key` covers: for hair, the style in that colour at every age (its family
    and hair colour, shown ones only); otherwise the part itself. [(key, property items, list of parts)]."""
    items = src.part(key)
    if items is None:
        raise RecolourError("the tracker can't find that part in the game")
    props = props_of(items)
    if props.get("outfit") not in OUTFITS:
        raise RecolourError("only hair, tops, bottoms and outfits are recoloured")
    out = [(key, items)]
    if props.get("outfit") == 1 and str(props.get("family", "")).strip("0-"):
        for other in src.family(props["family"]):
            if other == key:
                continue
            o = src.part(other)
            op = props_of(o) if o else {}
            if o and op.get("hairtone") == props.get("hairtone") and op.get("outfit") == 1 and not op.get("flags", 0) & 1:
                out.append((other, o))
    if len(out) > MAX_PARTS:
        raise RecolourError("that hairstyle has more parts than the tracker recolours at once")
    return [(k, it, src.parts_list(k)) for k, it in out]


def greys_for(src, parts):
    """(935) The game's own grey elder parts of the hairstyle `parts` (parts_for's) are a colour of, as parts_for gives them: a new colour takes
    them into its family as they are, since the game looks there when a Sim ages, and gave an elder another hairstyle, for good, when it found
    none. (1127) One hidden from Create-a-Sim counts where the style coloured is hidden too, as the bad salon hair and work hats are. Empty for
    clothes, for a grey hairstyle, for one with an elder's part of its own in that colour (made grey itself: 1158, a download's could have both), and for one with no grey, or a grey drawn with a material that isn't there (a download's): the
    checker would refuse the whole colour for it."""
    from studio.hairstyles import _mended_refs   # (the grey top hat's slip, seen mended in the game; it uses this module, so here)
    props = props_of(parts[0][1])
    grey = HAIRTONES["grey"]
    tone = lambda p: int(m.group(1), 16) if (m := re.match(r"([0-9a-f]{8})-", str(p.get("hairtone", "")).lower())) else 0   # noqa: E731
    if props.get("outfit") != 1 or tone(props) == grey or not str(props.get("family", "")).strip("0-"):
        return []
    sexes, own, out, hidden = 0, 0, [], props.get("flags", 0) & 1
    for _, items, _ in parts:
        p = props_of(items)
        sexes |= p.get("gender", 0)
        own |= p.get("gender", 0) if p.get("age") == 16 else 0
    for other in sorted(src.family(props["family"])):
        o = src.part(other)
        op = props_of(o) if o else {}
        if o and tone(op) == grey and op.get("outfit") == 1 and op.get("age", 0) & 16 and op.get("gender", 0) & sexes & ~own and (hidden or not op.get("flags", 0) & 1) \
                and src.catalogue(other) is not None:
            refs = _mended_refs(src.parts_list(other))
            drawn = _subsets(o, refs).values()
            if all(src.ref(*m) is not None for m in drawn or [r[:3] for r in refs if r[0] == T["TXMT"]]):   # (1116: one only listed, never drawn, is made good in make)
                out.append((other, o, refs))
    return out


def plan(src, key):
    """What a recolour of part `key` is made from: {"parts": parts_for's, "materials": {material key: (material,
    texture name or None)} in the order the parts list them, "textures": [texture name] in the order a recipe gives
    them, "labels": [what each texture is on the part: "hair", "hat"...]}. RecolourError if it can't be made."""
    parts = parts_for(src, key)
    mats, order, bare, unread = {}, [], False, False
    # (stage 1) only the materials a part's overrides name: a hairstyle's list of parts often names its other
    # colours' materials too (afhairaline_brown lists the grey ones), which it never draws; they stay the game's. A
    # part whose overrides name none keeps 0.77's way: every material it lists.
    used = {m for _, items, refs in parts for m in _subsets(items, refs).values()}
    for pkey, items, refs in parts:
        for r in refs:
            if r[0] != T["TXMT"] or tuple(r[:3]) in mats or (used and tuple(r[:3]) not in used):
                continue
            d = src.ref(*r[:3])
            if d is None:
                raise RecolourError("one of its materials isn't in the game")
            mat = _material(d)
            names = _source_textures(mat)
            if not names or src.texture(names[0], 32) is None:   # (1116: a fire fighter's helmet has no picture to colour, and a snow hat's earmuffs one that
                # isn't in the game's files for Sims; the hair and the hat have, so those stay the game's)
                bare, unread = True, unread or bool(names)
                continue
            mats[tuple(r[:3])] = (mat, names[0])
            if names[0] not in order:
                order.append(names[0])
    if bare and not order:
        raise RecolourError("its texture can't be read from the game")
    labels = []
    for t in order:
        word = ""
        for n, (_, items, refs) in enumerate(parts):   # (1116: a picture only another age's part uses is named by it, "hat, child", so its hat can be kept too)
            used = sorted({s for s, m in _subsets(items, refs).items() if m in mats and mats[m][1] == t})
            word = "hat" if any(u.startswith("hat") for u in used) else "hair" if any(u.startswith("hair") for u in used) else \
                (re.sub(r"[^a-z]+", " ", used[0]).strip() if used else "")
            if word:
                age = props_of(items).get("age", 0) if n else 0
                word += next((", " + a for a, bits in (("toddler", 1), ("child", 2), ("teen", 4), ("adult", 72), ("elder", 16)) if isinstance(age, int) and age & bits), "")
                break
        labels.append(word or "picture %d" % (len(labels) + 1))
    return {"parts": parts, "materials": mats, "textures": order, "labels": labels, "unread": unread}


def _subsets(items, refs):
    """{mesh group (subset) name: material key} from a part's own overrides: the game draws each group of the
    part's meshes with the material its override names (a shape's own material names are only defaults)."""
    props = props_of(items)
    out = {}
    n = props.get("numoverrides", 0)
    for k in range(n if isinstance(n, int) and 0 <= n <= 64 else 0):
        sub, idx = props.get("override%dsubset" % k), props.get("override%dresourcekeyidx" % k)
        if isinstance(sub, str) and type(idx) is int and 0 <= idx < len(refs) and refs[idx][0] == T["TXMT"]:
            out[sub.lower()] = tuple(refs[idx][:3])
    return out


def uv_maps(src, the_plan):
    """paint.uv_maps for the picked part's own meshes (the first of the plan's parts): {texture index: map}. Empty
    when the source has no meshes (the tests' stand-in) or none can be read."""
    meshes = getattr(src, "mesh", None)
    if meshes is None:
        return {}
    _, items, refs = the_plan["parts"][0]
    tex_of = {m: the_plan["textures"].index(t) for m, (_, t) in the_plan["materials"].items()}
    subsets = {s: tex_of[m] for s, m in _subsets(items, refs).items() if m in tex_of}
    pieces = []
    for r in refs:
        if r[0] != T["SHPE"]:
            continue
        d = src.ref(*r[:3])
        try:
            shape = cc_check.read_rcol(d, T["SHPE"])["block"] if d else None
        except cc_check.Bad:
            shape = None
        for node in (shape or {}).get("items", []):
            base = node.split("!")[-1]
            if not base.lower().endswith("_tslocator_gmnd") or re.search(r"lod\d+_tslocator", base.lower()):
                continue
            mesh = meshes(base[:-len("_tslocator_gmnd")])
            if mesh is None or not mesh.v or not mesh.uv:
                continue
            at = 0
            for gname, n in zip(mesh.groups, mesh.group_sizes):
                tris = mesh.t[at:at + n]
                at += n
                k = subsets.get(str(gname).lower())
                if k is not None and tris:
                    pieces.append((mesh.v, mesh.uv, tris, k))
    return paint.uv_maps(pieces, len(the_plan["textures"]))


def _free_base(base, textures, materials, parts, clash):
    """(1101, 1107) `base`, or the first of basen2 to basen11 whose numbers clash(type, instance) says nothing has: textures and materials go by a
    24-bit hash of their names, so with a dozen of them about one colour in twenty landed on one of the game's and was refused."""
    def ids(b):
        for t, end, count in ((T["TXTR"], "_%d", textures), (T["TXMT"], "_m%d", materials)):
            for n in range(count):
                yield t, w.key(b + end % n + cc_check.RCOL_TYPES[t][1], t)[2]
        for n in range(parts):
            for t, end in ((T["GZPS"], ""), (T["3IDR"], ""), (T["BINX"], "_binx"), (T["3IDR"], "_binx")):
                yield t, zlib.crc32(("%s_%d%s" % (b, n, end)).encode()) | 0x80000000
    return next((b for b in [base] + ["%sn%d" % (base, n) for n in range(2, 12)] if not any(clash(t, i) for t, i in ids(b))), base)


def make(src, key, target, label, small=False, clash=None, tone=None):
    """The resources of a recolour of the game's part `key`, named after `label`. target: a colour (sRGB 0-255
    triple: every texture evenly in it, as 0.77 made them) or a recipe (paint.recipe_from's request form, its layers
    already bytes). small: textures in the smaller picture format (DXT) instead of 32-bit. clash(type, instance): whether the game has it already:
    the name in the files (not `label`) steps to the next that has none. tone: the hair colour to file it under (HAIRTONES) in place of the nearest.
    {"resources", "parts", "kind", "hairtone", "name", "family", "worn"}; RecolourError if it can't be made."""
    the_plan = plan(src, key)
    try:
        recipes = paint.recipe_from(target, len(the_plan["textures"]))
    except paint.PaintError as e:
        raise RecolourError(str(e)) from None
    parts = the_plan["parts"]
    greys = greys_for(src, parts)
    kind = OUTFITS[props_of(parts[0][1])["outfit"]]
    colour = paint.main_colour(recipes)
    tag = "%02x%02x%02x" % tuple(target) if isinstance(target, (list, tuple)) else "r" + paint.recipe_key(recipes)
    first = props_of(parts[0][1]).get("name", "part")
    stem = re.sub(r"_[a-z]+$", "", str(first).lower()) if kind == "hair" else str(first).lower()
    short = slug(stem[2:] if len(stem) > 2 else stem)
    # (hair keeps its name as it was: a hair recolour covers every age's part, so the prefix doesn't tell two apart)
    shown = short if kind == "hair" and len(re.sub(r"[^a-z0-9]+", "", stem[2:])) <= 24 else slug_kept(stem, short)
    base = "s2t_%s_%s_%s%s" % (slug(label), shown, tag, "_s" if small else "")
    keep = {t for t, r in zip(the_plan["textures"], recipes) if r == "keep"}
    if clash is not None:
        base = _free_base(base, len(the_plan["textures"]) - len(keep), sum(t not in keep for _, t in the_plan["materials"].values()), len(parts) + len(greys), clash)
    family = str(uuid.uuid5(FAMILY_NS, base))
    tone = (tone if isinstance(tone, str) and tone in HAIRTONES else filed_under(src, the_plan, recipes)) if kind == "hair" else None
    cats = []
    for pkey, items, refs in parts + greys:
        cat = src.catalogue(pkey)
        if cat is None and not cats:
            raise RecolourError("the game has no catalogue entry for it, so Create-a-Sim wouldn't list it")
        cats.append(cat)   # (1116: None at another age than the one picked, as a teen's pirate hat: in the family for a Sim who ages, not listed, as the game's)
    res, tex_names, mat_keys = [], {}, {}
    for n, (pkey, items, refs) in enumerate(parts + greys):
        new_refs, own_grey = [], n >= len(parts)
        mine = [r for m in _subsets(items, refs).values() for r in refs if tuple(r[:3]) == m and src.ref(*m) is not None][:1]
        if mine:   # (1116: the snow hats list another colour's material that isn't in the game and is never drawn: one of their own holds its place)
            refs = [mine[0] if r[0] == T["TXMT"] and src.ref(*r[:3]) is None else r for r in refs]
        named = {k: v for _, k, v in items if k.endswith("idx")}
        spare = {at for at, r in enumerate(refs) if at not in named.values() and r[0] != T["TXMT"]}
        if any(tuple(refs[at]) == (0, 0, 0, 0) for at in spare) and 0 <= named.get("resourcekeyidx", -1) < len(refs):
            # (2401: some hair from Downloads shares one list with its catalogue entry, so the list holds that entry's own things too: an empty slot for the
            # missing picture and a collection no file holds, both refused. The part names none of them: its own model holds their places. A list with no empty
            # slot is carried over as it is, and a file the part does name must still be there)
            refs = [refs[named["resourcekeyidx"]] if at in spare else r for at, r in enumerate(refs)]
        if own_grey:   # (its pictures stay the game's, but one it shares with the colour, such as a hat's)
            drawn = set(_subsets(items, refs).values())
            new_refs, refs = [mat_keys[tuple(r[:3])] if tuple(r[:3]) in drawn and tuple(r[:3]) in mat_keys else tuple(r) for r in refs], []
        for r in refs:
            if r[0] != T["TXMT"] or tuple(r[:3]) not in the_plan["materials"] or the_plan["materials"][tuple(r[:3])][1] in keep:
                new_refs.append(tuple(r))   # (not a material, one it never draws, or one whose picture stays the game's)
                continue
            if r[:3] not in mat_keys:
                mat, t = the_plan["materials"][tuple(r[:3])]
                if t not in tex_names:
                    tex_names[t] = "%s_%d" % (base, len(tex_names))
                mname = "%s_m%d" % (base, len(mat_keys))
                props = [(k, w.PREFIX + tex_names[v.lower()] if k.startswith("stdMatBase") and k.endswith("TextureName")
                          and v and v.lower() in tex_names else v) for k, v in mat["props"].items()]
                texs = [w.PREFIX + tex_names[x.lower()] if x and x.lower() in tex_names else x for x in mat["textures"]]
                m = w.material(mname, mat["kind"], props, texs, description=w.PREFIX + mname)
                res.append(m)
                mat_keys[r[:3]] = m[:4]
            new_refs.append(mat_keys[r[:3]])
        name = "%s_%d" % (base, n)
        inst = zlib.crc32(name.encode()) | 0x80000000
        new_items = []
        for typ, k, v in items:
            if k == "product":
                continue
            if k == "name":
                v = name
            elif k == "family":
                v = family
            elif k == "hairtone" and tone and not own_grey:   # (an elder's own part as grey, where the game looks when a Sim ages: 1149, the game files its pink and purple ones apart)
                v = "%08x-0000-0000-0000-000000000000" % HAIRTONES["grey" if props_of(items).get("age") == 16 else tone]
            elif k == "creator":
                v = "00000000-0000-0000-0000-000000000000"
            elif k == "flags":
                v = v & ~1
            new_items.append((typ, k, v))
        res.append((T["GZPS"], w.GROUP, inst, 0, cpf_bytes(new_items)))
        res.append((T["3IDR"], w.GROUP, inst, 0, w.part_list(new_refs)))
        if cats[n] is None:
            continue
        bitems, brefs = catalogue_parts(cats[n], (T["GZPS"], w.GROUP, inst, 0))
        binst = zlib.crc32((name + "_binx").encode()) | 0x80000000
        res.append((T["BINX"], w.GROUP, binst, 0, cpf_bytes(bitems)))
        res.append((T["3IDR"], w.GROUP, binst, 0, w.part_list(brefs)))
    maps = uv_maps(src, the_plan) if any(r != "keep" and (r["style"] != "even" or r.get("areas")) for r in recipes) else {}
    for source, mine in tex_names.items():
        k = the_plan["textures"].index(source)
        got = src.texture(source)
        if got is None:
            raise RecolourError("its texture can't be read from the game")
        tw, th, px = got
        if tw & (tw - 1) or th & (th - 1) or max(tw, th) > cc_check.MAX_TEXTURE:
            raise RecolourError("its texture is a size the tracker doesn't make")
        new = _skin_kept(tw, th, px, painted(tw, th, px, recipes[k], maps.get(k)), kind)
        levels = mip_levels(tw, th, new)
        if small:
            fmt, levels = paint.dxt_levels(tw, th, levels)
            res.append(w.texture(mine, tw, th, fmt, levels))
        else:
            res.append(w.texture(mine, tw, th, 1, levels))
    worn = "%08x:%08x" % (w.GROUP, zlib.crc32(("%s_0" % base).encode()) | 0x80000000)   # (657: the picked part's own new one, as the 3D index names it)
    return {"resources": res, "parts": len(parts) + len(greys), "kind": kind, "hairtone": shown_tone(parts, tone), "name": base, "family": family, "worn": worn}


def painted(width, height, rgba, recipe, the_map=None):
    """A texture painted by one texture's recipe (paint.paint): an even colour exactly as 0.77's recolour_pixels."""
    if recipe.get("areas") and the_map:   # (E16: each garment in its own colour, then what's laid on top)
        apart = garments.paint_areas(width, height, rgba, recipe["areas"], the_map[0], lab, recolour_pixels)
        return apart if not recipe["layer"] else paint.paint(width, height, rgba, recipe, the_map, lambda *_: (apart, None))
    if recipe["style"] == "even" and not recipe["layer"]:
        return recolour_pixels(width, height, rgba, recipe["colour"])[0]
    return paint.paint(width, height, rgba, recipe, the_map or paint.rows_map(), recolour_pixels)


def _skin_kept(width, height, rgba, new, kind):
    """(2335) Painted clothes with their tights and the shadows on the skin as the game has them: the game's picture of tights stops at the knee
    on some outfits, so another colour left a line across both legs."""
    skin = garments.on_skin(width, height, rgba, lab) if kind != "hair" else None
    if not skin:
        return new
    out, k = bytearray(new), skin.find(1)
    while k >= 0:
        out[4 * k:4 * k + 3] = rgba[4 * k:4 * k + 3]
        k = skin.find(1, k + 1)
    return bytes(out)


def shown_tone(parts, tone):
    """The colour Create-a-Sim lists a hair recolour under: an elder-only style keeps the game's grey."""
    if tone and all(props_of(items).get("age") == 16 for _, items, _ in parts):
        return "grey"
    return tone


def _material(d):
    """A game material's kind, properties and textures, or RecolourError."""
    try:
        return cc_check.read_rcol(d, T["TXMT"])["block"]
    except cc_check.Bad:
        raise RecolourError("one of its materials is a kind the tracker doesn't recolour") from None


def waists_in(src, the_plan, maps):
    """(P1) {texture index: where the top meets the bottom, 0 to 1 down it} of a full outfit's pictures."""
    if props_of(the_plan["parts"][0][1]).get("outfit", 8) != 8:
        return {}
    got = {k: (src.texture(the_plan["textures"][k], 256), m[0]) for k, m in maps.items()}
    return {k: garments.waist_of(*pic, hs, lab) for k, (pic, hs) in got.items() if pic}


def garments_in(src, the_plan, maps=None):
    """(E16) {texture index: [the areas a full outfit's picture divides into, each with its own colour as "own" and where it's worn]}."""
    out, piece = {}, props_of(the_plan["parts"][0][1]).get("outfit", 8)
    for k, m in (uv_maps(src, the_plan) if maps is None else maps).items():
        got = src.texture(the_plan["textures"][k], 256)
        if got and (areas := garments.areas_of(*got, m[0], lab, piece)):
            out[k] = [{**{f: a[f] for f in ("lab", "from", "to", "share", "above")}, "own": "#%02x%02x%02x" % rgb(a["lab"]), "where": garments.where(a, piece)} for a in areas]
    return out


def previews(src, key, target, size=256):
    """[(texture index, (width, height, RGBA))] of each of a part's textures painted by `target` (a colour or a
    recipe, as make takes), at most `size` wide; a kept texture is the game's own. RecolourError."""
    the_plan = plan(src, key)
    try:
        recipes = paint.recipe_from(target, len(the_plan["textures"]))
    except paint.PaintError as e:
        raise RecolourError(str(e)) from None
    maps = uv_maps(src, the_plan) if any(r != "keep" and (r["style"] != "even" or r.get("areas")) for r in recipes) else {}
    out = []
    for k, (name, recipe) in enumerate(zip(the_plan["textures"], recipes)):
        got = src.texture(name, size)
        if not got:
            continue
        tw, th, px = got
        out.append((k, (tw, th, px if recipe == "keep" else _skin_kept(tw, th, px, painted(tw, th, px, recipe, maps.get(k)), OUTFITS[props_of(the_plan["parts"][0][1])["outfit"]]))))
    return out


class InstallSource:
    """The game's parts, materials and textures, from 3D faces' index of the install (face3d.Install)."""

    def __init__(self, install, textures, catalogues=(), meshes=None, named=None):
        """catalogues: the game's globalcatbin packages (savedsim.bins_files), where its catalogue entries are.
        meshes: a mesh by the name a shape gives it (face3d.Planner._mesh), for styles that follow the part's shape.
        named: the index's name for a texture a material names (Planner._texname; 1208: Downloads' have their group in front)."""
        self.ins, self.tex, self.named = install, textures, named or (lambda name: name)
        if meshes is not None:
            self.mesh = meshes
        self._fam = None
        self._catalogue_files = list(catalogues)
        self._cat = self._like = None

    def catalogue(self, key):
        """(property items, list of parts) of the game's catalogue entry for part `key`, or None. (1208) For a part from Downloads, the entry of
        one of the game's for the same place, age and sex: it says where Create-a-Sim lists it, and the new colour gets a copy of its own."""
        if self._cat is None:     # (built whole, then shared: another request never sees it half made)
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
                        items = cpf_items(pk.data(e))
                        refs = cc_check.read_idr(pk.data(lists[e[1:3]]))
                        n = props_of(items).get("objectidx")
                        nums = all(isinstance(v, int) and not isinstance(v, bool) for k, v in props_of(items).items() if k != "creatorid")
                        if set(props_of(items)) == cc_check.BINX_KEYS and nums and 0 <= n < len(refs) and refs[n][0] == T["GZPS"]:
                            cat.setdefault("%08x:%08x" % refs[n][1:3], (items, refs))
                    except (RecolourError, cc_check.Bad, struct.error, ValueError, UnicodeDecodeError, ElementTree.ParseError):
                        continue
            self._cat = cat
        got, entry = self._cat.get(key), self._entry(key)
        if got is None and (not entry or entry[1] < self.ins.idx.get("cc_from", 1 << 30)):
            return None
        whole = lambda c: 0 <= (n := props_of(c[0])["stringsetidx"]) < len(c[1]) and c[1][n][0] == T["STR#"]   # noqa: E731
        if got is not None and whole(got):   # (1116: the pirate hats' has no text list, which the checker asks for: another's in its place)
            return got
        kind, ages, sex = self._place(key)
        if self._like is None:
            like = {}
            for k in sorted(k for k, c in self._cat.items() if whole(c)):
                place = self._place(k)
                if place:
                    like.setdefault(place[0], []).append((k, *place[1:]))
            self._like = like
        same = self._like.get(kind, [])
        near = next((k for k, a, s in same if a & ages and (not sex or not s or s & sex)), None) or next((k for k, a, _ in same if a & ages), same[0][0] if same else None)
        return self._cat.get(near)

    def _place(self, key):
        """(outfit: 1 hair, 4 top, 8 whole outfit, 16 bottom; ages; sex) of a part in the index, or None."""
        v = self.ins.idx["gzps"].get(key)
        if v:
            return 1, v[3] or 0, (v[7] if len(v) > 7 else 0) or 0
        v = self.ins.idx.get("outfits", {}).get(key)
        return (v[5], v[2] or 0, v[3] or 0) if v else None

    def _entry(self, key):
        """A hair part's or clothes part's index entry ([name, package number, ...]), or None."""
        return self.ins.idx["gzps"].get(key) or self.ins.idx.get("outfits", {}).get(key)

    def _pkg(self, key):
        import dbpf
        entry = self._entry(key)
        if not entry:
            return None, None
        g, i = (int(x, 16) for x in key.split(":"))
        try:
            pk = dbpf.open_cached(self.ins.idx["pkgs"][entry[1]])
        except (OSError, ValueError, IndexError):
            return None, None
        return pk, (g, i)

    def part(self, key):
        pk, gi = self._pkg(key)
        if pk is None:
            return None
        e = next((e for e in pk.entries if e[0] == T["GZPS"] and e[1:3] == gi), None)
        try:
            return with_outfit(cpf_items(pk.data(e))) if e else None
        except (RecolourError, struct.error, ValueError, UnicodeDecodeError, ElementTree.ParseError, cc_check.Bad):
            return None

    def parts_list(self, key):
        entry = self._entry(key)
        g, i = key.split(":")
        d = self.ins.get("idr", "%d:%s:%s" % (entry[1], g, i))
        try:
            return cc_check.read_idr(d) if d else []
        except cc_check.Bad:
            raise RecolourError("its list of parts can't be read") from None

    def family(self, fam):
        if self._fam is None:   # (stage 1: the index has its own name, so the first call's answer is the family's)
            index = {}
            for k, v in self.ins.idx["gzps"].items():
                if len(v) > 2 and v[2]:
                    index.setdefault(v[2], []).append(k)
            self._fam = index
        return self._fam.get(fam, [])

    def ref(self, t, g, i):
        return self.ins.ref(t, g, i)

    def texture(self, name, want=1024):
        got = self.tex.rgba(self.named(name), want)
        return got if got and got[0] * got[1] * 4 == len(got[2]) else None
