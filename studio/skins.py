"""Make for the game (Phase 4b group 3): skin tones of the player's own.

A skin tone isn't one item. The game keeps (read on the Legacy copy, 15 Dec 2026; TS2Anthropometry notes
r2_custom_skin_tones.md):
- one skin tone record (0x4C158081, a property set of type "skintone"): its own family GUID, which a Sim's AGED
  `skincolor` and genes store, a name and a genetic value (0 = not genetic; the game's four tones 0.1, 0.3, 0.6, 0.9);
- every Create-a-Sim part (GZPS of type "skin") whose `skintone` is that GUID: a face, a bald head and the naked
  top, bottom and body (normal, fit and fat) for each age and sex, 57 for a game tone in the base game's set, each
  with a list of parts naming the game's own model and shape and a material whose texture is the tone's.

Body Shop's genetic skins (SleepyTabby's Imperfection, read 15 Dec) add one thing the game's own tones don't have: a
catalogue entry for the record in the built-in skin tones collection (0x0FFEFEFE, 0x0FFE0008: no file holds it, as
with the saved Sims' one), with a 64 x 64 picture (IMG) and a text list naming the tone. Create-a-Sim lists a custom
tone by it.

A tone made here copies a game tone the way Body Shop does:
- the record: the game's form, a new family, the player's name and genetic value;
- each of the game tone's base-game parts (the 57 Body Shop copies: `CASIE_` parts, and the baby's face and bald
  head; not the packs' werewolf and electrocuted outfits, nor the young adults' clones; 58 for Medium, as Body Shop's
  57 with the fat adult man's bottom it leaves out): the game's every value but its
  own name, the new tone in `skintone`, no creator and no pack number; its list of parts as the game's with the
  material swapped;
- a material per material those parts name, the same but the texture;
- a texture per texture they name, moved to the new colour: one change for the whole tone (lightness scaled, colour
  shifted, from the game tone's adult face to the target), so face, body and the game's lighter and darker places
  keep their relation. Always the smaller picture format: a tone is about 38 textures, most 1024 x 1024.

Babies (exact, SPEC 3.4): a not-genetic tone (0) on a Sim made in Create-a-Sim is "pure", so a baby with a game-tone
parent always gets it; on the scale, a baby gets any installed tone between the parents' values. Never a mix.

Made tones go in the game only while the server's SKINS_IN_GAME is on (since 8.11, after the Legacy copy sittings of
17-18 Dec 2026)."""
import collections
import re
import struct
import threading
import uuid
import zlib
from xml.etree import ElementTree

from studio import cc_check
from studio import dbpf_write as w
from studio import makeup
from studio import paint
from studio import recolour

T = cc_check.T
SKIN = 0x4C158081          # (a skin tone record; also cc_check.T["SKIN"])
SKIN_BIN = (0x6C4F359D, 0x0FFEFEFE, 0x0FFE0008, 0)   # (the built-in skin tones collection Body Shop files a tone in)
GAME_TONES = {"%08x-0000-0000-0000-000000000000" % n: v for n, v in ((1, 0.1), (2, 0.3), (3, 0.6), (4, 0.9))}
FAMILY_NS = uuid.UUID("6b1e3f2a-8d4c-4a7e-9f2b-1c5d7e3a9b40")   # (a made tone's family, from its name)
DROP = ("product", "version")
NOT_COPIED = re.compile(r"_fried|lycanthrop|_clone$", re.I)   # (the packs' electrocuted and werewolf outfits; the young adults' clones)
FACE_AGES = (1, 2, 4, 8, 16, 32)   # (toddler, child, teen, adult, elder, baby: a tone without a face at one is broken there)
ICON = 64
SCALE = (0.1, 0.9)         # (On the scale: lightest to darkest, as the game's own run)
KEPT = 64                  # (made textures kept, so Check and then Put in the game make each once)
_made_lock = threading.Lock()
_made = collections.OrderedDict()


class SkinError(ValueError):
    """Why that skin tone can't be made (shown to the player)."""


class GameSource(makeup.GameSource):
    """The game's skin tones: records and parts from its Skins packages, materials from its Sims3D packages, textures
    from 3D faces' texture index."""

    def tones(self):
        """{family: (name, genetic, {part name: (property items, props, list of parts)})} of the game's four tones,
        with the parts a made tone copies (see the module's note)."""
        if getattr(self, "_tones", None) is None:
            import dbpf
            names, parts = {}, collections.defaultdict(dict)
            for path in makeup.skins_files(self.install):
                try:
                    pk = dbpf.Package(path)
                except (OSError, ValueError):
                    continue
                lists = {e[1:3]: e for e in pk.entries if e[0] == T["3IDR"]}
                for e in pk.entries:
                    if e[0] not in (SKIN, T["GZPS"]):
                        continue
                    try:
                        items = recolour.cpf_items(pk.data(e))
                    except (recolour.RecolourError, cc_check.Bad, struct.error, ValueError, UnicodeDecodeError, ElementTree.ParseError):
                        continue
                    p = recolour.props_of(items)
                    if e[0] == SKIN:
                        fam = str(p.get("family", "")).lower()
                        if fam in GAME_TONES and p.get("type") == "skintone":
                            names.setdefault(fam, (str(p.get("name") or ""), p.get("genetic")))
                        continue
                    fam = str(p.get("skintone", "")).lower()
                    name = str(p.get("name", ""))
                    if p.get("type") != "skin" or fam not in GAME_TONES or e[1:3] not in lists or "product" in p or NOT_COPIED.search(name):
                        continue
                    try:
                        refs = makeup.game_refs(pk.data(lists[e[1:3]]))
                    except (cc_check.Bad, struct.error, ValueError):
                        continue
                    parts[fam].setdefault(name, (items, p, refs))
            out = {}
            for fam, (name, genetic) in names.items():
                got = parts.get(fam, {})
                low = {n.lower() for n in got}
                # (a part the game keeps twice, as CASIE_x and x, is copied once: as Body Shop, the CASIE_ one)
                keep = {n: v for n, v in got.items() if n.lower().startswith("casie_") or "casie_" + n.lower() not in low}
                out[fam] = (name, genetic, dict(sorted(keep.items())))
            self._tones = out
        return self._tones

    def tone(self, key):
        return self.tones().get(str(key).lower())


ELDER = 16


def _material_of(props, refs):
    n = props.get("override0resourcekeyidx")
    if props.get("numoverrides") != 1 or type(n) is not int or not 0 <= n < len(refs) or refs[n][0] != T["TXMT"]:
        return None
    return tuple(refs[n][:3])


def plan(src, key):
    """What a tone made from the game's tone `key` (its family) is made from: {"name", "genetic", "parts": [(name,
    items, props, refs, material key)], "materials": {material key: (material, texture name)}, "textures": [names],
    "face": the adult woman's face texture (the colour the whole tone is moved from), "ages"}. SkinError."""
    got = src.tone(key)
    if got is None:
        raise SkinError("that isn't one of the game's skin tones")
    name, genetic, parts = got
    out, mats, texs = [], {}, []
    for pname, (items, props, refs) in parts.items():
        mkey = _material_of(props, refs)
        if mkey is None:
            raise SkinError("one of its parts isn't in the form the tracker copies")
        if mkey not in mats:
            mat = src.material(mkey)
            tex = (mat or {}).get("props", {}).get("stdMatBaseTextureName", "").lower() if mat else ""
            if not tex or tex in ("null", "none"):
                raise SkinError("one of its materials can't be read from the game")
            mats[mkey] = (mat, tex)
            if tex not in texs:
                texs.append(tex)
        out.append((pname, items, props, refs, mkey))
    ages = {p.get("age") for _, _, p, _, _ in out if p.get("outfit") == 2}
    if not set(FACE_AGES) <= ages:
        raise SkinError("the game's tone hasn't a face for every age")
    face = next((mats[m][1] for n, _, p, _, m in out if p.get("outfit") == 2 and p.get("age") == 8 and p.get("gender") == 1), None)
    if face is None:
        raise SkinError("the game's tone hasn't an adult woman's face")
    return {"name": name, "genetic": genetic, "parts": out, "materials": mats, "textures": texs, "face": face,
            "ages": sorted(ages)}


def _target(target):
    if not (isinstance(target, (list, tuple)) and len(target) == 3 and all(type(x) is int and 0 <= x <= 255 for x in target)):
        raise SkinError("a skin tone is one colour")
    return tuple(target)


def face_lab(src, key):
    """The mean L*a*b* of a game tone's adult woman's face texture (what the whole tone is moved from)."""
    pl = plan(src, key)
    got = src.texture(pl["face"], 256)
    if got is None:
        raise SkinError("its face texture can't be read from the game")
    return recolour.mean_lab(*got)


GREY = (4.0, 12.0)         # (chroma below which a texel is the eyes' or teeth's white or grey and stays the game's; at
#                            the second it moves fully: skin and lips are 20 to 35 in the game's four tones)


def shift(width, height, rgba, source, target):
    """The texture moved from `source` to `target` (both L*a*b*): lightness scaled, colour shifted, transparency
    untouched, as recolour_pixels but by the tone's one change rather than this texture's own mean. Whites and greys
    (the eyeballs and teeth on a face texture, which the game keeps the same in every tone) stay as they are, and
    texels between grey and skin move in proportion."""
    if width * height > recolour.MAX_PIXELS or len(rgba) != width * height * 4:
        raise SkinError("its texture is larger than the tracker makes")
    scale = target[0] / source[0] if source[0] > 0.5 else 1.0
    da, db = target[1] - source[1], target[2] - source[2]
    memo, out = {}, bytearray(rgba)
    for k in range(0, len(rgba), 4):
        c = rgba[k:k + 3]
        got = memo.get(c)
        if got is None:
            L, a, b = recolour.lab(c)
            t = min(1.0, max(0.0, ((a * a + b * b) ** 0.5 - GREY[0]) / (GREY[1] - GREY[0])))
            got = memo[c] = bytes(recolour.rgb((min(100.0, L * (1 + (scale - 1) * t)), a + da * t, b + db * t))) if t else bytes(c)
        out[k:k + 3] = got
    return bytes(out)


def elder_targets(src, pl, source, target):
    """{texture name: target L*a*b*} for the textures only elders wear. (325) The game's elders have less colour in their
    skin than its adults (about three quarters), and moved by the adult's change alone a strong colour far from skin came
    out stronger on them. Their change is worked out from their own face, keeping that proportion; one change a sex, so
    their face and body still meet. Lightness, and a tone near a natural colour, come out as before."""
    worn, faces = {}, {}
    for _, _, p, _, m in pl["parts"]:
        worn.setdefault(pl["materials"][m][1], set()).add((p.get("age"), p.get("gender")))
        if p.get("outfit") == 2 and p.get("age") == ELDER:
            faces[p.get("gender")] = pl["materials"][m][1]
    s, t, out = complex(*source[1:]), complex(*target[1:]), {}
    if abs(s) < GREY[1]:
        return out
    for name, who in worn.items():
        face = faces.get(min(who)[1]) or next(iter(faces.values()), None)
        if {age for age, _ in who} != {ELDER} or face is None:
            continue
        got = src.texture(face, 256)
        if got is None:
            continue
        e = complex(*recolour.mean_lab(*got)[1:])
        move = t * (e / s) - e
        out[name] = (target[0], source[1] + move.real, source[2] + move.imag)
    return out


def genetic_on_scale(src, target):
    """(owner, 13 Dec) The genetic value for On the scale: the target's lightness placed among the game's four tones'
    faces (0.1 Light to 0.9 Dark), between them in proportion, kept within 0.1 to 0.9."""
    tl = recolour.lab(_target(target))[0]
    pts = []
    for fam, value in sorted(GAME_TONES.items(), key=lambda kv: kv[1]):
        try:
            pts.append((face_lab(src, fam)[0], value))
        except SkinError:
            continue
    if len(pts) < 2:
        raise SkinError("the game's tones can't be read to place it")
    pts.sort(key=lambda p: -p[0])   # (lightest face first)
    if tl >= pts[0][0]:
        v = pts[0][1]
    elif tl <= pts[-1][0]:
        v = pts[-1][1]
    else:   # (two faces of the same lightness can't be told apart: the nearer value, never a division by nothing)
        v = next((a[1] + (b[1] - a[1]) * (a[0] - tl) / (a[0] - b[0]) for a, b in zip(pts, pts[1:]) if a[0] >= tl >= b[0] and a[0] > b[0]),
                 min(pts, key=lambda p: abs(p[0] - tl))[1])
    return round(min(SCALE[1], max(SCALE[0], v)), 2)


def _made_texture(src, name, source, target):
    """(width, height, format, levels) of the game's texture `name` moved to `target`, in the smaller format: kept
    (KEPT at most), as a whole tone takes about half a minute to make."""
    k = (src.install, name, tuple(round(x, 3) for x in source), tuple(round(x, 3) for x in target))
    with _made_lock:
        got = _made.get(k)
        if got is not None:
            _made.move_to_end(k)
            return got
    tex = src.texture(name)
    if tex is None:
        raise SkinError("one of its textures can't be read from the game")
    tw, th, px = tex
    if tw & (tw - 1) or th & (th - 1) or max(tw, th) > cc_check.MAX_TEXTURE:
        raise SkinError("one of its textures is a size the tracker doesn't make")
    fmt, levels = paint.dxt_levels(tw, th, recolour.mip_levels(tw, th, shift(tw, th, px, source, target)))
    got = (tw, th, fmt, levels)
    with _made_lock:
        _made[k] = got
        while len(_made) > KEPT:
            _made.popitem(last=False)
    return got


def icon(target):
    """A 64 x 64 PNG swatch of the tone for Create-a-Sim's list (a little lighter at the top, as skin under light)."""
    rows = []
    for y in range(ICON):
        k = 1.12 - 0.24 * y / (ICON - 1)
        rows.append(bytes(min(255, int(round(c * k))) for c in target) * ICON)
    return png(ICON, ICON, rows)


def png(width, height, rows):
    """An RGB PNG from rows of bytes."""
    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    raw = b"".join(b"\0" + r for r in rows)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">2I5B", width, height, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


NAME_TRIES = 9   # (names a made tone tries before it gives up rather than clash, as coverings.NAME_TRIES)


def make(src, key, target, label, genetic=0.0, progress=None, clash=None):
    """The resources of a skin tone made from the game's tone `key`, moved to `target` (sRGB triple), named after
    `label`, with the genetic value `genetic` (0, or SCALE's range). {"resources", "parts", "kind": "skin", "name",
    "family", "genetic"}; SkinError if it can't be made. progress: called with 0..1 as the textures are made.
    clash: cc_check.World.clash. Made names are 24-bit hashes and a tone has about 90 of them, so now and then one
    lands on something in the game or Downloads (Sitting B: "Porcelain"); the tone is then named base_2, base_3...
    instead, as walls and floors are (coverings.free_name). The name the player sees stays `label`."""
    target = _target(target)
    if not (genetic == 0 or (isinstance(genetic, float) and SCALE[0] <= genetic <= SCALE[1])):
        raise SkinError("its genetic value isn't one the game uses")
    pl = plan(src, key)
    source, tlab = face_lab(src, key), recolour.lab(target)
    first = "s2t_%s_skin_%02x%02x%02x%s" % (recolour.slug(label), *target, "_g%02d" % round(genetic * 100) if genetic else "")
    pictures, elders = [], elder_targets(src, pl, source, tlab)
    for n, t in enumerate(pl["textures"]):
        pictures.append(_made_texture(src, t, source, elders.get(t, tlab)))
        if progress:
            progress((n + 1) / len(pl["textures"]))
    for n in range(1, NAME_TRIES + 1):
        got = _resources(pl, first if n == 1 else "%s_%d" % (first, n), pictures, target, label, genetic)
        if clash is None or not any(clash(r[0], r[2]) for r in got["resources"]):
            return got
    raise SkinError("its names clash with things already in your game or Downloads folder")


def _resources(pl, base, pictures, target, label, genetic):
    """make's resources under the names `base`, from the made textures `pictures` (in pl["textures"] order)."""
    family = str(uuid.uuid5(FAMILY_NS, base))
    res, tex_names, mat_keys = [], {}, {}
    for n, (t, (tw, th, fmt, levels)) in enumerate(zip(pl["textures"], pictures)):
        tex_names[t] = "%s_%d" % (base, n)
        res.append(w.texture(tex_names[t], tw, th, fmt, levels))
    for mkey, (mat, t) in pl["materials"].items():
        mname = "%s_m%d" % (base, len(mat_keys))
        props = [(k, w.PREFIX + tex_names[v.lower()] if k.startswith("stdMatBase") and k.endswith("TextureName") and v and v.lower() in tex_names else v)
                 for k, v in mat["props"].items()]
        m = w.material(mname, mat["kind"], props, [w.PREFIX + tex_names[x.lower()] if x and x.lower() in tex_names else x for x in mat["textures"]],
                       description=w.PREFIX + mname)
        res.append(m)
        mat_keys[mkey] = m[:4]
    first = None
    for n, (pname, items, props, refs, mkey) in enumerate(pl["parts"]):
        name = "%s_%d" % (base, n)
        inst = zlib.crc32(name.encode()) | 0x80000000
        new = []
        for typ, k, v in items:
            if k in DROP:
                continue
            if k == "name":
                v = name
            elif k == "skintone":
                v = family
            elif k == "creator":
                v = cc_check.ZERO_GUID
            new.append((typ, k, v))
        new_refs = [mat_keys[mkey] if tuple(r[:3]) == mkey else tuple(r) for r in refs]
        res.append((T["GZPS"], w.GROUP, inst, 0, recolour.cpf_bytes(new)))
        res.append((T["3IDR"], w.GROUP, inst, 0, w.part_list(new_refs)))
        first = first or new_refs
    S, U, F = recolour.CPF_TYPES["AnyString"], recolour.CPF_TYPES["AnyUint32"], recolour.CPF_TYPES["AnyFloat32"]
    record = [(U, "age", 63), (S, "creator", cc_check.TRACKER_CREATOR), (S, "family", family), (U, "flags", 0), (U, "gender", 3),
              (F, "genetic", float(genetic)), (S, "name", label[:40] or "Skin tone"), (S, "preview", ""), (U, "product", 0),
              (U, "species", 1), (S, "type", "skintone"), (U, "version", 6)]   # (r22: a creator and product 0 mark it custom)
    rinst = zlib.crc32((base + "_tone").encode()) | 0x80000000
    res.append((SKIN, w.GROUP, rinst, 0, recolour.cpf_bytes(record)))
    # (the catalogue entry, as Body Shop's: the first part's model, shape and material, the picture, the name, the
    # built-in collection and the record)
    iinst = zlib.crc32((base + "_icon").encode()) | 0x80000000
    res.append((T["IMG"], w.GROUP, iinst, 0, icon(target)))
    sinst = zlib.crc32((base + "_name").encode()) | 0x80000000
    res.append((T["STR#"], w.GROUP, sinst, 0, w.text_list([(1, label[:40] or "Skin tone", "")])))
    brefs = list(first[:3]) + [(T["IMG"], w.GROUP, iinst, 0), (T["STR#"], w.GROUP, sinst, 0), SKIN_BIN, (SKIN, w.GROUP, rinst, 0)]
    bitems = [(U, "binidx", 5), (S, "creatorid", cc_check.ZERO_GUID), (U, "iconidx", 3), (U, "objectidx", 6),
              (U, "sortindex", 1000), (U, "stringindex", 1), (U, "stringsetidx", 4)]
    binst = zlib.crc32((base + "_binx").encode()) | 0x80000000
    res.append((T["BINX"], w.GROUP, binst, 0, recolour.cpf_bytes(bitems)))
    res.append((T["3IDR"], w.GROUP, binst, 0, w.part_list(brefs)))
    return {"resources": res, "parts": len(pl["parts"]), "kind": "skin", "name": base, "family": family, "genetic": genetic}


def previews(src, key, target, size=256):
    """[(slot, (width, height, RGBA))]: the adult woman's face and body in the new tone, at most `size` wide."""
    pl, own = plan(src, key), target is paint.OWN
    source, tlab = (None, None) if own else (face_lab(src, key), recolour.lab(_target(target)))
    body = next((pl["materials"][m][1] for n, _, p, _, m in pl["parts"] if p.get("outfit") == 4 and p.get("age") == 8
                 and p.get("gender") == 1 and p.get("fitness") == 0), None)
    out = []
    for slot, name in enumerate(x for x in (pl["face"], body) if x):
        got = src.texture(name, size)
        if got:
            tw, th, px = got
            out.append((slot, (tw, th, px if own else shift(tw, th, px, source, tlab))))
    return out
