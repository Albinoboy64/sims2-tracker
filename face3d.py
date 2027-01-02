"""3D faces for the Baby Planner: a couple's possible children at every life stage.

Read-only: reads the game's install (head meshes, face templates, sliders, skin, eye, brow and hair
textures) and the parents' character files. Never writes to game files; the only files it writes are
its own (the install index, the face rig, the colour catalog), in the tracker's data folder.

How a newborn is made (the game's own code, decoded from Sims2EP9.exe and checked on a real birth, 2026-12-02;
the rules are in ts2gen/genetics.py, the full write-up in docs/TECHNICAL.md):
- Every Sim's character file stores their face shapes for every age (baby, toddler, child, teen, adult, elder)
  and for BOTH sexes (resource 0xCCCEF852, ts2gen/lxnr.py): what the game blends a baby of either sex from.
- At birth the game draws the genes and then, with the same dice, picks each face part (nose, brow, mouth,
  eyes, jaw, ears; cheekbones go with the eyes, cheeks with the mouth) from one parent: 50/50, or 67% from
  the father when only his DNA lists that part as dominant. No blends, no whole-face copies (those were
  Create-a-Sim's "Make a Child").
- It then builds the face at every age by copying each part from that parent with the game's soft region masks
  and moving parts up or down where two end up too far apart (ts2gen/rig.py reads all of this from the install).
  Baby, toddler and child faces come out bit for bit the same as the game's; older ones to within a float step.
- Every Sim's stored baby face is the plain baby head, so all newborns share one face; the baby's colours differ.
- The brow style is picked at birth (not inherited); a baby's face has only its skin and eyes.

Colours follow the game's own genes (the "Sim DNA" record) and its catalog's "genetic" values (see
ts2gen/genetics.py): each parent passes one of their two genes; for hair and eyes the lower value shows (equal is
50/50, a colour not in the catalog is a coin toss, genetic 0 beats everything); the skin shown is any catalog skin
tone between the tones picked from the parents' shown skin genes.

How the game draws a face (for the page's viewer, checked in the install):
- Shading normals: the average of the unit normals of the triangles round each point (unweighted); points the
  rig's "normals" mask touches keep the plain head's own normal. Checked bit for bit against the faces the game
  stored (a born child at every age and both parents, 2026-12-02). Face meshes carry no normal moves for
  expressions, so an expression moves points only and the normals stay.
- A Sim's stored face for their current age (and later ages) is the game's own; faces stored for ages already
  past are stale, so parents are drawn from their current one.
- Portraits use the fixed-function path: lit per point, colour = min(2 x texture x min(0.4 x lights, 1), 1),
  no shine (the specular settings in the materials are unused there).
- Hair: each group follows its own material. "blend" groups are alpha-blended without writing depth, with
  an alpha test only when the material turns one on; the others are solid, some alpha-tested (127, 110 or 90).
- The face texture is the skin with layers painted on in order (the face material's baseTexture0..N:
  eyes, stubble, beard, make-up, brows); textures are 512 x 512.
- The game's saved portraits (a 256 x 256 JPEG per life stage in the character file, its outline in an "ALFA"
  chunk) are lit by the "UIPieMenu" light rig (Sims3D/LightRigs.package, retuned by Res/Lights/LightRigs/
  PieMenu.txt) and seen by its camera with an 8.5-degree view, level with the middle of the face, at every age
  (light_rig, PORTRAIT_RIG; fitted to 74 Sims' portraits). Their arms hang straight down (ARM_DOWN).
"""
import base64
import glob
import hashlib
import json
import logging
import math
import os
import random
import re
import struct
import threading
import time
import zlib

import ccfolder
import clothessets
import discovery
import notices
import safefile
from dbpf import qfs_decompress as _qfs   # one decompressor for the whole tracker
import dbpf as _dbpf

log = logging.getLogger("tracker")

T_GMDC, T_TXTR, T_LIFO, T_GZPS = 0xAC4F8687, 0x1C4A276C, 0xED534136, 0xEBCF3E27
T_SHPE, T_TXMT, T_3IDR, T_MATD = 0xFC6EB1F7, 0x49596978, 0xAC506764, 0x49596978
T_AGED = 0xAC598EAC
T_GMND = 0x7BA3838C   # geometry node: a shape names it, and it points at the mesh (GMDC) itself
T_ANIM = 0xFB00791E   # an animation (Sims3D/Sims00.package holds the Sims' own)
E_MORPH_SLOTS, E_MORPH_DELTAS = 0xDCF2CFDC, 0x5CF2CFE1   # per point: 4 blend shape numbers, and a move for each
E_MORPH_NORMS = 0xCB6F3A6A   # (0.72c) and each blend shape's change to the shading direction (outfits carry one for every move)
# The game's facial expressions: its "a-facepose-<name>-loop" animations (adults, teens, elders and children
# share the face rig), each a single pose of the face's blend shapes. Toddlers have their own few and no
# expression animations, so they keep a resting face.
# The game's portrait head poses ("a-face-thumbnail-<name>" animations): neck and head angles. Each holds the
# bones' local rotations in degrees x 128 (the "default" one is exactly the skeleton's resting angles: neck 12.00,
# head -24.99, as its bind pose has them), so a pose turns each bone by its difference from "default".
HEAD_POSES = ["down", "downright", "tiltleft", "tiltright"]
POSE_BONES = {"neck": 6, "head": 7}   # the skeleton's neck and head (head's parent is the neck)
EXPRESSIONS = ["smile", "laugh", "embarrassedsmile", "interested", "surprise", "kiss", "winkl", "pout", "tired",
               "confused", "embarrassed", "frown", "sorrow", "disgusted", "fear", "horror", "anger", "yelling"]
E_POS, E_NORM, E_UV = 0x5B830781, 0x3B83078B, 0xBB8307AB
ARCH = ["Alien", "Heart", "Cara", "Caus", "Cban", "Ccel", "Ceth", "Cind", "Cino", "Cmas", "Cmay", "Cmed", "Cper",
        "Cpla", "Cpol", "Csla", "Cteu", "Eafr", "Easi", "Ecer", "Eeas", "Eelf", "Eeng", "Emed", "Erus", "Este", "Etge"]
STAGES = [(5, "Baby"), (0, "Toddler"), (1, "Child"), (2, "Teen"), (3, "Adult"), (4, "Elder")]   # the game's face ages
HAIR_STAGES = [s for s in STAGES if s[0] != 5]   # babies have no hairstyle: the game's bald baby cap in their skin tone
# The stages the Baby Planner draws in 3D: from toddler on. Every newborn has the game's plain baby head (each
# Sim's stored baby face is the plain head, but about 1 in 8 Sims in the owner's saves, mostly ready-made ones,
# carry tiny leftover baby offsets, up to 1 cm, that a blend would turn into a reshaped baby the game never
# shows), so a baby is shown by its colours instead (the child's "baby" entry).
DRAWN_STAGES = HAIR_STAGES
HEAD_PFX = {5: "bu", 0: "pu", 1: "cu", 2: "t", 3: "a", 7: "a", 4: "e"}
T_OBJD = 0x4F424A44   # an object's definition: furniture and other objects, never a Sim's part
T_MMAT = 0x4C697E5A   # an object's recolour
T_LXNR = 0xCCCEF852   # a Sim's stored face shapes, every age and both sexes (ts2gen/lxnr.py)
BROW_STYLES = ["combed", "bushy", "tweased"]   # the game picks one at birth; it isn't inherited (the install spells "tweased")
# The eye colours' face textures, by the colour's name in the game's catalog.
EYE_TEX = {"Dark Brown": "dkbrown", "Dark Blue": "dkblue", "Alien": "alien", "Light Blue": "ltblue", "Green": "green", "Grey": "gray"}
SKIN_NUM = {"Light": 1, "Medium": 2, "Medium-Dark": 3, "Tan": 3, "Dark": 4}   # "Tan": older tracker data
INDEX_VERSION = 16   # 16: names over 127 letters read whole (2402); 15: clothes that say what they are under "parts" (962); 14: the skin tone a custom overlay is made for; 13: custom make-up overlays and skin faces, hair parts' flags, category, gender and colour (photo matching); 12: pets' coat pictures (du..., fu...); 11: bottoms (outfit 16), for the whole body; 10: custom hair found by its kind, materials by name; 9: each hair group's material; 8: the genetics colour catalog; 7: names by group, geometry nodes, all outfit materials; 6: custom content; 5: outfits
BASES_VERSION = 1   # raise when FaceModel.basis changes: older saved bases are then made again
AGE_BITS = {0: 1, 1: 2, 2: 4, 3: 8 | 64, 4: 16, 5: 32}   # catalog "age" flags: toddler, child, teen, adult (+young adult), elder, baby
# Outfit categories: the catalog's "category" bits (everyday parts carry 1, 2 and 4) and the keys of a Sim's
# outfit lists in their character file (category << 16 | part: part 1 hair, 2 face, 4 top, 8 body, 16 bottom).
# Checked on the catalog's own names (swimwear, pyjamas, tuxedos, tracksuits, parkas...).
OUTFIT_CATS = {"everyday": 1, "formal": 32, "pyjamas": 16, "swimwear": 8, "athletic": 512, "outerwear": 4096}
EVERYDAY_CATS = 7   # (everyday is three of the game's marks: 1, 2 and 4)
# (1096) the other kinds of wear, in the order one is picked for clothes made for several
WEAR_CATS = {"formal": 32, "swimwear": 8, "pyjamas": 16, "athletic": 512, "outerwear": 4096}
GENDER_BITS = {"f": 1, "m": 2}
OUTFIT_BAD = re.compile(r"naked|nude|maternity|mascot|costume|claus|lobot|bigfoot|superhero|witch|zombie|alien|robot|"
                        r"uniform|socialworker|foodjudge|hermit|santa|fairy|grim|repo|police|nanny|maid|gardener|burglar")
HAIR_BAD = ("hat", "bald", "cap", "helmet", "hood", "bandana", "scarf", "costume", "kimono", "rave", "towel", "mask")


# ---------------------------------------------------------------- DBPF reading (by seek, no whole-file reads)

def gz_props(d):
    """{name: value} from a binary property set (catalog parts, a Sim's AGED record): u32 type, u32 name
    length, name, value (u32 length + text, a float, or a u32). Each name is read exactly by its length (the
    byte after it can look like part of a name: a 36-character ID's length byte is "$").
    The XML form (Maxis's own Sims that the game hasn't saved again, e.g. in the Legacy Collection's first
    neighbourhoods: <AnyUint32 key="gender" ...>1</AnyUint32>) is read too."""
    out = {}
    if d[:64].lstrip().startswith(b"<"):
        for m in re.finditer(rb'<Any(\w+)\s+key="([a-z][a-z0-9_$?]*)"[^>]*>([^<]*)</Any\w+>', d):
            kind, name, raw = m.group(1).decode().lower(), m.group(2).decode(), m.group(3).decode("latin1", "replace").strip()
            try:
                val = int(raw, 0) if kind.startswith(("uint", "sint", "int")) else float(raw) if kind.startswith("float") \
                    else raw.lower() == "true" if kind.startswith("bool") else raw
            except ValueError:
                val = raw
            out.setdefault(name, val)
        return out
    types ={b"\x18\xea\x8b\x0b": "s", b"\x08\x87\xc7\xab": "f", b"\xf7\xe4\x61\xeb": "u"}
    for m in re.finditer(rb"(\x18\xea\x8b\x0b|\x08\x87\xc7\xab|\xf7\xe4\x61\xeb)([\x01-\x40])\x00\x00\x00", d):
        n_len = m.group(2)[0]
        v = m.end() + n_len
        name = d[m.end():v]
        if not re.fullmatch(rb"[a-z][a-z0-9_$?]*", name):
            continue
        try:
            kind = types[m.group(1)]
            if kind == "s":
                ln = struct.unpack_from("<I", d, v)[0]
                val = d[v + 4:v + 4 + ln].decode("latin1", "replace")
            elif kind == "f":
                val = struct.unpack_from("<f", d, v)[0]
            else:
                val = struct.unpack_from("<I", d, v)[0]
        except struct.error:
            break
        out.setdefault(name.decode(), val)
    return out


# The colour catalogs the game's genetics use (Catalog/Skins and custom content): hair colours ("hairtone"),
# skin tones and eye colours (face overlays of subtype 3). Each has a GUID ("family") and a "genetic" strength:
# for hair and eyes the lower shows, for skin it places the tone on the light-to-dark scale.
T_HAIRTONE, T_SKINTONE, T_OVERLAY = 0x8C1580B5, 0x4C158081, 0x2C1FD8A1
GENETIC_TYPES = {T_HAIRTONE: "hair", T_SKINTONE: "skin", T_OVERLAY: "eye"}
GUID_RE = re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}")


def _genetic_item(t, d):
    """(guid, kind, name, genetic, subtype) of a hair colour, skin tone or eye colour record, or None."""
    from ts2gen.rig import read_props
    pr = read_props(d) if d else None
    if not pr:
        return None
    guid = str(pr.get("family") or "").strip().lower()
    if not GUID_RE.fullmatch(guid):
        return None
    kind = GENETIC_TYPES[t]
    try:
        sub = int(pr.get("subtype") or 0)
        genetic = float(pr.get("genetic") or 0.0)
    except (TypeError, ValueError):
        return None
    if kind == "eye" and (sub != 3 or str(pr.get("type", "")).lower() != "textureoverlay"):
        return None   # other face overlays (make-up, brows...) aren't genes
    if not math.isfinite(genetic):
        return None
    return guid, kind, str(pr.get("name") or "")[:80], genetic, sub


def _idr_refs(d):
    """A part list's (3IDR's) entries, (type, group, instance, instance-high) each: as many as its count says and its
    bytes hold. (Audit 20 Dec: the count alone was walked, so a damaged 0xFFFFFFFF took minutes for every request.)"""
    cnt = struct.unpack_from("<I", d, 8)[0]
    return [struct.unpack_from("<4I", d, 12 + 16 * k) for k in range(min(cnt, max(0, (len(d) - 12) // 16)))]


def _int_or(v, default=0):
    """A property's whole-number value (a number, or digits in the XML form), or default when it's missing or not one."""
    if isinstance(v, bool):
        return default
    if isinstance(v, int):
        return v
    if isinstance(v, str) and re.fullmatch(r"\s*(?:0x[0-9a-fA-F]{1,8}|\d{1,10})\s*", v):
        return int(v.strip(), 0)
    return default


def overlay_kind(sub, bin_):
    """(13) Which face overlay a texture overlay is, by its subtype and bin as the game's own are (cc_check.MAKEUP_KINDS:
    2 lipstick, 6 blush, 7 eyeshadow or (bin 6) eyeliner, 1 eyebrows, 0 facial hair or (bin 1) stubble, 3 eye colour),
    or None for anything else (pets' coats, the game's own marks)."""
    return {2: "lipstick", 6: "blush", 7: "eyeliner" if bin_ == 6 else "eyeshadow", 1: "brows", 0: "stubble" if bin_ == 1 else "beard",
            3: "eye"}.get(sub)


def _overlay_item(d):
    """A custom face overlay's record for the index: [name, package (filled in later), family, kind, layer, ages,
    gender bits, flags, hairtone, skintone], or None when it isn't a Sim's make-up, brows, facial hair or eye colour."""
    from ts2gen.rig import read_props
    pr = read_props(d) if d else None
    if not pr or str(pr.get("type", "")).lower() != "textureoverlay" or _int_or(pr.get("species"), 1) != 1:
        return None
    kind = overlay_kind(_int_or(pr.get("subtype"), -1), _int_or(pr.get("bin")))
    fam = str(pr.get("family") or "").strip().lower()
    if not kind or not GUID_RE.fullmatch(fam):
        return None
    return [str(pr.get("name") or "")[:80], 0, fam, kind, _int_or(pr.get("layer")), _int_or(pr.get("age")), _int_or(pr.get("gender")),
            _int_or(pr.get("flags")), str(pr.get("hairtone") or "").strip().lower()[:36], str(pr.get("skintone") or "").strip().lower()[:36]]


def genetics_catalog(idx=None):
    """{"hair": [...], "eye": [...], "skin": [...]} of {"id", "name", "genetic", "type"} for the genetics rules:
    the install's and custom content's records when the index has them, the base game's own values otherwise
    (and for any base colour the index lacks)."""
    from ts2gen.genetics import GAME_CATALOG
    out = {k: [dict(it) for it in v] for k, v in GAME_CATALOG.items()}
    found = (idx or {}).get("genetics") or {}
    for kind in out:
        known = {it["id"].lower(): it for it in out[kind]}
        for guid, (k, name, genetic, sub) in sorted(found.items()):
            if k != kind:
                continue
            if guid in known:
                known[guid]["genetic"] = genetic
            else:
                item = {"id": guid, "name": name or "Custom", "genetic": genetic, "custom": 1}
                if kind == "eye":
                    item["type"] = sub
                out[kind].append(item)
                known[guid] = item
    return out


def _package_index(path):
    """[(type, group, inst, inst2, offset, size, compressed)] read from the package's index only. Every size
    and place the file claims is checked against its real length first (a damaged or made-up package could
    otherwise claim gigabytes), and entries that point outside the file are left out. compressed: the part's full
    size as the package's compression list gives it (the game reads it as compressed), or 0."""
    with safefile.open_shared(path) as f:   # (shared: the game may delete or rename a save file meanwhile, audit 7.56)
        def read(o, n):
            f.seek(o)
            return f.read(n)
        try:   # dbpf's one index reader (audit D9); entries that point outside the file are left out
            entries, comp, _ = _dbpf.read_index(read, os.fstat(f.fileno()).st_size, bad_entry="skip")
        except _dbpf.Damaged:
            return []
    return [[t, g, i, i2, o, s, comp.get((t, g, i, i2), 0)] for t, g, i, i2, o, s in entries]


def read_res(path, off, size, comp, limit=None):
    """One resource's bytes, decompressed; with `limit`, only about the first `limit` bytes."""
    with safefile.open_shared(path) as f:
        return _read_from(f, off, size, comp, limit)


def _read_from(f, off, size, comp, limit=None, total=None):
    """Like read_res, from a file that's already open (unbuffered: only the bytes asked for are read).
    `total`: the file's length, if the caller knows it (else it's asked for). `comp`: the full size from
    _package_index; a whole part must unpack to exactly that, or the game refuses it (G8 8.6). True (or a short
    read with `limit`) skips that check."""
    if off + size > (total if total is not None else os.fstat(f.fileno()).st_size):
        raise ValueError("the resource runs past the end of its file")
    f.seek(off)
    d = f.read(size if not limit else min(size, limit * 4 + 64))
    if comp:
        if limit or comp is True:
            return _qfs(d, limit)
        return _qfs(d, size=comp)
    return d[:limit] if limit else d


def bare(name):
    """A resource name as the game matches it: lower case, without the "##0x1c050000!" group prefix custom
    content tools put in front (the game ignores it when one resource names another)."""
    return re.sub(r"^##0x[0-9a-f]{1,8}!", "", (name or "").strip().lower())


def _sgname(d):
    k = d.find(b"cSGResource")
    if k < 0 or k + 20 > len(d):
        return None
    return bare(_name_at(d, k + 19)) or None


def _name_at(d, o):
    """The name at o, by the length in front of it ("" when the data ends first). (2402) A name of 128 letters or more has a length of two bytes:
    read as one, a hair from Downloads whose model has such a name was drawn on the game's own hairstyle of the same ending."""
    try:
        return _sg_str(d, o)[0]
    except IndexError:
        return ""


def _txmt_texture(d):
    """The texture a material names (stdMatBaseTextureName), lower case, with its group prefix if it has one
    (custom content recolours often all name their texture the same and tell them apart by group), or None."""
    k = d.find(b"stdMatBaseTextureName")
    if k < 0 or k + 22 > len(d):
        return None
    k += 21
    return _name_at(d, k).strip().lower() or None


def _txmt_value(d, name):
    """A material property's value as text ("" if it hasn't got it): its name, then a length byte and the value."""
    k = d.find(name.encode())
    if k < 0 or k + len(name) + 1 > len(d):
        return ""
    k += len(name)
    return _name_at(d, k).strip()


def _txmt_blended(d):
    """Does a material blend by its texture's transparency (stdMatAlphaBlendMode "blend": a hair's strand
    layers) rather than draw solid ("none": its base, a hat)? The game's sim materials (its SimStandardMaterial
    shader) draw a blended one without writing depth, so it never hides what's drawn after it."""
    return _txmt_value(d, "stdMatAlphaBlendMode").lower() not in ("", "none")


def cut_at(alpha, both=False):
    """(2380) Where a solid part's picture is left out, as the page's shader takes it (0 to 1), from its material's
    alpha test (_txmt_alpha_test): leaves and branches on trees and bushes were drawn as whole plates without it.
    front (9.13): drawn from the front only, as the game draws all but the few materials that ask for both sides (_txmt_both): leaves are
    held twice, facing each way, and the dark back of the far one showed round each leaf as a thin outline."""
    return {"cut": alpha / 255, **({} if both else {"front": 1})} if alpha else {}


def _txmt_both(d):
    """Does a material ask for both its sides to be drawn (its stdMatCullMode "none")?"""
    return _txmt_value(d, "stdMatCullMode").lower() == "none"


def _run_on(clamped, uv):
    """(2312) {"repeat": 1} for a solid piece whose texture places run past its picture, which the game then lays again (unless its material
    says "clamp"); {} for every other."""
    return {} if clamped or all(-0.01 <= c <= 1.01 for p in uv for c in p) else {"repeat": 1}


def _txmt_clamped(d):
    return _txmt_value(d, "stdMatBaseTextureAddressingU").lower() == "clamp"


def _txmt_type(d):
    """A material's kind, the third name after its cSGResource header ("StandardMaterial", "SimSkin", or "Null":
    a group the game doesn't draw, e.g. a goatee's "..._null" group), or "" if it can't be read."""
    k = d.find(b"cSGResource")
    if k < 0:
        return ""
    try:
        i = k + 11 + 8   # then two numbers, the resource's name and its description's name
        for _ in range(2):
            i = _sg_str(d, i)[1]
        return _sg_str(d, i)[0]
    except IndexError:
        return ""


def _txmt_kind(d):
    """How the game's material scripts (Materials.package) draw a material, beyond its texture and blending:
    "skin" for a "SimSkin" one (a hairstyle's solid base: the game paints the Sim's bare scalp under its texture,
    so where the hair texture is see-through the scalp shows, as on a semi-bald head), "plain" for a
    "StandardMaterial" (a full beard, the twain and handlebar moustaches, some hats' parts: lit without the
    0.8 the game dims its Sim materials by, blended without writing depth and drawn on the side facing the camera
    only), "plain-both" for one whose stdMatCullMode is "none" (both sides), else "" (a Sim material)."""
    kind = _txmt_type(d)
    if kind == "SimSkin":
        return "skin"
    if kind == "StandardMaterial":
        return "plain-both" if _txmt_value(d, "stdMatCullMode").lower() == "none" else "plain"
    return ""


# The bare scalp the game paints under a hairstyle's base (its "SimSkin" material), as its own bald hairstyles
# use it: an elder's own, the women's for teen and grown-up girls, the men's for everyone else, in the Sim's
# skin tone ("emhairbald-skin-s2").
def scalp_texture(age, sex, tone):
    pfx = "e" + sex if age == 4 else "uf" if sex == "f" and age in (2, 3) else "um"
    return "%shairbald-skin-s%d" % (pfx, max(1, min(5, int(tone or 2))))


def _txmt_sim_hair(d):
    """Is a material one of the game's "sim hair" materials (simHairFlag true: a Sim's stored beard or moustache)?
    The game's sim material script (Materials.package, CreateSimStandardMaterialDX9 / SimHairAlphaState) draws a
    blended one writing depth and leaving out pixels of transparency 60 or less, unlike other blended hair."""
    return _txmt_value(d, "simHairFlag").lower() == "true"


def _txmt_alpha_test(d):
    """The transparency below which the game leaves a material's pixels out (0 to 255, the shader's
    "alphaTest ... acceptIfGreaterOrEqual" with stdMatAlphaRefValue), or 0 if it doesn't test. Most hair
    materials don't; about 1 in 30 do (some hats, ribbons and solid hair cut-outs, at 127, 110 or 90)."""
    if _txmt_value(d, "stdMatAlphaTestEnabled") not in ("1", "true"):
        return 0
    try:
        return max(0, min(255, int(float(_txmt_value(d, "stdMatAlphaRefValue") or 127))))
    except ValueError:
        return 127


def _rcol_link(d, typ):
    """(group, instance) of the first link of a type in an RCOL resource's header (a geometry node's link to
    its mesh), or None."""
    try:
        rcol = struct.unpack_from("<I", d, 0)[0]
        if rcol == 0xFFFF0001:
            n, at, size = struct.unpack_from("<I", d, 4)[0], 8, 16
        else:
            n, at, size = rcol, 4, 12
        for k in range(min(n, 64)):
            g, i = struct.unpack_from("<2I", d, at + k * size)
            t = struct.unpack_from("<I", d, at + k * size + size - 4)[0]
            if t == typ:
                return g, i
    except struct.error:
        pass
    return None


def _gmnd_names(d):
    """The geometry node names a shape lists, bare. Each is read exactly by the length in front of it (a name can hold
    dots, "#", "!"... and the length itself can look like a letter; 128 or more takes two bytes, 2402)."""
    out, end_tag = [], b"_tslocator_gmnd"
    for m in re.finditer(re.escape(end_tag), d):
        e = m.end()
        for start in range(max(1, e - 511), m.start()):   # the longest that fits: a letter inside can look like a length too
            n = e - start
            fits = d[start - 1] == n if n < 128 else start > 1 and d[start - 2] == n & 0x7F | 0x80 and d[start - 1] == n >> 7
            if fits and all(32 <= c < 127 for c in d[start:e]):
                out.append(bare(d[start:e - len(end_tag)].decode("latin1")))
                break
    return out


def _shape_parts(d):
    """[(mesh group, material name)] a shape gives, both bare and in lower case: the material each group of its
    mesh uses unless the catalog part overrides it. After the shape's geometry node names comes a count, then
    per group its name, its material's name (the TXMT's name without "_txmt") and 9 more bytes. [] if it can't
    be read."""
    ends = [m.end() for m in re.finditer(rb"_tslocator_gmnd", d)]
    if not ends:
        return []
    o, out = ends[-1], []
    try:
        n = struct.unpack_from("<I", d, o)[0]; o += 4
        if not 0 < n <= 64:
            return []
        for _ in range(n):
            pair = []
            for _ in range(2):
                text, o = _sg_str(d, o)
                if o > len(d) or not all(" " <= c < "\x7f" for c in text):
                    return []
                pair.append(bare(text))
            o += 9
            out.append(tuple(pair))
    except (struct.error, IndexError):
        return []
    return out


# ---------------------------------------------------------------- GMDC meshes

def parse_gmdc(d):
    o = [0]

    def u32():
        v = struct.unpack_from("<I", d, o[0])[0]; o[0] += 4; return v

    def u16():
        v = struct.unpack_from("<H", d, o[0])[0]; o[0] += 2; return v

    def s7():
        o[0] = _sg_str(d, o[0])[1]

    rcol = u32()   # 0xFFFF0001 then a link count; older files start with the link count itself
    links_n = u32() if rcol == 0xFFFF0001 else rcol
    o[0] += links_n * (16 if rcol == 0xFFFF0001 else 12)   # the resource's own links (usually none)
    blocks = u32()   # (not "o[0] += 4 * u32()": that would lose u32's own step forward)
    o[0] += 4 * blocks                                         # block type ids
    s7(); u32(); ver = u32(); s7(); u32(); u32(); s7()
    els = []
    for _ in range(u32()):
        u32(); ident = u32(); rep = u32(); u32(); u32(); bs = u32()
        data = d[o[0]:o[0] + bs]; o[0] += bs
        ic = u32(); o[0] += ic * (2 if ver == 4 else 4)
        els.append((ident, rep, data))
    links = []
    for _ in range(u32()):
        ic = u32(); idx = [u16() for _ in range(ic)]; refsz = u32(); u32()
        for _ in range(3):
            ac = u32(); o[0] += 2 * ac
        links.append((idx, refsz))
    groups = []
    for _ in range(u32()):
        u32(); li = u32(); name, o[0] = _sg_str(d, o[0])
        fc = u32(); faces = list(struct.unpack_from("<%dH" % fc, d, o[0])); o[0] += 2 * fc
        u32(); sc = u32(); bones = list(struct.unpack_from("<%dH" % sc, d, o[0])); o[0] += 2 * sc
        groups.append((li, name, faces, bones))
    # the bones' bind pose: per bone a rotation (x, y, z, w) and a translation, from the mesh's space to the bone's
    joints = []
    try:
        for _ in range(u32()):
            joints.append((struct.unpack_from("<4f", d, o[0]), struct.unpack_from("<3f", d, o[0] + 16)))
            o[0] += 28
    except struct.error:
        joints = []
    # its blend shapes, in order: (group, name), e.g. ("faceblends", "l_ycorner") for a head
    morphs = []
    try:
        for _ in range(u32()):
            pair = []
            for _ in range(2):
                n = d[o[0]]; pair.append(d[o[0] + 1:o[0] + 1 + n].decode("latin1").lower()); o[0] += 1 + n
            morphs.append(tuple(pair))
    except (struct.error, IndexError):
        morphs = []
    return {"els": els, "links": links, "groups": groups, "joints": joints, "morphs": morphs}


def element(g, ident, fmt="<3f", rep=0):
    """An element's values joined over every linkage the mesh's groups use (meshes can come in pieces)."""
    out, seen = [], []
    for li, *_ in g["groups"]:
        if li in seen or li >= len(g["links"]):
            continue
        seen.append(li)
        for k in g["links"][li][0]:
            e = g["els"][k]
            if e[0] == ident and e[1] == rep and e[2]:
                out += list(struct.iter_unpack(fmt, e[2]))
                break
    return out


def triangles(g):
    out, base, seen = [], 0, {}
    for li, _, f, *_ in g["groups"]:
        if li not in seen:
            seen[li] = base; base += g["links"][li][1]
        o = seen[li]
        out += [(f[k] + o, f[k + 1] + o, f[k + 2] + o) for k in range(0, len(f) - 2, 3)]
    return out


def solid_group(name):
    """Is a mesh group drawn solid? Hairstyles have a solid base ("hair", "noblend"), whose material has no
    blending (stdMatAlphaBlendMode none), and see-through strand layers ("alpha5", "hair_alpha3", "bangs_l1"),
    which blend (checked on the materials of 60 Maxis hairstyles)."""
    return not re.search(r"alpha|bangs|_l\d", name.lower())


class Mesh:
    def __init__(self, data):
        g = parse_gmdc(data)
        self.v = element(g, E_POS)
        self.uv = element(g, E_UV, "<2f")
        self.n = element(g, E_NORM)    # the game's own shading directions (used for hair, which isn't reshaped)
        self.t = triangles(g)
        self.groups = [gr[1] for gr in g["groups"]]
        # how many of the triangles (in order) belong to each group, so solid ones can be put first
        self.group_sizes = [len(gr[2]) // 3 for gr in g["groups"]]
        self._g = g   # kept for skin(): the bone weights are only read for outfits


# ---------------------------------------------------------------- the install index

def _scan_packages(jobs, owner=None, total=None, keep=None):
    """What each of a batch of (path, is custom content) packages holds: where each head, template, slider,
    texture, catalog part and outfit is. {path: findings}, the package number in each place left as 0 (it's
    set when everything is joined, so a package's findings can be kept and reused while it doesn't change).
    Custom content keeps everything that could be a Sim's part (its names follow no pattern), and its
    materials and shapes by type and instance too, as its own references often give no group.
    Module-level, so helper processes can run it.
    keep (Studio 0.70c): (mesh names, texture names) patterns kept instead of the usual ones (glasses and jewellery,
    which the index leaves out), for a one-off look through a few packages."""
    keep_mesh = re.compile(keep[0] if keep else r"(face|hair|arch|mask|mod|body|top|bottom)")
    keep_tex = re.compile(keep[1] if keep else r"(face|hair|eye|brow|body|top|bottom)|^[df]u[a-z]")   # (12: dogs' and cats' coats, ears and tails)
    found = {}
    for n, (path, cc) in enumerate(jobs):
        if owner is not None:
            owner.progress = n / max(1, total or len(jobs))
        gmdc, tex, gzps, tgi, idr, outfits, ti, gmnd, gmdc_gi, genetics, txmt = {}, {}, {}, {}, {}, {}, {}, {}, {}, {}, {}
        overlays, skinfaces = {}, {}
        found[path] = {"gmdc": gmdc, "tex": tex, "gzps": gzps, "tgi": tgi, "idr": idr, "outfits": outfits, "ti": ti,
                       "gmnd": gmnd, "gmdc_gi": gmdc_gi, "genetics": genetics, "txmt": txmt, "overlays": overlays, "skinfaces": skinfaces}
        try:
            entries = _package_index(path)
            fh = safefile.open_shared(path)   # one handle per package, not one per resource (shared: a save file)
            file_size = os.fstat(fh.fileno()).st_size
        except (OSError, struct.error, ValueError, MemoryError):
            continue   # damaged or unreadable: it just adds nothing
        # Custom content that's an object or an object's recolour (and holds no Sim part) has no mesh, texture or
        # material a Sim can use, so only its colours are read (audit SC1): big object collections no longer fill
        # the index. The game's own packages are read as always.
        types = {e[0] for e in entries} if cc else ()
        objects_only = cc and T_GZPS not in types and T_3IDR not in types and (T_OBJD in types or T_MMAT in types)
        with fh:
            for t, g, i, i2, off, size, comp in entries:
                if objects_only and t not in GENETIC_TYPES:
                    continue
                if t in GENETIC_TYPES:
                    try:   # (audit of 8.47, item 24) read once for both uses, and never one that unpacks to more than any real one
                        body = _read_from(fh, off, size, comp, total=file_size) if size < 65536 and (comp or 0) < 65536 else b""
                    except Exception:  # noqa: BLE001 - one damaged record is skipped
                        body = None
                    try:
                        item = _genetic_item(t, body) if body is not None else None
                    except Exception:  # noqa: BLE001
                        item = None
                    if item:
                        genetics.setdefault(item[0], item[1:])   # [kind, name, genetic, subtype]
                    if cc and t == T_OVERLAY and body:   # (13: custom make-up, brows, beards and eyes, for photo Sims)
                        try:
                            ov = _overlay_item(body)
                        except Exception:  # noqa: BLE001 - one damaged record is skipped
                            ov = None
                        if ov:
                            overlays["%08x:%08x" % (g, i)] = ov
                    continue
                if t not in (T_GMDC, T_TXTR, T_LIFO, T_GZPS, T_SHPE, T_TXMT, T_3IDR, T_GMND) or (t == T_GMND and not cc):
                    continue   # (geometry nodes matter only for custom content: the game's share their meshes' names)
                loc = [0, off, size, comp]
                if t == T_3IDR:
                    idr["%08x:%08x" % (g, i)] = loc
                    continue
                try:
                    head = _read_from(fh, off, size, comp, limit=3000 if t == T_GZPS else 400, total=file_size)
                except Exception:  # noqa: BLE001 - one damaged resource (often in custom content) is skipped
                    continue
                if t == T_GZPS:
                    s = [x.decode("latin1") for x in re.findall(rb"[ -~]{2,}", head)]
                    try:
                        pr = gz_props(head)
                    except Exception:  # noqa: BLE001 - unreadable properties: told apart by their words as before
                        pr = {}
                    # Custom hair is a part whose "outfit" is 1 (hair; hats on hair too), not only one with a mesh
                    # group called "hair": it often names its groups otherwise ("Base_Mesh") or names none (no
                    # "override" properties: its shape's own materials are used), and wasn't found before. The
                    # game's own parts are found as always (the new way would add 1,729 of its hats, and with them
                    # change which hairstyles the Baby Planner picks).
                    # (962) The oldest parts say what they are under "parts" instead: 90 of the game's outfits that Create-a-Sim offers (summer
                    # dresses, trench coats, children's parkas). People's only (species 1): pets' bodies are marked the same way.
                    kind = pr["outfit"] if "outfit" in pr else pr.get("parts") if pr.get("species", 1) == 1 else None
                    is_hair = kind == 1 if cc and isinstance(kind, int) else "hair" in s
                    name_at = s.index("name") + 1 if "name" in s else len(s)
                    hname = pr.get("name") if isinstance(pr.get("name"), str) else s[name_at] if name_at < len(s) else ""
                    if is_hair and hname.strip():
                        fam = pr.get("family") if isinstance(pr.get("family"), str) else s[s.index("family$") + 1] \
                            if "family$" in s and s.index("family$") + 1 < len(s) else ""
                        am = re.search(rb"\x03\x00\x00\x00age(....)", head)
                        ages = pr.get("age") if isinstance(pr.get("age"), int) else struct.unpack("<I", am.group(1))[0] if am else 0
                        # which material each mesh group gets ("override<N>subset" -> its 3IDR entry), as for outfits
                        try:
                            ovr = [[str(pr.get("override%dsubset" % k, "")).lower(), pr.get("override%dresourcekeyidx" % k)]
                                   for k in range(min(int(pr.get("numoverrides", 0) or 0), 16))]
                        except (TypeError, ValueError):   # unreadable: the shape's own materials for all
                            ovr = []
                        # (13) the fields photo matching chooses hair by (research E1): flags (1 hidden, 2 hat), category
                        # (1 everyday), gender (1 female, 2 male) and hairtone (the colour's GUID)
                        gzps["%08x:%08x" % (g, i)] = [bare(hname), 0, fam.lower(), ages, ovr, _int_or(pr.get("flags")), _int_or(pr.get("category")),
                                                      _int_or(pr.get("gender")), str(pr.get("hairtone") or "").strip().lower()[:36]]
                    elif "skin" in s:
                        pr = gz_props(head)
                        if cc and pr.get("outfit") == 2 and isinstance(pr.get("name"), str) and GUID_RE.fullmatch(str(pr.get("skintone") or "").strip()):
                            # (13) a custom skin tone's face part: [name, package, skin tone GUID, ages, gender bits]; its
                            # texture is found through its list of parts when a photo Sim wears it (Planner.skin_face)
                            skinfaces["%08x:%08x" % (g, i)] = [bare(pr["name"]), 0, str(pr["skintone"]).strip().lower(), _int_or(pr.get("age")), _int_or(pr.get("gender"))]
                        if kind in (4, 8, 16) and isinstance(pr.get("name"), str):
                            # [name, package, ages, gender bits, category bits, 4 top / 8 body / 16 bottom, flags, shape idx, material idx]
                            # every material the part gives a mesh group ("override<N>subset" -> its material)
                            # (audit 20 Dec: every number read as a number, so one odd part can't stop the index or the lists)
                            mats = [[str(pr.get("override%dsubset" % k, "")).lower(), pr.get("override%dresourcekeyidx" % k)]
                                    for k in range(min(_int_or(pr.get("numoverrides")), 16))]
                            outfits["%08x:%08x" % (g, i)] = [bare(pr["name"]), 0, _int_or(pr.get("age")), _int_or(pr.get("gender")),
                                                             _int_or(pr.get("category")), kind, _int_or(pr.get("flags")),
                                                             pr.get("shapekeyidx", 1), pr.get("override0resourcekeyidx", 2), mats,
                                                             str(pr.get("skintone", "")).lower() if "naked" in pr["name"].lower() else ""]
                    continue
                name = _sgname(head)
                if not name:
                    continue
                if t == T_GMND:
                    if cc:   # the game's own nodes and meshes share names; custom content's needn't
                        link = _rcol_link(head, T_GMDC)
                        if link:
                            gmnd[name] = [0, "%08x:%08x" % link]
                    continue
                if t == T_GMDC and (cc or keep_mesh.search(name)):
                    gmdc.setdefault(name, loc)
                    if cc:
                        gmdc_gi["%08x:%08x" % (g, i)] = loc
                elif t in (T_TXTR, T_LIFO) and (cc or keep_tex.search(name)):
                    tex.setdefault(name, loc)
                    if cc:   # also by group: recolours often all use one name, each in its own group
                        tex["%08x:%s" % (g, name)] = loc
                elif t in (T_SHPE, T_TXMT) and (cc or re.search(r"hair|body|top|bottom", name)):
                    tgi["%08x:%08x:%08x" % (t, g, i)] = loc
                    if t == T_TXMT:   # by name too: a shape names each mesh group's material ("..._txmt" left off)
                        txmt[name] = loc
                    if cc:
                        ti["%08x:%08x" % (t, i)] = loc
    return found


def _merge_index(found, pkgs, cc_from, sig):
    """Every package's findings joined in the order the game loads them: among the game's own packages the
    first wins for meshes and textures and the last for parts and materials (as one pass always did); custom
    content (pkgs[cc_from:]) comes after and wins over the game and over earlier custom content, as in the
    game (it loads Downloads last, in alphabetical order)."""
    out = {kind: {} for kind in ("gmdc", "tex", "gzps", "tgi", "idr", "outfits", "ti", "gmnd", "gmdc_gi", "genetics", "txmt", "overlays", "skinfaces")}
    for pi, path in enumerate(pkgs):
        parts = found.get(path) or {}
        cc = pi >= cc_from
        for kind, items in parts.items():
            dest = out.setdefault(kind, {})
            if kind == "genetics":   # a colour's genetic strength: the game's own first, then custom content's
                for k, v in items.items():
                    if cc or k not in dest:
                        dest[k] = list(v)
                continue
            slot = 1 if kind in ("gzps", "outfits", "overlays", "skinfaces") else 0
            for k, v in items.items():
                if kind == "idr":
                    k = "%d:%s" % (pi, k)
                if kind in ("gmdc", "tex") and not cc and k in dest:
                    continue   # the game's own: the first package wins
                v = list(v); v[slot] = pi
                dest[k] = v
    return {"version": INDEX_VERSION, "sig": sig, "pkgs": pkgs, "cc_from": cc_from, **out}


def free_memory_mb():
    """Physical memory free right now, in MB (Windows' own count), or None if it can't be told."""
    if os.name != "nt":
        return None
    try:
        import ctypes

        class MemStatus(ctypes.Structure):
            _fields_ = [("dwLength", ctypes.c_uint32), ("dwMemoryLoad", ctypes.c_uint32),
                        ("ullTotalPhys", ctypes.c_uint64), ("ullAvailPhys", ctypes.c_uint64),
                        ("ullTotalPageFile", ctypes.c_uint64), ("ullAvailPageFile", ctypes.c_uint64),
                        ("ullTotalVirtual", ctypes.c_uint64), ("ullAvailVirtual", ctypes.c_uint64),
                        ("ullAvailExtendedVirtual", ctypes.c_uint64)]
        m = MemStatus(); m.dwLength = ctypes.sizeof(m)
        if ctypes.WinDLL("kernel32").GlobalMemoryStatusEx(ctypes.byref(m)):
            return m.ullAvailPhys // 2**20
    except Exception:  # noqa: BLE001
        pass
    return None


# What one helper process needs at most (measured peaks: 29-44 MB reading the install, a little more for
# similar faces), with room to spare; and the free memory always left for Windows and the game.
HELPER_MB = {"index": 60, "shapes": 90}
_POOLS = set()   # helper pools at work, so closing the tracker can end them (end_helpers)


def _end_pool(pool):
    """(audit of 8.47, item 22) End a pool's helper processes now, one that hangs included. Python waits for every
    helper before it exits, so a stuck one kept the closed tracker, and its data file, open for ever. Helpers only
    read the game's files, so nothing is lost."""
    procs = list((getattr(pool, "_processes", None) or {}).values())
    pool.shutdown(wait=False, cancel_futures=True)
    for p in procs:
        try:
            p.terminate()
        except Exception:  # noqa: BLE001 - it has ended already
            pass
    _POOLS.discard(pool)


def end_helpers():
    """End every helper process still at work (the tracker is closing)."""
    for pool in list(_POOLS):
        _end_pool(pool)


BATCH_LIMIT = 900   # seconds one batch of the 3D index may take on a helper before it's read here instead
SAVE_EVERY = 60     # seconds between saves of the per-package findings while the 3D index is read
# Textures go to the page at the game's own full size (faces and hair 512, outfits and body skin 1024), at
# most this wide; the tracker keeps at most TEXTURE_BUDGET bytes of them ready.
TEXTURE_SIZE = 1024
TEXTURE_BUDGET = 192 * 2**20
OB_MAKERS = 8000   # (1656) how many things' pictures the planner can read again once they've been dropped
TEXTURE_MAX_BYTES = 24 * 2**20   # one texture: a 2048-pixel picture with no smaller copies is 16 MB
KEEP_FREE_MB, KEEP_FREE_GAME_MB = 1024, 2048


def helper_count(game_running=None, job="index"):
    """Helper processes for a big one-off job, scaled to the PC: up to 8, always leaving two cores free;
    at most 2 while The Sims 2 runs; and only as many as fit in free memory while still leaving 1 GB free
    (2 GB with the game running, as it needs plenty). 1 means no helpers: the job runs as it always did."""
    cores = os.cpu_count() or 1
    try:
        busy = bool(game_running and game_running())
    except Exception:  # noqa: BLE001
        busy = True
    n = max(1, min(2 if busy else 8, cores - 2))
    free = free_memory_mb()
    if free is None:
        return min(n, 2)
    room = (free - (KEEP_FREE_GAME_MB if busy else KEEP_FREE_MB)) // HELPER_MB.get(job, 90)
    return max(1, min(n, int(room)))


def _lowest_priority():
    """In a helper process: Windows' idle priority, so it only uses processor time nothing else wants."""
    if os.name == "nt":
        try:
            import ctypes
            k32 = ctypes.WinDLL("kernel32")
            k32.GetCurrentProcess.restype = ctypes.c_void_p
            k32.SetPriorityClass.argtypes = (ctypes.c_void_p, ctypes.c_uint32)
            k32.SetPriorityClass(k32.GetCurrentProcess(), 0x40)   # IDLE_PRIORITY_CLASS
        except Exception:  # noqa: BLE001
            pass


def kept_catalog(data_dir, downloads=None):
    """The colour catalog Install._keep_catalog kept for a Downloads folder (or for the game alone), else the
    base game's own values. Never raises."""
    try:
        with open(os.path.join(data_dir, "genetics_catalog.json"), encoding="utf-8") as f:
            kept = json.load(f)
        folders = kept.get("folders") or {}
        key = os.path.normcase(os.path.abspath(downloads)) if downloads else ""
        cat = folders.get(key) or folders.get("")
        if isinstance(cat, dict) and all(isinstance(cat.get(k), list) for k in ("hair", "eye", "skin")):
            return cat
    except (OSError, ValueError, AttributeError):
        pass
    return genetics_catalog(None)


def install_for(location):
    """The game install that plays a save location's games: discovery.install_for, under the name the server and
    the tests use (they stand in for it here)."""
    return discovery.install_for(location)


def _inside(path, folder):
    """True when path is in folder (Windows letter case ignored)."""
    p, f = os.path.normcase(path), os.path.normcase(folder).rstrip("\\/")
    return p.startswith(f + os.sep)


CC_RECHECK = 120   # seconds: how often a Downloads folder Windows isn't watching is looked at again for new custom content


IN_GAME_FOLDER = ("The tracker's data folder is inside the game's own folder, where it keeps nothing of its own. Close the tracker, move its folder "
                  "somewhere else, such as your desktop, and start it from there.")


class Install:
    """Where each head, template, slider, texture and catalog hair part lives in the game's install."""

    def __init__(self, data_dir, game_running=None):
        self.data_dir = data_dir
        self.cache = os.path.join(data_dir, "face3d_index.json")
        self.parts_cache = os.path.join(data_dir, "face3d_packages.json")   # each package's findings, by its time and size
        self.game_running = game_running or (lambda: False)
        self.idx = None
        self.error = None
        self.building = False
        self.progress = 0.0      # 0..1 while the index is being built
        self.downloads = None    # the Downloads folder whose custom content is in the index
        self._checked = 0.0
        self._seen = None        # (phase 5.4) the change notices' stamps when the index was last checked
        self.on_new_index = []   # (phase 5.4) called with the new index each time it's made or read again
        self._lock = threading.Lock()

    def _packages(self):
        out = []
        for root in discovery.game_folders(discovery.game_installs()):
            for dp, dn, fn in os.walk(root):
                parts = set(dp.lower().split(os.sep))
                if "tsdata" not in parts or "locale" in parts or not (parts & {"3d", "sims3d", "skins"}):
                    continue
                out += [os.path.join(dp, f) for f in fn if f.lower().endswith(".package")]
        return sorted(out)

    @staticmethod
    def _cc_packages(folder, got=None):
        """Every .package in a Downloads folder and its subfolders, in the order the game loads them. From the shared
        reading of the folder (ccfolder, phase 5.5), as its own os.walk gave it."""
        import loadorder
        out = []
        if folder and os.path.isdir(folder):
            got = got or ccfolder.reading(folder)
            # (phase 4.2) paths spelled as `folder` is: the shared reading may have been made by another part with the
            # folder's name in other letter case, and the index's file list (its sig) must match the kept one
            out = [os.path.join(folder, os.path.relpath(p, got.folder)) for p in got.files() if p.lower().endswith(".package")]
        return sorted(out, key=lambda p: loadorder.key(os.path.relpath(p, folder)))   # (G8 follow-up 2)

    @staticmethod
    def _sig(pkgs, got=None):
        """[[path, size, whole seconds]] of each package that's there; `got` (a ccfolder reading) stats its own files
        once for everyone."""
        sig = []
        for p in pkgs:
            try:
                st = got.stat(os.path.join(got.folder, os.path.relpath(p, got.folder))) if got is not None and _inside(p, got.folder) else os.stat(p)
                sig.append([p, st.st_size, int(st.st_mtime)])
            except OSError:
                pass
        return sig

    def _stamps(self):
        return (notices.stamp(notices.DOWNLOADS), notices.stamp(notices.GAME_FOLDER), notices.stamp(notices.MADE))

    def ready(self, downloads=None):
        """The index (the game's files and, if given, the custom content in a Downloads folder), loading or
        bringing it up to date if needed (call from a worker thread). Only packages added or changed since the
        last time are read again, so a big custom content collection costs a while once, then moments."""
        with self._lock:
            folder = os.path.normcase(os.path.abspath(downloads)) if downloads else self.downloads
            if folder is None and self.idx is None:
                folder = self._kept_folder()   # (7.88: the warm-up at start names none)
            now = __import__("time").time()
            # (phase 5.4) looked at again when a change notice says the game folders or Downloads changed; where Windows
            # isn't watching the Downloads folder, every 2 minutes as before
            same = self.idx is not None and folder == self.downloads and self._seen == self._stamps()
            if same and now - self._checked < (notices.BACKSTOP if folder and notices.watched(folder) else CC_RECHECK):
                return self.idx
            self.building = self.idx is None
            try:
                if self.idx is None and not discovery.tracker_there(self.data_dir) and discovery.game_folder_over(self.data_dir):   # (1188: every list here is made after this one, so none is)
                    raise RuntimeError(IN_GAME_FOLDER)
                seen = self._stamps()
                pkgs = self._packages()
                if not pkgs:
                    # (8.35) Faces and Babies show this with a button to Settings' game folders (it says where to look)
                    raise RuntimeError("The tracker can't find where The Sims 2 is installed. Check Settings → Game folders & packs.")
                got = ccfolder.reading(folder) if folder and os.path.isdir(folder) else None
                cc = self._cc_packages(folder, got)
                sig = self._sig(pkgs + cc, got) + [[folder or "", 0, 0]]
                self._checked = now
                self._seen = seen
                if self.idx is not None and self.idx.get("sig") == sig:
                    self.downloads = folder
                    return self.idx
                try:
                    with open(self.cache, encoding="utf-8") as f:
                        cached = json.load(f)
                    if cached.get("version") == INDEX_VERSION and cached.get("sig") == sig:
                        self.idx, self.downloads = cached, folder
                        self._keep_catalog(folder)
                        self._tell_new()
                        return self.idx
                except (OSError, ValueError):
                    pass
                self.building = True
                self.progress = 0.0
                idx = self._refresh(pkgs, cc, sig)
                self.idx, self.downloads = idx, folder   # used even if it can't be kept: it was made again at every request
                try:
                    safefile.write_json(self.cache, idx)
                except OSError as e:
                    log.warning("3D faces: couldn't keep the index: %s", e)
                self._keep_catalog(folder)
                self._tell_new()
                return self.idx
            finally:
                self.building = False

    def _tell_new(self):
        """(phase 5.4) Everything made from the index (the 3D faces' hair lists and the rest) is made again from the
        new one: each listener in on_new_index is told."""
        for fn in list(self.on_new_index):
            try:
                fn(self.idx)
            except Exception:  # noqa: BLE001
                log.exception("3D faces: couldn't bring something up to date with the new index")

    def _kept_folder(self):
        """The Downloads folder the kept index was made with, if it's still there (else None). The tracker's warm-up
        at start names no folder: without this, the kept index (made with the game's Downloads) never matched, and
        every start read the game's 3D files again, then once more when a Sim was drawn (7.88)."""
        try:
            with open(self.cache, encoding="utf-8") as f:
                last = json.load(f).get("sig", [[None]])[-1][0]
        except (OSError, ValueError, AttributeError, IndexError, TypeError):
            return None
        return last if isinstance(last, str) and last and os.path.isdir(last) else None

    def _keep_catalog(self, folder):
        """Keep the colour catalog (with this Downloads folder's custom colours) where the rest of the tracker
        can read it without the 3D index: genetics_catalog.json, one entry per Downloads folder."""
        path = os.path.join(os.path.dirname(self.cache), "genetics_catalog.json")
        try:
            with open(path, encoding="utf-8") as f:
                kept = json.load(f)
            if not isinstance(kept, dict) or kept.get("version") != INDEX_VERSION:
                kept = {}
        except (OSError, ValueError):
            kept = {}
        folders = kept.get("folders") if isinstance(kept.get("folders"), dict) else {}
        cat = genetics_catalog(self.idx)
        if folders.get(folder or "") == cat:
            return
        folders[folder or ""] = cat
        try:
            safefile.write_json(path, {"version": INDEX_VERSION, "folders": folders})
        except OSError as e:
            log.warning("3D faces: couldn't keep the colour catalog: %s", e)


    def _refresh(self, pkgs, cc, sig):
        """Read the packages that are new or changed (on helper processes when there are many), reuse the rest."""
        try:
            with open(self.parts_cache, encoding="utf-8") as f:
                kept = json.load(f)
            kept = kept.get("packages", {}) if kept.get("version") == INDEX_VERSION else {}
        except (OSError, ValueError, AttributeError):
            kept = {}
        stamp = {p: [size, mtime] for p, size, mtime in self._sig(pkgs + cc)}
        all_pkgs = [p for p in pkgs + cc if p in stamp]
        game = set(pkgs)
        todo = [(p, p not in game) for p in all_pkgs if p not in kept or kept[p][:2] != stamp[p]]
        found = {p: kept[p][2] for p in all_pkgs if p in kept and kept[p][:2] == stamp[p]}
        saved_at = [time.monotonic()]

        def keep_now(part, final=False):
            """Save what's been read so far (every SAVE_EVERY seconds, and at the end): a restart in the middle
            of a big first index only reads what wasn't done (audit SC1)."""
            found.update(part)
            if not final and time.monotonic() - saved_at[0] < SAVE_EVERY:
                return
            saved_at[0] = time.monotonic()
            keep = {p: stamp[p] + [found[p]] for p in all_pkgs if p in found} if not final else \
                {p: stamp[p] + [found.get(p, {})] for p in all_pkgs}
            try:
                safefile.write_json(self.parts_cache, {"version": INDEX_VERSION, "packages": keep})
            except OSError as e:
                log.warning("3D faces: couldn't keep the package list: %s", e)
        if todo:
            self._scan(todo, self.workers(), keep_now)
        keep_now({}, final=True)
        game_list = [p for p in pkgs if p in stamp]
        return _merge_index(found, game_list + [p for p in cc if p in stamp], len(game_list), sig)

    def workers(self):
        """Helper processes for reading the install the first time (see helper_count)."""
        return helper_count(self.game_running, "index")

    def _scan(self, todo, workers=1, on_part=None):
        """{path: findings} for the packages in todo, on helper processes at Windows' lowest priority when
        there are many (they only use spare processor time, so a running game never waits for them). Each batch
        has its own time limit: one that fails or runs over is read here on one core, and what the other helpers
        read is kept (audit SC1). `on_part(findings)` is told each batch's findings as they come in. The result
        is the same either way."""
        found, left = {}, todo

        def got(part):
            found.update(part)
            if on_part:
                on_part(part)
        if workers > 1 and len(todo) > 20:
            left = []
            try:
                import concurrent.futures
                import multiprocessing
                jobs = [j for j in (todo[k::workers * 4] for k in range(workers * 4)) if j]   # small batches, mixed sizes
                pool = concurrent.futures.ProcessPoolExecutor(workers, mp_context=multiprocessing.get_context("spawn"),
                                                              initializer=_lowest_priority)
                _POOLS.add(pool)
                try:
                    futures = [(job, pool.submit(_scan_packages, job)) for job in jobs]
                    for done, (job, fut) in enumerate(futures, 1):
                        try:
                            got(fut.result(timeout=BATCH_LIMIT))
                        except Exception as e:  # noqa: BLE001 - this batch is read on one core below
                            log.warning("3D faces: a helper didn't finish %d of the game's files (%s); reading them here", len(job), e)
                            left += job
                        self.progress = done / len(jobs)
                finally:
                    if left:
                        _end_pool(pool)
                    else:
                        pool.shutdown(wait=True)
                        _POOLS.discard(pool)
            except Exception as e:  # noqa: BLE001 - one core always works
                log.warning("3D faces: reading the game's files on one core instead (%s)", e)
                left = [j for j in todo if j[0] not in found]
        for k in range(0, len(left), 200):   # on one core, in parts, so what's read is saved as it goes
            got(_scan_packages(left[k:k + 200]))
            self.progress = max(self.progress, min(1.0, (len(found) / max(1, len(todo)))))
        return found

    @staticmethod
    def _build(pkgs, sig, owner=None, workers=1):
        """The index of a list of the game's own packages, read in one go (kept for the tests and tools)."""
        ins = Install.__new__(Install)
        ins.progress = 0.0
        found = ins._scan([(p, False) for p in pkgs], workers)
        return _merge_index(found, pkgs, len(pkgs), sig)

    def ref(self, t, g, i):
        """A shape or material by type, group and instance (custom content's own references often give no
        group, so by type and instance as a last resort), or None."""
        loc = self.idx["tgi"].get("%08x:%08x:%08x" % (t, g, i)) or self.idx.get("ti", {}).get("%08x:%08x" % (t, i))
        if not loc:
            return None
        pi, off, size, comp = loc
        return read_res(self.idx["pkgs"][pi], off, size, comp)

    def get(self, kind, key, limit=None):
        loc = self.idx.get(kind, {}).get(key)
        if not loc:
            return None
        pi, off, size, comp = loc
        return read_res(self.idx["pkgs"][pi], off, size, comp, limit)


# ---------------------------------------------------------------- textures

def _c565(c):
    return ((c >> 11 & 31) * 255 // 31, (c >> 5 & 63) * 255 // 63, (c & 31) * 255 // 31)


def dxt_decode(data, w, h, fmt):
    """DXT1 (fmt 4), DXT3 (5) or DXT5 (8) -> RGBA bytes."""
    out = bytearray(w * h * 4); bs = 8 if fmt == 4 else 16; o = 0
    for by in range(0, h, 4):
        for bx in range(0, w, 4):
            co = o if fmt == 4 else o + 8
            c0, c1, bits = struct.unpack_from("<HHI", data, co); a, b = _c565(c0), _c565(c1)
            if c0 > c1 or fmt != 4:
                pal = [a, b, tuple((2 * x + y) // 3 for x, y in zip(a, b)), tuple((x + 2 * y) // 3 for x, y in zip(a, b))]; tr = -1
            else:
                pal = [a, b, tuple((x + y) // 2 for x, y in zip(a, b)), (0, 0, 0)]; tr = 3
            if fmt == 5:
                a64 = int.from_bytes(data[o:o + 8], "little"); alpha = [((a64 >> 4 * k) & 15) * 17 for k in range(16)]
            elif fmt == 8:
                a0, a1 = data[o], data[o + 1]; ab = int.from_bytes(data[o + 2:o + 8], "little")
                ap = [a0, a1] + ([((6 - k) * a0 + (k + 1) * a1) // 7 for k in range(6)] if a0 > a1
                                 else [((4 - k) * a0 + (k + 1) * a1) // 5 for k in range(4)] + [0, 255])
                alpha = [ap[(ab >> 3 * k) & 7] for k in range(16)]
            else:
                alpha = [0 if (bits >> 2 * k) & 3 == tr else 255 for k in range(16)]
            for k in range(16):
                x, y = bx + (k & 3), by + (k >> 2)
                if x < w and y < h:
                    c = pal[(bits >> 2 * k) & 3]; q = 4 * (y * w + x)
                    out[q:q + 4] = bytes((c[0], c[1], c[2], alpha[k]))
            o += bs
    return bytes(out)


def png(w, h, rgba):
    raw = b"".join(b"\x00" + bytes(rgba[y * w * 4:(y + 1) * w * 4]) for y in range(h))

    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))


class Textures:
    def __init__(self, install):
        self.ins = install
        self.cache = {}
        self._lock = threading.Lock()   # requests run on several threads; loading itself happens outside the lock

    def rgba(self, name, want=256):
        """(w, h, RGBA bytes) of a game texture, nearest mip level no wider than `want`."""
        key = (name, want)
        with self._lock:
            if key in self.cache:
                return self.cache[key]
        r = self._load(name, want)
        with self._lock:
            while len(self.cache) > 200:   # drop the oldest, never what was just made
                self.cache.pop(next(iter(self.cache)), None)
            self.cache[key] = r
        return r

    def raw(self, name, want=256):
        """(w, h, format, data) of a game texture as stored (format 4/5/8: DXT1/3/5 blocks, 0: RGBA), for the
        page to decode on its own (in the browser, in another process); the nearest mip no wider than `want`."""
        return self._load(name, want, decode=False)   # not kept here: the Planner keeps the packed copy

    def _load(self, name, want, decode=True, get=None):
        get = get or (lambda key: self.ins.get("tex", key))   # (furniture: its own packages, Planner._objects)
        d = get(name + "_txtr")
        if not d:
            return None
        tag = ((name.split(":", 1)[1] if ":" in name else name) + "_txtr").encode("latin1", "replace")
        i = d[:4096].lower().find(tag)   # names in the file keep their own case (and custom content's prefix)
        if i < 0:
            return None
        i += len(tag)
        w, h, fmt, _ = struct.unpack_from("<4I", d, i); i += 16
        i += 12; n = d[i]; i += 1 + n
        cnt = struct.unpack_from("<I", d, i)[0]; i += 4
        levels = []
        for _ in range(cnt):
            typ = d[i]; i += 1
            if typ == 0:
                sz = struct.unpack_from("<I", d, i)[0]; i += 4; levels.append(d[i:i + sz]); i += sz
            else:
                n = d[i]; i += 1; levels.append(d[i:i + n].decode("latin1")); i += n
        for k in range(cnt - 1, -1, -1):
            lw, lh = max(1, w >> (cnt - 1 - k)), max(1, h >> (cnt - 1 - k))
            if lw > want and k != 0:
                continue
            data = levels[k]
            if isinstance(data, str):
                dd = get(bare(data))
                if not dd:
                    continue
                j = dd.find(data.encode("latin1", "replace")) + len(data)
                lw, lh = struct.unpack_from("<2I", dd, j); sz = struct.unpack_from("<I", dd, j + 12)[0]
                data = dd[j + 16:j + 16 + sz]
            if fmt in (4, 5, 8):
                need = ((lw + 3) // 4) * ((lh + 3) // 4) * (8 if fmt == 4 else 16)
                if len(data) < need:
                    return None
                return (lw, lh, dxt_decode(data, lw, lh, fmt)) if decode else (lw, lh, fmt, bytes(data[:need]))
            bpp = len(data) // (lw * lh)
            if bpp not in (3, 4):
                return None
            n = lw * lh
            data = data[:n * bpp]
            out = bytearray(n * 4)   # the game's BGR(A) to RGBA, a whole channel at a time
            out[0::4], out[1::4], out[2::4] = data[2::bpp], data[1::bpp], data[0::bpp]
            out[3::4] = data[3::4] if bpp == 4 else bytes([255]) * n
            return (lw, lh, bytes(out)) if decode else (lw, lh, 0, bytes(out))
        return None


# ---------------------------------------------------------------- the face model

def _key(a, b):
    return (round(a, 4), round(b, 4))


def neck_weights(head):
    """How much of a face's reshaping each vertex keeps: 0 on the open ring at the bottom of the neck (where
    the outfit's neck meets it, so the two stay joined with no gap), rising to 1 a little way up (2 cm on an
    adult head, less on smaller ones). The ring is the loop of open edges through the head's lowest point:
    the mouth and eyes are open loops too, and must keep their shape (a toddler's mouth is close to its chin)."""
    w = head.__dict__.get("_neck_w")
    if w is None:
        key = [tuple(round(x * 2e4) for x in p) for p in head.v]
        edges = {}
        for a, b, c in head.t:
            for e in ((a, b), (b, c), (c, a)):
                k = tuple(sorted((key[e[0]], key[e[1]])))
                edges[k] = edges.get(k, 0) + 1
        links = {}
        for (p, q), n in edges.items():
            if n == 1:
                links.setdefault(p, set()).add(q); links.setdefault(q, set()).add(p)
        pos = {key[j]: p for j, p in enumerate(head.v)}
        ring = set()
        if links:
            start = min(links, key=lambda k: pos[k][2])   # the lowest open point is on the neck ring
            todo = [start]
            while todo:
                k = todo.pop()
                if k not in ring:
                    ring.add(k); todo.extend(links[k] - ring)
        ring = [pos[k] for k in ring]
        zs = [p[2] for p in head.v]
        reach = 0.02 * (max(zs) - min(zs)) / 0.24
        w = []
        for p in head.v:
            d = min((math.dist(p, r) for r in ring), default=1.0)
            w.append(max(0.0, min(1.0, d / reach)))
        head._neck_w = w
    return w


def place(head, off):
    """The face's vertices: the plain head moved by the offsets, the neck ring left where the game has it."""
    return [[h[i] + o[i] * k for i in range(3)] for h, o, k in zip(head.v, off, neck_weights(head))]


def face_morphs(head, V=None, turns=None):
    """A head's blend shapes as the page uses them: {"names": [...], "idx": 4 shape numbers a point (base64
    bytes), "d": the 4 moves a point (base64 float32 x, y, z)}, or None (no blend shapes, e.g. custom heads).
    With a head pose (turns, and the face's unturned points V) the moves are turned with the face, so an
    expression is the same as made on the straight face, then turned: the bones turn every point by a
    weighted mix of rotations, which turns a move p -> p + d into exactly turn(p + d) - turn(p)."""
    g = head.__dict__.get("_g")
    if not g or not g.get("morphs"):
        return None
    slots = element(g, E_MORPH_SLOTS, "<4B")
    moves = [element(g, E_MORPH_DELTAS, "<3f", rep=k) for k in range(4)]
    n = len(head.v)
    if len(slots) != n:
        return None
    moves = [m if len(m) == n else [(0.0, 0.0, 0.0)] * n for m in moves]
    if turns and V is not None and len(V) == n:
        at, _ = turn_head(head, V, None, turns)
        moves = [[[b - a for a, b in zip(p, q)] for p, q in
                  zip(at, turn_head(head, [[c + e for c, e in zip(v, d)] for v, d in zip(V, m)], None, turns)[0])]
                 if any(any(c for c in d) for d in m) else m for m in moves]
    names = [b for _, b in g["morphs"]]
    groups = [a for a, _ in g["morphs"]]
    return {"names": names, "groups": groups, "idx": base64.b64encode(bytes(c for t in slots for c in t)).decode(),
            "d": _b64("f", [c for v in range(n) for k in range(4) for c in moves[k][v]])}


def pet_morphs(mesh):
    """(Studio 0.82) A pet head's blend shapes as face_morphs gives a Sim's. A pet's head comes in pieces (the face,
    eyes, teeth and tongue each their own linkage) and only some carry blend shapes, so they're read piece by piece
    in the order element() joins the points, a piece without them moving nothing. None if there are none."""
    g = mesh.__dict__.get("_g")
    if not g or not g.get("morphs"):
        return None
    idx, d, seen = bytearray(), [], []
    for li, *_ in g["groups"]:
        if li in seen or li >= len(g["links"]):
            continue
        seen.append(li)
        n = g["links"][li][1]
        els = [g["els"][k] for k in g["links"][li][0]]
        slots = next((e[2] for e in els if e[0] == E_MORPH_SLOTS and e[1] == 0 and e[2]), b"")
        moves = [next((e[2] for e in els if e[0] == E_MORPH_DELTAS and e[1] == k and e[2]), b"") for k in range(4)]
        if len(slots) != 4 * n:
            idx += bytes(4 * n); d += [0.0] * (12 * n)
            continue
        idx += slots
        m = [list(struct.iter_unpack("<3f", x)) if len(x) == 12 * n else [(0.0, 0.0, 0.0)] * n for x in moves]
        d += [c for v in range(n) for k in range(4) for c in m[k][v]]
    if len(idx) != 4 * len(mesh.v):
        return None
    return {"names": [b for _, b in g["morphs"]], "groups": [a for a, _ in g["morphs"]],
            "idx": base64.b64encode(bytes(idx)).decode(), "d": _b64("f", d)}


def _morph_points(morph, used):
    """face_morphs' blend shapes for only the points `used` (in that order), as a piece made of them is numbered."""
    idx = base64.b64decode(morph["idx"])
    d = struct.unpack("<%df" % (len(base64.b64decode(morph["d"])) // 4), base64.b64decode(morph["d"]))
    return dict(morph, idx=base64.b64encode(bytes(c for j in used for c in idx[4 * j:4 * j + 4])).decode(),
                d=_b64("f", [x for j in used for x in d[12 * j:12 * j + 12]]))


def facepose(d):
    """{blend shape: weight} of a face pose animation (cAnimResourceConst). Its channel names come as one run of
    zero-ended names, then a record per channel (u16 key count, u16 format, a placeholder), and the keys at the
    end of the file in channel order: format 0x0c is one signed 16-bit value; format 0x0d is <count> keys of three
    16-bit numbers (time, value, curve). Values are 4096 for full strength (the smile sets both mouth corners up
    to exactly 1). A time's top bit is a flag, so the tick is its low 15 bits. A "-loop" pose holds still, but a
    few channels ease in from a first key (laugh and surprise), so each channel's value is the one at the clip's
    middle tick (half its last key's tick, straight between keys), the held pose the game shows (STUDIO_DATA.md
    section 11). None unless every byte is accounted for (anything else isn't a pose this reader understands)."""
    runs = re.findall(rb"(?:[a-z_]{2,40}\x00){4,}", d)
    if not runs:
        return None
    run = max(runs, key=len)
    names = [x.decode() for x in run.split(b"\x00") if x]
    recs = re.findall(rb"(..)(..)\xf0\x05\xba\x11", d[d.find(run) + len(run):])
    if len(recs) < len(names):
        return None
    q = d.rfind(b"\xf0\x05\xba\x11") + 4
    chans = []
    try:
        for name, (cnt, fmt) in zip(names, recs):
            cnt, fmt = struct.unpack("<H", cnt)[0], struct.unpack("<H", fmt)[0]
            if fmt == 0x0C and cnt == 1:
                keys = [(0, struct.unpack_from("<h", d, q)[0])]; q += 2
            elif fmt == 0x0D and 1 <= cnt <= 64:   # (Studio 1.04: read as read_anim reads kind 1 keys, slopes and all)
                r = _Reader(d, q)
                keys = _anim_keys(r, cnt, fmt)
                keys = keys_mapped(keys, 4096)   # (/8192 per 17 bits; the weights below are /4096)
                q = r.o
            else:
                return None
            chans.append((name, keys))
    except struct.error:
        return None
    if q != len(d):
        return None
    mid = max((t for _, keys in chans for t, _ in keys), default=0) / 2
    out = {}
    for name, keys in chans:
        v = _key_at(keys, mid)
        if v:
            out[name] = round(v / 4096, 4)
    return out


def headpose(d):
    """{bone name: (x, y, z) degrees} of a portrait head pose animation: bone names as one run of zero-ended names
    ("neck", "head", "hair_trans"), a record per component (key count 1, format), and one signed 16-bit key per
    component at the end, degrees x 128, three components a bone. None unless every byte is accounted for."""
    runs = re.findall(rb"(?:[a-z_]{2,40}\x00){2,}", d)
    if not runs:
        return None
    run = max(runs, key=len)
    names = [x.decode() for x in run.split(b"\x00") if x]
    recs = re.findall(rb"\x01\x00(..)\xf0\x05\xba\x11", d[d.find(run) + len(run):])
    n = 3 * len(names)
    if len(recs) != n or len(d) < 2 * n:
        return None
    q = d.rfind(b"\xf0\x05\xba\x11") + 4
    if q + 2 * n != len(d):
        return None
    vals = struct.unpack_from("<%dh" % n, d, q)
    return {name: tuple(v / 128 for v in vals[3 * k:3 * k + 3]) for k, name in enumerate(names)}


def _rotation(axis_angle):
    """3x3 rotation matrix (rows) for a rotation vector (radians)."""
    x, y, z = axis_angle
    a = math.sqrt(x * x + y * y + z * z)
    if a < 1e-12:
        return ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
    x, y, z = x / a, y / a, z / a
    c, s_, t = math.cos(a), math.sin(a), 1 - math.cos(a)
    return ((t * x * x + c, t * x * y - s_ * z, t * x * z + s_ * y),
            (t * x * y + s_ * z, t * y * y + c, t * y * z - s_ * x),
            (t * x * z - s_ * y, t * y * z + s_ * x, t * z * z + c))


def _mat(m, v):
    return [m[0][0] * v[0] + m[0][1] * v[1] + m[0][2] * v[2], m[1][0] * v[0] + m[1][1] * v[1] + m[1][2] * v[2],
            m[2][0] * v[0] + m[2][1] * v[1] + m[2][2] * v[2]]


def turn_head(mesh, V, N, turns, weld=None):
    """V, N with the neck and head turned as a pose says ({bone number: (x, y, z) degrees about the bone's own
    axes}), each point moved by the mesh's own bone weights: the head turns about the head joint, then
    everything on the neck (head included) about the neck joint. Unchanged without bone data or turns.
    A BodyPose (the bigger view's Whole body) moves every bone instead (pose_mesh)."""
    if isinstance(turns, BodyPose):
        return pose_mesh(mesh, V, N, turns, weld)
    if not turns:
        return V, N
    sk = skin(mesh)
    if not sk or len(sk[1]) <= max(POSE_BONES.values()):
        return V, N
    weights, J = sk
    if weld:   # (an outfit's points on the head's neck ring move as the head's do: seam_weld)
        weights = [weld.get(i, w) for i, w in enumerate(weights)]
    joints = mesh._g["joints"]
    rot = {}
    for b, (ax, ay, az) in turns.items():
        q = joints[b][0]
        conj = (-q[0], -q[1], -q[2], q[3])   # the bind pose maps the mesh into the bone: back again for its axes
        axes = [_qrot(conj, e) for e in ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))]
        r = [sum(math.radians(a) * axes[i][c] for i, a in enumerate((ax, ay, az))) for c in range(3)]
        rot[b] = _rotation(r)
    neck, head = POSE_BONES["neck"], POSE_BONES["head"]
    ident = _rotation((0.0, 0.0, 0.0))
    rn, rh = rot.get(neck, ident), rot.get(head, ident)

    def move(p, b, vec=False):
        if b == head:
            p = _mat(rh, p) if vec else [a + c for a, c in zip(_mat(rh, [p[i] - J[head][i] for i in range(3)]), J[head])]
            b = neck
        if b == neck:
            p = _mat(rn, p) if vec else [a + c for a, c in zip(_mat(rn, [p[i] - J[neck][i] for i in range(3)]), J[neck])]
        return p

    V2, N2 = [], []
    have_n = N is not None and len(N) == len(V)
    for i, p in enumerate(V):
        ws = weights[i] if i < len(weights) else []
        tot = sum(w for _, w in ws) or 1.0
        acc, nacc = [0.0, 0.0, 0.0], [0.0, 0.0, 0.0]
        for b, w in ws or [(-1, 1.0)]:
            q2 = move(list(p), b)
            for k in range(3):
                acc[k] += w * q2[k]
            if have_n:
                m2 = move(list(N[i]), b, vec=True)
                for k in range(3):
                    nacc[k] += w * m2[k]
        V2.append([c / tot for c in acc])
        if have_n:
            ln = math.sqrt(sum(c * c for c in nacc)) or 1.0
            N2.append([c / ln for c in nacc])
    return V2, (N2 if have_n else N)


def face_normals(head, V, keep=None):
    """The game's shading directions for a face it has built, exactly as it stores them (checked on every Sim's
    stored face meshes in two neighbourhoods: 213,371 points of 401 faces, all alike): each point's is the
    average of the unit normals of the triangles it's in, except the points of the face rig's "normals" mask
    (`keep`, a set of point numbers: the rim where the face meets the scalp and neck, and around the eyes and
    mouth), which keep the plain head's own normal. A point only in triangles of no size gets none (0, 0, 0),
    as in the game. Without the mask, or a head without normals, every point is worked out."""
    if len(V) != len(head.v):
        return None
    acc = [[0.0, 0.0, 0.0] for _ in V]
    for t in head.t:
        a, b, c = V[t[0]], V[t[1]], V[t[2]]
        e1 = [b[k] - a[k] for k in range(3)]
        e2 = [c[k] - a[k] for k in range(3)]
        n = [e1[1] * e2[2] - e1[2] * e2[1], e1[2] * e2[0] - e1[0] * e2[2], e1[0] * e2[1] - e1[1] * e2[0]]
        ln = math.sqrt(sum(x * x for x in n))
        if ln:
            for i in t:
                for k in range(3):
                    acc[i][k] += n[k] / ln
    own = head.n if head.n and len(head.n) == len(V) else None
    out = []
    for i, n in enumerate(acc):
        if own and keep and i in keep:
            out.append(list(own[i]))
            continue
        ln = math.sqrt(sum(x * x for x in n))
        out.append([x / ln for x in n] if ln else [0.0, 0.0, 0.0])
    return out


class FaceModel:
    """Heads, templates and sliders from the install, and the per-age bases built from them."""

    def __init__(self, install, saved=None):
        self.ins = install
        self.meshes = {}
        self.bases = {}
        self.regions = {}
        self._lock = threading.Lock()
        # The bases depend only on the game's install, so they're kept in a file (beside the install index)
        # and made again only when the game's 3D files change: the first child of each start is then quick.
        self.saved_path = saved
        self._saved = None

    def _saved_key(self):
        return hashlib.sha256(json.dumps([BASES_VERSION, INDEX_VERSION, self.ins.idx.get("sig")]).encode()).hexdigest()

    def _load_saved(self):
        """{(age, sex): (names, columns, gram)} from the saved file, if it was made from this install."""
        self._saved = {}
        if not self.saved_path:
            return
        try:
            with open(self.saved_path, "rb") as f:
                raw = zlib.decompress(f.read())
            head, _, body = raw.partition(b"\0")
            info = json.loads(head)
            if info.get("key") != self._saved_key():
                return
            import array
            values = array.array("d")
            values.frombytes(body)
            at = 0
            only = self.__dict__.get("only_ages")
            for age, sex, names, length in info["entries"]:
                n = len(names)
                if only is None or age in only:
                    # columns stay packed arrays (8 bytes a number, not ~32 as a list): the same sums, far less memory
                    cols = [values[at + k * length:at + (k + 1) * length] for k in range(n)]
                    gram = [values[at + n * length + k * n:at + n * length + (k + 1) * n].tolist() for k in range(n)]
                    self._saved[(age, sex)] = (names, cols, gram)
                at += n * length + n * n
        except (OSError, ValueError, KeyError, zlib.error):
            self._saved = {}   # missing or damaged: they're made again

    def _store_saved(self):
        if not self.saved_path:
            return
        import array
        entries, values = [], array.array("d")
        for (age, sex), (names, cols, gram) in sorted(self.bases.items()):
            entries.append([age, sex, names, len(cols[0]) if cols else 0])
            for c in cols + gram:
                values.extend(c)
        head = json.dumps({"key": self._saved_key(), "entries": entries}).encode()
        try:
            safefile.write_bytes(self.saved_path, zlib.compress(head + b"\0" + values.tobytes(), 6))
        except OSError as e:
            log.warning("3D faces: couldn't keep the face bases: %s", e)

    def mesh(self, name):
        m = self.meshes.get(name, False)   # (one look: a new index can drop it meanwhile on another thread, audit 20 Dec)
        if m is False:
            d = self.ins.get("gmdc", name.lower() + "_tslocator_gmdc")
            m = self.meshes[name] = Mesh(d) if d else None
        return m

    def head(self, age, sex):
        p = HEAD_PFX[age]
        return self.mesh((p if len(p) == 2 else p + sex) + "Face")

    def _to_order(self, src, ref):
        """src's vertices in ref's vertex order (same UV, nearest position); None where unmatched."""
        key = {}
        for j, (a, b) in enumerate(src.uv):
            key.setdefault(_key(a, b), []).append(j)
        out = []
        for (a, b), r in zip(ref.uv, ref.v):
            c = key.get(_key(a, b))
            out.append(src.v[min(c, key=lambda j: math.dist(src.v[j], r))] if c else None)
        return out

    @staticmethod
    def _to_order_idx(src, ref):
        key = {}
        for j, (a, b) in enumerate(src.uv):
            key.setdefault(_key(a, b), []).append(j)
        cs = [max(c) - min(c) for c in zip(*src.v)]; cr = [max(c) - min(c) for c in zip(*ref.v)]
        ms = [sum(c) / len(c) for c in zip(*src.v)]; mr = [sum(c) / len(c) for c in zip(*ref.v)]
        out = []
        for (a, b), r in zip(ref.uv, ref.v):
            c = key.get(_key(a, b))
            rn = [(r[i] - mr[i]) / cr[i] for i in range(3)]
            out.append(min(c, key=lambda j: math.dist([(src.v[j][i] - ms[i]) / cs[i] for i in range(3)], rn)) if c else None)
        return out

    @staticmethod
    def _fill(cols, ref):
        V = len(ref.v)
        has = [any(abs(c[3 * v + i]) > 0 for c in cols for i in range(3)) for v in range(V)]
        moved = [u for u in range(V) if has[u]]
        src = [v if has[v] else min(moved, key=lambda u: math.dist(ref.v[u], ref.v[v])) for v in range(V)]
        return [[c[3 * src[v] + i] for v in range(V) for i in range(3)] for c in cols]

    def basis(self, age, sex):
        """(names, columns, gram) for an age: template deltas plus size-scaled slider deltas."""
        age = 3 if age in (4, 7) else age
        with self._lock:
            if (age, sex) in self.bases:
                return self.bases[(age, sex)]
            if self._saved is None:
                self._load_saved()
            if (age, sex) in self._saved:
                self.bases[(age, sex)] = self._saved[(age, sex)]
                return self.bases[(age, sex)]
            href = self.head(age, sex)
            p = {0: "pu", 1: "cu", 2: "t" + sex, 3: "a" + sex}[age]
            names, cols = [], []
            base = self._to_order(self.mesh(p + "ArchBase"), href)
            for a in ARCH:
                m = self.mesh(p + "Arch" + a)
                if not m:
                    continue
                v = self._to_order(m, href)
                cols.append([(x[i] - y[i]) if x and y else 0.0 for x, y in zip(v, base) for i in range(3)]); names.append(a)
            af = self.head(3, "f")
            tmap = self._to_order_idx(af, href)
            size = lambda m: [max(c) - min(c) for c in zip(*m.v)]
            k = [s / r for s, r in zip(size(href), size(af))]
            for n in sorted(x[:-len("_tslocator_gmdc")] for x in self.ins.idx["gmdc"]
                            if x.startswith("uumod") and "lod" not in x and x.endswith("_tslocator_gmdc")):
                m = self.mesh(n)
                if not m:
                    continue
                v = self._to_order(m, af)
                dl = [[(x[i] - h[i]) if x else 0.0 for i in range(3)] for x, h in zip(v, af.v)]
                cols.append([dl[j][i] * k[i] if j is not None else 0.0 for j in tmap for i in range(3)]); names.append(n)
            cols = self._fill(cols, href)
            # every pair of columns multiplied out: symmetric, so each pair once (math.sumprod runs in C)
            gram = [[0.0] * len(cols) for _ in cols]
            for i, ci in enumerate(cols):
                for j in range(i, len(cols)):
                    gram[i][j] = gram[j][i] = math.sumprod(ci, cols[j])
            self.bases[(age, sex)] = (names, cols, gram)
            self._store_saved()
            return self.bases[(age, sex)]

    def settings(self, sex, offsets, age=3):
        """Fit a face's offsets from its plain head as a mix of templates and sliders (ridge). The matrix to
        solve is the same for every face of an age and sex, so it's inverted once and kept: each fit is then
        one sum per template or slider (a whole neighbourhood's faces fit several times faster)."""
        names, cols, G = self.basis(age, sex)
        key = (3 if age in (4, 7) else age, sex)
        inv = self.__dict__.setdefault("_inverse", {})
        if key not in inv:
            n = len(cols); t = sum(G[i][i] for i in range(n)) / n
            A = [G[i][:] + [1.0 if j == i else 0.0 for j in range(n)] for i in range(n)]
            for i in range(n):
                A[i][i] += 1e-3 * t
            for i in range(n):   # Gauss-Jordan with partial pivoting
                p = max(range(i, n), key=lambda r: abs(A[r][i])); A[i], A[p] = A[p], A[i]
                d = A[i][i]
                A[i] = [x / d for x in A[i]]
                for r in range(n):
                    f = A[r][i]
                    if r != i and f:
                        A[r] = [x - f * y for x, y in zip(A[r], A[i])]
            inv[key] = [row[n:] for row in A]
        y = [c for v in offsets for c in v]
        b = [math.sumprod(col, y) for col in cols]
        x = [math.sumprod(row, b) for row in inv[key]]
        return dict(zip(names, x))

    def project(self, w, age, sex):
        """A face's offsets from its plain head: the template and slider deltas mixed by its weights (one
        sum per coordinate, done by math.sumprod in C over the basis turned on its side)."""
        names, cols, _ = self.basis(age, sex)
        key = (3 if age in (4, 7) else age, sex)
        rows = self.__dict__.setdefault("_rows", {})
        if key not in rows:
            rows[key] = list(zip(*cols))
        x = [w.get(n, 0.0) for n in names]
        p = [math.sumprod(r, x) for r in rows[key]]
        return [p[i:i + 3] for i in range(0, len(p), 3)]

    def baked(self, charfile, sex):
        """{age: offsets from the plain head} for the faces the game stored in a character file."""
        out = {}
        for t, g, i, i2, off, size, comp in _package_index(charfile):
            if t != T_GMDC:
                continue
            d = read_res(charfile, off, size, comp)
            m = re.search(rb"!age(\d+)_0_gmdc", d[:200])
            if not m or int(m.group(1)) not in HEAD_PFX:
                continue
            age = int(m.group(1)); href = self.head(age, sex); mesh = Mesh(d)
            v = self._to_order(mesh, href)
            if None not in v:
                out[age] = [[p[k] - h[k] for k in range(3)] for p, h in zip(v, href.v)]
        return out


class GameFaces:
    """Faces built the way the game builds them for every age and both sexes (TS2Anthropometry STUDIO_DATA.md
    section 7, from the decompile and checked on the saves):

        offset(age, sex) = sum_j T_j * (A_j(age, sex) - H(age, sex)) + sum_i v_i * scale_i(age, sign v_i) * D_i

    T (template weights, Base and Alien included) and v (slider values on the game's -1.5..+1.5 range, which
    Create-a-Sim shows as v / 1.5 * 100) are the same at every age and for both sexes. H is the stage's plain head
    and A_j its own <stage>Arch<name> (no term where a stage lacks one). D_i is the one slider delta, adult female
    head minus the slider's uuMod mesh, laid onto every stage head by texture place with no size scaling; only the
    per-age positive and negative scales change. The 42 hairneck points take no template term, and babies come out
    plain apart from their two templates (their slider scale is 0). Young adults use the adult stage.

    Offsets are per point in the stage head's own order (the rig's order, as genetics.parent_faces gives them).
    Read only; separate from FaceModel, whose bases the tracker's own made faces and look-alike scores use."""

    TEMPLATES = ["Base"] + ARCH
    STAGES = (5, 0, 1, 2, 3, 4)

    def __init__(self, model, sliders, stages):
        """model: a FaceModel (meshes from the install); sliders: ts2gen.rig.read_sliders(res); stages: the
        rig's raw stages (Planner._rig_raw(res)["stages"]) for the heads, texture places and hairneck mask."""
        self.model = model
        self.sliders = {k: v for k, v in sliders.items() if self._mesh(k)}
        self.names_sliders = sorted(self.sliders)
        self.stages = stages
        self._cols = {}
        self._inv = {}
        self._lock = threading.Lock()

    def _mesh(self, name):
        return self.model.mesh(name)

    @staticmethod
    def _sex(sex):
        return 1 if sex in (1, "f") else 0

    def _stage(self, age, sex):
        age = 3 if age == 7 else age
        return age, self.stages.get("%d|%d|0|0" % (age, self._sex(sex)))

    def scale(self, name, age, value):
        """The game's scale for a slider at an age on the side value falls (0 for babies)."""
        age = 3 if age == 7 else age
        if age == 5:
            return 0.0
        pos, neg = self.sliders[name]["scale"].get(age, (0.0, 0.0))
        return pos if value >= 0 else neg

    def columns(self, age, sex):
        """(template names, template columns, slider columns): each column 3 numbers per stage point. Slider
        columns are the unscaled deltas D_i (in names_sliders order)."""
        age, st = self._stage(age, sex)
        key = (age, self._sex(sex))
        with self._lock:
            if key in self._cols:
                return self._cols[key]
            V, UV = st["v"], st["uv"]
            n = len(V)
            at = {}
            for j, (u, v) in enumerate(UV):   # seams repeat a texture place: every point with it moves
                at.setdefault(_key(u, v), []).append(j)
            hair = st["alpha"].get("hairneck") or [0] * n
            pfx = HEAD_PFX[age]
            pfx = pfx if len(pfx) == 2 else pfx + ("f" if key[1] else "m")
            tnames, tcols = [], []
            for t in self.TEMPLATES:
                m = self._mesh(pfx + "Arch" + t)
                if not m:
                    continue
                lut = {}
                for i, (u, v) in enumerate(m.uv):
                    lut.setdefault(_key(u, v), i)
                col = [0.0] * (3 * n)
                for j, (u, v) in enumerate(UV):
                    i = lut.get(_key(u, v))
                    if i is None or hair[j]:
                        continue
                    col[3 * j:3 * j + 3] = [m.v[i][c] - V[j][c] for c in range(3)]
                tnames.append(t); tcols.append(col)
            scols = []
            if age != 5:
                af = self._mesh("afFace")
                aflut = {}
                for i, (u, v) in enumerate(af.uv):
                    aflut.setdefault(_key(u, v), i)
                for s in self.names_sliders:
                    m = self._mesh(s)
                    col = [0.0] * (3 * n)
                    for p, (u, v) in zip(m.v, m.uv):
                        k = _key(u, v)
                        i, js = aflut.get(k), at.get(k)
                        if i is None or js is None:
                            continue
                        d = [af.v[i][c] - p[c] for c in range(3)]
                        d = [x if abs(x) >= 1e-4 else 0.0 for x in d]   # the game's own cut-offs
                        if math.hypot(*d) < 1e-4:
                            continue
                        for j in js:
                            col[3 * j:3 * j + 3] = d
                    scols.append(col)
            self._cols[key] = (tnames, tcols, scols)
            return self._cols[key]

    def fit(self, offsets, age=3, sex="f", ridge=1e-6):
        """{template: weight, slider: value} for stored offsets at one stage (least squares with a small ridge,
        scaled by the columns' mean energy). A slider's value is its fitted amount divided by that age's scale on
        its side, so it is what the player set in Create-a-Sim."""
        age = 3 if age == 7 else age
        tnames, tcols, scols = self.columns(age, sex)
        cols = tcols + scols
        key = (age, self._sex(sex), ridge)
        if key not in self._inv:
            n = len(cols)
            G = [[0.0] * n for _ in range(n)]
            for i in range(n):
                for j in range(i, n):
                    G[i][j] = G[j][i] = math.sumprod(cols[i], cols[j])
            tr = sum(G[i][i] for i in range(n)) / n
            A = [G[i][:] + [1.0 if j == i else 0.0 for j in range(n)] for i in range(n)]
            for i in range(n):
                A[i][i] += ridge * tr
            for i in range(n):
                p = max(range(i, n), key=lambda r: abs(A[r][i])); A[i], A[p] = A[p], A[i]
                d = A[i][i]
                A[i] = [x / d for x in A[i]]
                for r in range(n):
                    f = A[r][i]
                    if r != i and f:
                        A[r] = [x - f * y for x, y in zip(A[r], A[i])]
            self._inv[key] = [row[n:] for row in A]
        y = [c for v in offsets for c in v]
        b = [math.sumprod(c, y) for c in cols]
        x = [math.sumprod(row, b) for row in self._inv[key]]
        out = dict(zip(tnames, x[:len(tnames)]))
        names = self.names_sliders if scols else []
        for s, c in zip(names, x[len(tnames):]):
            sc = self.scale(s, age, c)
            out[s] = c / sc if sc else 0.0
        return out

    def fit_within(self, offsets, age=3, sex="f", limit=1.5, ridge=1e-6, use=None):
        """fit(), each value kept in what Create-a-Sim allows while fitting (templates 0..1, sliders -limit..limit):
        one at a time until nothing moves (the sums are a positive matrix, so it settles). use: the names that may be
        set (the rest stay 0); all by default."""
        age = 3 if age == 7 else age
        tnames, tcols, scols = self.columns(age, sex)
        names = list(tnames) + (list(self.names_sliders) if scols else [])
        cols = tcols + scols
        keep = [k for k, n in enumerate(names) if use is None or n in use]
        y = [c for v in offsets for c in v]
        G = [[math.sumprod(cols[i], cols[j]) for j in keep] for i in keep]
        b = [math.sumprod(cols[i], y) for i in keep]
        n = len(keep)
        lam = ridge * (sum(G[i][i] for i in range(n)) / n if n else 0.0)
        bounds = []
        for k in keep:
            nm = names[k]
            if nm in tnames:
                bounds.append((0.0, 1.0))
            else:
                bounds.append((-limit * self.scale(nm, age, -1.0), limit * self.scale(nm, age, 1.0)))
        c = [0.0] * n
        for _ in range(2000):
            moved = 0.0
            for i in range(n):
                d = G[i][i] + lam
                if d <= 0:
                    continue
                r = b[i] - math.sumprod(G[i], c) + G[i][i] * c[i]
                new = max(bounds[i][0], min(bounds[i][1], r / d))
                moved = max(moved, abs(new - c[i]))
                c[i] = new
            if moved < 1e-9:
                break
        out = {}
        for i, k in enumerate(keep):
            nm = names[k]
            if nm in tnames:
                out[nm] = c[i]
            else:
                sc = self.scale(nm, age, c[i])
                out[nm] = c[i] / sc if sc else 0.0
        return out

    def project(self, w, age, sex):
        """A face's offsets from the stage's plain head, per point, by the formula above (one sum per coordinate,
        done by math.sumprod in C over the columns turned on their side)."""
        age = 3 if age == 7 else age
        tnames, tcols, scols = self.columns(age, sex)
        key = (age, self._sex(sex))
        rows = self.__dict__.setdefault("_rows", {})
        if key not in rows:
            rows[key] = list(zip(*(tcols + scols)))
        x = [w.get(t, 0.0) for t in tnames]
        if scols:
            x += [w.get(s, 0.0) * self.scale(s, age, w.get(s, 0.0)) for s in self.names_sliders]
        p = [math.sumprod(r, x) for r in rows[key]]
        return [p[i:i + 3] for i in range(0, len(p), 3)]


# ---------------------------------------------------------------- parents and children

def character_info(charfile):
    """Sex, face textures per age and hair parts from a character file."""
    info = {"sex": None, "faces": {}, "hair": [], "outfits": {}, "outfits_by_age": {}}
    ageds, refs, teens = [], [], None
    for t, g, i, i2, off, size, comp in _package_index(charfile):
        if t == T_AGED:
            d = read_res(charfile, off, size, comp)
            ageds.append(gz_props(d))   # one per life stage the game has made for the Sim (adult, elder...)
            sex = _aged_sex(d, ageds[-1])
            if sex:
                info["sex"] = sex
            if isinstance(ageds[-1].get("skincolor"), str):
                info["skin_guid"] = ageds[-1]["skincolor"].lower()
        elif t == T_MATD:
            d = read_res(charfile, off, size, comp)
            names = face_layers(d)
            m = names or re.search(rb"compositeBaseTextureName.?_((?:[a-z]{2}face_s\d)[a-z0-9_]*)-diffuse", d)
            if m and not names:
                parts = re.findall(rb"[a-z]{2}face-s\d|uuface-eye-[a-z]+|uuface-brow[a-z]+-[a-z]+", d[:m.start()])
                names = list(dict.fromkeys(x.decode() for x in parts))
            if m:
                skin = next((n for n in names if "face-s" in n), None) or (names[0] if names else None)
                if skin:
                    age = {"pu": 0, "cu": 1, "tm": 2, "tf": 2, "am": 3, "af": 3, "em": 4, "ef": 4}.get(bare(skin)[:2])
                    if age is None:   # a custom skin: the age is in the material's own name ("..._3_0_cmpm")
                        am = re.search(rb"_(\d)_\d+_cmpm", d[:300])
                        age = int(am.group(1)) if am and int(am.group(1)) in (0, 1, 2, 3, 4, 7) else None   # (7: young adult)
                    if age is not None and len(names) >= 2:
                        layers = [skin] + [n for n in names if n != skin]
                        if age == 3 and bare(skin)[:2] == "af" and re.search(rb"_2_\d+_cmpm", d[:300]):
                            teens = layers   # (2433, below; a woman's own, wherever it is in the file, counts for 3)
                            info["faces"].setdefault(3, layers)
                        else:
                            info["faces"][age] = layers
        elif t == T_3IDR:
            d = read_res(charfile, off, size, comp)
            if len(d) < 12:
                continue
            cnt = struct.unpack_from("<I", d, 8)[0]
            for k in range(cnt):
                if 12 + 16 * k + 16 > len(d):
                    break
                tt, gg, ii, _ = struct.unpack_from("<4I", d, 12 + 16 * k)
                if i == 1:
                    refs.append("%08x:%08x" % (gg, ii) if tt == T_GZPS else None)
                if tt == T_GZPS:
                    info["hair"].append("%08x:%08x" % (gg, ii))
    # (2433) a teen girl wears the women's face texture, so the skin's name alone says 3 (a woman): hers is the one whose material says 2, or in
    # older saves, whose materials say no age, the woman's (the same layers in every teen girl of the game's own neighbourhoods)
    if 2 not in info["faces"] and info["sex"] != "m" and (teens or any((_int_or(a.get("age")) & 39) for a in ageds)):   # (39: teens and younger)
        teens = teens or (info["faces"].get(3) if bare((info["faces"].get(3) or [""])[0])[:2] == "af" else None)
        if teens:
            info["faces"][2] = list(teens)
    # The Sim's outfits, per life stage (each stage's record has its own "age" bits): list k has key
    # lk<k> = category << 16 | part, and entries le<k>_<j> pointing into the character's first part list
    # (checked: everyday hair, face and body point at the Sim's own parts; an adult's elder record lists elder clothes).
    for aged in ageds:
        outfits = info["outfits_by_age"].setdefault(aged.get("age") or 0, {})
        for k in range(200):
            lk = aged.get("lk%d" % k)
            if lk is None:
                if k > 40:
                    break
                continue
            try:
                cat, part = int(lk) >> 16, int(lk) & 0xFFFF
            except (TypeError, ValueError):
                continue
            if part not in (1, 4, 8, 16):
                continue
            e = aged.get("le%d_0" % k)
            if isinstance(e, int) and 0 <= e < len(refs) and refs[e]:
                outfits.setdefault(cat, {})[part] = refs[e]
    by_age = info["outfits_by_age"]
    adult = [by_age[a] for a in sorted(by_age) if a & (8 | 64) and by_age[a]]
    info["outfits"] = adult[0] if adult else next((v for v in by_age.values() if v), {})
    return info


def _layer_name(raw):
    """A face layer's texture name, lower case. Custom make-up, eyes and skins keep the group code in front
    ("##0x1c050000!blush~stdmatbasetexturename"): recolours often share one name and differ only by group, so
    Planner._layers looks them up by group first (as _texname does for outfits). bare() gives the name alone."""
    m = re.match(r"\s*##0x([0-9a-f]{1,8})!(.*)", raw.lower())
    return "##0x%08x!%s" % (int(m.group(1), 16), bare(raw)) if m else bare(raw)


def face_layers(d):
    """The face texture's layers in the order the game paints them (the face material's baseTexture0,
    baseTexture1, ...: skin first, then eyes, stubble, beard, make-up, brows), or [] if it isn't a face."""
    m = re.search(rb"numTexturesToComposite([\x01-\x7f])", d)
    count = None
    if m:
        try:
            count = int(d[m.end():m.end() + m.group(1)[0]].decode("latin1"))
        except ValueError:
            count = None
    layers = {}
    for m in re.finditer(rb"\x0b?baseTexture(\d{1,2})", d):
        k = m.end()
        if k >= len(d):
            break
        n = d[k]
        v = d[k + 1:k + 1 + n]
        if n and re.fullmatch(rb"[ -~]+", v):
            layers.setdefault(int(m.group(1)), _layer_name(v.decode("latin1")))
    names = [layers[k] for k in sorted(layers) if count is None or k < count]
    # a face: the game's face skin first, or (custom skins) any skin with eyes painted on it
    if names and (re.match(r"[a-z]{2}face-s\d", bare(names[0])) or (len(names) > 1 and any("eye" in n for n in names[1:]))):
        return names
    return []


def _b64(fmt, values):
    return base64.b64encode(struct.pack("<%d%s" % (len(values), fmt), *values)).decode()


E_BONES, E_WEIGHTS = 0xFBD70111, 0x3BD70105   # per vertex: 4 bone slots (bytes), 3 weights (the 4th is the rest)


def skin(mesh):
    """[(bone, weight), ...] per vertex and the bones' positions (in metres), from the mesh's own bone data,
    or None if it has none. A vertex's bone slot points into its group's bone list, which points at a bone."""
    g = mesh.__dict__.get("_g")
    if not g or not g.get("joints"):
        return None
    slots, weights, bone_lists, seen = [], [], [], []
    for li, _, _, bones in g["groups"]:
        if li in seen or li >= len(g["links"]):
            continue
        seen.append(li)
        n = g["links"][li][1]
        els = [g["els"][k] for k in g["links"][li][0]]
        b = next((e[2] for e in els if e[0] == E_BONES and e[2]), None)
        w = next((e[2] for e in els if e[0] == E_WEIGHTS and e[2]), None)
        if not b or len(b) < 4 * n:
            return None
        slots += list(struct.iter_unpack("<4B", b[:4 * n]))
        weights += list(struct.iter_unpack("<3f", w[:12 * n])) if w and len(w) >= 12 * n else [(1.0, 0.0, 0.0)] * n
        bone_lists += [bones] * n
    if len(slots) != len(mesh.v):
        return None
    out = []
    for sl, ws, bones in zip(slots, weights, bone_lists):
        ws = list(ws) + [max(0.0, 1.0 - sum(ws))]
        out.append([(bones[k], wt) for k, wt in zip(sl, ws) if wt > 1e-4 and k < len(bones)])
    joints = []
    for q, t in g["joints"]:   # the bind pose maps the mesh into each bone's space: undo it for the bone's position
        x, y, z, w = -q[0], -q[1], -q[2], q[3]
        v = _qrot((x, y, z, w), t)
        joints.append([-c for c in v])
    return out, joints


def _qrot(q, v):
    x, y, z, w = q
    t = (2 * (y * v[2] - z * v[1]), 2 * (z * v[0] - x * v[2]), 2 * (x * v[1] - y * v[0]))
    return [v[0] + w * t[0] + (y * t[2] - z * t[1]), v[1] + w * t[1] + (z * t[0] - x * t[2]), v[2] + w * t[2] + (x * t[1] - y * t[0])]


# The game's Sim skeleton (the same 65 bones and numbering at every age, only sized differently): the left
# arm is bones 10-23 (shoulder 10, elbow 12, wrist 14, then the fingers), the right arm 25-38; 50-53 are
# extra twist bones sitting on the elbows and shoulders. Outfits are made in the T pose (arms straight out).
ARM_BONES = {"l": ({10, 11, 51}, set(range(12, 24)) | {50}, 10, 12, 1),
             "r": ({25, 26, 53}, set(range(27, 39)) | {52}, 25, 27, -1)}
# arms straight down by the sides, elbows a little bent: fitted to the game's saved portraits (2026-12-02, 48
# adults and elders: straight down matched their shoulders better than 78 degrees for 30, worse for 5)
ARM_DOWN, ELBOW_BEND = math.radians(90), math.radians(12)


# Body shape from the save (Studio 0.72; STUDIO_DATA.md section 21). Person data 0x51 (Body Flags, offset 0xAE): 0x1 fat,
# 0x2 pregnant and fully showing, 0x4 half way, 0x8 not showing yet, 0x10 fit. The game sets an outfit's blend shapes by
# name: "fattop" and "fatbot" at 1 for a fat Sim (never in between), "pregtop" and "pregbot" at 1, 0.5 or 0 by the
# pregnancy's stage (it steps, it doesn't grow day by day). A mesh without one keeps its shape, in the game too (49 of
# 935 Maxis outfit meshes: toddlers', babies', costumes, and two that name theirs "fatbotwackytempname").
FAT_MORPHS, PREG_MORPHS = ("fattop", "fatbot"), ("pregtop", "pregbot")
MATERNITY = 256   # the outfit kind the game dresses a pregnant Sim in once it shows (each Sim's file keeps one)


def body_shape(flags):
    """(fat weight, pregnancy weight, bare skin "" / "cut" / "soft") for a Sim's Body Flags. The bare skin is the
    game's fitness texture: fit wins over fat, as the game's own fitness value does (nudecut fit, nudesoft fat)."""
    f = flags if isinstance(flags, int) and not isinstance(flags, bool) else 0
    return (1.0 if f & 1 else 0.0, 1.0 if f & 2 else 0.5 if f & 4 else 0.0,
            "cut" if f & 0x10 else "soft" if f & 1 else "")


def body_flags(sim):
    """A saved Sim's Body Flags as the 3D views use them (sent with the genes as "body"): only for teens to elders, the
    ages the game's fatness and fitness are for. Some children and toddlers carry a flag in the saves (fit or fat from
    before they grew, or set by the game), and they're drawn as they always were."""
    return (sim.get("body") or 0) if sim.get("age") in ("Teen", "Young Adult", "Adult", "Elder") else 0


def shaped(mesh, fat=0.0, preg=0.0):
    """The outfit mesh with its fat and pregnancy blend shapes applied at those weights (a copy kept on the mesh, so
    the same mesh object comes back each time); the mesh itself when neither applies or it has no such shapes."""
    if not fat and not preg:
        return mesh
    cache = mesh.__dict__.setdefault("_shaped", {})
    key = (fat, preg)
    if key in cache:
        return cache[key]
    out, g = mesh, mesh.__dict__.get("_g") or {}
    w = [fat if b in FAT_MORPHS else preg if b in PREG_MORPHS else 0.0 for _, b in g.get("morphs") or []]
    if any(w):
        slots = element(g, E_MORPH_SLOTS, "<4B")
        n = len(mesh.v)
        if len(slots) == n:
            V = [list(p) for p in mesh.v]
            N = [list(q) for q in mesh.n] if len(getattr(mesh, "n", ())) == n else None
            turned = set()
            for k in range(4):
                moves = element(g, E_MORPH_DELTAS, "<3f", rep=k)
                if len(moves) != n:
                    continue
                nmoves = element(g, E_MORPH_NORMS, "<3f", rep=k) if N else []
                for i in range(n):
                    s = slots[i][k]
                    if s < len(w) and w[s]:
                        d = moves[i]
                        V[i] = [V[i][0] + w[s] * d[0], V[i][1] + w[s] * d[1], V[i][2] + w[s] * d[2]]
                        if len(nmoves) == n:   # (0.72c: lit as the shape it now is, as the game's shader does)
                            e = nmoves[i]
                            N[i] = [N[i][0] + w[s] * e[0], N[i][1] + w[s] * e[1], N[i][2] + w[s] * e[2]]
                            turned.add(i)
            for i in turned:
                ln = math.sqrt(N[i][0] ** 2 + N[i][1] ** 2 + N[i][2] ** 2)
                if ln > 1e-9:
                    N[i] = [N[i][0] / ln, N[i][1] / ln, N[i][2] / ln]
            out = Mesh.__new__(Mesh)
            out.__dict__.update({k: v for k, v in mesh.__dict__.items() if k not in ("_shaped", "_welds")})
            out.v = V
            if N:
                out.n = N
    cache[key] = out
    return out


def posed(mesh):
    """The outfit's vertices and normals with the arms lowered from the T pose to hang by the sides, as Sims
    stand in the game, each vertex moved by its own bone weights (so shoulders and sleeves bend smoothly).
    (mesh.v, mesh.n) unchanged if the mesh has no bone data."""
    sk = skin(mesh)
    if not sk:
        return mesh.v, mesh.n
    weights, J = sk
    if len(J) < 54:
        return mesh.v, mesh.n
    ca, sa, cb, sb = math.cos(ARM_DOWN), math.sin(ARM_DOWN), math.cos(ELBOW_BEND), math.sin(ELBOW_BEND)

    def arm(p, side, fore, pivot_only=False):
        upper, lower, sh, el, sg = ARM_BONES[side]
        x, y, z = p
        if fore:   # bend the elbow forward (about the upright axis through the elbow, in the T pose)
            ex, ey = (J[el][0], J[el][1]) if not pivot_only else (0.0, 0.0)
            dx, dy = x - ex, y - ey
            x, y = ex + dx * cb - dy * sb * sg, ey + dx * sb * sg + dy * cb
        # then the whole arm down (about the front-to-back axis through the shoulder)
        px, pz = (J[sh][0], J[sh][2]) if not pivot_only else (0.0, 0.0)
        dx, dz = x - px, z - pz
        return [px + dx * ca + dz * sa * sg, y, pz - dx * sa * sg + dz * ca]

    V, N = [], []
    have_n = len(mesh.n) == len(mesh.v)
    for i, p in enumerate(mesh.v):
        acc, nacc, total = [0.0, 0.0, 0.0], [0.0, 0.0, 0.0], 0.0
        n = mesh.n[i] if have_n else (0.0, 0.0, 1.0)
        for b, w in weights[i]:
            q, m = p, n
            for side in ("l", "r"):
                upper, lower, *_ = ARM_BONES[side]
                if b in upper or b in lower:
                    q = arm(p, side, b in lower)
                    m = arm(n, side, b in lower, pivot_only=True)
                    break
            for k in range(3):
                acc[k] += w * q[k]; nacc[k] += w * m[k]
            total += w
        if total <= 0:
            V.append(list(p)); N.append(list(n)); continue
        V.append([c / total for c in acc])
        ln = math.sqrt(sum(c * c for c in nacc)) or 1.0
        N.append([c / ln for c in nacc])
    return V, (N if have_n else mesh.n)


# ---------------------------------------------------------------- body poses (the game's skeleton and animations)
#
# The game's skeletons are resources of their own ("auskel_cres" for adults and elders, "tuskel_cres" teens,
# "cuskel_cres" children, "puskel_cres" toddlers, Sims3D/Sims06.package): a tree of transform nodes, each with a
# name, its children, a rest position and rotation (x, y, z, w) relative to its parent, and a bone number. The bone
# numbers are the ones every Sim mesh's bone weights use (checked 2026-12-06: the adult skeleton at rest puts all
# 65 numbered bones within 7 mm of an adult outfit's own bind pose). The animations (cAnimResourceConst) set a
# bone's rotation as x, y, z degrees (applied x, then y, then z, as the skeleton's own rest rotations read) and its
# position, both replacing the rest values. Arms and legs mostly aren't animated bone by bone: the animation
# places targets (the hands' "handcontrol" nodes, the feet's "foot_ikctr", and "ikpole" points the elbows and
# knees aim at), positions in the room, and the game bends the arm or leg to reach them (inverse kinematics).
# Layout of the animation resource: learnt from the OpenTS2 project's notes (MPL 2.0; no code taken), checked
# against the game's files: every animation read here accounts for its bytes up to its IK and event sections.

T_CRES = 0xE519C933
SKELETONS = {0: "puskel_cres", 1: "cuskel_cres", 2: "tuskel_cres", 3: "auskel_cres", 4: "auskel_cres", 5: "buskel_cres"}
_SKEL_BLOCKS = {0x65246462: b"cTransformNode", 0xE9075BC5: b"cBoneDataExtension", 0x6A836D56: b"cDataListExtension",
                0xE519C933: b"cResourceNode"}


def read_skeleton(d):
    """{bone name: {"parent", "t" (x, y, z), "q" (x, y, z, w), "bone" (number, or None for a helper node)}} from a
    skeleton resource. ValueError if it can't be read whole."""
    try:
        links = struct.unpack_from("<I", d, 4)[0] if struct.unpack_from("<I", d, 0)[0] == 0xFFFF0001 else None
        o = 8 + 16 * links if links is not None else 4 + 12 * struct.unpack_from("<I", d, 0)[0]
        nb = struct.unpack_from("<I", d, o)[0]; o += 4
        if not 0 < nb <= 2000:
            raise ValueError("block count %d" % nb)
        types = struct.unpack_from("<%dI" % nb, d, o); o += 4 * nb
        starts = []
        for t in types:
            nm = _SKEL_BLOCKS.get(t)
            if nm is None:
                raise ValueError("block type %08x" % t)
            j = d.find(bytes([len(nm)]) + nm + struct.pack("<I", t), o)
            if j < 0:
                raise ValueError("block %s not found" % nm)
            starts.append(j); o = j + 1
        info = {}
        for bi, t in enumerate(types):
            if t != 0x65246462:
                continue
            o = starts[bi] + 1 + 14 + 8                       # "cTransformNode", type, version
            for nm in (b"cCompositionTreeNode", b"cObjectGraphNode"):
                if d[o + 1:o + 1 + len(nm)] != nm:
                    raise ValueError("expected %s" % nm)
                o += 1 + len(nm) + 8
            ne = struct.unpack_from("<I", d, o)[0]
            exts = [struct.unpack_from("<I", d, o + 4 + 6 * k + 2)[0] for k in range(ne)]
            o += 4 + 6 * ne
            n = d[o]; name = d[o + 1:o + 1 + n].decode("latin1").lower(); o += 1 + n
            crc_name(name)   # (Studio 1.04: so a reach chain's bone hashes read back as names)
            nk = struct.unpack_from("<I", d, o)[0]; o += 4
            if nk > 200:
                raise ValueError("child count %d" % nk)
            kids = [struct.unpack_from("<I", d, o + 6 * c + 2)[0] for c in range(nk)]; o += 6 * nk
            tx = struct.unpack_from("<3f", d, o); q = struct.unpack_from("<4f", d, o + 12)
            bone = struct.unpack_from("<I", d, o + 28)[0]
            info[bi] = {"name": name, "t": tx, "q": q, "bone": bone if bone < 1000 else None, "kids": kids,
                        "orient": next((_bone_orient(d, starts[e]) for e in exts if 0 <= e < nb and types[e] == 0xE9075BC5), None)}
    except (struct.error, IndexError, UnicodeDecodeError) as e:
        raise ValueError("unreadable skeleton: %s" % e)
    for v in info.values():
        for c in v["kids"]:
            if c in info:
                info[c]["parent"] = v["name"]
    out = {v["name"]: {"parent": v.get("parent"), "t": v["t"], "q": v["q"], "bone": v["bone"], "orient": v["orient"]}
           for v in info.values()}
    if sum(1 for v in out.values() if v["parent"] is None) != 1:
        raise ValueError("not one tree")
    return out


# (Studio 0.72, C3) Teens' skeleton as the game builds it (STUDIO_DATA.md sections 6 and 10, Code.c FUN_00edf860):
# every saved teen points at the adult skeleton with a stretch of 0.94 (286 of 286 teens in the owner's saves; no save
# names the tuskel file). Each joint but the top node has its local position scaled by f = 1 + (s - 1) * w along its
# stretch axis (x, y or z), or not at all; a joint without the game's bone data is scaled along y by s. Teens first set
# the upper arms to their y axis. Rotations are left as they are. The tuskel file differs by up to 33 mm on helper joints
# (breathing, mouth grip, hair 19 mm) though it agrees within 0.075 mm on the 56 joints the body bends by.
TEEN_STRETCH = 0.94
STRETCH_AXES = {"root_trans": (2, 1.0), "l_thigh": (0, 1.0), "r_thigh": (0, 1.0), "spine2": (1, 0.9), "neck": (1, 0.25),
                "head": (1, 0.25), "l_clavicle": (1, 0.7), "r_clavicle": (1, 0.7), "l_thumb0": (1, 1.0), "r_thumb0": (1, 1.0),
                "l_upperarm": (1, 1.0), "r_upperarm": (1, 1.0)}   # (the upper arms: teens' own setting)
STRETCH_NONE = frozenset("head_grip head_ikctr head_ikpole l_eye_grip r_eye_grip l_foot_ikctr r_foot_ikctr l_foot_ikpole "
                         "r_foot_ikpole l_hand_ikctr r_hand_ikctr l_hand_ikpole r_hand_ikpole l_handcontrol0 r_handcontrol0 "
                         "l_handcontrol0rot r_handcontrol0rot l_handcontrol1 r_handcontrol1 l_handcontrol1rot r_handcontrol1rot "
                         "l_toe r_toe l_toe_grip r_toe_grip pelvis root_rot".split())


def stretched_skeleton(sk, s=TEEN_STRETCH):
    """The adult skeleton (read_skeleton) stretched as the game stretches it for a teen (see TEEN_STRETCH)."""
    out = {}
    for name, b in sk.items():
        t = list(b["t"])
        if b["parent"] is not None and name not in STRETCH_NONE:
            axis, w = STRETCH_AXES.get(name, (1, 1.0))
            t[axis] *= 1 + (s - 1) * w
        out[name] = dict(b, t=tuple(t))
    return out


def _bone_orient(d, at):
    """A bone's joint orientation (x, y, z, w) from its cBoneDataExtension, or None if it has none (an unturned
    one). After the extension's header: a count, 0, a kind, a weight (0.25 for the neck and head, 0.9 the upper
    spine, 0.7 the collarbones: not used here), then the turn. The collarbones' is -14 degrees about x, the thumbs'
    45: an animation's turn for the bone comes after it (orientation, then the keyed x, y, z), which puts the
    standing pose's collarbones on their rest within about 1 degree (14 without it, a hunch). Checked 2026-12-06."""
    k = d.find(b"cExtension", at)
    if k < 0:
        return None
    try:
        q = struct.unpack_from("<4f", d, k + len(b"cExtension") + 8 + 16)
    except struct.error:
        return None
    if abs(q[3]) > 0.99999 or not 0.99 < sum(c * c for c in q) < 1.01:
        return None
    return q


class _Reader:
    def __init__(self, d, o):
        self.d, self.o = d, o

    def take(self, fmt):
        v = struct.unpack_from("<" + fmt, self.d, self.o)
        self.o += struct.calcsize("<" + fmt)
        return v if len(v) > 1 else v[0]

    def text(self):
        e = self.d.index(b"\x00", self.o)
        s = self.d[self.o:e].decode("latin1"); self.o = e + 1
        return s

    def pad(self, start):
        """After a section of names come (its length mod 4) bytes 0, 1, 2 (not "up to a multiple of 4": checked on
        the game's files; anything else isn't this format)."""
        n = (self.o - start) % 4
        if self.d[self.o:self.o + n] != bytes(range(n)):
            raise ValueError("padding")
        self.o += n


_FACE_TARGETS = ("faceblends", "topteethblends", "botteethblends")   # an animation's face: blend shape weights
# (Studio 0.82) a pet's face in its own animations (eyelids, brows, sniff, smile, snarl, growl, howl): kept apart as
# "petmorphs", so the tracker's own pet views stay as they are; Studio's pet interactions use them
_PET_FACE_TARGETS = ("dufaceblends", "lufaceblends", "fufaceblends", "wufaceblends", "kufaceblends")


_CRC_NAMES = {}   # (Studio 1.04) CRC-32/MPEG-2 of a name -> the name: every skeleton node and clip channel read so far


def crc_name(name):
    """A name's CRC-32/MPEG-2 (lower case), as a clip's reach chains name bones and channels; remembered, so the
    hash can be turned back into the name (_crc_lookup)."""
    c = _dbpf.crc32_mpeg2(name.lower().encode("latin1"))
    _CRC_NAMES[c] = name.lower()
    return c


def _crc_lookup(h):
    return _CRC_NAMES.get(h) if h else None


# (the names a clip's chains use, known before any skeleton is read: a clip read first still finds its chains)
for _n in ("bellytarget_surface", "head_grip", "root_grip", "backtarget_surface", "rumptarget_surface", "shouldertarget_surface",
           "neck_grip", "spine0", "spine1", "spine2", "pelvis", "root_trans", "bottomtarget_surface", "spine_grip"):
    crc_name(_n)
for _s in "lr":
    for _n in ("upperarm", "forearm", "hand", "hand_ikpole", "handcontrol0", "handcontrol1", "thigh", "calf", "foot", "foot_ikctr",
               "foot_ikpole", "shouldertarget_surface", "hiptarget_surface", "thighfronttarget_surface", "thightarget_surface",
               "upperarmtarget_surface", "forearmtarget_surface", "calftarget_surface", "hand_grip", "bracelet_grip", "ankle_grip"):
        crc_name(_s + "_" + _n)


def _anim_parse(d):
    """(Studio 1.04: read_anim's reading on its own, so any clip's channels can be had, an object's too) (ticks, the
    skeleton's name, the reference stretch, [(target name, [{"name", "flags", "keys": [one key list per
    component]}])]). ValueError if it isn't an animation this reader understands."""
    k = d.find(b"cAnimResourceConst")
    if k < 0:
        raise ValueError("not an animation")
    try:
        r = _Reader(d, k + len(b"cAnimResourceConst") + 8)
        r.o += 1 + d[r.o]; r.take("II"); r.o += 1 + d[r.o]   # its cSGResource header and name
        r.take("I")
        ticks, ntargets, nevents = r.take("HHH")
        dslen, version, flags, prio, loco, sklen = r.take("BBBBBB")
        r.take("4I"); f9 = r.take("9f")
        sec = r.o
        skeleton = r.text().lower(); r.text()
        r.pad(sec)
        targets = []
        for _ in range(ntargets):
            r.take("II"); kind, nch = r.take("HH"); nik, _ = r.take("BB"); r.take("H"); r.take("3I")
            targets.append([kind, nch, None, [], nik])
        sec = r.o
        for t in targets:
            t[2] = r.text().lower()
        r.pad(sec)
        for t in targets:
            for _ in range(t[1]):
                w = r.take("6I")
                t[3].append({"flags": w[4]})
        sec = r.o
        for t in targets:
            for c in t[3]:
                c["name"] = r.text().lower()
        r.pad(sec)
        for t in targets:
            for c in t[3]:
                c["comp"] = [r.take("HBBI")[:2] for _ in range((c["flags"] >> 29) & 7)]
        # (Studio 1.04, R11) the channel's own 15-bit length (flags & 0x7FFF) is never read by the game: its evenly
        # spaced keys come at fixed times (_baked_tick), and the clip stops at the header's length
        for t in targets:
            for c in t[3]:
                c["keys"] = [_anim_keys(r, nk, packed) for nk, packed in c["comp"]]
                crc_name(c["name"])
    except (struct.error, IndexError, UnicodeDecodeError) as e:
        raise ValueError("unreadable animation: %s" % e)
    chains = _anim_chains(d, r.o, targets)
    # "ref": the stretch the clip was made at (header float 8): 0.94 on the game's teen-made clips (nearly every
    # t-, t2t- and t2o- one and about 700 adults'), 1 on the rest; anim_scale divides by it, as the game does
    ref = f9[7] if 0.5 <= f9[7] <= 2.0 else 1.0
    return ticks, skeleton, ref, [(t[2], t[3], chains.get(t[2], [])) for t in targets]


def _anim_chains(d, o, targets):
    """(Studio 1.04, from the research's R4/R13 reading of the game's clips) The reach chains after the keys (from
    byte o): {target name: [{"upper", "end", "pole", "root", "targets": [{"type" (0 free, in the Sim's space; 1 a
    bone of the Sim's own; 2 a bone on the other Sim or object), "bone", "channel", "rot", "offset"}]}]}, names from
    their CRC-32/MPEG-2 (None where unknown, the hash kept under "<name>_h"). A chain record is 0x46 bytes (its
    target count at +10, the upper joint's hash at +26, the end's at +36, the pole's at +46, a further root joint at
    +51 for the seated baby holds), each target 0x2B bytes (type at +12, bone at +13, channel at +23, its turn at
    +28, its offset channel at +33). Anything that doesn't read leaves no chains: the clip plays as before 1.04."""
    out = {}
    try:
        recs = []
        for t in targets:
            for _ in range(t[4]):
                raw = d[o:o + 0x46]
                if len(raw) < 0x46:
                    raise ValueError("cut short")
                recs.append((t[2], raw))
                o += 0x46
        for tname, raw in recs:
            ch = {"targets": []}
            for k, off in (("upper", 26), ("end", 36), ("pole", 46), ("root", 51)):
                h = struct.unpack_from("<I", raw, off)[0]
                ch[k], ch[k + "_h"] = _crc_lookup(h), h
            for _ in range(struct.unpack_from("<H", raw, 0x0A)[0]):
                tr = d[o:o + 0x2B]
                if len(tr) < 0x2B:
                    raise ValueError("cut short")
                o += 0x2B
                tg = {"type": tr[12]}
                for k, off in (("bone", 13), ("channel", 23), ("rot", 28), ("offset", 33)):
                    h = struct.unpack_from("<I", tr, off)[0]
                    tg[k], tg[k + "_h"] = _crc_lookup(h), h
                ch["targets"].append(tg)
            out.setdefault(tname, []).append(ch)
    except (ValueError, struct.error, IndexError):
        return {}
    return out


def anim_channels(d):
    """(Studio 1.04) {"ticks", "skeleton", "targets": {target name: [{"name", "kind" (3 turn, 4 place, 0 one
    value...), "keys": [key list per component]}]}} of any animation (a Sim's or an object's): the keys as the game
    reads them, for checks against its own values. A bone can have a turn and a place channel of the same name."""
    ticks, skeleton, ref, targets = _anim_parse(d)
    return {"ticks": ticks, "skeleton": skeleton,
            "targets": {n: [{"name": c["name"], "kind": (c["flags"] >> 22) & 7, "keys": c["keys"]} for c in chans] for n, chans, _ in targets},
            "chains": {n: ch for n, _, ch in targets if ch}}


def read_anim(d):
    """{"ticks": length (milliseconds), "skeleton": its name, "bones": {bone name: {"rot": [keys x, keys y, keys z],
    "pos": [...]}}, "ik": {name: weight keys}} of a Sim animation (the body only: the target named after its
    skeleton; keys are [(tick, value), ...]). ValueError for anything else, so an animation this reader doesn't
    understand is left out, never drawn wrong."""
    ticks, skeleton, ref, targets = _anim_parse(d)
    out = {"ticks": ticks, "skeleton": skeleton, "bones": {}, "ik": {}, "morphs": {}, "ref": ref, "chains": {}, "reach": {}}
    pet = {}
    for tname, chans, chains in targets:
        if tname == skeleton:   # (Studio 1.04) each arm's and leg's reach chain, by its end bone ("l_hand")
            out["chains"] = {(c["end"] or _crc_lookup(c["end_h"])): c for c in chains if c["end"] or _crc_lookup(c["end_h"])}
        for c in chans:
            kind = (c["flags"] >> 22) & 7
            keys = c["keys"]
            if tname in _FACE_TARGETS and kind == 0 and len(keys) == 1:   # the face's blend shapes (expressions)
                out["morphs"][c["name"]] = keys[0]
                continue
            if tname in _PET_FACE_TARGETS and kind == 0 and len(keys) == 1:
                pet[c["name"]] = keys[0]
                continue
            if tname != skeleton:   # the body (auskel, tuskel, cuskel, puskel: the animation names its skeleton)
                continue
            if kind == 3 and len(keys) == 3:
                out["bones"].setdefault(c["name"], {})["rot"] = keys
            elif kind == 4 and len(keys) == 3:
                out["bones"].setdefault(c["name"], {})["pos"] = keys
            elif kind == 0 and len(keys) == 1 and c["name"].endswith("_a"):
                out["ik"][c["name"]] = keys[0]
            elif kind == 0 and len(keys) == 1 and re.fullmatch(r"[lr]_handcontrol0", c["name"]):
                # (Studio 1.04, R13) the plain weight: the whole arm's reach on or off (the arm then back on its own keys)
                out["reach"][c["name"]] = keys[0]
    if pet:
        out["petmorphs"] = pet
    if not out["bones"] and not out["morphs"]:
        raise ValueError("nothing for a Sim in this animation")
    return out


class Keys(list):
    """(Studio 1.04) A component's timed keys [(tick, value), ...] with the curve slopes the game stores with them:
    slopes[i] = (in, out), in value units per millisecond. _key_at draws a curve between such keys (the game's
    Hermite curve); a plain list, or one whose slopes are None, is drawn straight, as evenly spaced keys are."""
    __slots__ = ("slopes",)

    def __init__(self, items=(), slopes=None):
        super().__init__(items)
        self.slopes = slopes


_F33, _F16 = struct.unpack("<2f", struct.pack("<2f", 1000 / 30, 1 / 6))   # (33.333332 and 0.16666667 as float32s)


def _baked_tick(i):
    """The tick of evenly spaced key i, as the game places it (R16, from FUN_00e29c50): ROUND(i * 33.333332f +
    0.16666667f) with the sum held in more than float32 precision, so 0, 33, 67, 100, 133, 167, 200 ... The sum is
    just under a half at i = 1, 4, 7 ..., so key 1 is at 33, not 34 (a plain round(i * 33.333 + 0.167) is wrong).
    Before Studio 1.04 the keys were spread over the channel's own length, so most clips ran up to a frame early."""
    return math.floor(i * _F33 + _F16 + 0.5)


def _slope(u):
    """A stored curve slope (u16): sign bit 15, exponent bits 10-14, mantissa bits 0-9, +/- 2^(e-21) * m/1024 a
    millisecond, with no hidden bit (R11)."""
    v = math.ldexp((u & 0x3FF) / 1024, ((u >> 10) & 31) - 21)
    return -v if u & 0x8000 else v


def _anim_keys(r, count, packed):
    """One component's keys. packed: low 2 bits the curve (0 values only, evenly spaced at the game's own times,
    _baked_tick; 1 time, value, one slope used both ways; 2 time, value, in slope, out slope), bit 4 plain floats,
    else bits 2-4 a fixed-point kind: 0 -> /128, 1 -> /1024, 3 -> /4096 for evenly spaced keys, and /128, /2048,
    /8192 for timed ones, whose value takes the top bit of its 16-bit time as its lowest bit (17 bits in all).
    Timed keys come back as Keys with their slopes (R11: kind 1's slope at +4; kind 2's in at +4 and out at +6; the
    float kinds 0x11 one at +6, 0x12 in at +6 and out at +8)."""
    curve = packed & 3
    if curve == 3:
        raise ValueError("curve 3")
    fixed = not packed & 0x10
    if fixed:
        sel = (packed >> 2) & 7
        div = {0: (128, 128), 1: (1024, 2048), 3: (4096, 8192)}.get(sel)
        if div is None:
            raise ValueError("value kind %d" % sel)
        div = div[0] if curve == 0 else div[1]
    if curve == 0:
        return [(_baked_tick(i), r.take("h") / div if fixed else r.take("f")) for i in range(count)]
    out, slopes = Keys(), []
    for i in range(count):
        t = r.take("H")
        if fixed:
            raw = r.take("H")
            val = (raw << 1) | (t >> 15)
            if val & 0x10000:
                val -= 0x20000
            v = val / div
            t &= 0x7FFF
        else:
            v = r.take("f")
        if curve == 1:
            a = _slope(r.take("H"))
            slopes.append((a, a))
        else:
            a, b = r.take("HH")
            slopes.append((_slope(a), _slope(b)))
        out.append((t, v))
    out.slopes = slopes
    return out


def _key_at(keys, tick):
    """A component's value at a tick, as the game works it out (R16): the first key's value before it and the last
    key's after it; between, the segment from the last key at or before the tick, drawn straight for evenly spaced
    keys and as the game's Hermite curve for timed ones (Keys: m0 = out slope x span, m1 = the next key's in slope x
    span). Before Studio 1.04 timed keys were drawn straight too."""
    if not keys:
        return 0.0
    if tick <= keys[0][0]:
        return keys[0][1]
    if tick >= keys[-1][0]:
        return keys[-1][1]
    i = 0
    for j in range(1, len(keys)):
        if keys[j][0] > tick:
            break
        i = j
    (t0, p0), (t1, p1) = keys[i], keys[i + 1]
    if t1 <= t0:
        return p1
    d = t1 - t0
    s = (tick - t0) / d
    sl = getattr(keys, "slopes", None)
    if not sl:
        return p0 + (p1 - p0) * s
    m0, m1 = sl[i][1] * d, sl[i + 1][0] * d
    return (((2 * p0 - 2 * p1 + m0 + m1) * s + (3 * p1 - 3 * p0 - 2 * m0 - m1)) * s + m0) * s + p0


def keys_mapped(keys, scale=1.0, add=0.0):
    """(Studio 1.04) keys with every value v made v * scale + add, their curve slopes scaled with them, so the curve
    is the same curve, moved (the helpers that size or shift a clip by one amount)."""
    sl = getattr(keys, "slopes", None)
    return Keys([(t, v * scale + add) for t, v in keys], [(a * scale, b * scale) for a, b in sl] if sl else None)


def keys_resampled(keys, fn):
    """(Studio 1.04) keys with fn applied to every value. A curve (Keys with slopes) is first sampled at the game's
    evenly spaced times and at its own keys, so fn applies to the curve as drawn and the result is drawn straight
    between close samples; straight keys keep their own times."""
    sl = getattr(keys, "slopes", None)
    if not sl or len(keys) < 2:
        return [(t, fn(v)) for t, v in keys]
    a, b = keys[0][0], keys[-1][0]
    times, i = {t for t, _ in keys}, 0
    while _baked_tick(i) < b:
        if _baked_tick(i) > a:
            times.add(_baked_tick(i))
        i += 1
    return [(t, fn(_key_at(keys, t))) for t in sorted(times)]


def _euler_q(x, y, z):
    """x, y, z degrees, applied x first, then y, then z, as a quaternion (x, y, z, w)."""
    hx, hy, hz = (math.radians(a) / 2 for a in (x, y, z))
    return _qmul((0.0, 0.0, math.sin(hz), math.cos(hz)), _qmul((0.0, math.sin(hy), 0.0, math.cos(hy)), (math.sin(hx), 0.0, 0.0, math.cos(hx))))


def _qconj(q):
    return (-q[0], -q[1], -q[2], q[3])


def _q_euler(q):
    """(0.72c) _euler_q undone: the x, y, z degrees (x first, then y, then z) that make quaternion q."""
    x, y, z, w = q
    r00, r10, r20 = 1 - 2 * (y * y + z * z), 2 * (x * y + w * z), 2 * (x * z - w * y)
    r21, r22 = 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)
    return (math.degrees(math.atan2(r21, r22)), math.degrees(math.asin(max(-1.0, min(1.0, -r20)))), math.degrees(math.atan2(r10, r00)))


def _q_from_axes(x, y, z):
    """The rotation whose columns are the unit vectors x, y, z."""
    m00, m11, m22 = x[0], y[1], z[2]
    tr = m00 + m11 + m22
    if tr > 0:
        s = math.sqrt(tr + 1.0) * 2
        return ((y[2] - z[1]) / s, (z[0] - x[2]) / s, (x[1] - y[0]) / s, 0.25 * s)
    if m00 > m11 and m00 > m22:
        s = math.sqrt(1.0 + m00 - m11 - m22) * 2
        return (0.25 * s, (y[0] + x[1]) / s, (z[0] + x[2]) / s, (y[2] - z[1]) / s)
    if m11 > m22:
        s = math.sqrt(1.0 + m11 - m00 - m22) * 2
        return ((y[0] + x[1]) / s, 0.25 * s, (z[1] + y[2]) / s, (z[0] - x[2]) / s)
    s = math.sqrt(1.0 + m22 - m00 - m11) * 2
    return ((z[0] + x[2]) / s, (z[1] + y[2]) / s, 0.25 * s, (x[1] - y[0]) / s)


def _unit(v):
    n = math.sqrt(sum(c * c for c in v)) or 1.0
    return [c / n for c in v]


def _cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


_TREES = {}   # id(skeleton) -> (the skeleton itself, so its id stays its own; its bones and their parents; _tree's answer): the last few
_TREES_LOCK = threading.Lock()


def _tree(sk):
    """(258) A skeleton's bones with parents before children, and {bone: itself and every bone below it, the same way round}."""
    parents, got = [(n, b["parent"]) for n, b in sk.items()], _TREES.get(id(sk))
    if got and got[0] is sk and got[1] == parents:
        return got[2]
    order, below = [], {}

    def add(n):
        if n not in below:
            p = sk[n]["parent"]
            if p is not None:
                add(p)
            below[n] = []
            order.append(n)
    for n in sk:
        add(n)
    for n in order:
        up = n
        while up is not None:
            below[up].append(n)
            up = sk[up]["parent"]
    with _TREES_LOCK:
        while len(_TREES) >= 16:
            _TREES.pop(next(iter(_TREES)))
        _TREES[id(sk)] = (sk, parents, (order, below))
    return order, below


def _place_bones(sk, local, W, names):
    """Each of names (parents before children) placed in the room, into W."""
    for n in names:
        q, t = local[n]
        p = sk[n]["parent"]
        if p is None:
            W[n] = (q, list(t))
        else:
            pq, pt = W[p]
            r = _qrot(pq, t)
            W[n] = (_qmul(pq, q), [pt[0] + r[0], pt[1] + r[1], pt[2] + r[2]])


def _place_again(sk, local, W, moved):
    """(258) W put right after the bones in `moved` (the highest first) turned: they and what hangs from them, the rest being
    where it was. The whole skeleton was placed again each time, about nine times a moment."""
    below, done = _tree(sk)[1], set()
    for n in moved:
        if n not in done:
            _place_bones(sk, local, W, below[n])
            done.update(below[n])


def _skeleton_world(sk, local):
    out = {}
    _place_bones(sk, local, out, _tree(sk)[0])
    return out


# Bones whose animated values are positions and turns in the room (the auskel root's space), not relative to
# their parent: the hand targets hang from root_trans in the skeleton, but at rest they sit where the hands rest
# by the hips, which only their values in the room give (checked against the game's standing animations).
_IK_CONTROLS = re.compile(r"^[lr]_handcontrol\d(rot)?$")
_HAND_ROT = (-math.sqrt(0.5), 0.0, 0.0, math.sqrt(0.5))   # -90 degrees about x
_LIMBS = [("l_upperarm", "l_forearm", "l_hand", "l_handcontrol0", "l_hand_ikpole", "l_handcontrol0_a"),
          ("r_upperarm", "r_forearm", "r_hand", "r_handcontrol0", "r_hand_ikpole", "r_handcontrol0_a"),
          ("l_thigh", "l_calf", "l_foot", "l_foot_ikctr", "l_foot_ikpole", None),
          ("r_thigh", "r_calf", "r_foot", "r_foot_ikctr", "r_foot_ikpole", None)]


def _qslerp(a, b, f):
    """The shortest turn from quaternion a towards b, a fraction f of the way (f 0: a; 1: b)."""
    d = sum(x * y for x, y in zip(a, b))
    if d < 0:
        b, d = tuple(-x for x in b), -d
    if d > 0.9995:
        q = [x + (y - x) * f for x, y in zip(a, b)]
    else:
        th = math.acos(d)
        sa, sb = math.sin((1 - f) * th) / math.sin(th), math.sin(f * th) / math.sin(th)
        q = [sa * x + sb * y for x, y in zip(a, b)]
    n = math.sqrt(sum(x * x for x in q)) or 1.0
    return tuple(x / n for x in q)


def hand_weights(anim, side, tick):
    """(Studio 1.04) [(target channel, weight 0-1), ...] for a hand: each of its targets' "_a" weight, held between 0
    and 1 (the curves overshoot a little); a keyed first target without a weight holds the hand fully."""
    out = []
    for k in "01":
        goal = "%s_handcontrol%s" % (side, k)
        w = anim["ik"].get(goal + "_a")
        if w is not None:
            out.append((goal, min(1.0, max(0.0, _key_at(w, tick)))))
        elif k == "0" and "pos" in anim["bones"].get(goal, {}):
            out.append((goal, 1.0))
    return out


def _own_bones(anim, side):
    """The Sim's own bones a hand's targets are on (kind 1 in its reach chain)."""
    chain = (anim.get("chains") or {}).get(side + "_hand") or {}
    return [t.get("bone") or _crc_lookup(t.get("bone_h")) for t in chain.get("targets", []) if t.get("type") == 1]


def _on_arm(sk, anim, side, other):
    """Is one of this hand's own-bone targets on the other arm (the headlock's hands clasped: the left on the right
    wrist's grip)?"""
    for b in _own_bones(anim, side):
        while b in sk:
            if b == other + "_upperarm":
                return True
            b = sk[b]["parent"]
    return False


def _limb_order(sk, anim):
    """The legs first (Studio 1.04, part D: a hand resting on a thigh reaches for the thigh where the leg ends up; no
    foot's target hangs on an arm), then the arms, an arm whose hand holds the other arm posed after it. Before, the
    arms went first and a seated Sim's hands aimed at the thighs as keyed, up to 21 cm below where the legs end up."""
    arms = [_LIMBS[1], _LIMBS[0]] if _on_arm(sk, anim, "l", "r") and not _on_arm(sk, anim, "r", "l") else _LIMBS[:2]
    return _LIMBS[2:] + arms


def _hand_aim(sk, anim, tick, room, W, side, attach=None):
    """(Studio 1.04) Where a hand reaches now, as the game's clips say (R4, R7, R13): ((turn, place) in the room, the
    weight of the reach), or None if no target holds it. Each target is placed by its kind in the clip's reach chain:
    free (its keyed place, in the Sim's space), on one of the Sim's own bones (that bone as it moves now, with the
    target's keyed offset in the bone's own frame: the belly or hip point a relaxing Sim's hands rest on), or on the
    other Sim or object (attach, from pair_frames). The targets are blended by their weights, place and turn, as the
    game cross-fades them, and the plain weight (R13's "handcontrol0" without "_a") brings the whole arm in and out.
    A target that can't be placed (on another Sim, with nobody there) gives its share back to the arm's own keys.
    Before 1.04 each hand switched to whichever target's weight was 0.5 or more."""
    chain = (anim.get("chains") or {}).get(side + "_hand") or {}
    kinds = {}
    for t in chain.get("targets", []):   # (several targets on one channel: the first; when the game moves to the next
        ch = t.get("channel") or _crc_lookup(t.get("channel_h"))   # isn't in the records, a question for the research)
        if ch:
            kinds.setdefault(ch, t)
    def keyed(name):
        """A target channel's keyed (turn, place); what the clip doesn't key is none (the target on its bone itself,
        not the skeleton's resting node, which for l_handcontrol1 is a metre out)."""
        ch = anim["bones"].get(name) or {}
        q, t = room.get(name) or ((0.0, 0.0, 0.0, 1.0), [0.0, 0.0, 0.0])
        return (q if "rot" in ch else (0.0, 0.0, 0.0, 1.0)), (t if "pos" in ch else [0.0, 0.0, 0.0])

    got, lost = [], 0.0
    for goal, w in hand_weights(anim, side, tick):
        if w <= 1e-6:
            continue
        tg = kinds.get(goal)
        kind = tg["type"] if tg else (0 if goal.endswith("0") else 2)
        rot = goal + "rot"
        rq = room[rot][0] if rot in room else sk[rot]["q"] if rot in sk else _HAND_ROT
        if kind == 0:
            at = room.get(goal) if "pos" in anim["bones"].get(goal, {}) else None   # (keyed in the clip only)
            if at is None:
                lost += w
                continue
            q, t = at
        elif kind == 1:
            bone = tg.get("bone") or _crc_lookup(tg.get("bone_h"))
            off = tg.get("offset") or _crc_lookup(tg.get("offset_h"))
            if bone not in W:
                lost += w
                continue
            bq, bt = W[bone]
            ot = keyed(off if off and "pos" in anim["bones"].get(off, {}) else goal)[1]
            q, t = _qmul(bq, keyed(goal)[0]), [a + b for a, b in zip(_qrot(bq, ot), bt)]
        else:
            if not (attach and goal in attach):
                lost += w
                continue
            aq, ap = attach[goal]
            gq, gt = keyed(goal)
            q, t = _qmul(aq, gq), [a + b for a, b in zip(_qrot(aq, gt), ap)]
        got.append((w, _qmul(q, rq), t))
    total = sum(w for w, _, _ in got)
    if total <= 1e-6:
        return None
    q, t, acc = got[0][1], list(got[0][2]), got[0][0]
    for w, gq, gt in got[1:]:
        acc += w
        q = _qslerp(q, gq, w / acc)
        t = [a + (b - a) * w / acc for a, b in zip(t, gt)]
    eff = min(1.0, total)   # (the share a target that can't be placed had goes back to the arm's own keys)
    plain = (anim.get("reach") or {}).get(side + "_handcontrol0")
    if plain is not None and "rot" in anim["bones"].get(side + "_upperarm", {}):   # (every clip with it keys the arm: checked)
        eff *= min(1.0, max(0.0, _key_at(plain, tick)))
    return (q, t), eff


def rest_world(sk):
    """Every bone's place in the room as the skeleton rests."""
    return _skeleton_world(sk, {n: (b["q"], b["t"]) for n, b in sk.items()})


def pose_skeleton(sk, anim, tick=0.0, turns=None, locals_out=None, attach=None, world_out=None, aims_out=None, rest=None):
    """{bone number: (q, t)}, each bone's place in the room for this moment of the animation: the animated bones
    turned and moved as it says, then each arm and leg bent (two-bone inverse kinematics) so the hand or foot
    reaches its target, the elbow or knee towards its pole, the hand or foot turned as its target is (the feet's
    targets rest exactly as the feet do; a hand keeps its rest offset from its target). Only the adult skeleton
    has nodes for the hand targets (and the toddler's none for the feet): the animations carry them all the same,
    so a target the skeleton lacks is taken from the animation as it stands. turns: a head pose, {bone number:
    (x, y, z) degrees} added on the neck and head about their own axes. rest: rest_world(sk), from whoever poses many moments."""
    if anim.get("ticks") and tick > anim["ticks"]:   # (Studio 1.04, R6/R16: a clip's clock stops at its header's length)
        tick = float(anim["ticks"])
    local = {n: (b["q"], list(b["t"])) for n, b in sk.items()}
    room = {}   # targets in the room: (q, t)
    for name, ch in anim["bones"].items():
        q, t = local[name] if name in sk else ((0.0, 0.0, 0.0, 1.0), [0.0, 0.0, 0.0])
        if "rot" in ch:
            q = _euler_q(*(_key_at(k, tick) for k in ch["rot"]))
            if name in sk and sk[name].get("orient"):   # the joint's orientation, then the keyed turn (_bone_orient)
                q = _qmul(sk[name]["orient"], q)
        if "pos" in ch:
            t = [_key_at(k, tick) for k in ch["pos"]]
        if _IK_CONTROLS.match(name) or name not in sk:
            room[name] = (q, t)
        else:
            local[name] = (q, t)
    by_num = {b["bone"]: n for n, b in sk.items() if b["bone"] is not None}
    for num, (ax, ay, az) in (turns or {}).items():
        n = by_num.get(num)
        if n:
            local[n] = (_qmul(local[n][0], _euler_q(ax, ay, az)), local[n][1])
    W = _skeleton_world(sk, local)
    if rest is None:
        rest = rest_world(sk)

    def where(name):
        return room.get(name) or (W[name] if name in sk else None)
    firm = {}
    for upper, mid, end, goal, pole, weight in _limb_order(sk, anim):
        if not all(n in sk for n in (upper, mid, end)) or where(pole) is None:
            continue
        if weight:   # an arm: its hand targets blended by their weights (Studio 1.04, R7/R13)
            aim = _hand_aim(sk, anim, tick, room, W, end[0], attach)
            if aim is None:
                firm[end] = 0.0
                continue   # (no target holds this hand now: its own keys, or its rest, stand)
            (gq, gt), eff = aim
            firm[end] = eff
            other = ("r" if end[0] == "l" else "l") + "_hand"
            if aims_out is not None:   # (stance_reaches: where each hand was sent, and how firmly; a hand held on the
                # other arm counts only while that arm is held too, as it's posed first)
                aims_out[end] = (gt, eff if not _on_arm(sk, anim, end[0], other[0]) or firm.get(other, 1.0) >= 0.999 else 0.0)
            if eff >= 0.999:
                _two_bone(sk, local, W, upper, mid, end, gt, where(pole)[1], gq)
            else:   # partly held: the reached arm blended with the arm's own keys by the weight
                chain = list(dict.fromkeys(n for n in (upper, sk[mid]["parent"], mid, sk[end]["parent"], end) if n in sk))   # (once each)
                own = {n: local[n] for n in chain}
                _two_bone(sk, local, W, upper, mid, end, gt, where(pole)[1], gq)
                for n in chain:
                    local[n] = (_qslerp(own[n][0], local[n][0], eff), local[n][1])
                _place_again(sk, local, W, chain)
            continue
        if goal not in anim["bones"]:
            continue   # (only a leg the animation gives a target: else its own keys, or its rest, stand)
        gq, gt = where(goal)
        rest_goal = rest[goal][0] if goal in sk else rest[end][0]   # a foot: its target rests exactly as the foot does
        _two_bone(sk, local, W, upper, mid, end, gt, where(pole)[1], _qmul(gq, _qmul(_qconj(rest_goal), rest[end][0])))
    W = _skeleton_world(sk, local)
    if locals_out is not None:   # (the photo studio: each bone's turn and place relative to its parent)
        locals_out.update(local)
    if world_out is not None:   # (pair_frames: every node's place by name)
        world_out.update(W)
    return {sk[n]["bone"]: W[n] for n in sk if sk[n]["bone"] is not None}


def studio_json(sk, local):
    """A skeleton in a pose for the page to pose further itself (the photo studio): [[name, parent's index or -1,
    bone number or -1, qx, qy, qz, qw, x, y, z], ...], parents before their children, each bone's turn and place
    relative to its parent (pose_skeleton's locals_out)."""
    order, seen = [], set()

    def add(n):
        if n in seen:
            return
        p = sk[n]["parent"]
        if p is not None:
            add(p)
        seen.add(n)
        order.append(n)
    for n in sorted(sk):
        add(n)
    at = {n: i for i, n in enumerate(order)}
    out = []
    for n in order:
        q, t = local[n]
        b = sk[n]["bone"]
        out.append([n, at.get(sk[n]["parent"], -1), -1 if b is None else b] + [round(c, 6) for c in list(q) + list(t)])
    return out


def _two_bone(sk, local, W, upper, mid, end, target, pole, end_q):
    """Bend upper (shoulder or hip) and mid (elbow or knee) so end reaches target, the joint towards pole, and end
    turned to end_q. Both joints bend about their own x axis, towards their +z side (as the rest pose bends them).
    W is brought up to date for the three bones."""
    R, M, E = W[upper][1], W[mid][1], W[end][1]
    a, b = math.dist(R, M), math.dist(M, E)
    to = [t - r for t, r in zip(target, R)]
    d = max(abs(a - b) + 1e-4, min(a + b - 1e-4, math.sqrt(sum(c * c for c in to)) or 1e-4))
    u = _unit(to)
    pp = [p - r for p, r in zip(pole, R)]
    along = sum(x * y for x, y in zip(pp, u))
    v = _unit([p - along * x for p, x in zip(pp, u)])
    ca = max(-1.0, min(1.0, (a * a + d * d - b * b) / (2 * a * d)))
    sa = math.sqrt(1 - ca * ca)
    joint = [r + a * (ca * x + sa * y) for r, x, y in zip(R, u, v)]
    goal = [r + d * x for r, x in zip(R, u)]
    y_ax = _unit([j - r for j, r in zip(joint, R)])
    inside = [g - r for g, r in zip(goal, R)]
    k = sum(x * y for x, y in zip(inside, y_ax))
    z_ax = _unit([c - k * y for c, y in zip(inside, y_ax)])
    x_ax = _cross(y_ax, z_ax)
    parent = sk[upper]["parent"]
    upper_q = _q_from_axes(x_ax, y_ax, z_ax)
    local[upper] = (_qmul(_qconj(W[parent][0]), upper_q), local[upper][1])
    fore = _unit([g - j for g, j in zip(goal, joint)])
    bend = math.acos(max(-1.0, min(1.0, sum(x * y for x, y in zip(y_ax, fore)))))
    local[mid] = ((math.sin(bend / 2), 0.0, 0.0, math.cos(bend / 2)), local[mid][1])
    _place_again(sk, local, W, (upper, mid))
    twist = sk[end]["parent"]
    if twist != mid and sk.get(twist, {}).get("parent") == mid:
        # (Studio 1.04, R7) an arm: the forearm's twist bone (l_wrist, between the elbow and the hand) takes 0.75 of the
        # hand's turn about the forearm's length (its y), as the game's reach does; the hand keeps its turn in the room
        rel = _qmul(_qconj(W[mid][0]), end_q)
        if rel[3] < 0:
            rel = tuple(-c for c in rel)   # (the shorter way round)
        n = math.hypot(rel[1], rel[3]) or 1.0
        half = 0.75 * math.atan2(rel[1] / n, rel[3] / n)
        local[twist] = ((0.0, math.sin(half), 0.0, math.cos(half)), local[twist][1])
        _place_again(sk, local, W, (twist,))
    local[end] = (_qmul(_qconj(W[sk[end]["parent"]][0]), end_q), local[end][1])
    # (Studio 1.06) and the hand's own turn, so a target on a bone below it (the other hand's grip on this hand's
    # r_hand_grip) is found where the reached hand put it, not where the clip had it
    _place_again(sk, local, W, (end,))


WELDS_KEPT = 16   # (Part 9) heads whose welds an outfit mesh keeps, the oldest dropped first


def textures_kept(planner, answer):
    """(Part 9) Whether every picture id ("tex") a kept answer points to is still among the planner's textures: past
    TEXTURE_BUDGET the oldest are dropped, and an answer kept from before would then point the page at nothing."""
    pngs = getattr(planner, "pngs", None)
    if pngs is None:
        return True
    todo = [answer]
    while todo:
        o = todo.pop()
        if isinstance(o, dict):
            t = o.get("tex")
            if isinstance(t, str) and t not in pngs:
                return False
            todo.extend(v for v in o.values() if isinstance(v, (dict, list)))
        elif isinstance(o, list):
            todo.extend(v for v in o if isinstance(v, (dict, list)))
    return True


def seam_weld(mesh, head):
    """{outfit point: the head's bone weights} for an outfit's points that sit on the head's neck ring (the head's
    open ring at the bottom of its neck, neck_weights 0). The head's ring is weighted to the neck alone and an
    outfit's matching points to the neck and spine together, so when the neck turns against the spine (a head
    pose, a body pose, an animation) the two rings drift apart, up to about 9 mm in the game's animations, and
    a crack shows: welded, both rings move as the head's does. {} without bone data. Kept per pair of meshes: (Part 9)
    on the outfit mesh itself, with the head it was worked out for, so it goes when the mesh does (an id kept apart
    from its objects could be handed out again to another pair once the planner was let go)."""
    welds = mesh.__dict__.setdefault("_welds", {})
    got = welds.get(id(head))
    if got is not None and got[0] is head:
        return got[1]
    out = {}
    hs, ms = skin(head), skin(mesh)
    if hs and ms and len(hs[0]) == len(head.v):
        nw = neck_weights(head)
        ring = [(head.v[i], hs[0][i]) for i, w in enumerate(nw) if w == 0.0]
        if ring:
            lo, hi = min(p[2] for p, _ in ring) - 0.003, max(p[2] for p, _ in ring) + 0.003
            for j, p in enumerate(mesh.v):
                if lo <= p[2] <= hi:
                    near = min(ring, key=lambda r: math.dist(r[0], p))
                    if math.dist(near[0], p) < 0.002:
                        out[j] = list(near[1])
    welds.pop(id(head), None)
    welds[id(head)] = (head, out)
    while len(welds) > WELDS_KEPT:
        welds.pop(next(iter(welds)))
    return out


# A Sim skeleton's hair bones (c_, f_, r_, l_ and b_hair, the same numbers at every age; children of the head's
# "head_grip"). The game moves them with the hair's own motion each frame; at the skeleton's rest they point
# outwards, so long hair weighted to them flicked out at the shoulders in Whole body (7.76). Their weight goes to
# the head instead: the hair keeps its own shape and follows the head, as it does in the head view.
HAIR_BONES, HEAD_BONE = frozenset((60, 61, 62, 63, 64)), 7


def held_hair(mesh, weights):
    """weights with any weight on a hair bone (HAIR_BONES) moved to the head, for a Sim's mesh that has the head's
    bind pose; a pet's (mesh.pet: its own skeleton numbers its bones differently) is left as it is."""
    if getattr(mesh, "pet", False) or len(mesh._g.get("joints") or []) <= HEAD_BONE:
        return weights
    out = []
    for ws in weights:
        if any(b in HAIR_BONES for b, _ in ws):
            merged = {}
            for b, w in ws:
                b = HEAD_BONE if b in HAIR_BONES else b
                merged[b] = merged.get(b, 0.0) + w
            ws = list(merged.items())
        out.append(ws)
    return out


def pose_mesh(mesh, V, N, bones, weld=None):
    """V, N moved by the mesh's own bone weights to a pose ({bone number: (q, t)} in the room, pose_skeleton):
    each point goes into each of its bones' space by the mesh's bind pose, then out to where that bone is now,
    mixed by its weights. Unchanged without bone data."""
    sk = skin(mesh)
    if not sk:
        return V, N
    weights = held_hair(mesh, sk[0])
    if weld:   # (seam_weld)
        weights = [weld.get(i, w) for i, w in enumerate(weights)]
    joints = mesh._g["joints"]
    have_n = N is not None and len(N) == len(V)
    V2, N2 = [], []
    for i, p in enumerate(V):
        acc, nacc, tot = [0.0, 0.0, 0.0], [0.0, 0.0, 0.0], 0.0
        for b, w in (weights[i] if i < len(weights) else []):
            if b >= len(joints) or b not in bones:
                continue
            bq, bt = joints[b]
            wq, wt = bones[b]
            pb = [c + e for c, e in zip(_qrot(bq, p), bt)]          # into the bone (mesh -> bone, the bind pose)
            q = [c + e for c, e in zip(_qrot(wq, pb), wt)]          # out to where the bone is now
            for k in range(3):
                acc[k] += w * q[k]
            if have_n:
                m = _qrot(wq, _qrot(bq, N[i]))
                for k in range(3):
                    nacc[k] += w * m[k]
            tot += w
        if tot <= 0:
            V2.append(list(p)); N2.append(list(N[i]) if have_n else None); continue
        V2.append([c / tot for c in acc])
        if have_n:
            N2.append(_unit(nacc))
    return V2, (N2 if have_n else N)



OTHER_OUTFIT = 1_000_000_000   # (plan 254) an outfit number from here up: Other outfits was pressed (faces.js nextOutfit)


def _drop_private(out):
    """A reply without the faces' private notes (keys starting "_")."""
    for lst in (out.get("parents") or [], out.get("stages") or [], (out.get("twin") or {}).get("stages") or [], [out.get("face")]):
        for entry in lst:
            if isinstance(entry, dict):
                for k in [k for k in entry if k.startswith("_")]:
                    del entry[k]
    return out


class BodyPose(dict):
    """A whole-body pose, {bone number: (q, t)} (pose_skeleton), passed where a head pose goes: turn_head and the
    outfits then move every bone. Its key names it in caches."""

    def __init__(self, bones, key, skin=False):
        super().__init__(bones)
        self.key = key
        self.skin = skin   # the rest pose for an animation: the meshes are sent with their bone data (skin_json)

    def __repr__(self):
        return "BodyPose(%s)" % self.key


# The body poses offered in the bigger view's Whole body: (key, label, the game's animations to try, {a} the age
# letter: a adult and young adult, e elder, t teen, c child, p toddler; {s} f or m). The first that reads and whose
# hands and feet reach their targets on this age's skeleton (within 2 cm) is used; one that doesn't isn't offered.
# The still poses (Standing, the photo poses) are held as they are; the Create-a-Sim stances are loops that start
# from plain standing and move into the stance (the hands handing over from their standing targets to the arms'
# own keys), so they're held halfway through, where the stance is formed. The photo poses are the game's own
# "UI poses" (used for its pictures of Sims), without the vampire, werewolf and zombie ones.
STANCES = [("stand", "Standing", ["{a}-pose-neutral-stand-cas", "{a}-pose-neutral-stand"]),
           ("relaxed", "Relaxed", ["{a}-cas-idle-breathe-{s}", "{a}-cas-idle-breathe", "{a}-cas-idle-breatheloop50"]),
           ("neat", "Neat", ["{a}-cas-idle-neat-{s}", "{a}-cas-idle-neat"]),
           ("nice", "Nice", ["{a}-cas-idle-nice-{s}", "{a}-cas-idle-nice"]),
           ("shy", "Shy", ["{a}-cas-idle-shy-{s}", "{a}-cas-idle-shy"]),
           ("serious", "Serious", ["{a}-cas-idle-serious-{s}", "{a}-cas-idle-serious"]),
           ("lazy", "Lazy", ["{a}-cas-idle-lazy-{s}", "{a}-cas-idle-lazy"]),
           ("sloppy", "Sloppy", ["{a}-cas-idle-sloppy-{s}", "{a}-cas-idle-sloppy"]),
           ("mean", "Mean", ["{a}-cas-idle-mean-{s}", "{a}-cas-idle-mean"]),
           ("active", "Active", ["{a}-cas-idle-active-{s}", "{a}-cas-idle-active"]),
           # the game's camera poses: held poses with a little breathing ("...-breathe"), so poses here, not animations
           ("waving", "Waving", ["{a}-camerapose-wave-breathe"]), ("thumbsup", "Thumbs up", ["{a}-camerapose-thumbsup-breathe"]),
           ("tadah", "Ta-dah", ["{a}-camerapose-tadah-breathe"])] + \
          [("photo%d" % k, "Photo pose %d" % k, ["{a}-uipose-{s}%02d" % k]) for k in range(1, 9)]
STANCE_KEYS = [k for k, _, _ in STANCES]
AGE_LETTER = {0: "p", 1: "c", 2: "t", 3: "a", 4: "e", 5: "b"}
BABY_BODY = "bubodynaked"   # (Studio 0.95) the game's baby body outfit (every skin tone: its texture is the tone's own)
# (Studio 0.95) a baby's own body poses, lying on their back as the game's babies do on their own: the game's "stand"
# for a baby is the in-arms pose, a metre up
BABY_STANCES = [("stand", "Lying awake", ["b-floor-idle-loopbreathe"]),
                ("b-sleep", "Asleep", ["b-floor-sleep-loopbreathe"]),
                ("b-cry", "Crying", ["b-floor-cry-loopfastsquall"])]
BABY_STANCE_KEYS = [k for k, _, _ in BABY_STANCES]


def _stance_moment(anim):
    """The moment of a Create-a-Sim stance loop to hold: halfway through if it can be, else the nearest quarter or
    eighth, where neither hand is held by a target on another Sim or an object (_held_elsewhere: its place only
    makes sense against something the game attaches while playing; since Studio 1.04 a hand on the Sim's own body
    is drawn, as anim_plays allows). None if there's no such moment."""
    n = anim["ticks"]
    elsewhere = [w for side in "lr" for w in _held_elsewhere(anim, side)]
    for f in (0.5, 0.375, 0.625, 0.25, 0.75, 0.125, 0.875):
        t = n * f
        if all(_key_at(anim["ik"][w], t) < 0.5 for w in elsewhere):
            return t
    return None


# The animations the bigger view can play in Whole body: (key, label, the game's animations to try, as in STANCES).
# Teens and elders mostly use the adults' animations in the game ("a-..."): elders share the adult skeleton; for
# teens the animation's positions are scaled to their skeleton's height (anim_scale), which puts every hand and
# foot exactly on its target. Each is offered only if, all the way through, the hands and feet reach their targets
# (within 2 cm), the Sim stays roughly in place (under 35 cm) and neither hand uses its second target (see
# _stance_moment): checked on the game's files, 2026-12-06.
ANIMS = [("cheer", "Cheer", ["{a}-react-cheer-loopclap-standing"]),
         ("clap", "Clap", ["{a}-clapbig-loop-standing"]), ("fistpump", "Fist pump", ["{a}-receptivity-pumpfist-fullbody"]),
         ("shrug", "Shrug", ["{a}-react-shrug-standing"]), ("yawn", "Yawn", ["{a}-receptivity-bigyawn-fullbody"]),
         ("sad", "Sad", ["{a}-react-sad-loopbreathe"]), ("cry", "Cry", ["{a}-react-cry-loopsob-standing"]),
         ("dance1", "Dance, arms up", ["{a}-dance-inplace-hipshift-armsup"]), ("dance2", "Dance, shoulders", ["{a}-dance-inplace-shoulderpump"]),
         ("dance3", "Dance, arm swing", ["{a}-dance-inplace-armswingdance"]), ("jacks", "Jumping jacks", ["{a}-active-standing-workout-jumpingjack-loop"]),
         ("stretch", "Side stretch", ["{a}-active-standing-workout-stretchside"]), ("breathe", "Breathe", ["{a}-cas-idle-breathe-{s}", "{a}-cas-idle-breathe"]),
         ("lookaround", "Look around", ["{a}-cas-idle-lookaround-{s}"]), ("casstretch", "Stretch and sigh", ["{a}-cas-idle-stretch-{s}"]),
         ("tapfoot", "Tap foot", ["{a}-cas-idle-tapfoot-{s}"]),
         # (Studio 1.04) the game's elder idles (adult-named, played by elders only)
         ("elbow", "Rub an elbow", ["a-idle-elder-armships-wtr-massageelbow"]), ("hand", "Rub a hand", ["a-idle-elder-armships-wtr-massagehand"]),
         ("knee", "Rub a knee", ["a-idle-elder-armsside-wtc-rubknee"]), ("neck", "Ease a stiff neck", ["a-idle-elder-armsx-wtr-kinkneck"])]
ANIM_KEYS = [k for k, _, _ in ANIMS]
ELDER_ANIMS = {"elbow", "hand", "knee", "neck"}   # (offered to elders only)
ANIM_FPS = 30   # the game's evenly spaced keys come every 33.3 ms (the decompiled key decoder)


def anim_frame_count(ticks):
    """(Studio 1.04) How many frames a clip of this length is played in, ANIM_FPS a second: its length in frames,
    rounded half up (as the page's Math.round), at least one. Every place that plays or checks a clip uses this, so
    the frames checked are the frames played (before, anim_plays rounded down and the rest rounded to even)."""
    return max(1, int(ticks * ANIM_FPS / 1000 + 0.5))


def frame_times(ticks, frames, loop=True):
    """(Studio 1.06) The moment (ms) each of a clip's frames shows: ANIM_FPS a second; for a clip played once
    (loop False) the last frame is its end, the pose the game holds (R6: at the clip's length), rather than up to a
    frame and a half before it. The count, and so the clip's length on the page, stays the same."""
    out = [f * 1000 / ANIM_FPS for f in range(frames)]
    if not loop and frames > 1:
        out[-1] = max(out[-1], float(ticks))
    return out


def anim_names(entry_patterns, age, sex):
    """The animation names to try for an age: its own letter first, then (teens and elders) the adults'."""
    letters = [AGE_LETTER.get(age, "a")] + (["a"] if age in (2, 4) else [])
    return [pat.format(a=a, s=sex) + "_anim" for a in letters for pat in entry_patterns]


def anim_scale(anim, sk, skeletons, own):
    """How much an animation's positions are scaled for this skeleton (own: its name, "tuskel"; not its top node's,
    which is "auskel" in the teen's too): the Sim's stretch against the animation's skeleton (1 for its own, else the
    ratio of the two skeletons' hip heights: 0.94 for a teen on the adults' "auskel"), divided by the stretch the
    clip was made at (read_anim's "ref"), as the game's f = stretch / ref (FUN_00debbd0; STUDIO_DATA.md section 10).
    So every clip plays at the size it was made for on its own age: a teen's own clips (made at 0.94, on "auskel")
    at 1 on a teen, an adult clip at 0.94 on them, and an adult clip made at teen size at 1/0.94 on an adult. Before
    Studio 1.01 the ref was left out, so teens' own clips were shrunk twice (knees bent to about 135 degrees in a
    standing idle against 160-170 made at their size) and the adults' teen-made ones played too small. None if the
    animation's skeleton isn't to be had."""
    ref = anim.get("ref") or 1.0
    if anim.get("skeleton") in (None, own):
        return 1.0 / ref
    other = skeletons(anim["skeleton"])
    if not other or "root_trans" not in other or "root_trans" not in sk:
        return None
    return sk["root_trans"]["t"][2] / other["root_trans"]["t"][2] / ref


def scaled_anim(anim, k):
    """The animation fitted to a Sim of another size by k (anim_scale) as the game does it (0.72, STUDIO_DATA.md
    section 10, from 116 teen clips against their adult ones and the engine's code): the hips' height (root_trans)
    scales, and the free hand targets' (hand IK and hand controls) reach forward and height (y, and z where it's above
    the floor), their sideways x untouched; the hips' travel across the floor, the foot targets and every pole stay
    as they are, so feet land on the same spots. Before 0.72 all three axes of every target were scaled, so a teen's
    feet landed 6% nearer the middle and travelled 6% less than in the game. (0.72c: 0.72 left the hands' forward
    reach unscaled too, so a teen boy's arms couldn't reach the adult stretch and it was no longer offered.)"""
    if abs(k - 1.0) < 1e-9:
        return anim
    bones = {}
    for name, ch in anim["bones"].items():
        ch = dict(ch)
        if "pos" in ch and len(ch["pos"]) == 3 and name == "root_trans":
            ch["pos"] = [comp if c < 2 else keys_mapped(comp, k) for c, comp in enumerate(ch["pos"])]
        elif "pos" in ch and len(ch["pos"]) == 3 and re.search(r"hand_ikctr|handcontrol", name):
            ch["pos"] = [ch["pos"][0], keys_mapped(ch["pos"][1], k), keys_resampled(ch["pos"][2], lambda v: v * k if v > 0 else v)]
        bones[name] = ch
    return dict(anim, bones=bones)


def scaled_pair_anim(anim, k, k_up):
    """A two-Sim animation's half scaled by k across the floor (one amount for both Sims, so they meet) and by k_up
    up and down (the Sim's own, so their hips and feet stay where their legs reach)."""
    bones = {}
    for name, ch in anim["bones"].items():
        ch = dict(ch)
        if "pos" in ch and (name == "root_trans" or re.search(r"ikctr|ikpole|handcontrol", name)) and len(ch["pos"]) == 3:
            ch["pos"] = [keys_mapped(comp, f) for comp, f in zip(ch["pos"], (k, k, k_up))]
        bones[name] = ch
    return dict(anim, bones=bones)


def stretched_anim(anim, ticks):
    """(Studio 1.04, R12) anim played over `ticks` instead of its own length: every key's time scaled by the same
    amount and its curve slopes (per millisecond) by the inverse, so the curve keeps its shape. The game plays the
    following half of a two-Sim animation this way, stretched to the leading half's length and locked to its phase."""
    own = anim.get("ticks") or 0
    if not own or not ticks or own == ticks:
        return anim
    f = ticks / own

    def st(keys):
        sl = getattr(keys, "slopes", None)
        out = [(t * f, v) for t, v in keys]
        return Keys(out, [(a / f, b / f) for a, b in sl]) if sl else out
    bones = {name: {kind: [st(comp) for comp in comps] for kind, comps in ch.items()} for name, ch in anim["bones"].items()}
    return dict(anim, ticks=ticks, bones=bones, ik={k: st(v) for k, v in anim["ik"].items()},
                morphs={k: st(v) for k, v in anim.get("morphs", {}).items()},
                reach={k: st(v) for k, v in (anim.get("reach") or {}).items()})


def trimmed_anim(anim, start, end):
    """The part of an animation from start to end (fractions of its length), its keys sampled ANIM_FPS a second
    from there, so it loops by itself."""
    t0, t1 = anim["ticks"] * start, anim["ticks"] * end
    n = max(2, int((t1 - t0) * ANIM_FPS / 1000))
    times = [i * 1000 / ANIM_FPS for i in range(n)]

    def cut(keys):
        return [(t, _key_at(keys, t0 + t)) for t in times]
    bones = {name: {kind: [cut(comp) for comp in comps] for kind, comps in ch.items()} for name, ch in anim["bones"].items()}
    return dict(anim, ticks=int(times[-1]), bones=bones, ik={k: cut(v) for k, v in anim["ik"].items()},
                morphs={k: cut(v) for k, v in anim.get("morphs", {}).items()},
                reach={k: cut(v) for k, v in (anim.get("reach") or {}).items()})   # (1.05 review: the reach weight too)


# Two Sims together (7.76): the game's paired social animations ("a2a-...", one for each Sim). key, label, how
# they stand, the first Sim's animation, the second's. "face": each was made at its own spot facing forward, so the
# second Sim stands that far (metres) in front of the first, facing them (worked out from where hands meet, or
# the usual half a metre or so); "shared": made in one space, both stand on the same spot and the animations place
# them. Teens and older only (the game's own pairs are for them; teens play the adults', scaled).
# SOCIAL_DISTANCE (7.80): how far apart the game puts two Sims for a social that doesn't touch, read from the game's
# objects.package (base game, read only): its global behaviour "Route - Social Distance" (Globals group 0x7FD46CD0,
# 0x227) sends the Sim to global routing slot 33, else one of slots 23-30 (eight spots round the other Sim), else 34;
# each is 0.7 tiles from the other Sim (the global SLOT resource, 0x64: minimum, maximum and best all 0.7; a tile
# is one unit, as in the animations). The touching pairs keep the distance measured from their contact.
SOCIAL_DISTANCE = 0.7
PAIRS = [("chat", "Chat", SOCIAL_DISTANCE, "a2a-soc-gossip-gossiper-accept", "a2a-soc-gossip-gossipee-accept"),
         ("joke", "Tell a joke", SOCIAL_DISTANCE, "a2a-insidejoke-accept-teller", "a2a-insidejoke-accept-listener"),
         ("cheerup", "Cheer up", SOCIAL_DISTANCE, "a2a-soc-cheerup-cheerer-accept", "a2a-soc-cheerup-cheeree-accept"),
         ("apologise", "Apologise", SOCIAL_DISTANCE, "a2a-soc-apologize-apologizer-standing", "a2a-soc-apologize-apologizee-standing"),
         ("highfive", "High five", 0.56, "a2a-greethighfive-greet-greeter", "a2a-greethighfive-greet-greetee"),
         ("hug", "Hug", 0.42, "a2a-soc-hugfriendly-hugger-accept", "a2a-soc-hugfriendly-huggee-accept"),
         ("bighug", "Big hug", 0.42, "a2a-soc-hugsqueeze-hugger-accept", "a2a-soc-hugsqueeze-huggee-accept"),
         ("romhug", "Romantic hug", 0.5, "a2a-soc-hugromantic-hugger-accept", "a2a-soc-hugromantic-huggee-accept"),
         ("leaphug", "Leap into arms", 0.6, "a2a-soc-hugleapintoarms-hugger-accept", "a2a-soc-hugleapintoarms-huggee-accept"),
         ("handkiss", "Kiss hand", 0.56, "a2a-soc-kisshand-kisser-accept", "a2a-soc-kisshand-kissee-accept-female"),
         ("peck", "Peck on the lips", 0.45, "a2a-soc-kisspeck-kisser-accept", "a2a-soc-kisspeck-kissee-accept"),
         ("kiss", "Romantic kiss", 0.5, "a2a-soc-kissromantic-kisser-accept", "a2a-soc-kissromantic-kissee-accept"),
         # (7.80) make out: the two halves share one spot, the second Sim turned to face the first (0 m apart); on
         # the same spot facing the same way, as before, their heads stayed 0.65 m apart, here 0.10 to 0.25 m
         ("makeout", "Make out", 0.0, "a2a-soc-kissmakeout-kisser-loop1", "a2a-soc-kissmakeout-kissee-loop1"),
         ("holdhands", "Hold hands", 0.56, "a2a-soc-flirtholdhands-flirter-accept", "a2a-soc-flirtholdhands-flirtee-accept"),
         ("backrub", "Back rub", "shared", "a2a-soc-backrub-backrubber-loop1", "a2a-soc-backrub-backrubbee-loop1"),
         ("tickle", "Tickle", 0.58, "a2a-soc-play-tickle-tickler-accept", "a2a-soc-play-tickle-ticklee-accept"),
         ("slowdance", "Slow dance", 0.52, "a2a-closedance-sima-loop1", "a2a-closedance-simb-loop1"),
         ("yell", "Yell at", SOCIAL_DISTANCE, "a2a-react-yellat-yeller", "a2a-react-yellat-yellee"),
         ("poke", "Poke", 0.56, "a2a-soc-fightpoke-fighter", "a2a-soc-fightpoke-fightee"),
         ("shove", "Shove", 0.56, "a2a-soc-fightshove-shover", "a2a-soc-fightshove-shovee"),
         ("slap", "Slap", 0.56, "a2a-soc-fight-slap-slapper", "a2a-soc-fight-slap-slappee"),
         ("fight", "Start a fight", 0.56, "a2a-soc-fightattack-fighter-start", "a2a-soc-fightattack-fightee-start", (0.0, 0.62)),
         ("headlock", "Headlock", "shared", "a2a-soc-fightattack-fighter-loopheadlock", "a2a-soc-fightattack-fightee-loopheadlock", (0.15, 0.8)),
         ("pillow", "Pillow fight", 0.48, "a2a-pillowfight-fighter-loop1", "a2a-pillowfight-fightee-loop1"),
         # (7.78) on furniture, made in one space with the piece: "sofa", both from the first seat of a sofa or
         # loveseat (the first Sim towards the next seat); "bed", both from the middle of a double bed
         ("sofacuddle", "Cuddle on the sofa", "sofa", "a2a-sofa-cuddler-mild-loop1", "a2a-sofa-cuddlee-mild-loop1"),
         ("sofacuddle2", "Cuddle closely on the sofa", "sofa", "a2a-sofa-cuddler-intense-loop1", "a2a-sofa-cuddlee-intense-loop1"),
         ("bedspoon", "Cuddle asleep in bed", "bed", "a2a-bed-sleep-side-trans-cuddler-loop", "a2a-bed-sleep-side-trans-cuddlee-loop"),
         ("bedkiss", "Kiss in bed", "bed", "a2a-bed-cuddler-kiss-smooch", "a2a-bed-cuddlee-kiss-smooch"),
         ("bedmakeout", "Make out in bed", "bed", "a2a-bed-cuddler-makeout-loop", "a2a-bed-cuddlee-makeout-loop")]
# (a sixth value: the part of the loops played; the game's fight loops begin and end with both Sims sunk into its
# cloud of dust, below the floor)
PAIR_KEYS = [k for k, *_ in PAIRS]
# The furniture pairs are laid over a pose (the game plays them on top of one): they key only some bones (a sofa
# cuddle not the legs or hips, a bed's not the legs), the rest coming from sitting or lying on the piece
PAIR_BASES = {"sofacuddle": "a-idle-outdoor-chairliving-deepbreath", "sofacuddle2": "a-idle-outdoor-chairliving-deepbreath",
              "bedspoon": "a2o-bed-sleep-side-loop", "bedkiss": "a2o-bed-relax-loop-breathe", "bedmakeout": "a2o-bed-relax-loop-breathe"}


# A half the game has for each sex (7.79): the name in PAIRS, and the other sex's ("f" or "m") in its place
PAIR_SEXED = {"a2a-soc-kisshand-kissee-accept-female": {"m": "a2a-soc-kisshand-kissee-accept-male"}}
# (Holding hands, 7.80-1.03 PAIR_HOLD: now from the clips' own reach chains, which name the second Sim's hands' grips
# as each one's target and give the first Sim's hands none.)
# (7.80) Where a held hand may go, for pairs where the first reachable bone of _ATTACH_TO was wrong (a visual pass on
# the game's animations; the animation files don't say): each Sim's bones to try, in order, still within reach
# (or, as {"l": ..., "r": ...}, each hand's).
# (The headlock's two Sims don't come close enough in its loop for its hands to reach the other's head, wherever
# they stand: left as it was, a known issue.)
# "own:" is the Sim's own bone: a pillow fight's left hand holds the pillow in their own right hand (its keyed
# place, 6 cm from the target all through, is the pillow's grip), not the other Sim's arm.
# Make out (facing, 0 m apart): the first bone in reach put both Sims' hands on the other's upper back, so close
# to their own shoulders (a fifth of the arm's length) that the arms folded up; these keep each hand half to all
# of an arm's length away all through: the first Sim's on the other's head and back, the second's on the back.
PAIR_ATTACH = {"pillow": {"a": ("own:r_hand",), "b": ("own:r_hand",)}}
# (Studio 1.04, part D) What a two-Sim clip's Sims hold, as the game holds it: {pair key: (the Sim's bone it hangs
# from, the object's name)}. The pillow's own clip (the Sim's clip's name with "o2" and the Sim's age letter in
# front: a2a-pillowfight-fighter-loop1 -> o2a-pillowfight-fighter-loop1, c2c- -> o2c-) keys its root still, its
# right corner on that bone, and the free hand's reach chain names its left corner
# (slot_accessorypillow_leftcorner_surface). Measured on both halves' loops: hung from r_hand_grip both left hands
# stay within reach all through (from r_hand, up to 7 cm out of reach in 2 frames of 30; any other bone, more).
# PAIR_ATTACH's own right hand stays for when the pillow can't be read.
PAIR_OBJECTS = {"pillow": ("r_hand_grip", "accessorypillow")}


def held_clip(name):
    """The held object's own clip for a Sim's half of a two-Sim clip (PAIR_OBJECTS)."""
    return "o2" + name[0] + name[3:]


def node_skeleton(nodes):
    """A scene graph's nodes (object_nodes) as a skeleton pose_skeleton can pose, each node its own bone (its name
    known to reach chains, which name bones by their CRC)."""
    for n in nodes:
        crc_name(n)
    out = {n: {"parent": v["parent"] if v["parent"] in nodes else None, "t": list(v["t"]), "q": tuple(v["q"]), "bone": i,
               "orient": None} for i, (n, v) in enumerate(nodes.items())}
    # (Studio 1.06) a damaged scene graph whose names make a loop (a -> b -> a) would recurse for ever in
    # _skeleton_world: the link that closes it is cut, so that node becomes a top node
    for n in out:
        seen, p = {n}, out[n]["parent"]
        while p is not None:
            if p in seen:
                out[n]["parent"] = None
                break
            seen.add(p)
            p = out[p]["parent"]
    return out
# Pairs whose distance is fine-tuned so they touch (pair_distance): the first Sim's joints, the second's, and how far
# apart those joints are when they touch (two head bones when lips meet; a head and the hand it kisses; two hands).
# The others keep the distance measured for them (their contact is a hand on a chest or back, a bone inside the body).
PAIR_TOUCH = {"peck": (("head",), ("head",), 0.18), "kiss": (("head",), ("head",), 0.18),
              "handkiss": (("head",), ("r_hand", "l_hand"), 0.12), "highfive": (("r_hand", "l_hand"), ("r_hand", "l_hand"), 0.07),
              "holdhands": (("r_hand", "l_hand"), ("r_hand", "l_hand"), 0.07)}


def over_base(anim, base):
    """anim laid over base: base's bones, targets and weights where anim has none of its own."""
    if not base:
        return anim
    out = dict(anim, bones={**base["bones"], **anim["bones"]}, ik={**base["ik"], **anim["ik"]})
    # (Studio 1.06) with each target's chain (what it's bound to) and the plain reach weights, so a hand held only by
    # the base (a sofa pair over the chair idle) keeps its bone rather than being read as free
    for k in ("chains", "reach"):
        if base.get(k) or anim.get(k):
            out[k] = {**(base.get(k) or {}), **(anim.get(k) or {})}
    return out
# Each Sim's half as an animation key ("pair-hug-a", "pair-hug-b"), played as ANIMS are
PAIR_ANIMS = [("pair-%s-%s" % (p[0], r), p[1], [nm]) for p in PAIRS for r, nm in (("a", p[3]), ("b", p[4]))]
PAIR_WINDOWS = {"pair-%s-%s" % (p[0], r): p[5] for p in PAIRS if len(p) > 5 for r in "ab"}
PAIR_ANIM_KEYS = [k for k, _, _ in PAIR_ANIMS]
# The game's photo poses for two (its couple portraits), made in one space: a body pose for each ("c-...-a", "-b")
COUPLE_POSES = [("armonshoulder", "Arm round the shoulder"), ("armbehindback", "Arm behind the back"), ("bunnyears", "Bunny ears"),
                ("kisscheek", "Kiss on the cheek"), ("kneelingarmonshoulder", "Kneeling together"), ("kneelingsquatbeside", "Crouching together")]
COUPLE_STANCES = [("c-%s-%s" % (k, r), lab, ["a2a-couple-sim%s-portraitpose-%s" % (r, k)]) for k, lab in COUPLE_POSES for r in "ab"]
COUPLE_STANCE_KEYS = [k for k, _, _ in COUPLE_STANCES]


def _held_elsewhere(anim, side):
    """The weight channels of a hand's targets on another Sim or an object (kind 2 in its reach chain, or a second
    target the clip has no chain for): a hand on the Sim's own body (kind 1: an elder rubbing their own elbow) or
    free in their space is drawn on its own."""
    chain = (anim.get("chains") or {}).get(side + "_hand") or {}
    kinds = {}
    for t in chain.get("targets", []):
        kinds.setdefault(t.get("channel") or _crc_lookup(t.get("channel_h")), t.get("type"))   # (the first, as _hand_aim)
    out = []
    for k in "01":
        goal = "%s_handcontrol%s" % (side, k)
        if goal + "_a" in anim["ik"] and kinds.get(goal, 2 if k == "1" else 0) == 2:
            out.append(goal + "_a")
    return out


def anim_plays(sk, anim, roam=False):
    """Does an animation play right on this skeleton all the way through (see ANIMS)? roam: it may move the Sim
    about (two Sims' animations: one steps in to the other)."""
    num = {n: b["bone"] for n, b in sk.items()}
    hipname = "pelvis" if "pelvis" in num else "root_trans"
    if num.get(hipname) is None:
        return False
    frames = anim_frame_count(anim["ticks"])
    start, rest = None, rest_world(sk)
    elsewhere = [w for side in "lr" for w in _held_elsewhere(anim, side)]
    for f in range(0, frames + 1):   # (Studio 1.04: every frame played, now hands blend; about 40 moments before)
        t = min(anim["ticks"], f * 1000 / ANIM_FPS)
        if not roam and any(_key_at(anim["ik"][w], t) >= 0.5 for w in elsewhere):
            return False   # (a hand held on another Sim or an object, which a Sim on their own hasn't got)
        aims = {}
        bones = pose_skeleton(sk, anim, t, aims_out=aims, rest=rest)
        if not stance_reaches(sk, anim, bones, tick=t, aims=aims):
            return False
        hip = bones[num[hipname]][1]
        start = start or hip
        if not roam and math.hypot(hip[0] - start[0], hip[1] - start[1]) > 0.35:
            return False
    return True


def clip_loops(name):
    """(Studio 1.04, plan 2d; R6) Whether a clip is played as a loop. The game's caller decides (a clip's file has no
    loop flag), and the clips it loops are named so: "-loop", a breathing idle, a dance. Everything else plays once
    and holds its last frame, as the game holds a one-off until the next move fades in (checked in game, 4a)."""
    n = (name or "").lower()
    return "loop" in n or "breathe" in n or "-dance" in n or "-solodance-pos" in n or "-solodance-floor" in n


def drawn_parents(sk, nums):
    """(Studio 1.04, plan 2a) For each bone in nums, the place in nums of its nearest drawn parent (a bone with a
    number), or -1: what the page needs to fade one pose into another bone by bone, relative to its parent."""
    at = {b["bone"]: name for name, b in sk.items() if b["bone"] is not None}
    where = {n: i for i, n in enumerate(nums)}
    out = []
    for n in nums:
        p = sk[at[n]]["parent"]
        while p is not None and sk[p]["bone"] is None:
            p = sk[p]["parent"]
        out.append(where.get(sk[p]["bone"], -1) if p is not None else -1)
    return out


def anim_frames(sk, anim, turns=None, loop=True):
    """Every frame of an animation (ANIM_FPS a second) as the page plays it: {"fps", "frames", "bones": [bone
    numbers], "data": base64 float32, per frame per bone (qx, qy, qz, qw, x, y, z) in the room, "morph": its face
    (morph_frames) or None, "parents" (drawn_parents), "loop": whether it loops (clip_loops) or plays once and holds
    its last frame}."""
    nums = sorted(b["bone"] for b in sk.values() if b["bone"] is not None)
    frames = anim_frame_count(anim["ticks"])
    data = []
    for f, ms in enumerate(frame_times(anim["ticks"], frames, loop)):
        bones = pose_skeleton(sk, anim, ms, turns)
        for n in nums:
            q, t = bones[n]
            data += list(q) + list(t)
    return {"fps": ANIM_FPS, "frames": frames, "bones": nums, "data": _b64("f", data), "morph": morph_frames(anim, frames, loop),
            "parents": drawn_parents(sk, nums), "loop": bool(loop)}


_ATTACH_TO = ("spine2", "neck", "l_clavicle", "r_clavicle", "head", "spine1", "spine0", "pelvis", "l_upperarm", "r_upperarm",
              "l_forearm", "r_forearm", "l_hand", "r_hand")


# (Studio 1.04, R8 and the 4a in-game check) The game stands a couple portrait's two Sims on marks this far apart, the
# second Sim (the "-b" half) to the first one's left, both facing the camera, and plays both halves as made: the
# clips' own offsets close the gap (the hips end 0.35-0.40 m apart). Before 1.04 the tracker stood both on one spot,
# which put them on the wrong sides, and Studio mirrored the offsets (the right sides, too close).
COUPLE_GAP = 0.7


def couple_contacts(an, raw, sk0, other_raw, osk, other, tick, near=0.15, shift=0.0):
    """A couple pose's hands that touch the other Sim, moved with them (7.80): an (this Sim's half, scaled) with each
    hand target that the game's pose puts on the other Sim (within `near` of one of their bones, both halves posed
    on the animation's own skeleton sk0: raw, other_raw) kept at the same place on that bone as the other Sim is
    drawn (osk, other: their skeleton and half as scaled). A teen and an adult share one scale across the floor, but
    each keeps their own height, so an adult's hand on a teen's shoulder floated above it. shift: where the other
    Sim stands across this one's space (x; Studio 1.04: -COUPLE_GAP for the first Sim, whose partner is on their
    left, +COUPLE_GAP for the second)."""
    W0, W1, M = {}, {}, {}
    pose_skeleton(sk0, other_raw, tick, world_out=W0)
    pose_skeleton(osk, other, tick, world_out=W1)
    if shift:
        for W in (W0, W1):
            for n, (q, t) in list(W.items()):
                W[n] = (q, [t[0] + shift, t[1], t[2]])
    bones = dict(an["bones"])
    for side in "lr":
        goal = side + "_handcontrol0"
        ch = raw["bones"].get(goal) or {}
        w = raw["ik"].get(goal + "_a")
        if "pos" not in ch or (w and _key_at(w, tick) < 0.5):
            continue
        T = [_key_at(c, tick) for c in ch["pos"]]
        best = min(((math.dist(T, W0[n][1]), n) for n in _ATTACH_TO if n in W0 and n in W1), default=None)
        if not best or best[0] > near:
            continue
        q0, t0 = W0[best[1]]
        q1, t1 = W1[best[1]]
        off = _qrot(_qconj(q0), [a - b for a, b in zip(T, t0)])
        new = [a + b for a, b in zip(_qrot(q1, off), t1)]
        bones[goal] = dict(bones[goal], pos=[[(0, v)] for v in new])
        M[side] = best[1]
    return dict(an, bones=bones), M


def pair_distance(skA, anA, skB, anB, dist, touch, ticks=None):
    """dist fine-tuned (within a third either way) so the two Sims touch as the game has them (7.79): the closest the
    first Sim's joints in touch (PAIR_TOUCH) come to the second's over the animation is brought to the gap they have
    when touching, the two bodies not passing through each other. The typed distance alone missed for some pairs and Sims."""
    ticks = ticks or [t * min(anA["ticks"], anB["ticks"]) / 24 for t in range(25)]
    ka, kb, gap = touch
    kb = tuple(kb) + ("spine2",)
    poses = []
    for t in ticks:
        WA, WB = {}, {}
        pose_skeleton(skA, anA, t, world_out=WA)
        pose_skeleton(skB, anB, t, world_out=WB)
        poses.append((WA, WB))
    best = None
    for step in range(-14, 15):
        d = dist * (1 + step / 40)
        score = 9.0
        for WA, WB in poses:
            # B stands at (0, d) turned half round: its point (x, y, z) is at (-x, d - y, z) in A's frame
            pb = {n: (-WB[n][1][0], d - WB[n][1][1], WB[n][1][2]) for n in kb if n in WB}
            if "spine2" in pb and "spine2" in WA and math.dist(WA["spine2"][1], pb["spine2"]) < 0.24:
                score = 9.0
                break
            for a in ka:
                if a in WA:
                    for n, b in pb.items():
                        if n != "spine2":
                            score = min(score, math.dist(WA[a][1], b))
        score = abs(score - gap) if score < 9 else score   # (touching: the joints that far apart, not through each other)
        if best is None or score < best[0] - 1e-6 or (abs(score - best[0]) < 1e-6 and abs(step) < abs(best[2])):
            best = (score, d, step)
    return best[1] if best and best[0] < 9 else dist


def pair_frames(skA, anA, skB, anB, dist, fps=ANIM_FPS, attach_to=None, loop=True, objects=None):
    """Both Sims' frames of a two-Sim animation (PAIRS), each as anim_frames gives one, worked out together (7.78):
    a hand target on the other Sim is placed on the bone of theirs the clip's reach chain names (Studio 1.04, R4: a
    hug's hands on the back, a kiss's on the neck, holding hands on the other's hand grips), its keyed place
    relative to that bone, and pose_skeleton blends it with the hand's other target by their weights. For a clip
    whose chain names no bone the other Sim has (an object's, as the pillow's), a hand held by its second target
    ("handcontrol1") whose arm the clip doesn't key goes to the first of attach_to (PAIR_ATTACH's entry, each Sim's
    bones to try) or _ATTACH_TO that keeps the target within the arm's reach all through, as before 1.04.
    dist: PAIRS' third value (a number: the second Sim stands that far in front of the first, facing them; else
    the two share one spot; (8.47) a (turn, x, y): where the second Sim's own spot is in the first's frame, as from two
    seats of a hot tub). objects (Studio 1.04, part D): {"a" or "b": (the Sim's bone, the object's skeleton
    (node_skeleton), its clip)} for a thing that Sim holds (PAIR_OBJECTS); a reach chain naming one of its bones
    takes it as it hangs from that bone, frame by frame."""
    if isinstance(dist, (int, float)):
        rel = ((0.0, 0.0, 1.0, 0.0), [0.0, float(dist), 0.0])   # B's frame in A's (turned half round), and A's in B's: the same
    else:
        rel = ((0.0, 0.0, 0.0, 1.0), [0.0, 0.0, 0.0])
    rels = {"a": rel, "b": rel}   # (the other Sim's frame in each one's own)
    if isinstance(dist, tuple):
        turn, x, y = dist
        c, s = math.cos(turn), math.sin(turn)
        rels = {"a": ((0.0, 0.0, math.sin(turn / 2), math.cos(turn / 2)), [x, y, 0.0]),
                "b": ((0.0, 0.0, -math.sin(turn / 2), math.cos(turn / 2)), [-c * x - s * y, s * x - c * y, 0.0])}
    # (Studio 1.04, R12) the second Sim's half stretched to the first's length, as the game locks the following half
    # to the leading one (the first Sim, who starts it, leads); before, both were cut to the shorter
    anB = stretched_anim(anB, anA["ticks"])
    frames = max(1, int(anA["ticks"] * fps / 1000 + 0.5))   # (rounded half up, as anim_frame_count)
    ticks = [f * 1000 / fps for f in range(frames)]
    first = {}
    for who, sk, an in (("a", skA, anA), ("b", skB, anB)):
        ws = []
        for t in ticks:
            W = {}
            pose_skeleton(sk, an, t, world_out=W)
            ws.append(W)
        first[who] = ws
    objw = {}
    for who, (bone, osk, oan) in (objects or {}).items():
        oan = stretched_anim(oan, anA["ticks"])   # (played with the Sim's half, which follows the first's length)
        ws = []
        for t in ticks:
            W = {}
            pose_skeleton(osk, oan, t, world_out=W)
            ws.append(W)
        if bone in first[who][0]:
            objw[who] = (bone, ws)

    def placed(who, q, t):
        rq, rt = rels[who]
        return _qmul(rq, q), [a + b for a, b in zip(_qrot(rq, t), rt)]

    def carrier(who, bone, k):
        """Where the bone a hand hangs from is at frame k, in the Sim's own frame ("own:": their own bone; or a bone
        of what they hold, objects)."""
        if who in objw and bone in objw[who][1][k]:
            cq, ct = first[who][k][objw[who][0]]
            bq, bt = objw[who][1][k][bone]
            return _qmul(cq, bq), [a + b for a, b in zip(_qrot(cq, bt), ct)]
        if bone.startswith("own:"):
            return first[who][k].get(bone[4:])
        got = first["b" if who == "a" else "a"][k].get(bone)
        return placed(who, *got) if got else None

    def reaches(who, an, side, goal, bone):
        """Does the target on this bone stay within the arm's reach in at least 9 in 10 of the frames it holds the
        hand (weight 0.5 or more)? Where the two Sims aren't placed as the game places them (on a bed or sofa, until
        their slots are read), a hand would reach out at nothing: its arm keeps its own keys there instead."""
        w = an["ik"].get(goal + "_a")
        held = [k for k, t in enumerate(ticks) if w is None or _key_at(w, t) >= 0.5]
        if not held:
            return True
        W0 = first[who][0]
        arm = (math.dist(W0[side + "_upperarm"][1], W0[side + "_forearm"][1])
               + math.dist(W0[side + "_forearm"][1], W0[side + "_hand"][1]))
        ch = an["bones"][goal]
        ok = 0
        for k in held:
            bq, bt = carrier(who, bone, k)
            off = [_key_at(c, ticks[k]) for c in ch["pos"]] if "pos" in ch else [0.0, 0.0, 0.0]
            target = [a + b for a, b in zip(_qrot(bq, off), bt)]
            ok += math.dist(target, first[who][k][side + "_upperarm"][1]) <= arm * 1.02
        return ok >= 0.9 * len(held)

    def named(who, an, side):
        """(Studio 1.04) {target channel: the other Sim's bone it's on}, as the clip's reach chain names them (R4: a
        hug's hands on the back, a kiss's on the neck), where it stays in reach (reaches); a bone the other Sim
        hasn't got (a pillow's, an object's) is left to choose."""
        out, seen = {}, set()
        if not all(side + n in first[who][0] for n in ("_upperarm", "_forearm", "_hand")):
            return out
        for t in ((an.get("chains") or {}).get(side + "_hand") or {}).get("targets", []):
            bone, goal = t.get("bone") or _crc_lookup(t.get("bone_h")), t.get("channel") or _crc_lookup(t.get("channel_h"))
            if goal in seen:
                continue   # (several targets on one channel: the first, as _hand_aim)
            seen.add(goal)
            if t.get("type") == 2 and bone and goal and goal in an["bones"] and carrier(who, bone, 0) is not None                     and reaches(who, an, side, goal, bone):
                out[goal] = bone
        return out

    def choose(who, sk, an, side):
        """The bone the hand's second target hangs from (the other Sim's, or "own:" a bone of their own), or None
        (the arm keeps its keys): for a clip whose reach chain doesn't name one the other Sim has (attach_to, or the
        first of _ATTACH_TO in reach), as before 1.04."""
        w1 = side + "_handcontrol1_a"
        keyed = "rot" in an["bones"].get(side + "_upperarm", {})
        if w1 not in an["ik"] or keyed or side + "_handcontrol1" not in an["bones"]:
            return None
        held = [k for k, t in enumerate(ticks) if _key_at(an["ik"][w1], t) >= 0.5]
        if not held:
            return None
        arm = (math.dist(first[who][0][side + "_upperarm"][1], first[who][0][side + "_forearm"][1])
               + math.dist(first[who][0][side + "_forearm"][1], first[who][0][side + "_hand"][1]))
        best = None
        cands = (attach_to or {}).get(who, _ATTACH_TO)
        for bone in (cands.get(side, _ATTACH_TO) if isinstance(cands, dict) else cands):
            if carrier(who, bone, 0) is None:
                continue
            ok = 0
            for k in held:
                bq, bt = carrier(who, bone, k)
                ch = an["bones"][side + "_handcontrol1"]
                off = [_key_at(c, ticks[k]) for c in ch["pos"]] if "pos" in ch else [0.0, 0.0, 0.0]
                target = [a + b for a, b in zip(_qrot(bq, off), bt)]
                if math.dist(target, first[who][k][side + "_upperarm"][1]) <= arm * 1.02:
                    ok += 1
            if ok >= 0.9 * len(held):
                return bone
            if best is None or ok > best[0]:
                best = (ok, bone)
        return best[1] if best and best[0] else None

    out = {}
    for who, sk, an in (("a", skA, anA), ("b", skB, anB)):
        binds = {}
        for side in "lr":
            got = named(who, an, side)
            if side + "_handcontrol1" not in got and not any(t.get("type") == 2 and (t.get("channel") or _crc_lookup(t.get("channel_h"))) == side + "_handcontrol1"
                                                              and (t.get("bone") or _crc_lookup(t.get("bone_h"))) in first["b" if who == "a" else "a"][0]
                                                              for t in ((an.get("chains") or {}).get(side + "_hand") or {}).get("targets", [])):
                bone = choose(who, sk, an, side)
                if bone:
                    got[side + "_handcontrol1"] = bone
            binds.update(got)
        sides = {side: binds.get(side + "_handcontrol1") or next((b for g, b in binds.items() if g[0] == side), None) for side in "lr"}
        nums = sorted(b["bone"] for b in sk.values() if b["bone"] is not None)
        data = []
        for k, t in enumerate(ticks):
            attach = {goal: carrier(who, bone, k) for goal, bone in binds.items()}
            attach = {g: v for g, v in attach.items() if v is not None}
            bones = pose_skeleton(sk, an, t, attach=attach or None)
            for n in nums:
                q, tt = bones[n]
                data += list(q) + list(tt)
        out[who] = {"fps": fps, "frames": frames, "bones": nums, "data": _b64("f", data), "morph": morph_frames(an, frames),
                    "held": {side: bone for side, bone in sides.items() if bone}, "parents": drawn_parents(sk, nums),
                    "loop": bool(loop)}
    out["dist"] = dist   # (where the second Sim stands: the page places them by it)
    return out


def morph_frames(anim, frames=None, loop=True):
    """An animation's face, frame by frame (ANIM_FPS a second): {"names": [blend shape], "data": base64 float32, per
    frame per name its weight (1 = full)}, or None if it moves no blend shape. Body animations carry their faces
    this way too (a Sim yawns with its face), as do the game's face animations (FACE_ANIMS)."""
    names = [n for n, keys in sorted(anim.get("morphs", {}).items()) if any(abs(v) > 1e-4 for _, v in keys)]
    if not names:
        return None
    frames = frames or anim_frame_count(anim["ticks"])
    data = [_key_at(anim["morphs"][n], ms) for ms in frame_times(anim["ticks"], frames, loop) for n in names]
    return {"names": names, "data": _b64("f", data)}


# The game's face animations, for the face alone (key, label, its animation): its "natural" loops with blinking and
# swallowing, and the expression loops the Expression menu's still faces come from. Adults' faces (the face rig is
# the adults'; toddlers keep a resting face, as with expressions).
FACE_ANIMS = [("natural", "Natural, blinking", "a-face-nuexpressions-natural-loop-blink"),
              ("swallow", "Natural, swallowing", "a-face-nuexpressions-natural-loop-swallow"),
              ("happy", "Happy, blinking", "a-face-nuexpressions-happy-blink"),
              ("veryhappy", "Very happy", "a-face-nuexpressions-veryhappy-blink"),
              ("sad", "Sad, blinking", "a-face-nuexpressions-sad-blink"),
              ("verysad", "Very sad", "a-face-nuexpressions-verysad-blink"),
              ("surprisenu", "Surprised", "a-face-nuexpressions-surprise"),
              ("disgust", "Disgusted", "a-face-nuexpressions-disgust")] + \
             [("pose-" + e, e.capitalize(), "a-facepose-%s-loop" % e)
              for e in ("smile", "laugh", "kiss", "winkl", "pout", "tired", "interested", "surprise", "embarrassedsmile",
                        "anger", "confused", "disgusted", "embarrassed", "fear", "frown", "horror", "sorrow", "yelling")]
FACE_ANIM_KEYS = [k for k, _, _ in FACE_ANIMS]


def skin_json(mesh, used=None, weld=None):
    """A mesh's bone data for the page to move it itself (an animation; sent as its "rig", as "skin" already marks
    a hairstyle's base with the scalp under it): per point 4 bone numbers ("idx", bytes) and
    4 weights ("w", float32), and the mesh's bind pose ("joints": per bone (qx, qy, qz, qw, x, y, z), mesh to
    bone), its points as sent being the mesh at rest. used: the points kept (a cut outfit), in order. None if the
    mesh has no bone data."""
    sk = skin(mesh)
    if not sk:
        return None
    weights = held_hair(mesh, sk[0])
    if weld:   # (seam_weld)
        weights = [weld.get(i, w) for i, w in enumerate(weights)]
    keep = used if used is not None else range(len(weights))
    idx, w = [], []
    for j in keep:
        ws = sorted(weights[j], key=lambda bw: -bw[1])[:4] if j < len(weights) else []
        tot = sum(x for _, x in ws) or 1.0
        ws = ws + [(0, 0.0)] * (4 - len(ws))
        idx += [min(255, b) for b, _ in ws]
        w += [x / tot for _, x in ws]
    joints = [c for q, t in mesh._g["joints"] for c in list(q) + list(t)]
    return {"idx": base64.b64encode(bytes(idx)).decode(), "w": _b64("f", w), "joints": _b64("f", joints)}


def stance_reaches(sk, anim, bones, within=0.02, tick=0.0, hands=0.025, aims=None):
    """Do the hands and feet of a pose (pose_skeleton) reach the targets the animation gives them, within `within`
    metres for the feet and `hands` for the hands? (Not when the Sim is raised or crouched further than its arms and
    legs reach, e.g. a child standing on a step for a family picture: such a pose isn't offered rather than drawn
    with floating feet.) (0.72c) Hands get 5 mm more: an adult's stretch on a teen, scaled the game's way, ends with
    the arm straight 21 mm short of its target, as the game draws it; every age's poses and animations are then
    exactly those offered before 0.72. aims (Studio 1.04: pose_skeleton's aims_out): where each hand was sent and how
    firmly; a hand is checked only while fully held (a hand partly let go is meant to be off its target), against the
    blended place it was sent to."""
    num = {n: b["bone"] for n, b in sk.items()}
    for end, goal in (("l_hand", "l_handcontrol0"), ("r_hand", "r_handcontrol0"), ("l_foot", "l_foot_ikctr"), ("r_foot", "r_foot_ikctr")):
        if num.get(end) not in bones:
            continue
        if aims is not None and end.endswith("hand"):
            if end not in aims or aims[end][1] < 0.999:
                continue
            want = aims[end][0]
        else:
            ch = anim["bones"].get(goal) or {}
            weight = anim["ik"].get(goal + "_a")
            if "pos" not in ch or (weight and _key_at(weight, tick) < 0.5):
                continue
            want = [_key_at(k, tick) for k in ch["pos"]]
        if math.dist(bones[num[end]][1], want) > (hands if end.endswith("hand") else within):
            return False
    return True


def _layer_order(name):
    """Where a see-through hair layer is drawn: by the number in its name, inner layers first
    ("alpha3" before "alpha5", "bangs_l1" before "bangs_l3"), as the game layers them. (The meshes store their
    layers in another order, often outer first; checked against the game's saved portraits, 2026-12-02: of 23
    Sims whose picture the order changes, 19 match this order better.)"""
    m = re.search(r"(\d+)\D*$", name)
    return int(m.group(1)) if m else 0


def hair_json(hm, turns=None, mats=None, tex=None, skip=(), reshape=None):
    """A hairstyle's mesh with its solid base triangles first ("solid": how many indices), then its solid groups
    that cut out their see-through pixels ("tested": [start index, count, alpha test 1-255] each), then its
    see-through layers in order ("layers": [start index, count] each, or [start, count, alpha test] for one that
    also tests), drawn one after another.
    mats ({group: (texture, blended[, alpha test[, writes depth]])}, the game's own materials, see
    Planner._hair_materials) says how each group is drawn; without one a group goes by its name (solid_group).
    A see-through layer whose material writes depth (the game's "sim hair" materials, see _txmt_sim_hair) is
    sent as [start, count, alpha test, 1]. Groups whose material has another texture than `tex` (a hat) come
    apart: "more" = [[texture, mesh like this one], ...], drawn before the hair. So do groups whose material
    the game draws another way (a fifth value, see _txmt_kind): a "skin" piece (marked "skin": the scalp goes
    under its texture) and a "plain" one (marked "light": 0.5, the game's undimmed lighting, and "oneside" unless
    it's "plain-both"). (2402) Everything see-through is drawn after everything solid, as in the game, in its layers' order whatever
    texture each has: strands with a texture of their own are pieces after the base, those marked "after" drawn after the hair. Groups named in `skip` (lower case) aren't drawn. reshape (Studio 0.67, D3): a function
    giving the mesh's points moved (a photo Sim's hair made to their photo), applied before any head pose.
    See-through strands are "oneside" too (8.38): the game's Sim material script never asks for both sides, and its
    hairstyles hold each sheet of strands twice, one facing in and one out. Drawn both sides, the far side of the head
    was laid over the near one as the Sim turned."""
    mats = mats or {}
    # (texture, None = the hair's own; kind) -> (solid triangles, [(test, triangles)], [(order, n, test, triangles)])
    pieces = {}
    at = 0
    for name, n in zip(hm.groups, hm.group_sizes):
        if name.lower() in skip:
            at += n
            continue
        mat = mats.get(name.lower())
        key = (mat[0] if mat and tex and mat[0] != tex else None, mat[4] if mat and len(mat) > 4 else "")
        test = mat[2] if mat and len(mat) > 2 else 0
        depth = bool(mat[3]) if mat and len(mat) > 3 else False
        solid, tested, layers = pieces.setdefault(key, ([], [], []))
        if (not mat[1]) if mat else solid_group(name):
            if test:
                tested.append((test, hm.t[at:at + n]))
            else:
                solid.extend(hm.t[at:at + n])
        else:
            layers.append((_layer_order(name), at, test, hm.t[at:at + n], depth))
        at += n
    if at != len(hm.t):   # couldn't split it: all see-through, as before
        pieces = {(None, ""): ([], [], [(0, 0, 0, list(hm.t), False)])}
    V, N = turn_head(hm, reshape(hm.v) if reshape else hm.v, hm.n, turns)   # a head pose turns the hair with the head (its own bone weights)

    def one(solid, tested, layers, kind=""):
        tris, cut, spans = list(solid), [], []
        for test, t in tested:
            cut.append([3 * len(tris), 3 * len(t), test])
            tris.extend(t)
        for _, _, test, t, depth in sorted(layers, key=lambda x: x[:2]):
            spans.append([3 * len(tris), 3 * len(t)] + ([test, 1] if depth else [test] if test else []))
            tris.extend(t)
        out = mesh_json(V, hm.uv, tris, N)
        if getattr(turns, "skin", False):
            out["rig"] = skin_json(hm)
        out["solid"], out["layers"] = 3 * len(solid), spans
        if cut:
            out["tested"] = cut
        if kind == "skin":
            out["skin"] = True
        elif kind.startswith("plain"):
            out["light"] = 0.5
            if kind == "plain":
                out["oneside"] = True
        if spans and kind != "plain-both":   # (8.38) strands too: the game draws only the side facing the camera
            out["oneside"] = True
        return out
    own = pieces.pop((None, ""), ([], [], []))
    # (2402) strands with another texture went in front of the base: drawn first and writing no depth, they were painted over by it
    before, after = [], []
    strands = sorted((x[0], k is None, x[1], k, x) for k, p in [(None, own), *pieces.items()] for x in p[2] if not x[4])
    if any(k is not None for _, _, _, k, _ in strands):
        for p in (own, *pieces.values()):
            p[2][:] = [x for x in p[2] if x[4]]
        for _, _, _, k, x in strands:
            if k is None and not after:
                own[2].append(x)
                continue
            to = after if after or any(own) else before
            if not to or to[-1][0] != k:
                to.append((k, []))
            to[-1][1].append(x)
    main = one(*own)
    # the base with the scalp under it last, so it's drawn just before the hair's own layers, as it was within them
    order = sorted(((k, p) for k, p in pieces.items() if any(p)), key=lambda kv: (kv[0][1] == "skin", kv[0][0] or "", kv[0][1]))
    main["more"] = [[t or tex, one(*p, kind=kind)] for (t, kind), p in order]
    for late, runs in ((0, before), (1, after)):
        for k, run in runs:
            t, kind = k or (None, "")
            main["more"].append([t or tex, dict(one([], [], run, kind=kind), **({"after": 1} if late else {}))])
    return main


def _txmt_props(d):
    """A material's properties {name: value} (its kind's name, then a count and that many name, value pairs, each a
    scene-graph string: _sg_str), or {} if it can't be read."""
    k = d.find(b"cSGResource")
    if k < 0:
        return {}
    try:
        i = k + 11 + 8
        for _ in range(3):   # its name, its description's name, its kind ("SimSkin", "StandardMaterial"...)
            i = _sg_str(d, i)[1]
        count = struct.unpack_from("<I", d, i)[0]
        i += 4
        out = {}
        for _ in range(min(count, 400)):   # (a long value, such as the coat's composite name, has a 2-byte length)
            name, i = _sg_str(d, i)
            out[name], i = _sg_str(d, i)
        return out
    except (IndexError, struct.error):
        return {}


def coat_layers(props):
    """A pet's coat as its material paints it (7.75): [(texture, mask or None, amount 0-255), ...], the first the
    whole coat's base colour, then each colour laid over it where its mask is light, by its amount (the game leaves
    out a full 255), and the mask that makes the whole piece see-through where it's dark (baseMask0: fur cards,
    a tail's brush), or None. The colours, masks and eyes are the game's own pictures; the pattern the player
    painted is in which colour each mask gets."""
    try:
        n = int(props.get("numTexturesToComposite") or 0)
    except ValueError:
        n = 0
    layers = []
    for k in range(max(n, 1)):
        tex = (props.get("baseTexture%d" % k) or "").strip().lower()
        if not tex:
            if k == 0:
                return [], None
            continue
        mask = (props.get("baseMask%d" % k) or "").strip().lower() if k else ""
        try:
            amount = max(0, min(255, int(props.get("baseMaskAmount%d" % k) or 255)))
        except ValueError:
            amount = 255
        layers.append((tex, mask or None, amount))
    alpha = (props.get("baseMask0") or "").strip().lower() or None
    return layers, alpha


# A pet's life stage (its record's "age" bits) -> the meshes the game saved for it in its character file ("age3_..."):
# adults 3, elders 4, puppies and kittens 5. The game bakes a pet's breed shape, ears and tail into these (its
# skeleton, "duskel" dogs, "fuskel" cats..., isn't needed for a pet standing as saved).
PET_MESH_AGE = {8: 3, 16: 4, 32: 5}
PET_SPECIES = {2: "Large dog", 4: "Small dog", 8: "Cat"}


def pet_letter(species, age):
    """A pet's skeleton and animations by their letter ("duskel_cres", "d-pose-neutral-stand"): d large dogs, l
    small dogs, f cats, w puppies (both sizes), k kittens. The meshes saved for a pet are already in its own
    skeleton's shape (checked: posed on it at rest, nothing moves)."""
    if age == 32:
        return "k" if species == 8 else "w"
    return {2: "d", 4: "l", 8: "f"}.get(species, "d")


# A pet's body poses and animations (7.75), as STANCES and ANIMS are for Sims: {l} is the pet's letter. Floppy ears
# stick out sideways in the saved meshes; the game's standing pose lets them hang, so a pet always stands in one.
PET_STANCES = [("stand", "Standing", ["{l}-pose-neutral-stand", "{l}-neutral-pose-stand"]),
               ("sit", "Sitting", ["{l}-idle-sit-pose"]),
               ("down", "Lying down", ["{l}-down-pose", "{l}-idle-down-pose"]),
               ("sleep", "Asleep", ["{l}-floor-sleep-pose", "{l}-idle-floor-sleep-pose"])]
PET_ANIMS = [("breathe", "Breathe", ["{l}-idle-stand-breathe"]),
             ("sitbreathe", "Sit and breathe", ["{l}-idle-sit-breathe"]),
             ("pant", "Pant", ["{l}-idle-stand-breathe-pant-loop"]),
             ("wait1", "Waiting 1", ["{l}-cap-idle-loop1"]), ("wait2", "Waiting 2", ["{l}-cap-idle-loop2"]),
             ("wait3", "Waiting 3", ["{l}-cap-idle-loop3"]), ("wait4", "Waiting 4", ["{l}-cap-idle-loop4"]),
             ("playful", "Playful", ["{l}-cap-friendly-playful"]), ("growl", "Growl", ["{l}-cap-agressive-growl"]),
             ("whine", "Whine", ["{l}-cap-cowardly-whine"]), ("attention", "Ask for attention", ["{l}-cap-hyper-interactwithme"]),
             ("meow", "Meow", ["{l}-cap-friendly-meow"]), ("hiss", "Hiss", ["{l}-cap-agressive-hiss"]),
             ("jump", "Jump", ["{l}-cap-hyper-jump"]), ("groom", "Groom", ["{l}-cap-finicky-groomself"]),
             ("scratch", "Scratch", ["{l}-cap-pigpen-scratch"])]
PET_STANCE_KEYS = [k for k, _, _ in PET_STANCES]
PET_ANIM_KEYS = [k for k, _, _ in PET_ANIMS]


def _sg_texts(d):
    """The scene-graph strings in a resource, in order (each a length byte, then 3 to 127 printable letters): a
    shape's mesh node, then its (mesh group, material) pairs."""
    out, i = [], 0
    while i < len(d):
        n = d[i]
        if 3 <= n < 128 and i + 1 + n <= len(d) and all(32 <= c < 127 for c in d[i + 1:i + 1 + n]):
            out.append(d[i + 1:i + 1 + n].decode("latin1").lower())
            i += 1 + n
        else:
            i += 1
    return out


def object_slots(d):
    """The named places in a piece of furniture's scene graph ({name: ((x, y, z), (qx, qy, qz, qw))}, "slot_0"...:
    where Sims sit or lie on it), found by their transform nodes alone (the furniture's other blocks aren't read).
    {} if there are none."""
    out = {}
    tag = bytes([14]) + b"cTransformNode" + struct.pack("<I", 0x65246462)
    at = d.find(tag)
    while at >= 0:
        try:
            o = at + 1 + 14 + 8
            for nm in (b"cCompositionTreeNode", b"cObjectGraphNode"):
                if d[o + 1:o + 1 + len(nm)] != nm:
                    raise ValueError(nm)
                o += 1 + len(nm) + 8
            ne = struct.unpack_from("<I", d, o)[0]
            o += 4 + 6 * ne
            n = d[o]; name = d[o + 1:o + 1 + n].decode("latin1").lower(); o += 1 + n
            nk = struct.unpack_from("<I", d, o)[0]; o += 4 + 6 * nk
            t = struct.unpack_from("<3f", d, o); q = struct.unpack_from("<4f", d, o + 12)
            if re.fullmatch(r"slot_\d+", name) and all(math.isfinite(c) for c in t + q):
                out[name] = (t, q)
        except (struct.error, IndexError, ValueError, UnicodeDecodeError):
            pass
        at = d.find(tag, at + 1)
    return out


_T_TRANSFORM, _T_SHAPEREF = 0x65246462, 0x65245517


def _sg_block_at(d, o, t):
    """Where the next block of type t starts at or after o (its class name's length byte), or -1. A scene graph's
    blocks each begin with their class name ("cTransformNode"...) and type id; the name is found by its length."""
    pat = struct.pack("<I", t)
    j = d.find(pat, o)
    while j >= 0:
        for n in range(3, 48):
            s = j - n
            if s >= 1 and s - 1 >= o and d[s - 1] == n and d[s:s + 1] == b"c" and all(48 <= c < 123 for c in d[s:j]):
                return s - 1
        j = d.find(pat, j + 1)
    return -1


def object_nodes(d):
    """(Studio 1.05, C) Every named transform in a piece's scene graph (CRES), placed in the piece's own space:
    {name: {"parent", "t" (x, y, z), "q" (x, y, z, w), "at" (x, y, z) and "turn" (its quaternion) in the piece's
    space, "shape": True for a shape's own node}}. The game hangs each mesh without a joint list on the node it's
    named for ("<piece>_chairdining_rot_gmdc" on chairdining_rot, 0.30 m up on dining chairs), and Sims' places
    ("slot_0", "route_0_e", "slot_bedsingle_relax_0", "slot0_grip") are nodes too. Blocks of kinds this doesn't
    know (lights, extensions) are stepped over by their names. {} if the graph can't be read."""
    tag = bytes([14]) + b"cTransformNode" + struct.pack("<I", _T_TRANSFORM)
    try:
        links = struct.unpack_from("<I", d, 4)[0] if struct.unpack_from("<I", d, 0)[0] == 0xFFFF0001 else None
        o = 8 + 16 * links if links is not None else 4 + 12 * struct.unpack_from("<I", d, 0)[0]
        nb = struct.unpack_from("<I", d, o)[0]
        if not 0 < nb <= 2000:
            return {}
        types = struct.unpack_from("<%dI" % nb, d, o + 4)
        o += 4 + 4 * nb
        info = {}
        for bi, t in enumerate(types):
            j = _sg_block_at(d, o, t)
            if j < 0:
                return {} if not info else _object_nodes_out(info)
            o = j + 1
            if t not in (_T_TRANSFORM, _T_SHAPEREF):
                continue
            k = d.find(tag, j)
            if k < 0 or (t == _T_TRANSFORM and k != j):
                continue
            p = k + 1 + 14 + 8
            for nm2 in (b"cCompositionTreeNode", b"cObjectGraphNode"):
                if d[p + 1:p + 1 + len(nm2)] != nm2:
                    raise ValueError("transform layout")
                p += 1 + len(nm2) + 8
            ne = struct.unpack_from("<I", d, p)[0]
            if ne > 200:
                raise ValueError("extension count")
            p += 4 + 6 * ne
            n = d[p]
            name = d[p + 1:p + 1 + n].decode("latin1").lower() or "shape%d" % bi
            p += 1 + n
            nk = struct.unpack_from("<I", d, p)[0]
            if nk > 500:
                raise ValueError("child count")
            kids = [struct.unpack_from("<I", d, p + 4 + 6 * c + 2)[0] for c in range(nk)]
            p += 4 + 6 * nk
            tx, q = struct.unpack_from("<3f", d, p), struct.unpack_from("<4f", d, p + 12)
            if not all(math.isfinite(c) for c in tx + q):
                continue
            ln = math.sqrt(sum(c * c for c in q)) or 1.0
            info[bi] = {"name": name, "kids": kids, "t": tx, "q": tuple(c / ln for c in q), "shape": t == _T_SHAPEREF}
            o = p + 28
    except (struct.error, IndexError, UnicodeDecodeError, ValueError):
        return {}
    return _object_nodes_out(info)


def _object_nodes_out(info):
    parent = {}
    for bi, v in info.items():
        for c in v["kids"]:
            if c in info and c != bi:
                parent.setdefault(c, bi)
    out, seen = {}, set()
    for bi, v in info.items():
        if v["name"] in seen:
            continue
        seen.add(v["name"])
        # (its place in the piece: up its parents to the root; a loop in a damaged graph stops where it repeats)
        q, t, at, chain = v["q"], list(v["t"]), bi, {bi}
        while at in parent and parent[at] not in chain:
            at = parent[at]
            chain.add(at)
            pq, pt = info[at]["q"], info[at]["t"]
            q, t = _qmul(pq, q), [a + b for a, b in zip(pt, _qrot(pq, t))]
        out[v["name"]] = {"parent": info[parent[bi]]["name"] if bi in parent else None, "t": v["t"], "q": v["q"],
                          "at": tuple(t), "turn": tuple(q), "shape": v["shape"]}
    return out


def shapes_drawn(planner, base):
    """The shapes a piece is drawn with, sorted: those whose names start with its own ("<base>_..._shpe"), but not its pictures,
    lower-detail copies or shadows, nor (2424) any its scene graphs don't link to. The game draws only what a graph links
    to, and 67 of its pieces hold leftovers: an older copy lying on the real one, or beside it, as the racing car bed's.
    Where a linked shape can't be told by its name (some custom content), nothing is left out."""
    objs = planner._objects()
    shpe, cres = objs["shpe"], objs.get("cres") or {}
    kept = planner.__dict__.setdefault("_shapes_by", {})
    if kept.get("of") is not shpe:   # (every piece on a lot looked through all 9,800 names: both kept by the part before their first "_")
        by = ({}, {})
        for names, to in ((shpe, by[0]), (cres, by[1])):
            for n in names:
                if "_" in n:
                    to.setdefault(n.split("_", 1)[0], []).append(n)
        kept.clear()
        kept.update(of=shpe, by=by, got={})
    if base in kept["got"]:
        return kept["got"][base]
    # (a model's own name may hold "_": then its names are under the part before it)
    near, graphs = (by.get(base.split("_", 1)[0], ()) for by in kept["by"])
    own = [n for n in near if n.startswith(base + "_")]
    out = sorted(n for n in own if not re.search(r"thumbnail|lod\d|shadow", n))
    if len(out) > 1:
        links = set()
        for n in graphs:
            if n.startswith(base + "_") and "thumbnail" not in n:
                links |= _shape_links(planner._obj_res("cres", n))
        number = {n: _dbpf.crc32_mpeg2(n.encode("latin1", "replace")) for n in own}
        if links and links <= set(number.values()):
            out = [n for n in out if number[n] in links] or out
    kept["got"][base] = out
    return out


def _shape_links(d):
    """The second instances of the shapes a scene graph (CRES) links to, from its link list."""
    if not d or len(d) < 8 or struct.unpack_from("<I", d, 0)[0] != 0xFFFF0001:
        return set()
    n = struct.unpack_from("<I", d, 4)[0]
    if 8 + 16 * n > len(d):
        return set()
    return {i2 for _, _, i2, t in (struct.unpack_from("<4I", d, 8 + 16 * k) for k in range(n)) if t == T_SHPE}


def node_yaw(q):
    """A node's turn about up (radians), as object_stage's slots give it."""
    return 2 * math.atan2(q[2], q[3]) if abs(q[0]) < 1e-4 and abs(q[1]) < 1e-4 else math.atan2(
        2 * (q[3] * q[2] + q[0] * q[1]), 1 - 2 * (q[1] * q[1] + q[2] * q[2]))


def mesh_joint(model, gmdc_name):
    """The scene-graph node a piece's mesh hangs on, by its name ("<model>_chairdining_rot_gmdc" ->
    "chairdining_rot"), or None for one in the piece's own space ("_tslocator_gmdc", or one named otherwise)."""
    g = (gmdc_name or "").split("!")[-1].lower()
    if not g.startswith(model + "_") or not g.endswith("_gmdc") or g.endswith("_tslocator_gmdc"):
        return None
    return g[len(model) + 1:-5] or None


APART = 0.002


def drawn_apart(mesh, V, N):
    """(2382) V, with each face the mesh holds twice (the same corners, one facing out and one in, as a bed's covers) moved 2 mm
    out along its own way. The game draws only the side that faces you; drawn both ways, the two fought over the same place
    and the light on the inner one showed through in speckles. V itself when there's none."""
    if len(N) != len(V):
        return V
    faces, twice = {}, set()
    at = [tuple(round(c, 4) for c in v) for v in V]
    for t in mesh.t:
        if max(t) >= len(V):
            return V
        i = min(range(3), key=lambda k: at[t[k]])
        a, b, c = t[i], t[i - 2], t[i - 1]   # (from its lowest corner, the way round it turns)
        faces.setdefault((at[a], at[b], at[c]), []).append((a, b, c))
    for (pa, pb, pc), own in faces.items():
        for u in faces.get((pa, pc, pb), ()) if pb < pc else ():
            for t in own:
                if all(i != j and sum(x * y for x, y in zip(N[i], N[j])) < 0 for i, j in ((t[0], u[0]), (t[1], u[2]), (t[2], u[1]))):
                    twice.update(t, u)
    if not twice:
        return V
    return [tuple(c + APART * n for c, n in zip(v, N[k])) if k in twice else v for k, v in enumerate(V)]


def on_joint(mesh, nodes, joint):
    V, N = _on_joint(mesh, nodes, joint)
    return drawn_apart(mesh, V, N), N


def _on_joint(mesh, nodes, joint):
    """(Studio 1.05, C) A mesh with no joint list of its own, as the game draws it: on its node (object_nodes), so
    a dining chair stands on the floor rather than 0.30 m into it. Returns (points, normals) moved, or the mesh's
    own when it carries joints, the node isn't there or it sits at the piece's origin unturned."""
    nd = nodes.get(joint) if joint else None
    g = getattr(mesh, "_g", None) or {}
    if not nd or g.get("joints"):
        return mesh.v, mesh.n
    q, t = nd["turn"], nd["at"]
    if max(abs(c) for c in t) < 1e-6 and abs(abs(q[3]) - 1) < 1e-9:
        return mesh.v, mesh.n
    return ([tuple(a + b for a, b in zip(_qrot(q, v), t)) for v in mesh.v], [tuple(_qrot(q, n)) for n in mesh.n])


_PLACE_NODE = re.compile(r"(?!.*_fx$)(?:.*(slot|pillow).*|route_.*|.*_grip|.*target_surface|.*seatgrab_surface)")
_BED_SLOT = re.compile(r"slot_(?:bedsingle_)?(\d+)")


def object_places(nodes, use=""):
    """(Studio 1.05, C) The places on a piece Sims use, read from its scene graph (object_nodes), in the piece's own
    space: {"points": {node: [x, y, z, turn]}} for its slots, routes, grips and surfaces; and for a bed, "lie": where
    a Sim lies, one per side it can get in from. The game plays a bed's lying loops at "slot_N" (or
    "slot_bedsingle_N") with the Sim keeping the heading of the route spot it got in from ("route_N_e" turned +90°,
    its head at the pillow end), and on the west side ("_w") the clip is mirrored (research R4: the getin clip's
    0.92 m is the gap from route to slot; the mirror is inferred from the pillows). Each "lie" entry: {"slot", "at":
    [x, y, z, the route's turn], "route", "from": the route spot [x, y, z, turn], "side": "e" or "w", "mirror"}.
    Only the slots at the pillow end lie (a double bed's slot_2 and slot_3, at the foot, are where Sims sit up)."""
    pts = {}
    for n, v in nodes.items():
        if v["shape"] or not _PLACE_NODE.fullmatch(n):
            continue
        pts[n] = [round(v["at"][0], 4), round(v["at"][1], 4), round(v["at"][2], 4), round(node_yaw(v["turn"]), 4)]
    out = {"points": dict(sorted(pts.items()))} if pts else {}
    if use != "bed":
        return out
    slots = {n: p for n, p in pts.items() if _BED_SLOT.fullmatch(n)}
    if not slots:
        return out
    pillows = [p for n, p in pts.items() if "pillow" in n]
    head_y = min(p[1] for p in pillows) if pillows else min(p[1] for p in slots.values())
    near = min(abs(p[1] - head_y) for p in slots.values())
    lie = []
    for n, p in sorted(slots.items(), key=lambda kv: int(_BED_SLOT.fullmatch(kv[0]).group(1))):
        if abs(p[1] - head_y) > near + 0.3:
            continue   # (the foot end)
        num = _BED_SLOT.fullmatch(n).group(1)
        stem = "route_bedsingle_%s_" % num if "bedsingle" in n else "route_%s_" % num
        for side in ("e", "w"):
            r = pts.get(stem + side)
            if r:
                lie.append({"slot": n, "at": [p[0], p[1], p[2], r[3]], "route": stem + side, "from": r, "side": side,
                            "mirror": side == "w"})
    if lie:
        out["lie"] = lie
    return out


# The game's furniture in the photo studio (7.77): key, label, the piece's name in the game's files (its shapes are
# "<name>_..._shpe"), and what Sims can do with it (OBJECT_POSES). One of each kind, picked from the base game.
OBJECTS = [("sofa", "Sofa", "sofaclub", "sit"), ("loveseat", "Loveseat", "loveseatclub", "sit"),
           ("armchair", "Armchair", "chairlivingclub", "sit"), ("diningchair", "Dining chair", "chairdiningclub", "dine"),
           ("diningtable", "Dining table", "tablediningclub", ""), ("coffeetable", "Coffee table", "tablecoffeeclub1x1", ""),
           ("doublebed", "Double bed", "beddoublecountry", "bed"), ("singlebed", "Single bed", "bedsinglecheap", "bed"),
           ("plant", "Potted plant", "plantficus", ""), ("lamp", "Floor lamp", "lightingfloorclublamptorch", ""),
           ("bookcase", "Bookcase", "bookcasecolonial", ""), ("fireplace", "Fireplace", "fireplacemantlecolonial", ""),
           ("stereo", "Stereo", "stereomoderate", ""), ("rug", "Rug", "rugclassic", ""),
           ("crib", "Crib", "cribcheap", "crib"),   # (Studio 1.04, part D: a baby lies in it, Studio's crib uses)
           ("hottub", "Hot tub", "hottubraisedvalue", "tub")]   # (Studio 1.05: "tub", four corner seats)
OBJECT_KEYS = [k for k, *_ in OBJECTS]
# Body poses on furniture (a Sim's place is then one of the piece's slots): key, label, what it's for, the game's
# animation (the pose is its first moment). Sitting on a living-room seat or a dining chair, lying in bed. Each age
# its own clip, teens and elders then the adults' (Studio 1.04, part D: a child had the adults' sit shrunk to their
# size, the hips 13 cm below where the child's own c-idle clip seats them, inside the chair).
OBJECT_POSES = [("o-sit", "Sitting", "sit", ["{a}-idle-outdoor-chairliving-deepbreath"]),
                ("o-dine", "Sitting at the table", "dine", ["{a}-idle-outdoor-chairdining-deepbreath"]),
                ("o-sleepback", "Asleep on their back", "bed", ["{a}2o-bed-sleep-back-loop"]),
                ("o-relax", "Relaxing in bed", "bed", ["{a}2o-bed-relax-loop-breathe", "a2o-bed-relax-loop-breathe"])]
# (Studio 1.06) the game has no relaxing-in-bed clip for children or toddlers; they keep the adults' at their size, as
# 7.83 offered it, so nothing offered is lost
OBJECT_POSE_KEYS = [k for k, *_ in OBJECT_POSES]
_HALF_TURN = (0.0, 0.0, 1.0, 0.0)   # half a turn about the vertical


def faced_forward(sk, anim, tick):
    """(Studio 1.04, part D) anim, or, if it faces the Sim backwards, its pose at tick turned half round about the
    vertical through the root. The game takes a clip's root heading as the Sim's own facing (as walking moves the Sim)
    and seats a Sim along the chair's slot whatever the clip keys there: the children's chair idles
    (c-idle-outdoor-chairdining/chairliving-*, c2o-chairdining-sitfwd-breathe-45) key a half turn on root_rot, where
    the adults' and the child's own putting a plate down (c2o-chairdining-putplate) key none, and the getting-out
    clips key 0 to 180 degrees. Drawn as keyed, a child sat facing away from the table. Only the pose at tick is kept
    (still keys): the root, and the foot and free hand targets, which are in the Sim's own space, turned with it."""
    if not all(n in sk for n in ("root_trans", "root_rot")):
        return anim
    W = {}
    pose_skeleton(sk, anim, tick, world_out=W)
    rest = _skeleton_world(sk, {n: (b["q"], b["t"]) for n, b in sk.items()})
    h = _qrot(W["root_rot"][0], _qrot(_qconj(rest["root_rot"][0]), (0.0, 1.0, 0.0)))   # (where the Sim's front is now)
    if not h[1] < -abs(h[0]):   # (turned less than three eighths of a turn: as keyed)
        return anim
    kinds = {}
    for s in "lr":
        for t in ((anim.get("chains") or {}).get(s + "_hand") or {}).get("targets", []):
            ch = t.get("channel") or _crc_lookup(t.get("channel_h"))
            if ch:
                kinds.setdefault(ch, t.get("type"))

    def keyed(name):
        ch = anim["bones"].get(name, {})
        q, t = (sk[name]["q"], list(sk[name]["t"])) if name in sk else ((0.0, 0.0, 0.0, 1.0), [0.0, 0.0, 0.0])
        if "rot" in ch:
            q = _euler_q(*(_key_at(k, tick) for k in ch["rot"]))
            if name in sk and sk[name].get("orient"):
                q = _qmul(sk[name]["orient"], q)
        if "pos" in ch:
            t = [_key_at(k, tick) for k in ch["pos"]]
        return q, t

    def still(v):
        return [[(0.0, float(x))] for x in v]

    def rot_keys(name, q):
        o = sk.get(name, {}).get("orient") if name in sk else None
        return still(_q_euler(_qmul(_qconj(o), q) if o else q))
    q, t = keyed("root_trans")
    rx, ry = t[0], t[1]
    bones = dict(anim["bones"])
    bones["root_trans"] = dict(anim["bones"].get("root_trans", {}), pos=still(t), rot=rot_keys("root_trans", _qmul(_HALF_TURN, q)))
    for name in anim["bones"]:
        if name.endswith("rot") and _IK_CONTROLS.match(name):
            continue   # (1.05 review: a target's turn node is local to the target, which is turned already: turning it
            # again left both hands half round in the children's chair idles)
        if not (re.search(r"_(ikctr|ikpole)$", name) or (_IK_CONTROLS.match(name) and kinds.get(name, 0) == 0)):
            continue   # (a hand target on a bone holds an offset from it: turned with it)
        q, t = keyed(name)
        bones[name] = dict(anim["bones"][name], pos=still([2 * rx - t[0], 2 * ry - t[1], t[2]]), rot=rot_keys(name, _qmul(_HALF_TURN, q)))
    return dict(anim, bones=bones)


def mesh_json(V, uv, tris, normals=None):
    big = len(V) > 65535   # big custom content meshes: 32-bit indices (the page draws them with them)
    out = {"pos": _b64("f", [c for p in V for c in p]), "uv": _b64("f", [c for p in uv for c in p]),
           "tri": _b64("I" if big else "H", [i for t in tris for i in t]), "n": len(V)}
    if big:
        out["tri32"] = True
    if normals and len(normals) == len(V):
        out["nor"] = _b64("f", [c for p in normals for c in p])
    return out


# -- the game's light rigs (Res/Sims3D/LightRigs.package and Res/Lights): the lights its 3D portraits are lit by
T_DIR_LIGHT = 0xC9C81BA3
_SG_BETWEEN = ("cRenderableNode", "cBoundedNode", "cTransformNode", "cSGResource")


def _sg_str(d, o):
    """A scene-graph string: a 7-bit length, then the bytes. (text, offset after it)."""
    n = s = 0
    while True:
        b = d[o]
        o += 1
        n |= (b & 0x7F) << s
        s += 7
        if not b & 0x80:
            break
    return d[o:o + n].decode("latin1"), o + n


def _sg_hdr(d, o):
    """A block's class header: (class name, type id, version, offset after it)."""
    name, o = _sg_str(d, o)
    tid, ver = struct.unpack_from("<II", d, o)
    return name, tid, ver, o + 8


def _sg_find(d, tid, o):
    """Where the next block of this type starts at or after o: its class name (length first, starting with c)
    followed by its type id. -1 if there's none."""
    key = struct.pack("<I", tid)
    h = d.find(key, o)
    while h >= 0:
        for n in range(4, 64):
            s = h - n - 1
            if s >= o and d[s] == n and re.fullmatch(rb"c[A-Za-z]+", d[s + 1:h]):
                return s
        h = d.find(key, h + 1)
    return -1


def scene_graph(d):
    """A CRES scene graph's links (the resources it uses, as (type, group, instance, instance 2)) and its
    nodes, in block order: {"cls", "name", "kids" (block numbers), "t" (translation), "q" (rotation x, y, z, w),
    "tail" (offset after the transform)}, or None for a block that isn't a node (an extension). The parent's
    transform applies to its children's. Raises ValueError if the resource can't be read."""
    try:
        ver, nl = struct.unpack_from("<II", d, 0)
        o, links = 8, []
        for _ in range(nl):
            if ver == 0xFFFF0001:
                g, i, i2, t = struct.unpack_from("<4I", d, o)
                o += 16
            else:
                (g, i, t), i2 = struct.unpack_from("<3I", d, o), 0
                o += 12
            links.append((t, g, i, i2))
        nb, = struct.unpack_from("<I", d, o)
        types = struct.unpack_from("<%dI" % nb, d, o + 4)
        o += 4 + 4 * nb
        nodes = []
        for tid in types:
            s = _sg_find(d, tid, o)
            if s < 0:
                raise ValueError("block %08x not found" % tid)
            cls, _, _, p = _sg_hdr(d, s)
            node, o = None, s + 1
            if cls == "cResourceNode":
                p = d.find(b"\x0bcSGResource", p, p + 8)
            seen = []
            while 0 <= p < len(d) - 8 and d[p] < 64 and d[p + 1:p + 2] == b"c":
                name, _, gver, p = _sg_hdr(d, p)
                if name == "cSGResource":
                    _, p = _sg_str(d, p)
                elif name == "cCompositionTreeNode":
                    name, _, gver, p = _sg_hdr(d, p)
                    if name != "cObjectGraphNode":
                        break
                    ne, = struct.unpack_from("<I", d, p)
                    p += 4 + 6 * ne
                    label = ""
                    if gver >= 4:
                        label, p = _sg_str(d, p)
                    nc, = struct.unpack_from("<I", d, p)
                    kids = [struct.unpack_from("<BBI", d, p + 4 + 6 * k)[2] for k in range(nc)]
                    p += 4 + 6 * nc
                    node = {"cls": cls, "name": label, "kids": kids, "t": None, "q": None, "tail": p}
                    if "cTransformNode" in seen or cls == "cTransformNode":
                        node["t"] = struct.unpack_from("<3f", d, p)
                        node["q"] = struct.unpack_from("<4f", d, p + 12)
                        node["tail"] = p + 28
                    o = node["tail"]
                    break
                elif name not in _SG_BETWEEN:
                    break
                seen.append(name)
            nodes.append(node)
        return links, nodes
    except (struct.error, IndexError) as e:
        raise ValueError("unreadable scene graph: %s" % e)


def _qmul(a, b):
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    return (aw * bx + ax * bw + ay * bz - az * by, aw * by - ax * bz + ay * bw + az * bx,
            aw * bz + ax * by - ay * bx + az * bw, aw * bw - ax * bx - ay * by - az * bz)


def scene_world(nodes):
    """Each node's place in the scene: {block number: (rotation, position)}, its parents' transforms applied."""
    parent = {c: k for k, n in enumerate(nodes) if n for c in n["kids"]}
    out = {}
    for k, n in enumerate(nodes):
        if not n:
            continue
        chain, j = [], k
        while j is not None and j < len(nodes) and nodes[j] and j not in chain:
            chain.append(j)
            j = parent.get(j)
        Q, T = (0.0, 0.0, 0.0, 1.0), (0.0, 0.0, 0.0)
        for j in reversed(chain):
            if nodes[j]["q"]:
                T = tuple(a + b for a, b in zip(T, _qrot(Q, nodes[j]["t"])))
                Q = _qmul(Q, nodes[j]["q"])
        out[k] = (Q, T)
    return out


def light_overrides(text):
    """A Res/Lights/LightRigs/<rig>.txt tuning file: {light name in lower case: {"intensity": v, "color": (r, g, b)}}.
    Comment lines (#) and anything not understood are skipped."""
    out = {}
    for line in text.replace("\r\n", "\n").split("\n"):
        line = line.split("#", 1)[0].strip()
        m = re.match(r"lightAttribOverride\s+(\S+)\s+(intensity|color)\s+(.+)$", line, re.I)
        if not m:
            continue
        nums = re.findall(r"-?\d+(?:\.\d*)?(?:[eE]-?\d+)?|-?\.\d+", m.group(3))
        try:
            vals = [float(x) for x in nums]
        except ValueError:
            continue
        what = m.group(2).lower()
        if what == "intensity" and len(vals) == 1:
            out.setdefault(m.group(1).lower(), {})["intensity"] = vals[0]
        elif what == "color" and len(vals) == 3:
            out.setdefault(m.group(1).lower(), {})["color"] = tuple(vals)
    return out


# The game's saved portraits (checked 2026-12-02 against 74 Sims' portraits, toddler to elder, both games):
# - lit by the UIPieMenu rig with its tuning file (Res/Lights/LightRigs/PieMenu.txt), the rig LightRig.txt gives
#   Create-a-Sim, the family view and the Sim's head in the control panel; through the fixed-function rule
#   (colour = min(2 x texture x min(0.4 x lights, 1), 1)) it matches their colours with no cast left (median
#   difference 18.7 of 255, against 26.7 for UIPersonHead and 32.3 for SimThumbnails, the Make-a-Baby rig);
#   no light of its own beyond those (no ambient);
# - seen by the rig's camera, 3.387 m in front of the Sim, with an 8.5-degree view (top to bottom), looking level
#   at the middle of the face (5 mm above it) at every age: a toddler's head shows smaller than an adult's.
PORTRAIT_RIG, PORTRAIT_FOV, PORTRAIT_LIFT = "UIPieMenu", 8.5, 0.005
# UIPieMenu as read from the game, for when the game's files can't be read: [L, colour x strength], L pointing from
# the head towards the light; x to the Sim's right (the viewer's left), y towards the camera, z up.
DEFAULT_LIGHTS = [[(0.4349, 0.7945, 0.4237), (1.6452, 1.6452, 1.4076)], [(0.0, 0.0, -1.0), (0.864, 0.864, 0.96)],
                  [(-0.9816, 0.0, 0.1908), (0.84, 0.798, 0.714)], [(-0.3803, -0.9168, -0.1222), (0.2976, 0.3963, 0.6)],
                  [(0.2934, -0.829, 0.4761), (0.6912, 0.6668, 0.5633)]]
DEFAULT_CAMERA = 3.3868


def light_rig(res, name):
    """A light rig from an install's base Res folder (LightRigs.package scene graph, its light records, and the
    tuning files Res/Lights/LightRigs/*.txt that change them): {"name", "lights": [{"node", "L", "colour"}] (colour
    x strength, lights switched off left out), "camera": {"pos", "look", "centre"} or None}, L pointing from the head
    towards the light (each light shines along its node's -z). The tuning files name lights as the scene does
    (key_SimThumbnails), in any case. Raises ValueError if the rig isn't there or can't be read."""
    pkg = os.path.join(res, "Sims3D", "LightRigs.package")
    idx = _package_index(pkg)
    want = (name.lower() + "_cres").encode()
    for t, g, i, i2, off, size, comp in idx:
        if t != T_CRES:
            continue
        d = read_res(pkg, off, size, comp)
        if want not in d[:300].lower():
            continue
        links, nodes = scene_graph(d)
        world = scene_world(nodes)
        recs = {(t2, g2, i3, j2): (off2, size2, c2) for t2, g2, i3, j2, off2, size2, c2 in idx if t2 == T_DIR_LIGHT}
        tune = {}   # every tuning file: they're named after their lights' suffix (PieMenu.txt tunes UIPieMenu)
        for tf in sorted(glob.glob(os.path.join(glob.escape(res), "Lights", "LightRigs", "*.txt"))):
            try:
                with open(tf, encoding="latin1") as f:
                    tune.update(light_overrides(f.read()))
            except OSError:
                pass
        lights, cam = [], {}
        for k, n in enumerate(nodes):
            if not n:
                continue
            Q, T = world[k]
            if n["cls"] == "cLightRefNode":
                # after the transform: its joint id (u32); the renderable part (u16, a count of render group
                # names, the names, u32, u8); then the light reference (u16, the light's link number u32)
                p = n["tail"] + 6
                ng, = struct.unpack_from("<I", d, p)
                p += 4
                for _ in range(ng):
                    _, p = _sg_str(d, p)
                li, = struct.unpack_from("<I", d, p + 7)
                if li >= len(links) or links[li] not in recs:
                    raise ValueError("light %s has no record" % n["name"])
                rec = read_res(pkg, *recs[links[li]])
                strength, _, r, gr, b = struct.unpack_from("<5f", rec, len(rec) - 20)
                colour = (r, gr, b)
                o = tune.get(n["name"].lower(), {})
                strength, colour = o.get("intensity", strength), o.get("color", colour)
                if strength <= 0 or not any(colour):
                    continue    # switched off (UIPersonHead's red, green and blue helpers; eye fill in SimThumbnails)
                L = tuple(-c for c in _qrot(Q, (0.0, 0.0, -1.0)))
                lights.append({"node": n["name"], "L": tuple(round(c, 4) for c in L),
                               "colour": tuple(round(c * strength, 4) for c in colour)})
            elif n["name"].lower().startswith("coi_trans"):
                cam["centre"] = tuple(round(c, 4) for c in T)    # what the camera turns about
            elif n["name"].lower().startswith("cam") and not n["kids"]:
                cam["pos"] = tuple(round(c, 4) for c in T)       # the camera, looking along its -z
                cam["look"] = tuple(round(c, 4) for c in _qrot(Q, (0.0, 0.0, -1.0)))
        return {"name": name, "lights": lights, "camera": cam or None}
    raise ValueError("no light rig called %s" % name)


class Planner:
    """The Baby Planner's 3D faces: everything above, with caches, for the server."""

    def __init__(self, data_dir, game_running=None):
        self.install = Install(data_dir, game_running)
        self.model = FaceModel(self.install, os.path.join(data_dir, "face3d_bases.bin"))
        self.tex = Textures(self.install)
        self.parents = {}
        self.pngs = {}
        self._hair_names = None
        self.job = None           # {"pct": 0-100, "text": ...} while a child is being made
        self._lookalikes = None
        self._lookalikes_dir = data_dir
        self.rig_file = os.path.join(data_dir, "face_rig.json")   # the game's face rig, read once (see rig)
        self.objects_file = os.path.join(data_dir, "face3d_objects.json")   # (7.80) the furniture index (see _objects)
        self.lists_file = os.path.join(data_dir, "face3d_lists.json")   # (8.38) what each age can do with others and furniture (see _sim_lists)
        self._made_from = None
        self.install.on_new_index.append(self._index_changed)

    def _index_changed(self, idx):
        """(phase 5.4) The lists made from the index's hair and textures are made again from a new index (new or
        changed custom content, a made recolour): before, they lasted until the 3D faces were let go. The same index
        keeps them, so the children the Baby planner draws only change when the custom content does."""
        if self._made_from is not None and self._made_from is not idx:
            self._hair_names = None
            for name in ("_hair_tex", "_hdb", "_photo_hdb", "_outfit_choices", "_swatches", "_bottoms", "_makers", "_skin_bodies", "_bodies"):
                # (audit 20 Dec: the bottoms and bodies too: a bottom set aside since was still picked, and given to a saved Sim)
                self.__dict__.pop(name, None)
            cache = getattr(getattr(self, "tex", None), "cache", None)
            if hasattr(cache, "clear"):
                cache.clear()   # (a custom texture changed under the same name)
            # (audit of 8.47, item 26) nor the pictures made ready for the page. One whose file has changed under the same
            # name gets a new id (_tid), or the page would go on showing the copy it holds
            stamps = [{x[0]: tuple(x[1:]) for x in i.get("sig") or [] if len(x) == 3} for i in (self._made_from, idx)]

            def where(i, loc, stamp):
                """Where a custom part is, and its file's size and time (None for the game's own)."""
                if not loc or loc[0] < i.get("cc_from", 0):
                    return None
                path = i["pkgs"][loc[0]]
                return (path, *loc[1:], *stamp.get(path, ()))
            was, now = self._made_from.get("tex") or {}, idx.get("tex") or {}
            again = dict(self.__dict__.get("_tex_again") or {})
            for key, loc in was.items():
                a, b = where(self._made_from, loc, stamps[0]), where(idx, now.get(key), stamps[1])
                if a != b and (a or b):
                    again[key] = zlib.crc32(repr(b).encode("utf-8", "replace"))
            if again:
                self._tex_again = again
                self._tid = self._tid_again
            self.pngs, self._png_bytes = {}, 0
            # (17 Dec 2026) the head models' meshes: one looked for and not found (a custom mesh added since), or found
            # somewhere else now (changed or moved under the same name), is read again when next asked for; the rest
            # are kept, so the game's own heads aren't read again for every new download
            old, new = self._made_from.get("gmdc") or {}, idx.get("gmdc") or {}
            for model in (self.__dict__.get("model"), self.__dict__.get("_unfilled_model")):
                meshes = getattr(model, "meshes", None)
                if isinstance(meshes, dict):
                    for name, m in list(meshes.items()):
                        key = name.lower() + "_tslocator_gmdc"
                        if m is None or old.get(key) != new.get(key):
                            meshes.pop(name, None)
        self._made_from = idx

    def lookalikes(self):
        if self._lookalikes is None:
            self._lookalikes = Lookalikes(self.model, self._lookalikes_dir, self.install.game_running)
        return self._lookalikes

    def status(self):
        if self.install.idx is not None:
            return "ready"
        return "building" if self.install.building else "cold"

    def progress(self):
        """How far the current work has got, for the page's progress bar."""
        if self.install.building:
            return {"pct": round(5 + 85 * self.install.progress), "text": "Reading the game's 3D files (only the first time)"}
        return self.job

    # -- hair
    def hair_names(self):
        if self._hair_names is None:
            self._hair_names = {}
            for k, v in self.install.idx["gzps"].items():
                self._hair_names.setdefault(v[0], k)
        return self._hair_names

    def _hair_materials(self, key):
        """(mesh name, texture name, {mesh group: (texture name, blended, alpha test 0-255 or 0, False, kind)})
        for a catalog hair part (kind: how the game draws the material, see _txmt_kind). The groups'
        materials are the game's own: the part's "override<N>subset" properties name each mesh group's material
        (a hat on hair has its own texture; strand layers blend, the base doesn't: stdMatAlphaBlendMode). The
        texture name is the hair's own (its "hair" group's), used for any group without a material."""
        mesh, tex = self._hair_parts_by_name(key)
        entry = self.install.idx["gzps"][key]
        ovr = entry[4] if len(entry) > 4 else []
        name, pi = entry[:2]
        g, i = key.split(":")
        d = self.install.get("idr", "%d:%s:%s" % (pi, g, i))
        refs = []
        if d and len(d) >= 12:
            refs = _idr_refs(d)

        def material(r):
            t = _txmt_texture(r) if r else None
            return (self._texname(t), _txmt_blended(r), _txmt_alpha_test(r), False, _txmt_kind(r)) if t else None
        mats = {}
        # each group's material as the mesh's shape names it, used where the part doesn't override it (custom
        # hair often has no overrides at all, and then the shape alone says which texture each group has)
        shape = next((self.install.ref(*r[:3]) for r in refs if r[0] == T_SHPE), None)
        for sub, r in self._shape_materials(shape, refs).items():
            m = material(r)
            if m:
                mats[sub] = m
        for sub, k in ovr:
            if not sub or not isinstance(k, int) or not 0 <= k < len(refs) or refs[k][0] != T_TXMT:
                continue
            m = material(self.install.ref(*refs[k][:3]))
            if m:
                mats[sub] = m
        # the hair's own texture: its "hair" group's, else a solid group's ("Base_Mesh"), else any group's
        own = mats.get("hair") or next((v for s, v in mats.items() if not v[1] and "hair" in s), None)
        if own:
            tex = own[0]
        elif not tex and mats:
            tex = next((v for v in mats.values() if not v[1]), next(iter(mats.values())))[0]
        return mesh, tex, mats

    def _shape_materials(self, shape, refs):
        """{mesh group: material (TXMT bytes)} as a shape names them (_shape_parts). A material the part's own
        reference list holds comes first: a mesh's recolours often all call their materials the same and differ
        only by which one their part lists. Else the material of that name in the game or Downloads."""
        own = {}
        for t, g, i, _ in refs:
            r = self.install.ref(t, g, i) if t == T_TXMT else None
            if r and _sgname(r):
                own.setdefault(_sgname(r), r)
        out = {}
        for sub, mname in _shape_parts(shape) if shape else ():
            r = own.get(mname + "_txmt") or self.install.get("txmt", mname + "_txmt")
            if r and sub not in out:
                out[sub] = r
        return out

    def _hair_entry(self, key, style, scalp=None, reshape=None, **extra):
        """A catalog hair part ready for the page ({"mesh", "tex", "style", ...}, the mesh's "more" pieces with their
        texture ids), or None if it can't be drawn. A piece whose own texture can't be had is left out.
        scalp (a texture name, see scalp_texture): the Sim's bare scalp, painted under the hair's base as the game
        does (its "SimSkin" pieces: ["scalp id", "hair id"], layered by the page); without one, or if the install
        hasn't got it, the base shows the hair's texture alone. reshape: as hair_json's."""
        mname, tname, mats = self._hair_materials(key)
        hm = self._mesh(mname[:-len("_tslocator_gmdc")]) if mname else None
        if not (hm and hm.v and hm.uv and tname):
            if extra.get("own"):   # (the log says why a Sim's own hair, often custom content, isn't drawn)
                log.info("3D faces: %s isn't drawn: %s", style, "no texture named" if hm and hm.v and hm.uv else
                         "its mesh %s isn't in the game or its Downloads folder" % (mname or "(none named)"))
            return None
        htid = self._tid("h", tname)
        if not self._png(htid, lambda: self.tex.raw(tname, TEXTURE_SIZE)):
            if extra.get("own"):
                log.info("3D faces: %s isn't drawn: its texture %s can't be read", style, tname)
            return None
        mesh = hair_json(hm, self.__dict__.get("_turns"), mats, tname, reshape=reshape)
        stid = self._tid("h", scalp) if scalp else None
        if stid and not self._png(stid, lambda: self.tex.raw(scalp, TEXTURE_SIZE)):
            stid = None
        more = []
        for t, piece in mesh.pop("more", []):
            tid = self._tid("h", t)
            late = {"after": 1} if piece.pop("after", 0) else {}
            if self._png(tid, lambda t=t: self.tex.raw(t, TEXTURE_SIZE)):
                more.append({"mesh": piece, "tex": [stid, tid] if piece.pop("skin", False) and stid else tid, **late})
            else:
                log.info("3D faces: %s: no texture %s for one of its parts", style, t)
        return dict({"mesh": mesh, "tex": htid, "style": style, "more": more}, **extra)

    def _hair_parts_by_name(self, key):
        name, pi = self.install.idx["gzps"][key][:2]
        g, i = key.split(":")
        refs = []
        d = self.install.get("idr", "%d:%s:%s" % (pi, g, i))
        if d and len(d) >= 12:
            refs = _idr_refs(d)
        gm, tx = [], []
        for t, gg, ii, _ in refs:
            if t not in (T_SHPE, T_TXMT):
                continue
            r = self.install.ref(t, gg, ii)
            if not r:
                continue
            if t == T_SHPE:
                gm += [n + "_tslocator_gmdc" for n in _gmnd_names(r)]
            elif _txmt_texture(r):
                tx.append(self._texname(_txmt_texture(r)))
        m = re.match(r"^(?:casie_)?([a-z]{2}hair[a-z]+?)(?:_ep\d+)?_([a-z]+)", name)
        colour = m.group(2) if m else ""
        spell = {"grey": ("grey", "gray"), "blond": ("blond", "blonde")}.get(colour, (colour,))
        if tx and colour and not any(c in tx[0] for c in spell):
            tx = []    # material points at another colour: use the naming convention
        if m and not gm:
            gm = [m.group(1) + "_tslocator_gmdc"]
        for c in (spell if m and not tx else ()):
            suffix = m.group(1)[2:] + "-" + c
            tx = sorted(self._hair_textures().get(suffix, []), key=lambda k: (k[:2] != m.group(1)[:2], k))[:1]
            if tx:
                break
        for c in (spell if m and not tx else ()):   # looser: any texture of this style in this colour ("uuhairdreadsband-gray")
            stem = re.sub(r"(dark|light|long|short)$", "", m.group(1)[2:])
            tx = sorted(k for k in self._hair_textures().get("-" + c, []) if k[2:].startswith(stem))[:1]
            if tx:
                break
        gm.sort(key=lambda n: "lod" in n)   # the most detailed mesh, not a far-away one ("...lod15...")
        return (gm[0] if gm else None), (tx[0] if tx else None)

    def _texname(self, raw):
        """The index name of a texture a material names: by its group first where the name gives one
        ("##0x5fec75bf!top~stdmatbasetexturename" -> "5fec75bf:top~stdmatbasetexturename"), else by name."""
        if not raw:
            return None
        m = re.match(r"##0x([0-9a-f]{1,8})!(.*)", raw.lower())
        name = bare(raw)
        if m and "%08x:%s_txtr" % (int(m.group(1), 16), name) in self.install.idx["tex"]:
            return "%08x:%s" % (int(m.group(1), 16), name)
        return name

    def _mesh(self, name):
        """A mesh by the name a shape gives (without "_tslocator_gmdc"): by that name, else (custom content)
        through the geometry node of that name, which points at the mesh by group and instance."""
        m = self.model.mesh(name)
        if m:
            return m
        link = self.install.idx.get("gmnd", {}).get(name + "_tslocator_gmnd")
        loc = self.install.idx.get("gmdc_gi", {}).get(link[1]) if link else None
        if not loc:
            return None
        key = "gi:" + link[1]
        if key not in self.model.meshes:
            pi, off, size, comp = loc
            self.model.meshes[key] = Mesh(read_res(self.install.idx["pkgs"][pi], off, size, comp))
        return self.model.meshes[key]

    def expressions(self):
        """{name: {blend shape: weight}} for the game's facial expressions (see EXPRESSIONS), read once."""
        if self.__dict__.get("_expressions") is None:
            out, want = {}, {"a-facepose-%s-loop_anim" % e: e for e in EXPRESSIONS}
            want.update({"a-face-thumbnail-%s_anim" % p: "pose:" + p for p in HEAD_POSES + ["default"]})
            for p in self.install.idx["pkgs"]:
                if not os.path.basename(p).lower().startswith("sims0"):
                    continue
                try:
                    entries = _package_index(p)
                    with open(p, "rb", buffering=0) as fh:
                        total = os.fstat(fh.fileno()).st_size
                        for t, g, i, i2, off, size, comp in entries:
                            if t != T_ANIM or size > 65536:
                                continue
                            name = _sgname(_read_from(fh, off, size, comp, limit=200, total=total))   # the name first
                            if name in want and want[name] not in out:
                                d = _read_from(fh, off, size, comp, total=total)
                                pose = headpose(d) if want[name].startswith("pose:") else facepose(d)
                                if pose:
                                    out[want[name]] = pose
                except (OSError, ValueError, struct.error):
                    continue
            self._expressions = {e: out[e] for e in EXPRESSIONS if e in out}
            # head poses: each bone's turn from the default portrait pose
            base = out.get("pose:default") or {}
            self._head_poses = {}
            for p in HEAD_POSES:
                pose = out.get("pose:" + p)
                if pose and base:
                    self._head_poses[p] = {POSE_BONES[b]: tuple(a - c for a, c in zip(pose[b], base[b]))
                                           for b in POSE_BONES if b in pose and b in base}
        return self._expressions

    def head_poses(self):
        """{pose name: {bone: (x, y, z) degrees}} for the game's portrait head poses (see HEAD_POSES)."""
        self.expressions()
        return self.__dict__.get("_head_poses") or {}

    def _hair_textures(self):
        """The game's hair textures by the ends of their names ("...hairlong-black" under "hairlong-black" and
        "-black"), made once: looking one up doesn't go through every texture, however much custom content."""
        if self.__dict__.get("_hair_tex") is None:
            out = {}
            for k in self.install.idx["tex"]:
                if k.endswith("_txtr") and "hair" in k and "-" in k:
                    name = k[:-5]
                    out.setdefault(name[2:], []).append(name)
                    out.setdefault(name[name.rindex("-"):], []).append(name)
            self._hair_tex = out
        return self._hair_tex

    def _hair_db(self):
        """Hair parts grouped into styles. The game links one style across ages with a shared
        "family" ID (a Sim keeps the family when they grow up, if it has a part for the new age; the
        parts can have different names, e.g. a toddler's "simple" becomes a child's "meg"). Some
        Maxis styles use a new family per age but keep the name ("...hairbraidsup"): families that
        hold only that one name are joined up by it."""
        if getattr(self, "_hdb", None):
            return self._hdb
        parts, parent = [], {}

        def find(x):
            while parent.setdefault(x, x) != x:
                parent[x] = parent[parent[x]]; x = parent[x]
            return x

        def union(a, b):
            parent[find(a)] = find(b)
        letters = {"p": 1, "c": 2, "t": 4, "y": 64, "a": 8 | 64, "e": 16, "u": 1 | 2 | 4 | 8 | 16 | 64}
        for key, v in self.install.idx["gzps"].items():
            name, fam, ages = v[0], (v[2] if len(v) > 2 else ""), (v[3] if len(v) > 3 else 0)
            m = re.match(r"^(?:casie_)?([a-z])([mfu])hair([a-z]+?)(?:_ep\d+)?_(black|brown|blond|red|grey)(_clone)?$", name)
            if not m or any(w in m.group(3) for w in HAIR_BAD):
                continue
            if len(name) >= 32 and m.group(5) and v[1] < self.install.idx.get("cc_from", 1 << 30):
                # the game's copies ("..._clone") with names of 32 letters or more: only found since 7.65 (see
                # _scan_packages), and left out here so the hairstyles picked for children stay as they were
                continue
            p = {"key": key, "name": name, "sex": m.group(2), "stem": m.group(3), "colour": m.group(4),
                 "clone": bool(m.group(5)), "ages": ages or letters.get(m.group(1), 0)}
            p["fam"] = fam if fam and fam.strip("0-") else "n:" + name   # no family: a style of its own
            parts.append(p)
        stems = {}
        for p in parts:
            stems.setdefault(p["fam"], set()).add(p["stem"])
        for p in parts:
            find("f:" + p["fam"])
            if stems[p["fam"]] == {p["stem"]}:      # a single-name family: join others of that name
                union("f:" + p["fam"], "s:" + p["stem"])
        for p in parts:
            p["group"] = find("f:" + p["fam"])
        label = {}
        for p in parts:
            label.setdefault(p["group"], {}).setdefault(p["stem"], 0)
            label[p["group"]][p["stem"]] += 1
        # a style is named after its child version where it has one (what the picker lists)
        kid = {}
        for p in parts:
            if p["ages"] & AGE_BITS[1]:
                kid.setdefault(p["group"], p["stem"])
        label = {g: kid.get(g) or max(c.items(), key=lambda kv: (kv[1], -len(kv[0])))[0] for g, c in label.items()}
        by_label = {}
        for g, lab in sorted(label.items()):
            by_label.setdefault(lab, g)
        self._hdb = {"parts": parts, "label": label, "by_key": {p["key"]: p for p in parts}, "by_stem": by_label}
        return self._hdb

    def hair_plan(self, sex, colour, prefer, rnd):
        """{age: hair part name} for one child's whole life, the game's way: one style kept across
        ages wherever it has a part for that age; where it has none, one other style that covers as
        many of the missing ages as possible (so the hair doesn't jump around from age to age)."""
        db = self._hair_db()
        cand = {}
        for age, _ in HAIR_STAGES:
            want = "grey" if age == 4 else colour
            c = {}
            for p in db["parts"]:
                if p["ages"] & AGE_BITS[age] and p["sex"] in (sex, "u") and p["colour"] == want:
                    c.setdefault(p["group"], []).append(p)
            cand[age] = c
        plan, missing = {}, [a for a, _ in HAIR_STAGES]
        if prefer:
            for a in list(missing):
                if prefer in cand[a]:
                    plan[a] = prefer; missing.remove(a)
        while missing:
            cover = {}
            for a in missing:
                for g in cand[a]:
                    cover[g] = cover.get(g, 0) + 1
            if not cover:
                break
            best = max(cover.values())
            options = sorted(g for g, n in cover.items() if n == best)
            g = options[rnd.randrange(len(options))]
            for a in list(missing):
                if g in cand[a]:
                    plan[a] = g; missing.remove(a)
        out = {}
        order = lambda ps: [p["name"] for p in sorted(ps, key=lambda p: (p["clone"], p["sex"] == "u", len(p["name"])))]
        for a, _ in HAIR_STAGES:
            first = order(cand[a][plan[a]]) if a in plan else []
            others = sorted(g for g in cand[a] if g != plan.get(a))
            rnd2 = random.Random(rnd.random())
            rnd2.shuffle(others)
            out[a] = first + [n for g in others for n in order(cand[a][g])[:1]]   # fallbacks if a part can't be drawn
        return out

    def styles(self, sex):
        """Hairstyles a child of this sex can have (styles with a child version), for the picker."""
        db = self._hair_db()
        groups = {p["group"] for p in db["parts"] if p["ages"] & AGE_BITS[1] and p["sex"] in (sex, "u")}
        return sorted({db["label"][g] for g in groups})

    # -- the game's face rig (ts2gen/rig.py): the stage faces, region masks and rules a newborn's face is built with
    def game_faces(self, location=None):
        """The game-exact face builder (GameFaces) for the install that plays this location's saves, or None if
        there's no install to read. Read once per install and kept."""
        from ts2gen import rig as R
        res = None
        if location is None:   # (0.72c) the install whose rig is kept (the one playing the saves), so a PC with two installs doesn't read the other's and keep it over this one's
            kept = self.__dict__.get("_rig_res")
            if kept is None:
                try:
                    with open(self.rig_file, encoding="utf-8") as f:
                        kept = json.load(f).get("res") or ""
                except (OSError, ValueError, AttributeError):
                    kept = ""
                self._rig_res = kept
            res = kept if isinstance(kept, str) and kept and os.path.isdir(kept) else None
        if not res:
            inst = install_for(location)
            res = R.res_folder(inst) if inst else None
        if not res:
            return None
        cache = self.__dict__.setdefault("_game_faces", {})
        with self.__dict__.setdefault("_game_faces_lock", threading.Lock()):
            if res not in cache:
                try:
                    cache[res] = GameFaces(self.model, R.read_sliders(res), self._rig_raw(res)["stages"])
                except Exception as e:   # (0.72c: an odd install is read once, not again for every Sim)
                    log.warning("3D faces: couldn't read how the game builds faces: %s", e)
                    cache[res] = None
            return cache[res]

    def rig(self, location=None):
        """(the engine's face rig, how its mask weights are rounded) for the game that plays this location's saves.
        The rig is read from the install once and kept in rig_file (about 1 MB); the rounding depends on which
        game program it is (the Legacy Collection's divides, the Ultimate Collection's multiplies). (None, why)
        if there's no install to read it from."""
        from ts2gen import rig as R
        inst = install_for(location)
        res = R.res_folder(inst) if inst else None
        if not res:
            return None, "The game's face files weren't found."
        exe = R.game_exe(inst)
        try:
            st = os.stat(exe) if exe else None
            ek = (exe, st.st_size, int(st.st_mtime)) if st else None
        except OSError:
            ek = None
        rules = self.__dict__.setdefault("_weight_rules", {})
        if ek not in rules:
            rules[ek] = R.detect_weight_rule(exe if ek else None)
        rule, why = rules[ek]
        cache = self.__dict__.setdefault("_rigs", {})
        if (res, rule) not in cache:
            cache[(res, rule)] = R.for_engine(self._rig_raw(res), rule)
            self._check_rig(cache[(res, rule)])
        return cache[(res, rule)], why

    def portrait(self, location=None):
        """How the game lights and frames its saved portraits, for the page: {"lights": [[L, colour], ...] (up to 8),
        "dist": camera distance, "fov": view in degrees, "lift": metres above the face's middle it looks at}. Read
        from the install that plays this location's saves (kept), else the values read before (DEFAULT_LIGHTS)."""
        from ts2gen import rig as R
        inst = install_for(location)
        res = R.res_folder(inst) if inst else None
        cache = self.__dict__.setdefault("_portraits", {})
        if res not in cache:
            lights, dist = DEFAULT_LIGHTS, DEFAULT_CAMERA
            try:
                if res:
                    got = light_rig(res, PORTRAIT_RIG)
                    if got["lights"]:
                        lights = [[l["L"], l["colour"]] for l in got["lights"]][:8]
                    pos, centre = (got["camera"] or {}).get("pos"), (got["camera"] or {}).get("centre")
                    if pos and centre and 1 < math.dist(pos, centre) < 20:
                        dist = round(math.dist(pos, centre), 4)
            except (OSError, ValueError, KeyError, struct.error) as e:   # an odd install: the values read before
                log.warning("3D faces: couldn't read the portrait lights: %s", e)
            cache[res] = {"lights": lights, "dist": dist, "fov": PORTRAIT_FOV, "lift": PORTRAIT_LIFT}
        return cache[res]

    def _rig_raw(self, res):
        """The rig's contents for an install's base Res folder: from rig_file if it was made from the same files,
        else read from the install (under a second) and kept."""
        from ts2gen import rig as R
        files = [os.path.join(res, *p) for p in (("Sims3D", "Sims03.package"), ("Sims3D", "CASFace.package"),
                                                  ("Catalog", "Skins", "Skins.package"), ("Catalog", "Skins", "FaceInfo.package"))]
        key = hashlib.sha256(json.dumps([R.RIG_FORMAT, Install._sig(files)]).encode()).hexdigest()
        try:
            with open(self.rig_file, encoding="utf-8") as f:
                kept = json.load(f)
            if kept.get("key") == key and isinstance(kept.get("rig"), dict):
                return kept["rig"]
        except (OSError, ValueError, AttributeError):
            pass
        self.job = {"pct": 4, "text": "Reading how the game builds a baby's face (only the first time)"}
        raw = R.build_rig(res, lambda f: self.__dict__.__setitem__("job", {"pct": 4 + round(3 * f), "text": "Reading how the game builds a baby's face (only the first time)"}))
        try:
            safefile.write_json(self.rig_file, {"key": key, "rig": raw, "res": res})   # (0.72c: which install it's for, see game_faces)
            self._rig_res = res
        except OSError as e:
            log.warning("3D faces: couldn't keep the face rig: %s", e)
        return raw

    @staticmethod
    def _keep_normals(rig, age, sex01):
        """The points of a stage's face that keep the plain head's normal when the game builds a face: its rig's
        "normals" mask (see face_normals), or None if the rig hasn't got one."""
        key = "%d|%d|0|0" % (age, sex01)
        cache = (rig or {}).setdefault("_keep", {}) if rig is not None else {}
        if key not in cache:
            w = ((rig or {}).get("masks", {}).get(key) or {}).get("normals")
            idx = (rig or {}).get("corners", {}).get(key)
            cache[key] = {v for c, v in enumerate(idx) if w[c] > 0} if w and idx and len(w) == len(idx) else None
        return cache[key]

    def _check_rig(self, rig):
        """The rig's stage faces must be the heads the tracker draws (the same points in the same order): a stage
        where they differ (a custom content default replacement, say) is drawn on the rig's own mesh instead."""
        rig["heads"] = {}
        for key, vb in rig["vertexBase"].items():
            age, sex = int(key.split("|")[0]), "f" if key.split("|")[1] == "1" else "m"
            h = self.model.head(age, sex)
            same = bool(h) and [list(map(float, v)) for v in h.v] == vb and [c for t in h.t for c in t] == rig["corners"][key]
            if not same:
                log.warning("3D faces: the game's %s face isn't the one the tracker draws; using the rig's own", key)
                tris = rig["corners"][key]
                h = type("RigHead", (), {})()
                h.v, h.uv, h.t = [tuple(v) for v in vb], [tuple(u) for u in rig["vertexUv"][key]], \
                    [tuple(tris[k:k + 3]) for k in range(0, len(tris) - 2, 3)]
                h.n, h.groups, h.group_sizes, h._g = [], [], [], None
            rig["heads"][(age, sex)] = h

    # -- parents
    def parent(self, charfile, rig=None, need_adult=True):
        """A parent's sex, faces, face texture layers, hairstyle and outfits from their character file. Their faces
        are the game's own stored face shapes (every age, both sexes: what the game blends a baby from); a Sim
        without them gets a face fitted to their stored adult face (see _shape)."""
        st = os.stat(charfile); key = (charfile, st.st_mtime_ns, st.st_size)
        if key in self.parents:
            hit = self.parents[key]
            # (a record kept from a call that didn't need an adult face: one that does gets the error a fresh read
            # gives, so no result depends on what was drawn first)
            if need_adult and not hit["shapes"] and hit["fit"] is None:
                raise ValueError("no stored adult face")
            return hit
        info = character_info(charfile)
        sex = info["sex"] or "m"
        shapes = None
        if rig:
            from ts2gen import genetics as G
            for t, g, i, i2, off, size, comp in _package_index(charfile):
                if t == T_LXNR:
                    try:
                        shapes = G.parent_faces(read_res(charfile, off, size, comp), rig) or None
                    except (ValueError, KeyError, IndexError, struct.error) as e:   # damaged: the fitted face instead
                        log.warning("3D faces: couldn't read the stored face shapes in %s: %s", os.path.basename(charfile), e)
                    break
            _mend_shapes(shapes, rig, charfile)
        p = {"sex": sex, "shapes": shapes, "fit": None, "own": None, "file": charfile, "faces": info["faces"],
             "tex": info["faces"].get(3) or info["faces"].get(7) or info["faces"].get(4)   # (7: a young adult's, never their elder one)
             or next(iter(info["faces"].values()), None), "style": None, "outfits": info.get("outfits", {}),
             "outfits_by_age": info.get("outfits_by_age", {}), "skin_guid": info.get("skin_guid", "")}
        if not shapes:
            faces = self.model.baked(charfile, sex)
            age = 3 if 3 in faces else 7 if 7 in faces else None   # an elder's face has other points: not fitted
            if age is None and need_adult:
                raise ValueError("no stored adult face")
            if age is not None:   # (a younger Sim shown as they are needn't have one: their own age's face is drawn)
                p["fit"], p["own"] = self.model.settings(sex, faces[age], 3), faces[age]
                # the same face as the game builds it, for their other ages and the other sex (GameFaces: within
                # 0.1 mm of what the game stores for 9 in 10 Sims made in Create-a-Sim; the fit above is kept
                # for the face at their own age, drawn from their stored face itself)
                # (the default install's face files: the same base-game files in every install)
                try:
                    gf = self.game_faces()
                    if gf and len(faces[age]) == len(gf.stages["3|%d|0|0" % (1 if sex == "f" else 0)]["v"]):
                        p["game"] = gf.fit(faces[age], 3, sex)
                except Exception as e:   # (an odd install: the fitted face above is drawn, as before 0.64)
                    log.warning("3D faces: couldn't build %s's face the game's way: %s", os.path.basename(charfile), e)
        db = self._hair_db()
        for key2 in info["hair"]:
            hit = db["by_key"].get(key2)
            if hit:
                p["style"] = hit["group"]; break
        while len(self.parents) > 40:
            self.parents.pop(next(iter(self.parents)), None)
        self.parents[key] = p
        return p

    def _shape(self, P, age, sex01, rig):
        """A parent's face at one stage and sex (points in the stage head's order): the game's stored one, else
        (no stored shapes) the plain baby head for babies (every Sim's stored baby face is the plain head) or
        their face built by the game's formula from their fitted settings ("game", GameFaces), else the older
        fitted face on that head. None if none can be made."""
        got = (P.get("shapes") or {}).get((age, sex01))
        if got:
            return got
        key = "%d|%d|0|0" % (age, sex01)
        if age == 5 and rig and key in rig["vertexBase"]:
            return [list(v) for v in rig["vertexBase"][key]]
        if P.get("game") is not None:   # the game's own formula (GameFaces), elders included
            try:
                gf = self.game_faces()
                if gf and key in gf.stages:
                    st = gf.stages[key]
                    off = gf.project(P["game"], age, sex01)
                    more = (P.get("rest") or {}).get((age, sex01))   # (Studio, N2: a copied Sim's face beyond what the sliders make)
                    if more and len(more) == len(off):
                        off = [[a + b for a, b in zip(o, m)] for o, m in zip(off, more)]
                    return [[h + o for h, o in zip(hv, ov)] for hv, ov in zip(st["v"], off)]
            except Exception as e:   # (an odd install: the older fitted face, if there is one)
                log.warning("3D faces: couldn't build a face the game's way: %s", e)
        if P.get("fit") is None:
            return None
        sex = "f" if sex01 else "m"
        href = self.model.head(age, sex)
        off = self.model.project(P["fit"], age, sex)
        if not href or len(off) != len(href.v):
            return None   # (an elder woman's head has fewer points than the adult one the fit is made on)
        return place(href, off)

    def _png(self, key, maker):
        """A texture for the page, kept ready by id: "S2TX", width, height, format, then the game's own data
        (the page decodes it; see f3dTex in index.html)."""
        if key.startswith("ob-"):   # (1641: how to read a thing's picture again, once it's been dropped: see texture)
            made = self.__dict__.setdefault("_ob_makers", {})
            made.pop(key, None)   # (1656: newest last, and only so many, or they'd be kept for as long as the tracker runs)
            made[key] = maker
            while len(made) > OB_MAKERS:
                made.pop(next(iter(made)), None)
        if key not in self.pngs:
            try:
                r = maker()
            except Exception:  # noqa: BLE001 - a damaged or unusual texture (custom content) is left out
                r = None
            if r and len(r[3]) > TEXTURE_MAX_BYTES:
                r = None   # far bigger than any the game uses (custom content can be): left out rather than slow everything
            data = (b"S2TX" + struct.pack("<3I", *r[:3]) + r[3]) if r else None
            # oldest first, keeping at most TEXTURE_BUDGET bytes (a 1024-pixel body skin is 4 MB): textures a
            # reply just pointed to are the newest, so they stay available
            self._png_bytes = self.__dict__.get("_png_bytes", 0) + len(data or b"")
            while self.pngs and self._png_bytes > TEXTURE_BUDGET:
                old = self.pngs.pop(next(iter(self.pngs)), None)
                self._png_bytes -= len(old or b"")
            self.pngs[key] = data
        return self.pngs[key]

    def _layers(self, names, size=TEXTURE_SIZE):
        """Picture ids for a face's texture layers (skin first), sent separately at the game's full size
        and painted together by the page; layers the install doesn't have (custom content) are left out.
        [] if even the skin is missing. A name in made_layers (Studio's own layers, such as a photo Sim's age lines
        held lighter) is painted by its maker, given the size, instead of read from the game."""
        out = []
        made = self.__dict__.get("made_layers") or {}
        for k, name in enumerate(names):
            name = self._texname(name) if name.startswith("##") else name   # by its group first (_layer_name)
            tid = self._tid("t", name, size)
            if self._png(tid, (lambda: made[name](size)) if name in made else (lambda: self.tex.raw(name, size))):
                out.append(tid)
            elif k == 0:
                return []
        return out

    @staticmethod
    def _tid(kind, name, size=TEXTURE_SIZE):
        """A texture's id for the page: its name where it's plain (the game's), else a safe form of it with a
        checksum (custom content names hold "!", "#", spaces...)."""
        if re.fullmatch(r"[a-z0-9_\-]{1,140}", name):
            tid = "%s-%s" % (kind, name)
        else:
            tid = "%s-%s-%08x" % (kind, re.sub(r"[^a-z0-9_\-]+", "_", name.lower())[:100], zlib.crc32(name.encode("utf-8", "replace")))
        return tid if size == TEXTURE_SIZE else "%s-%d" % (tid, size)

    def _tid_again(self, kind, name, size=TEXTURE_SIZE):
        """_tid, with a mark for a custom texture that has changed since the tracker started (see _index_changed)."""
        tid, n = Planner._tid(kind, name, size), self._tex_again.get(bare(name) + "_txtr")
        return tid if n is None else "%s-%08x" % (tid, n)

    # -- outfits (necks and shoulders)
    def outfit_choices(self, age, sex, cat):
        """Catalog outfits (whole outfits and tops) a Sim of this age and sex can wear in this category, as
        Create-a-Sim offers them: no parts the game hides from Create-a-Sim (flag 1), no costumes or NPC
        uniforms, none of the CAS-only copies ("casie_")."""
        key = (age, sex, cat)
        cache = self.__dict__.setdefault("_outfit_choices", {})
        if key not in cache:
            bit, letter = OUTFIT_CATS.get(cat, 1), "pctaeb"[age]
            out = []
            for k, v in self.install.idx.get("outfits", {}).items():
                name, ages, gender, category, flags = v[0], v[2] or 0, v[3] or 0, v[4] or 0, v[6] or 0
                if v[5] not in (4, 8):   # a bottom (16) goes with a top in the whole body (bottom_for)
                    continue
                # adults: adult parts only (young-adult-only clothes are for university)
                if (ages & (8 if age == 3 else AGE_BITS[age]) and (not gender or gender & GENDER_BITS[sex]) and category & bit
                        and not flags & 1 and name[:1] == letter and not name.startswith("casie_")
                        and not OUTFIT_BAD.search(name)):
                    out.append((name, k))
            cache[key] = [k for _, k in sorted(out)]
        return cache[key]

    # -- body poses (the bigger view's Whole body; see pose_skeleton)
    def _body_files(self):
        """{name: (package, offset, size, compressed)} of the game's Sim skeletons and the animations STANCES may
        use, found once (in the Sims3D packages, where expressions() finds the faces' animations)."""
        if self.__dict__.get("_bfiles") is None:
            want = {pat.format(a=a, s=x) + "_anim" for _, _, pats in STANCES + ANIMS for pat in pats for a in "pctaeb" for x in "fm"}   # (b: Studio's babies)
            want |= {pat + "_anim" for _, _, pats in PAIR_ANIMS + COUPLE_STANCES for pat in pats}
            want |= {held_clip(n) + "_anim" for p in PAIRS if p[0] in PAIR_OBJECTS for n in p[3:5]}
            want |= {pat.format(a=a) + "_anim" for _, _, _, pats in OBJECT_POSES for pat in pats for a in "pctae"}
            want |= {name + "_anim" for name in PAIR_BASES.values()}
            want |= {name + "_anim" for alt in PAIR_SEXED.values() for name in alt.values()}
            want |= {name + "_anim" for _, _, name in FACE_ANIMS}
            want |= {pat + "_anim" for _, _, pats in BABY_STANCES for pat in pats}   # (Studio 0.95)
            want |= {pat.format(l=x) + "_anim" for _, _, pats in PET_STANCES + PET_ANIMS for pat in pats for x in "dlfwk"}
            skels = set(SKELETONS.values()) | {x + "uskel_cres" for x in "dlfwk"}
            out = {}
            for p in self.install.idx["pkgs"]:
                if not re.match(r"(sims0|objects\d)", os.path.basename(p).lower()):   # (7.77: furniture's own animations too)
                    continue
                try:
                    entries = _package_index(p)
                    with safefile.open_shared(p) as fh:
                        total = os.fstat(fh.fileno()).st_size
                        for t, g, i, i2, off, size, comp in entries:
                            if t not in (T_ANIM, T_CRES) or size > 1 << 20:
                                continue
                            name = _sgname(_read_from(fh, off, size, comp, limit=200 if t == T_ANIM else 5000, total=total))
                            if name and (name in want if t == T_ANIM else name in skels):
                                out.setdefault(name, (p, off, size, comp))
                except (OSError, ValueError, struct.error):
                    continue
            self._bfiles = out
        return self._bfiles

    def _body_res(self, name, reader):
        """A skeleton or animation read once (reader: read_skeleton or read_anim), or None if it can't be."""
        cache = self.__dict__.setdefault("_bres", {})
        if name == SKELETONS[2] and reader is read_skeleton and name not in cache:   # (0.72: a teen's is the adult's, stretched)
            adult = self._body_res("auskel_cres", read_skeleton)
            cache[name] = stretched_skeleton(adult) if adult else None
        if name not in cache:
            loc = self._body_files().get(name)
            try:
                cache[name] = reader(read_res(*loc)) if loc else None
            except (OSError, ValueError) as e:
                log.info("3D faces: %s can't be used for a body pose: %s", name, e)
                cache[name] = None
        return cache[name]

    def _stance(self, age, sex, key, partner=None):
        """A body pose (BodyPose) for this age and sex, with the head pose chosen added, or None if the game has no
        animation for it that reads and reaches (see STANCES). partner (7.80, a couple pose only): the other Sim's
        age; both halves are then scaled across the floor by one amount, as Planner.pair scales an interaction's
        (scaled_pair_anim), so a teen and an adult line up. Each scaled to its own Sim, an arm round the
        shoulder floated or sank."""
        if age == 5 and not self.__dict__.get("_studio"):   # (Studio 0.95: a baby's body poses are Studio's Scene's only)
            return None
        cache = self.__dict__.setdefault("_stances", {})
        head = self.__dict__.get("_head_turns")
        partner = partner if key in COUPLE_STANCE_KEYS and partner not in (None, age) else None
        ck = (age, sex, key, repr(head), partner)
        if ck not in cache:
            cache[ck] = None
            sk = self._body_res(SKELETONS.get(age, "auskel_cres"), read_skeleton)
            entry = next((x for x in (BABY_STANCES if age == 5 else STANCES + COUPLE_STANCES + [(k, lab, pats) for k, lab, _, pats in OBJECT_POSES]) if x[0] == key), None)
            for name in (anim_names(entry[2], age, sex) if entry and sk else []):   # (teens and elders: then the adults')
                an = self._body_res(name, read_anim)
                k = anim_scale(an, sk, lambda tag: self._body_res(tag + "_cres", read_skeleton),
                               SKELETONS.get(age, "auskel_cres")[:-5]) if an else None
                if not k:
                    continue
                if partner is not None:   # (the other Sim's own scale for the same animation, averaged with this one's)
                    psk = self._body_res(SKELETONS.get(partner, "auskel_cres"), read_skeleton)
                    kp = anim_scale(an, psk, lambda tag: self._body_res(tag + "_cres", read_skeleton),
                                    SKELETONS.get(partner, "auskel_cres")[:-5]) if psk else None
                    raw, an = an, scaled_pair_anim(an, (k + kp) / 2 if kp else k, k)
                    # a hand on the other Sim (their shoulder, their head) goes where that is as they're drawn
                    oname = COUPLE_STANCES[COUPLE_STANCE_KEYS.index(key) ^ 1][2][0] + "_anim"   # (the other half: -a and -b are side by side)
                    oraw, sk0 = self._body_res(oname, read_anim), self._body_res((raw.get("skeleton") or "") + "_cres", read_skeleton)
                    if kp and oraw and sk0 and oraw.get("skeleton") == raw.get("skeleton"):
                        try:
                            an, _ = couple_contacts(an, raw, sk0, oraw, psk, scaled_pair_anim(oraw, (k + kp) / 2, kp), 0.0,
                                                    shift=-COUPLE_GAP if key.endswith("-a") else COUPLE_GAP)
                        except (KeyError, ValueError, ZeroDivisionError) as e:
                            log.info("3D faces: %s's hands can't be moved with the other Sim: %s", name, e)
                else:
                    an = scaled_anim(an, k)
                # (Studio 1.04, R3 and the 4a in-game check: an elder plays an adult's clip upright, as the game does;
                # their stoop is in their own clips only. 0.72-1.03 added e-idle-bentspine-fk on top.)
                tick = _stance_moment(an) if "-cas-idle-" in name else 0.0
                if tick is None:
                    continue
                aims = {}
                try:
                    if key in ("o-sit", "o-dine"):   # (Studio 1.04, part D: a child's chair idle keys a half turn)
                        an = faced_forward(sk, an, tick)   # (1.05 review: inside the guard, as the posing it does)
                    bones = pose_skeleton(sk, an, tick, head, aims_out=aims)
                except (KeyError, ValueError, ZeroDivisionError) as e:
                    log.info("3D faces: %s can't be used for a body pose: %s", name, e)
                    continue
                if stance_reaches(sk, an, bones, tick=tick, aims=aims):
                    cache[ck] = BodyPose(bones, "%s/%d/%s/%s" % (name, age, repr(head), partner))
                    cache[ck].made = (sk, an, tick)   # (for the photo studio's start pose)
                    break
        return cache[ck]

    def stances(self, age, sex):
        """The body poses offered for this age and sex (STANCE_KEYS that work)."""
        return [k for k in (BABY_STANCE_KEYS if age == 5 else STANCE_KEYS) if self._stance(age, sex, k)]

    def _anim(self, age, sex, key):
        """(skeleton, animation scaled to it) for one of ANIMS at this age and sex, or None if none of the game's
        plays right here (anim_plays)."""
        cache = self.__dict__.setdefault("_anims", {})
        ck = (age, sex, key)
        if ck not in cache:
            cache[ck] = None
            sk = self._body_res(SKELETONS.get(age, "auskel_cres"), read_skeleton)
            entry = next((x for x in ANIMS + PAIR_ANIMS if x[0] == key), None)
            if key in ELDER_ANIMS and age != 4:
                entry = None   # (the game's elder idles: elders only)
            for name in (anim_names(entry[2], age, sex) if entry and sk else []):
                an = self._body_res(name, read_anim)
                k = anim_scale(an, sk, lambda tag: self._body_res(tag + "_cres", read_skeleton),
                               SKELETONS.get(age, "auskel_cres")[:-5]) if an else None
                if not k:
                    continue
                an = scaled_anim(an, k)
                if key in PAIR_WINDOWS:
                    an = trimmed_anim(an, *PAIR_WINDOWS[key])
                try:
                    ok = anim_plays(sk, an, roam=key in PAIR_ANIM_KEYS)
                except (KeyError, ValueError, ZeroDivisionError) as e:
                    log.info("3D faces: %s can't be played: %s", name, e)
                    ok = False
                if ok:
                    cache[ck] = (sk, an)
                    break
        return cache[ck]

    def pair(self, age_a, sex_a, age_b, sex_b, key):
        """A two-Sim animation (PAIRS) for these two, both Sims' frames worked out together (pair_frames), or None
        if either half doesn't play for them. 7.79: both halves are scaled by one amount (the two Sims' sizes
        averaged; each scaled to its own Sim, a teen and an adult missed each other), each Sim gets the half for
        their sex where the game has one (PAIR_SEXED), and a touching pair's distance is fine-tuned (pair_distance)."""
        # (7.80) kept once worked out (1 to 4 seconds each), the latest few: playing it again is then instant
        cache = self.__dict__.setdefault("_pairs", {})
        ck = (age_a, sex_a, age_b, sex_b, key)
        with self.__dict__.setdefault("_pair_lock", threading.Lock()):   # (two quick clicks: worked out once)
            if ck not in cache:
                got = self._pair(age_a, sex_a, age_b, sex_b, key)
                while len(cache) >= 16:
                    cache.pop(next(iter(cache)))
                cache[ck] = got
            else:
                cache[ck] = cache.pop(ck)   # (most recently used last)
            return cache[ck]

    def _pair(self, age_a, sex_a, age_b, sex_b, key):
        entry = next((p for p in PAIRS if p[0] == key), None)
        if not entry or not self._anim(age_a, sex_a, "pair-%s-a" % key) or not self._anim(age_b, sex_b, "pair-%s-b" % key):
            return None
        halves = []
        for age, sex, name in ((age_a, sex_a, entry[3]), (age_b, sex_b, entry[4])):
            sk = self._body_res(SKELETONS.get(age, "auskel_cres"), read_skeleton)
            an = self._body_res(PAIR_SEXED.get(name, {}).get(sex, name) + "_anim", read_anim) or self._body_res(name + "_anim", read_anim)
            k = anim_scale(an, sk, lambda tag: self._body_res(tag + "_cres", read_skeleton), SKELETONS.get(age, "auskel_cres")[:-5]) if an and sk else None
            if not k:
                return None
            halves.append([sk, an, k])
        k = (halves[0][2] + halves[1][2]) / 2
        base = self._body_res(PAIR_BASES[key] + "_anim", read_anim) if key in PAIR_BASES else None
        if key in PAIR_BASES and not base:
            return None
        for h in halves:
            h[1] = over_base(scaled_pair_anim(h[1], k, h[2]), scaled_pair_anim(base, k, h[2]) if base else None)
            if len(entry) > 5:
                h[1] = trimmed_anim(h[1], *entry[5])
        halves[1][1] = stretched_anim(halves[1][1], halves[0][1]["ticks"])   # (Studio 1.04, R12: before the distance is tuned)
        dist = entry[2]
        if isinstance(dist, (int, float)):
            dist *= k
            if key in PAIR_TOUCH:
                dist = pair_distance(halves[0][0], halves[0][1], halves[1][0], halves[1][1], dist, PAIR_TOUCH[key])
        return pair_frames(halves[0][0], halves[0][1], halves[1][0], halves[1][1], dist, attach_to=PAIR_ATTACH.get(key),
                           loop=clip_loops(entry[3]) or clip_loops(entry[4]),
                           objects=self.pair_objects(key, [PAIR_SEXED.get(entry[3], {}).get(sex_a, entry[3]), PAIR_SEXED.get(entry[4], {}).get(sex_b, entry[4])]))

    def pair_objects(self, key, names, clip=None):
        """(Studio 1.04, part D) pair_frames' objects for a two-Sim clip whose Sims hold something (PAIR_OBJECTS),
        each Sim's half named in names; {} if there's nothing held or it can't be read (the hands then hang from
        PAIR_ATTACH's bones, as before). clip(name): another way to read an animation (Studio's own index)."""
        if key not in PAIR_OBJECTS:
            return {}
        bone, base = PAIR_OBJECTS[key]
        nodes = self.object_nodes(base)
        if not nodes:
            return {}
        osk, out = node_skeleton(nodes), {}
        for who, name in zip("ab", names):
            oan = (clip or (lambda n: self._body_res(n + "_anim", read_anim)))(held_clip(name))
            if oan:
                out[who] = (bone, osk, oan)
        return out

    def face_anim(self, key):
        """One of FACE_ANIMS frame by frame (morph_frames, with "fps" and "frames"), or None if it can't be had."""
        entry = next((x for x in FACE_ANIMS if x[0] == key), None)
        an = self._body_res(entry[2] + "_anim", read_anim) if entry else None
        if not an:
            return None
        if key.startswith("pose-"):   # (1623: a held face, though in a few of them a channel or two creeps: still, as facepose reads them)
            mid = max((t for keys in an.get("morphs", {}).values() for t, *_ in keys), default=0) / 2
            an = dict(an, morphs={n: [(0, _key_at(keys, mid))] for n, keys in an.get("morphs", {}).items()})
        frames = anim_frame_count(an["ticks"])
        got = morph_frames(an, frames)
        return dict(got, fps=ANIM_FPS, frames=frames) if got else None

    def animations(self, age, sex):
        """The animations offered for this age and sex (ANIM_KEYS that play right; ELDER_ANIMS for elders only)."""
        return [k for k in ANIM_KEYS if (age == 4 or k not in ELDER_ANIMS) and self._anim(age, sex, k)]

    def _rest_pose(self, age):
        """The skeleton at rest for an animation: the meshes are sent unmoved, with their bone data (BodyPose.skin)."""
        sk = self._body_res(SKELETONS.get(age, "auskel_cres"), read_skeleton)
        if not sk:
            return None
        W = _skeleton_world(sk, {n: (b["q"], b["t"]) for n, b in sk.items()})
        return BodyPose({b["bone"]: W[n] for n, b in sk.items() if b["bone"] is not None}, "rest/%d" % age, skin=True)

    def _pose_turns(self, age, sex, info=None):
        """What a face of this age and sex is turned by: in Whole body the body pose asked for (else Standing),
        with the head pose on top; otherwise the head pose alone, as always. info (a dict) is told the pose used
        and the ones offered."""
        if not self.__dict__.get("_whole"):
            return self.__dict__.get("_turns")   # (exactly as always)
        if info is not None:
            info["anims"] = self.animations(age, sex)
            info["_who"] = (age, sex)   # (for anim_for; not sent)
        if self.__dict__.get("_anim_key") or self.__dict__.get("_studio"):   # an animation or the photo studio: the Sim at rest, its meshes with their bone data
            if info is not None and self.__dict__.get("_studio"):   # (the studio's Body pose menu)
                want = self.__dict__.get("_stance_key") or "stand"
                info["stance"], info["stances"] = (want if self._stance(age, sex, want, self.__dict__.get("_partner_age")) else "stand"), self.stances(age, sex)
            rest = self._rest_pose(age)
            if rest:
                return rest
        head = self.__dict__.get("_head_turns")
        want = self.__dict__.get("_stance_key") or "stand"
        pose = self._stance(age, sex, want)
        used = want if pose else "stand"
        pose = pose or self._stance(age, sex, "stand")
        if info is not None and pose:
            info["stance"], info["stances"] = used, self.stances(age, sex)
        return pose or head

    def bottom_for(self, top_key, age, sex, cats=None):
        """A bottom (trousers, skirt, shoes: catalog outfit 16) to go with a top in the whole body, as
        Create-a-Sim would offer it: same age and sex, sharing one of the top's categories (everyday, formal...),
        no hidden, costume or CAS-only parts. Picked by the top's own key, so the same top always gets the same
        bottom (no dice: the outfits and children picked stay exactly as they were). None if there's none.
        cats: only for these categories (1096), rather than any the top has. (1129) Without them, one that isn't for what
        the top is worn for in the game (EVERYDAY_CATS, else the first of WEAR_CATS) is picked again among those that are,
        so what's drawn and what goes into the game are the same. (1144) A Downloads top that isn't for every day gets one from its
        own set first, where there is one (clothessets)."""
        top = self.install.idx.get("outfits", {}).get(top_key)
        if not top:
            return None
        if not cats:
            has = top[4] or 0
            worn = EVERYDAY_CATS if not has or has & EVERYDAY_CATS else next((b for b in WEAR_CATS.values() if has & b), 0)
            low = self._bottom_of(top_key, top, age, sex, has)
            marks = (self.install.idx["outfits"][low][4] or 0) if low else 0
            return low if not worn or low and (not marks or marks & worn) else self._bottom_of(top_key, top, age, sex, worn)
        return self._bottom_of(top_key, top, age, sex, cats)

    def _bottom_of(self, top_key, top, age, sex, cats):
        """bottom_for's pick among the bottoms of these categories."""
        key = (age, sex, cats)
        cache = self.__dict__.setdefault("_bottoms", {})
        if key not in cache:
            letter, out, more, sets, cc_from = "pctaeb"[age], [], [], [], self.install.idx.get("cc_from", 1 << 30)
            for k, v in self.install.idx.get("outfits", {}).items():
                name, ages, gender, category, flags = v[0], v[2] or 0, v[3] or 0, v[4] or 0, v[6] or 0
                if (v[5] == 16 and ages & (8 if age == 3 else AGE_BITS[age]) and (not gender or gender & GENDER_BITS[sex])
                        and category & (cats or 1) and not flags & 1
                        and not OUTFIT_BAD.search(name) and "naked" not in name):
                    if isinstance(v[1], int) and v[1] >= cc_from:
                        sets.append((name, k))
                    if name.startswith("casie_"):   # (the game's Create-a-Sim copies; what Body Shop makes is often named so too, and counts in a set)
                        continue
                    if name[:1] == letter:
                        out.append((name, k))
                    elif isinstance(v[1], int) and v[1] >= cc_from:
                        more.append((name, k))
            # (1123: the game's bottoms are all for every day, so a Downloads top for anything else needs one from Downloads,
            # which may be named anything: only where there's none named as the game's are, so no other pick changes)
            # (1156: and where there's none of those, any from Downloads: Body Shop's "casie_" ones)
            cache[key] = [k for _, k in sorted(out or more or sets)], [k for _, k in sorted(sets)]
        options, sets = cache[key]
        if sets and cats and not cats & EVERYDAY_CATS and isinstance(top[1], int) and top[1] >= self.install.idx.get("cc_from", 1 << 30):
            options = clothessets.same_set(top_key, sets, self._part_file, self._part_maker, lambda k: self.install.idx["outfits"][k][0]) or options
        # one in the top's colour where the game has one ("aftopsweaterset_blue" with "..._blue" trousers)
        colour = top[0].rsplit("_", 1)[-1] if "_" in top[0] else ""
        same = [k for k in options if colour and self.install.idx["outfits"][k][0].rsplit("_", 1)[-1] == colour]
        options = same or options
        return options[zlib.crc32(top_key.encode()) % len(options)] if options else None

    def _part_file(self, key):
        """The file a piece of clothing is in ("" if the index doesn't say)."""
        pkgs, at = self.install.idx.get("pkgs") or [], self.install.idx["outfits"][key][1]
        return pkgs[at] if isinstance(at, int) and 0 <= at < len(pkgs) else ""

    def _part_maker(self, key):
        """(1144) The creator's ID in a piece of clothing from Downloads, or "": read when it's first asked for, once a file."""
        cache, path = self.__dict__.setdefault("_makers", {}), self._part_file(key)
        if path not in cache:
            got = clothessets.makers(path, gz_props)
            if got is None:   # (1218: it couldn't be opened just now: asked again next time)
                return ""
            cache[path] = got
        return cache[path].get(key, "")

    def _part_layer(self, kind, key):
        """(13) The face layer a custom part paints (a skin tone's face part or a face overlay, from the index's
        "skinfaces" or "overlays"), named as a saved Sim's face material names it ("##0x<group>!<texture>"): the
        first material in its list of parts that names a texture the index has. None if there isn't one."""
        cache = self.__dict__.setdefault("_part_layers", {})
        ck = (kind, key, id(self.install.idx))
        if ck in cache:
            return cache[ck]
        found = None
        entry = (self.install.idx.get(kind) or {}).get(key)
        if entry and len(entry) > 1 and isinstance(entry[1], int):
            g, i = key.split(":")
            d = self.install.get("idr", "%d:%s:%s" % (entry[1], g, i))
            refs = []
            if d and len(d) >= 12:
                refs = _idr_refs(d)[:64]
            for r in refs:
                if r[0] != T_TXMT:
                    continue
                try:
                    t = _txmt_texture(self.install.ref(*r[:3]) or b"")
                except Exception:  # noqa: BLE001 - a damaged material is passed over
                    t = None
                if t:
                    name = _layer_name(t)
                    look = self._texname(name) if name.startswith("##") else name
                    if look and look + "_txtr" in self.install.idx.get("tex", {}) or look in self.install.idx.get("tex", {}):
                        found = name
                        break
        cache[ck] = found
        return found

    def skin_face(self, guid, age, sex):
        """(13) A custom skin tone's face texture layer for this age and sex ("##0x<group>!<texture>"), or None for
        the game's tones or when the skin has no face part for them (the photo Sim is then drawn in its game tone)."""
        if not guid or re.fullmatch(r"0000000[0-6]-0000-0000-0000-000000000000", guid):
            return None
        bit = 8 if age == 3 else AGE_BITS.get(age, 8)
        for k, v in sorted((self.install.idx.get("skinfaces") or {}).items()):
            if len(v) > 4 and v[2] == guid and (v[3] or 0) & bit and (not v[4] or v[4] & GENDER_BITS[sex]):
                got = self._part_layer("skinfaces", k)
                if got:
                    return got
        return None

    def overlay_layer(self, family, age=3, sex="f", hair="", skin="", only=False):
        """(13) A custom face overlay's texture layer by its family GUID (make-up, brows, facial hair or an eye colour
        from Downloads or made in Studio), for this age and sex: (layer name, kind, layer number), or None.
        (8.44) An item can be made for one hair colour or skin tone (brows and beards come one to a hair colour): the one
        for the Sim's own (hair, skin: their GUIDs) is picked first, and with `only` no other will do. The game takes one
        that isn't theirs off again when the Sim is loaded (seen on the Legacy copy, 22 Dec 2026)."""
        bit = 8 if age == 3 else AGE_BITS.get(age, 8)
        wrong = lambda v: sum(1 for n, mine in ((8, hair), (9, skin)) if len(v) > n and v[n].strip("0-") and v[n] != mine)   # noqa: E731
        for k, v in sorted((self.install.idx.get("overlays") or {}).items(), key=lambda kv: (wrong(kv[1]), kv[0])):
            if only and wrong(v):
                break
            if len(v) > 7 and v[2] == family and (not v[5] or v[5] & bit) and (not v[6] or v[6] & GENDER_BITS[sex]):
                got = self._part_layer("overlays", k)
                if got:
                    return got, v[3], v[4]
        return None

    def skin_body(self, guid, age, sex):
        """The bare-body texture of a custom skin tone (its own "...topnaked..." or "...bodynaked..." part for this
        age and sex), or None for the game's tones (00000001-00000004) or when there isn't one."""
        if not guid or re.fullmatch(r"0000000[0-6]-0000-0000-0000-000000000000", guid):
            return None
        key = (guid, age, sex)
        cache = self.__dict__.setdefault("_skin_bodies", {})
        if key not in cache:
            found = None   # stored only when the search is finished, so a request at the same time never sees a half answer
            bit = 8 if age == 3 else AGE_BITS[age]
            for k, v in self.install.idx.get("outfits", {}).items():
                if len(v) > 10 and v[10] == guid and (v[2] or 0) & bit and (not v[3] or v[3] & GENDER_BITS[sex]) and v[5] in (4, 8):
                    try:
                        made = self._body_mesh(v, k, -1e9)
                    except Exception:  # noqa: BLE001
                        made = None
                    if made:
                        found = made[0][1]
                        break
            cache[key] = found
        return cache[key]

    def body(self, okey, age, sex, tone, head, skin_guid="", bottom=None, shape=None):
        """Neck and shoulders for one outfit: the outfit's own mesh (whole outfit or top), kept from the
        chest up, and its texture painted over the game's bare-skin body texture of this age and skin tone
        (the outfit texture is see-through where skin shows, e.g. at the neck). None if it can't be made.
        For the whole body (self._whole, the bigger view's Whole body) nothing is cut off, and a top comes with a
        bottom: `bottom` (the Sim's own saved one) or one picked for it (bottom_for).
        shape (Studio 0.72): body_shape()'s (fat, pregnancy, bare skin) for the Sim; None is the plain body."""
        v = self.install.idx.get("outfits", {}).get(okey)
        if not v or not head or not head.v:
            return None
        whole = bool(self.__dict__.get("_whole"))
        zs = [p[2] for p in head.v]
        cut = -1e9 if whole else min(zs) - 1.6 * (max(zs) - min(zs))   # from the chest up: the rest is out of the picture
        turns = self.__dict__.get("_turns")
        cache = self.__dict__.setdefault("_bodies", {})

        def made_for(key):
            ck = (key, age, sex, round(cut, 3), repr(turns)) + ((tuple(shape[:2]),) if shape and any(shape[:2]) else ())
            made = cache.get(ck, cache)   # (the cache itself stands for "not there": None means it couldn't be made)
            if made is cache:
                ov = self.install.idx.get("outfits", {}).get(key)
                try:
                    made = self._body_mesh(ov, key, cut, turns, head, shape) if ov else None
                except Exception as e:  # noqa: BLE001 - an odd outfit (often custom content): another one is used
                    log.info("3D faces: outfit %s couldn't be shown: %s", ov[0] if ov else key, e)
                    made = None
                cache[ck] = made
                # Kept in a local, and the oldest dropped from a copy of the keys, so another request using the
                # cache at the same time can't make this one fail.
                for old in list(cache)[:-60]:
                    cache.pop(old, None)
            return made
        made = made_for(okey)
        if not made:
            return None
        under = None
        if whole and v[5] == 4:   # a top: its bottom (trousers, skirt, shoes) too
            # (1123: with no bottom for what the top's worn for, an everyday one, so they're not drawn without legs; the page says it can't go in)
            for bkey in [k for k in (bottom, self.bottom_for(okey, age, sex) or self.bottom_for(okey, age, sex, 1)) if k]:
                low = made_for(bkey)
                if low:
                    made, under = list(made) + list(low), bkey
                    break
        pfx = {0: "pu", 1: "cu", 2: "t" + sex, 3: "a" + sex, 4: "e" + sex, 5: "bu"}[age]   # (5: Studio's babies, BABY_BODY)
        skin_tex = self.skin_body(skin_guid, age, sex) or "%sbodynaked-nude-s%d" % (pfx, max(1, min(4, tone)))
        if shape and shape[2] and age in (2, 3, 4) and not self.skin_body(skin_guid, age, sex):
            # (0.72) the game's fitness skin (fit: nudecut, fat: nudesoft), for teens, adults and elders, who have one
            fit_tex = "%sbodynaked-nude%s-s%d" % (pfx, shape[2], max(1, min(4, tone)))
            skin_tex = fit_tex if self._layers([fit_tex]) else skin_tex
        parts = []
        for mesh, cloth, skin in made:   # the game's full size (outfits are 1024)
            tex = self._layers([skin_tex, cloth] if skin else [cloth])
            if skin and len(tex) < 2:
                tex = self._layers([cloth]) or tex   # no bare skin for this age and tone: the outfit alone
            if tex:
                parts.append({"mesh": mesh, "tex": tex})
        out = {"parts": parts, "outfit": v[0]} if parts else None
        if out and whole:
            out["whole"] = True
            if under:
                out["bottom"] = self.install.idx["outfits"][under][0]
                out["own_bottom"] = under == bottom
            if self.__dict__.get("_studio"):   # (Studio: which parts these are, so a top or a bottom can be changed alone)
                out["keys"], out["part"], out["cats"] = [okey, under or ""], v[5], v[4] or 0   # (cats: 1096, what they're worn for)
        return out

    def _body_mesh(self, v, okey, cut, turns=None, head=None, shape=None):
        pi, g, i = v[1], *okey.split(":")
        d = self.install.get("idr", "%d:%s:%s" % (pi, g, i))
        if not d or len(d) < 12:
            return None
        refs = _idr_refs(d)
        pickref = lambda idx, typ: refs[idx] if isinstance(idx, int) and 0 <= idx < len(refs) and refs[idx][0] == typ \
            else next((r for r in refs if r[0] == typ), None)
        shp = pickref(v[7], T_SHPE)
        sd = self.install.ref(*shp[:3]) if shp else None
        if not sd:
            return None
        # each material the part gives its mesh groups ("top" -> skin material, "top2" -> the shirt...), the
        # first one for any group it doesn't name; SimSkin materials have the bare skin painted under them
        mats = {}
        for subset, idx in (v[9] if len(v) > 9 and v[9] else [["", v[8]]]):
            mat = pickref(idx, T_TXMT)
            md = self.install.ref(*mat[:3]) if mat else None
            if md and _txmt_texture(md):
                mats.setdefault(subset, (self._texname(_txmt_texture(md)), b"SimSkin" in md[:600]))
        # groups the part doesn't name use the material its shape names, as in the game (custom clothes often
        # name none, and a top with a jacket over it has two materials)
        for subset, md in self._shape_materials(sd, refs).items():
            if subset not in mats and _txmt_texture(md):
                mats[subset] = (self._texname(_txmt_texture(md)), b"SimSkin" in md[:600])
        if not mats:
            return None
        names = sorted(_gmnd_names(sd), key=lambda n: "lod" in n)
        mesh = self._mesh(names[0]) if names else None
        if not mesh or not mesh.v or not mesh.uv:
            return None
        if shape:   # (0.72) fat and pregnant, by the outfit's own blend shapes
            mesh = shaped(mesh, *shape[:2])
        weld = seam_weld(mesh, head) if head is not None and turns else None   # (the neck seam stays shut: seam_weld)
        if isinstance(turns, BodyPose):   # Whole body: the game's own pose, every bone
            V, Nm = pose_mesh(mesh, mesh.v, mesh.n, turns, weld)
        else:
            V, Nm = posed(mesh)   # arms down, as Sims stand in the game, then cut off below the chest
            V, Nm = turn_head(mesh, V, Nm, turns, weld)   # a head pose turns the outfit's neck with it
        first = next(iter(mats.values()))
        by_mat, at = {}, 0
        for gname, n in zip(mesh.groups, mesh.group_sizes):
            by_mat.setdefault(mats.get(gname.lower(), first), []).extend(mesh.t[at:at + n])
            at += n
        if at != len(mesh.t):
            by_mat = {first: list(mesh.t)}
        parts = []
        for (tex, skin), tris in by_mat.items():
            keep = [t for t in tris if min(V[t[0]][2], V[t[1]][2], V[t[2]][2]) > cut]
            used = sorted({j for t in keep for j in t})
            if not used:
                continue
            new = {j: n for n, j in enumerate(used)}
            nor = [Nm[j] for j in used] if len(Nm) == len(V) else None
            piece = mesh_json([V[j] for j in used], [mesh.uv[j] for j in used], [(new[a], new[b], new[c]) for a, b, c in keep], nor)
            if getattr(turns, "skin", False):
                piece["rig"] = skin_json(mesh, used, weld)
            parts.append((piece, tex, skin))
        return parts or None

    def texture(self, tid):
        """A picture _png made, by its id. (1641) A thing's (furniture, or held in the hand) that has since been dropped, for the budget or
        because Downloads changed, is read again: answers kept here and in the page still point to it, and it wasn't drawn."""
        got = self.pngs.get(tid)
        again = None if tid in self.pngs else self.__dict__.get("_ob_makers", {}).get(tid)
        if again:
            got = self._png(tid, again)
            if got is None:   # (gone from the game's files or Downloads, or not readable just now: tried afresh next time)
                self.pngs.pop(tid, None)
        return got

    # -- children
    def children(self, file_a, file_b, genes_a, genes_b, seed, sex=None, style=None, outfit="everyday", oseed=0, pose="",
                 carrier=None, pin="", twins=False, copy_of=None, whole=False, stance="", anim="", only="", studio=False, game=None):
        """The children (and their parents beside them). whole: every outfit head to toe, for the bigger view's
        Whole body (the same children and outfits; see body). anim (with whole): one face ("p0", "p1", "k<n>",
        "t<n>": only) sent at rest with its bone data and that animation's frames (see with_anim). studio (with
        whole; Sims 2 Tracker Studio): every face sent at rest with its bone data and its skeleton in the body
        pose's start (studio_for), as sim_face's studio sends one Sim; off, nothing changes.
        file_a, file_b (Sims 2 Tracker Studio): either may instead be a parent record as parent() gives (a photo Sim's,
        whose faces the game's formula makes); game: the game folder then, when neither is a file."""
        # one family at a time: two quick clicks never build the same caches at once or share the progress bar
        with self.__dict__.setdefault("_work", threading.Lock()):
            try:
                self._turns = self._head_turns = self.head_poses().get(pose) if pose else None
                self._whole, self._stance_key = bool(whole), stance if stance in STANCE_KEYS else ""
                self._anim_key = anim if whole and anim in ANIM_KEYS else ""
                if studio:
                    self._studio = bool(whole and not self._anim_key)
                out = self._children(file_a, file_b, genes_a, genes_b, seed, sex, style, outfit, oseed, carrier, pin, twins,
                                     copy_of, game)
                if self.__dict__.get("_studio"):
                    for entry in (out.get("parents") or []) + (out.get("stages") or []) + ((out.get("twin") or {}).get("stages") or []):
                        if isinstance(entry, dict):
                            entry.update(self.studio_for(entry) or {})
                return self.with_anim(out, only) if self._anim_key else _drop_private(out)
            finally:
                self.job = None
                self._whole, self._anim_key = False, ""
                if studio:
                    self._studio = False

    def sim_face(self, charfile, genes, outfit="everyday", oseed=0, pose="", whole=False, stance="", anim="", studio=False, age=None,
                 partner=None, other_age=False):
        """One adult or elder Sim's own face as the game saved it, for the 3D Faces view: made by the same code as
        the parents beside the Baby Planner's children (_parent_face), so it looks the same in both places.
        whole: their outfit head to toe (see children). other_age (Sims 2 Tracker Studio): age is a life stage they
        aren't at, so clothes they never had saved for it aren't borrowed from their own age (see _parent_face)."""
        with self.__dict__.setdefault("_work", threading.Lock()):
            try:
                self._turns = self._head_turns = self.head_poses().get(pose) if pose else None
                self._whole, self._stance_key = bool(whole), stance if stance in STANCE_KEYS + COUPLE_STANCE_KEYS + OBJECT_POSE_KEYS else ""   # (couple poses, furniture: the photo studio)
                self._anim_key = anim if whole and anim in ANIM_KEYS + PAIR_ANIM_KEYS else ""   # (two Sims together: the photo studio)
                self._studio = bool(whole and studio and not self._anim_key)
                self._partner_age = partner if partner in (2, 3, 4) else None   # (a couple pose: the other Sim's age, see _stance)
                self.job = {"pct": 5, "text": "Reading the game's 3D files"}
                game = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(charfile)))))
                self.install.ready(discovery.downloads_of(game))
                rig, rule_why = self.rig(game)
                if rig is None:
                    raise ValueError(rule_why)
                self.job = {"pct": 40, "text": "Reading their face"}
                P = self.parent(charfile, rig, need_adult=age in (None, 3, 4) and not other_age)   # (Studio, 0.56: an elder drawn younger has no saved adult face)
                outfit = outfit if outfit in OUTFIT_CATS else "everyday"
                self.job = {"pct": 70, "text": "Making the face"}
                face = self._parent_face(P, genes, 1, outfit, random.Random(oseed or 1), rig, age, other_age=other_age,
                                         others=oseed - OTHER_OUTFIT if oseed >= OTHER_OUTFIT else None)
                if not face:
                    raise ValueError("The tracker couldn't make a 3D face for this Sim.")
                out = {"face": face, "outfit": outfit, "expressions": self.expressions(), "poses": sorted(self.head_poses()),
                       "portrait": self.portrait(game)}
                if self._anim_key:
                    face.update(self.anim_for(face) or {})
                if self._studio:
                    face.update(self.studio_for(face) or {})
                return _drop_private(out)
            finally:
                self.job = None
                self._whole, self._anim_key, self._studio, self._partner_age = False, "", False, None

    def _pet_anim(self, letter, table, key):
        """One of a pet's body poses or animations (PET_STANCES, PET_ANIMS) for its letter, or None."""
        entry = next((x for x in table if x[0] == key), None)
        for pat in (entry[2] if entry else []):
            an = self._body_res(pat.format(l=letter) + "_anim", read_anim)
            if an and an.get("bones"):
                return an
        return None

    def pet_face(self, charfile, whole=False, stance="", anim="", studio=False):
        """A pet as the game saved it (7.75), for the 3D Faces view: its own meshes from its character file (the
        game bakes the breed's shape into them), painted with its coat (coat_layers), standing in the game's pose
        for it (or, in Whole body, the body pose asked for). The head is "face"; the body, ears, tail, eyes and
        teeth are solid parts and the fur cards and a tail's brush see-through ones, drawn as a hairstyle's strands
        are. anim (Whole body): the meshes at rest with their bone data and that animation's frames, as for a Sim.
        studio (Whole body, Studio's Scene): the meshes at rest with their bone data and the skeleton in the body
        pose's start (studio_json), for the page to pose, as sim_face's studio does; off, nothing changes.
        ValueError if it can't be made."""
        with self.__dict__.setdefault("_work", threading.Lock()):
            try:
                self.job = {"pct": 30, "text": "Reading the pet"}
                game = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(charfile)))))
                self.install.ready(discovery.downloads_of(game))
                res, age, species = {}, None, None
                for t, g, i, i2, off, size, comp in _package_index(charfile):
                    if t == T_AGED and age is None:
                        props = gz_props(read_res(charfile, off, size, comp))
                        age, species = props.get("age"), props.get("species")
                    elif t in (T_SHPE, T_GMDC, T_TXMT):
                        d = read_res(charfile, off, size, comp)
                        name = (_sgname(d) or "").split("!")[-1]   # (without its "#0x6f000677!" prefix)
                        if name:
                            res.setdefault((t, name), d)
                if species not in PET_SPECIES:
                    raise ValueError("This isn't a pet the tracker can show in 3D.")
                ages = sorted({int(m.group(1)) for (t, n) in res if t == T_SHPE for m in [re.match(r"age(\d+)_\d+_shpe$", n)] if m})
                want = PET_MESH_AGE.get(age)
                mage = want if want in ages else (ages[0] if ages else None)
                if mage is None:
                    raise ValueError("The game hasn't saved this pet's 3D shape yet.")
                self.job = {"pct": 60, "text": "Making the pet"}
                stage = {"age": "Pet", "face": None, "tex": None, "hair": {"more": []}, "body": {"parts": []}, "pet": PET_SPECIES[species]}
                letter = pet_letter(species, age)
                sk = self._body_res(letter + "uskel_cres", read_skeleton)
                played = self._pet_anim(letter, PET_ANIMS, anim) if sk and whole and anim else None
                studio = bool(studio and sk and whole and not played)
                bones = None
                if sk and not played:
                    used = stance if whole and stance in PET_STANCE_KEYS and self._pet_anim(letter, PET_STANCES, stance) else "stand"
                    pose = self._pet_anim(letter, PET_STANCES, used)
                    if pose:
                        try:
                            bones = pose_skeleton(sk, pose, 0.0)
                        except (KeyError, ValueError, ZeroDivisionError) as e:
                            log.info("3D faces: a pet's pose %s can't be used: %s", used, e)
                    if whole and bones:
                        stage["stance"] = used
                        stage["stances"] = [k for k in PET_STANCE_KEYS if self._pet_anim(letter, PET_STANCES, k)]
                    if studio and bones:   # (Studio: the skeleton in the pose, the meshes at rest for the page to pose)
                        local = {}
                        pose_skeleton(sk, pose, 0.0, None, local)
                        stage["studio"] = studio_json(sk, local)
                        bones = None
                    elif studio:
                        studio = False
                if sk and whole:
                    stage["anims"] = [k for k in PET_ANIM_KEYS if self._pet_anim(letter, PET_ANIMS, k)]
                if played:
                    entry = next((e for e in PET_ANIMS if e[0] == anim), None)
                    stage["anim"] = anim_frames(sk, played, loop=any(clip_loops(n) for n in entry[2]) if entry else True)
                for (t, name) in sorted(k for k in res if k[0] == T_SHPE and k[1].startswith("age%d_" % mage)):
                    sd = res[(t, name)]
                    texts = [x.decode("latin1").lower() for x in re.findall(rb"[\x20-\x7e]{4,}", sd)]
                    node = next((x.split("!")[-1] for x in texts if x.endswith("_gmnd") and "lod" not in x), None)
                    md = res.get((T_GMDC, node[:-5] + "_gmdc")) if node else None
                    if not md:
                        continue
                    mats = {}
                    for x in texts:
                        m = re.fullmatch(r"([a-z0-9_]+)!([a-z0-9_]+_cmpm)", x)
                        if m:
                            mats[m.group(1)] = res.get((T_TXMT, m.group(2) + "_txmt"))
                    mesh = Mesh(md)
                    if not mesh.v or not mesh.uv:
                        continue
                    mesh.pet = True   # (its own skeleton's bone numbers: held_hair leaves them be)
                    V, Nm = (pose_mesh(mesh, mesh.v, mesh.n, bones) if bones else (mesh.v, mesh.n))
                    by_group, at = {}, 0
                    for gname, n in zip(mesh.groups, mesh.group_sizes):
                        by_group.setdefault(gname.lower(), []).extend(mesh.t[at:at + n])
                        at += n
                    for gname, tris in by_group.items():
                        mat = mats.get(gname)
                        if not mat or not tris:
                            continue
                        props = _txmt_props(mat)
                        layers, alpha = coat_layers(props)
                        if not layers:
                            continue
                        tex = {"coat": [[self._coat_tex(a), self._coat_tex(b) if b else None, c] for a, b, c in layers],
                               "alpha": self._coat_tex(alpha) if alpha and _txmt_blended(mat) else None}
                        if not tex["coat"][0][0]:
                            continue
                        used = sorted({j for tr in tris for j in tr})
                        new = {j: k for k, j in enumerate(used)}
                        nor = [Nm[j] for j in used] if len(Nm) == len(V) else None
                        piece = mesh_json([V[j] for j in used], [mesh.uv[j] for j in used], [(new[a], new[b], new[c]) for a, b, c in tris], nor)
                        if played or studio:
                            piece["rig"] = skin_json(mesh, used)
                        if studio and gname == "face" and stage["face"] is None:   # (Studio 0.82: its blend shapes, for its face in interactions)
                            got = pet_morphs(mesh)
                            if got:
                                piece["morph"] = _morph_points(got, used)
                        if gname == "face" and stage["face"] is None:
                            stage["face"], stage["tex"] = piece, tex
                        elif tex["alpha"]:
                            stage["hair"]["more"].append({"mesh": dict(piece, solid=0), "tex": tex})
                        else:
                            stage["body"]["parts"].append({"mesh": piece, "tex": tex})
                if stage["face"] is None:
                    raise ValueError("The tracker couldn't make this pet in 3D: its saved head couldn't be read.")
                if not stage["hair"]["more"]:
                    stage["hair"] = None
                return {"face": stage, "outfit": "everyday", "expressions": {}, "poses": [], "portrait": self.portrait(game), "pet": True}
            finally:
                self.job = None

    def _coat_tex(self, name):
        """A picture id for one of a coat's game pictures (coat_layers), or None if the install hasn't got it."""
        tid = self._tid("t", name)
        return tid if self._png(tid, lambda: self.tex.raw(name, TEXTURE_SIZE)) else None

    # -- furniture (7.77): the game's own pieces in the photo studio
    OBJECTS_FORMAT = 3   # raise when what _objects keeps changes: a saved index is then made again (2: LIFOs kept;
    # 3: scene graphs read far enough to find their names, Studio 1.05)
    # (with the LIFOs, pieces' pictures are their full size: their ids start "ob-", not the old "o-", so a browser
    # doesn't keep showing the small copies it was sent before for the day it may keep them)

    def _objects(self):
        """{kind: {name: (package, offset, size, compressed)}} of the scene-graph resources in the game's Objects
        packages ("cres", "shpe", "gmnd", "gmdc", "txmt", "txtr"), found once (about 4 seconds). 7.80: saved in the
        data folder (objects_file) with each package's size and time, so later runs don't read them again; it's
        made again when any of them changes, or one is added or gone."""
        if self.__dict__.get("_objidx") is None:
            # (a texture's bigger sizes are often LIFOs beside its TXTR, named "<texture><level>_lifo": kept with the
            # TXTRs, or every piece is drawn at the small size its TXTR holds itself)
            kinds = {T_CRES: "cres", T_SHPE: "shpe", T_GMND: "gmnd", T_GMDC: "gmdc", T_TXMT: "txmt", T_TXTR: "txtr", T_LIFO: "txtr"}
            out = {v: {} for v in kinds.values()}
            idx = self.install.idx
            pkgs = [p for p in idx["pkgs"][:idx.get("cc_from", len(idx["pkgs"]))] if re.match(r"objects\d+\.package$", os.path.basename(p).lower())]
            sig = [self.OBJECTS_FORMAT, Install._sig(pkgs)]
            path = self.__dict__.get("objects_file")
            try:
                with open(path, encoding="utf-8") as f:
                    saved = json.load(f)
                if isinstance(saved, dict) and saved.get("sig") == sig and set(saved.get("index") or {}) == set(kinds.values()):
                    def entry(v):   # (a damaged file: anything but a package's place in the list is refused, and it's read again)
                        if type(v[0]) is not int or not 0 <= v[0] < len(pkgs) or len(v) != 4:
                            raise ValueError("bad entry")
                        return (pkgs[v[0]],) + tuple(v[1:])
                    self._objidx = {k: {n: entry(v) for n, v in d.items()} for k, d in saved["index"].items()}
                    return self._objidx
            except (OSError, ValueError, TypeError, AttributeError, IndexError):
                pass   # (none yet, or damaged: read again)
            for p in pkgs:
                try:
                    with safefile.open_shared(p) as fh:
                        total = os.fstat(fh.fileno()).st_size
                        for t, g, i, i2, off, size, comp in _package_index(p):
                            kind = kinds.get(t)
                            if not kind or size > 32 << 20:
                                continue
                            # (a scene graph lists its blocks' kinds before its name, 4 bytes each: every
                            # double bed has 127 and the baby carrier more, so 300 bytes missed 94 of them)
                            name = _sgname(_read_from(fh, off, size, comp, limit=2400 if kind == "cres" else 300, total=total))
                            if name:
                                out[kind].setdefault(name.split("!")[-1], (p, off, size, comp))
                except (OSError, ValueError, struct.error):
                    continue
            self._objidx = out
            if path and pkgs:
                try:
                    at = {p: k for k, p in enumerate(pkgs)}   # (each package by its place in sig: a third of the size)
                    safefile.write_json(path, {"sig": sig, "index": {k: {n: [at[v[0]]] + list(v[1:]) for n, v in d.items()} for k, d in out.items()}})
                except OSError as e:
                    log.info("3D furniture: the index couldn't be saved: %s", e)
        return self._objidx

    def _obj_res(self, kind, name):
        loc = self._objects()[kind].get(name)
        try:
            return read_res(*loc) if loc else None
        except (OSError, ValueError):
            return None

    def object_nodes(self, base):
        """(Studio 1.05, C) object_nodes of a piece by the name its files start with: its own scene graph
        ("<base>_cres"), else any other of its graphs but the catalogue pictures'. Cached; {} if there's none."""
        cache = self.__dict__.setdefault("_objnodes", {})
        if base not in cache:
            cres = self._objects()["cres"]
            d = self._obj_res("cres", base + "_cres") if base + "_cres" in cres else None
            got = object_nodes(d) if d else {}
            if not got:   # (no graph of its own name: another of its graphs, but not the catalogue pictures')
                for n in sorted(n for n in cres if n.startswith(base + "_") and n != base + "_cres" and "thumbnail" not in n):
                    d = self._obj_res("cres", n)
                    got = object_nodes(d) if d else {}
                    if got:
                        break
            while len(cache) >= 600:
                cache.pop(next(iter(cache)))
            cache[base] = got
        return cache[base]

    def object_stage(self, key, model=None):
        """One of OBJECTS as the page draws it: {"body": {"parts": [{"mesh", "tex"}]} (one per material, its
        shadows left out), "hair": see-through parts or None, "slots": [[x, y, z, turn]] where Sims sit or lie,
        "use": OBJECTS' fourth value, "label"}, in the piece's own space; None if it can't be had. model (Studio):
        another of the game's pieces of the same kind, by the name its shapes start with (the caller checks it is
        one); then "model" is in the answer too. Without it, nothing changes."""
        entry = next((o for o in OBJECTS if o[0] == key), None)
        if not entry:
            return None
        cache = self.__dict__.setdefault("_objstages", {})
        ck = key if model is None else (key, model)
        if ck in cache and textures_kept(self, cache[ck]):
            return cache[ck]
        _, label, base, use = entry
        if model is not None:
            base = model
        objs = self._objects()
        parts, more = [], []
        nodes = Planner.object_nodes(self, base)   # (as Planner's own: Studio's Downloads view passes itself)
        for sname in shapes_drawn(self, base):
            sd = self._obj_res("shpe", sname)
            texts = _sg_texts(sd or b"")
            node = next((x for x in texts if x.endswith("_gmnd") and "lod" not in x), None)
            gname_ = node.split("!")[-1][:-5] + "_gmdc" if node else None
            md = self._obj_res("gmdc", gname_) if node else None
            if not md:
                continue
            k = texts.index(node) + 1
            mats = {}
            while k + 1 < len(texts):   # then (mesh group, material) pairs
                group, mat = texts[k], texts[k + 1]
                k += 2
                if "shadow" in group or "shadow" in mat or "opacity" in mat:
                    continue
                md2 = self._obj_res("txmt", mat + "_txmt")
                tex = _txmt_texture(md2) if md2 else None
                if tex:
                    mats[group] = (tex, _txmt_blended(md2), _txmt_alpha_test(md2), _txmt_clamped(md2), _txmt_both(md2))
            try:
                mesh = Mesh(md)
            except (ValueError, struct.error, IndexError):
                continue
            if not mesh.v or not mesh.uv:
                continue
            mv, mn = on_joint(mesh, nodes, mesh_joint(base, gname_))   # (a mesh with no joints: on its node)
            at = 0
            for gname, n in zip(mesh.groups, mesh.group_sizes):
                tris = mesh.t[at:at + n]
                at += n
                mat = mats.get(gname.lower())
                if not mat or not tris:
                    continue
                tid = self._tid("ob", mat[0])
                if not self._png(tid, lambda name=mat[0]: self.tex._load(name, TEXTURE_SIZE, decode=False, get=lambda key: self._obj_res("txtr", key))):
                    continue
                used = sorted({j for t in tris for j in t})
                if used[-1] >= min(len(mv), len(mesh.uv)):
                    continue   # (1.05: a mesh in pieces whose corners this reader can't match up, as the lots skip)
                new = {j: i for i, j in enumerate(used)}
                nor = [mn[j] for j in used] if len(mn) == len(mv) else None
                piece = mesh_json([mv[j] for j in used], [mesh.uv[j] for j in used], [(new[a], new[b], new[c]) for a, b, c in tris], nor)
                if mat[1]:
                    more.append({"mesh": dict(piece, solid=0, **({"tested": [[0, len(tris) * 3, mat[2]]]} if mat[2] else {})), "tex": tid})
                else:
                    parts.append({"mesh": dict(piece, **cut_at(mat[2], mat[4]), **_run_on(mat[3], [mesh.uv[j] for j in used])), "tex": tid})
        if not parts and not more:
            cache[ck] = None
            return None
        slots = {}
        if use != "bed":   # (a bed's own places are in "lie" below; its "slots" stay the measured ones the page uses)
            for cname in (n for n in objs["cres"] if n.startswith(base + "_")):
                slots.update(object_slots(self._obj_res("cres", cname) or b""))
        out = {"body": {"parts": parts}, "hair": {"more": more} if more else None, "use": use, "label": label, "item": key,
               "slots": [[round(t[0], 4), round(t[1], 4), round(t[2], 4), round(2 * math.atan2(q[2], q[3]), 4)]
                         for _, (t, q) in sorted(slots.items(), key=lambda kv: int(kv[0].split("_")[1]))]}
        out.update(object_places(nodes, use))
        if use == "crib":   # (Studio 1.04, part D, R5: a baby lies at the crib's slot_crib_0, 0.5 m up in every crib)
            out["slots"] = [[round(c, 4) for c in p] for n, p in sorted((out.get("points") or {}).items()) if re.fullmatch(r"slot_crib_\d+", n)]
        if use == "tub":   # (Studio 1.05) a hot tub's four corner seats, slot0-3_grip, each turned to face the middle
            grips = sorted((int(m.group(1)), v) for n, v in (out.get("points") or {}).items() for m in [re.fullmatch(r"slot(\d)_grip", n)] if m)
            out["slots"] = [list(v) for _, v in grips]
        if model is not None:
            out["model"] = model
        if use == "sit":
            # The sitting animation's Sim stands 0.18 m further forward than a living-room seat's slot: there its
            # back meets the cushions (checked on the sofa and armchair: the back cushions start 0.13 m behind the
            # slot, a seated Sim's back 0.1 m behind its spine)
            out["slots"] = [[round(x - 0.18 * math.sin(t), 4), round(y + 0.18 * math.cos(t), 4), z, t] for x, y, z, t in out["slots"]]
        if not out["slots"] and use in ("bed", "dine"):
            pts = [c for part in parts for c in struct.unpack("<%df" % (len(base64.b64decode(part["mesh"]["pos"])) // 4), base64.b64decode(part["mesh"]["pos"]))]
            xs, ys = pts[0::3], pts[1::3]
            if use == "dine":
                out["slots"] = [[0.0, 0.0, 0.0, 0.0]]
            else:
                # A bed's headboard is at its back (-y, as a sofa's is) and its foot at the front; a Sim lies along
                # the animation's x, head first, about 0.32 m from where it stands, so it stands 0.77 m from the
                # headboard, turned to face the foot; a double bed has room for two side by side.
                cx, y0 = (min(xs) + max(xs)) / 2, min(ys)
                across = [cx - 0.33, cx + 0.33] if max(xs) - min(xs) > 1.3 else [cx]
                y = y0 + 0.77
                out["slots"] = [[round(x, 4), round(y, 4), 0.0, round(math.pi / 2, 4)] for x in across]
        cache[ck] = out
        return out

    def studio_for(self, entry):
        """{"studio": skeleton in its start pose (studio_json)} for one face in the photo studio: the body pose asked
        for (else Standing), or {} if there's none to be had."""
        who = entry.get("_who")
        if not who:
            return {}
        pose = self._stance(*who, self.__dict__.get("_stance_key") or "stand", self.__dict__.get("_partner_age")) or self._stance(*who, "stand")
        made = getattr(pose, "made", None)
        if not made:
            return {}
        sk, an, tick = made
        local = {}
        pose_skeleton(sk, an, tick, self.__dict__.get("_head_turns"), local)
        out = {"studio": studio_json(sk, local)}
        if self.__dict__.get("_no_lists"):   # (8.38: a Sim only looked at, as in the photo window)
            return out
        out.update(self._sim_lists(*who))
        return out

    LISTS_FORMAT = 1   # raise it when what plays is judged another way (anim_plays, _stance)

    def _sim_lists(self, age, sex):
        """(8.38) {"pairs", "couples", "object_poses"} for one age and sex (see studio_for). Each of the game's
        animations is played through to see that it fits, 10 to 20 seconds for an adult, so what's found is kept in the
        data folder (lists_file) with the size and time of the game's packages it was read from, and made again when one
        changes. self.job says how far it has got."""
        kept = self.__dict__.setdefault("_simlists", {})
        if (age, sex) in kept:
            return kept[age, sex]
        path, sig, saved = self.__dict__.get("lists_file"), None, {}
        pkgs = sorted({v[0] for v in self._body_files().values()}) if path and self.install.idx else []
        if pkgs:
            words = hashlib.sha256(repr((PAIRS, PAIR_ANIMS, COUPLE_POSES, COUPLE_STANCES, OBJECT_POSES)).encode()).hexdigest()
            sig = [self.LISTS_FORMAT, words, Install._sig(pkgs)]
            try:
                with open(path, encoding="utf-8") as f:
                    got = json.load(f)
                if isinstance(got, dict) and got.get("sig") == sig and isinstance(got.get("lists"), dict):
                    saved = got["lists"]
            except (OSError, ValueError):
                pass
        key = "%s|%s" % (age, sex)
        if isinstance(saved.get(key), dict):
            kept[age, sex] = saved[key]
            return saved[key]
        job = self.__dict__.get("job")
        try:
            out, whole = self._make_sim_lists(age, sex, job)
        finally:
            self.job = {**job, "pct": max(job.get("pct") or 0, (self.job or {}).get("pct") or 0)} if job else job   # (the bar never goes back)
        kept[age, sex] = out
        if pkgs and whole:   # (one that failed is tried again next time)
            try:
                safefile.write_json(path, {"sig": sig, "lists": {**saved, key: out}})
            except OSError as e:
                log.info("3D faces: what Sims can do together couldn't be kept: %s", e)
        return out

    def _make_sim_lists(self, age, sex, job):
        """(_sim_lists' lists, whether every one could be made), worked out from the game's animations."""
        out, whole = {}, True
        at, total = 0, (2 * len(PAIRS) + 2 * len(COUPLE_POSES) if age in (2, 3, 4) else 0) + len(OBJECT_POSES)
        start = (job or {}).get("pct") or 0

        def tick(x):
            nonlocal at
            at += 1
            if job:
                self.job = {"pct": round(start + (99 - start) * at / total), "text": "Checking which animations fit them (only the first time)"}
            return x
        if age in (2, 3, 4):   # (7.76) what this Sim can do with another: each pair's halves and couple poses it plays
            try:
                out["pairs"] = [[k, lab, dist, "".join(r for r in "ab" if tick(self._anim(age, sex, "pair-%s-%s" % (k, r))))]
                                for k, lab, dist, *_ in PAIRS]
                out["couples"] = [[k, lab, "".join(r for r in "ab" if tick(self._stance(age, sex, "c-%s-%s" % (k, r))))] for k, lab in COUPLE_POSES]
            except Exception as e:  # noqa: BLE001 - the studio still opens for posing without them
                log.info("3D faces: two Sims' animations can't be listed: %s", e)
                out.pop("pairs", None)
                whole = False
        if age in (0, 1, 2, 3, 4):   # (Studio 1.04, part D) the furniture poses the game has for this age: children's
            try:                     # own sitting, dining and relaxing in bed, a toddler's relaxing (before, teens up only)
                out["object_poses"] = [[k, lab, use] for k, lab, use, _ in OBJECT_POSES if tick(self._stance(age, sex, k))]
            except Exception as e:  # noqa: BLE001 - the studio still opens for posing without them
                log.info("3D faces: the furniture poses can't be listed: %s", e)
                whole = False
        return out, whole

    def anim_for(self, entry):
        """{"anim": frames} for one face (its age and sex as _pose_turns noted them), or {} if it can't play."""
        who = entry.get("_who")
        got = self._anim(*who, self._anim_key) if who else None
        entry = next((e for e in ANIMS if e[0] == self._anim_key), None)
        return {"anim": anim_frames(*got, loop=any(clip_loops(n) for n in entry[2]) if entry else True)} if got else {}

    def with_anim(self, out, only):
        """A family reply cut down to the one face being animated ("p0", "p1", "k<n>", "t<n>"; the others None, in
        their places) with that animation's frames. ValueError for anything else."""
        m = re.fullmatch(r"([pkt])(\d{1,2})", only or "")
        if not m:
            raise ValueError("bad face")
        kind, i = m.group(1), int(m.group(2))
        lists = {"p": out.get("parents") or [], "k": out.get("stages") or [], "t": (out.get("twin") or {}).get("stages") or []}
        for k, lst in lists.items():
            for j in range(len(lst)):
                if lst[j] is not None and (k, j) == (kind, i):
                    lst[j].update(self.anim_for(lst[j]))
                elif lst[j] is not None:
                    lst[j] = None
        return _drop_private(out)

    def _load_parent(self, f, genes, rig):
        if isinstance(f, dict):   # (a parent record already made: a Studio photo Sim's)
            return f
        try:
            return self.parent(f, rig)
        except ValueError:
            if genes.get("no_genes"):   # an Unsavory Charlatan: passes on no genes, so their face isn't needed
                return {"sex": character_sex(f) or "m", "shapes": None, "fit": None, "own": None, "tex": None,
                        "style": None, "outfits": {}, "outfits_by_age": {}, "skin_guid": "", "no_face": True}
            raise

    def _children(self, file_a, file_b, genes_a, genes_b, seed, sex, style, outfit="everyday", oseed=0, carrier=None,
                  pin="", twins=False, copy_of=None, game=None):
        """One possible child of two Sims (two with twins=True), the game's way (see ts2gen/genetics.py):
        - parent 1 is the Sim who carries the baby (the woman; with two men, `carrier` "a" or "b": an alien
          pregnancy); a parent who passes on no genes (an Unsavory Charlatan) leaves the other as both parents;
        - the genes and face parts are drawn with the game's own dice and rules from a starting point (`seed`);
          the game's real starting point can't be known, so this is one possible baby, not a prediction;
        - the faces at every age are the game's own blend of the parents' stored faces (bit for bit for baby,
          toddler and child against a real birth);
        - `pin`: six of "1", "2" or "-" (nose, brow, mouth, eyes, jaw, ears) fixes those parts to parent 1 or 2;
        - `copy_of` (character file, genes) of the couple's eldest child: First-Born mode. Without a First-Born
          Syndrome fix the game's genetics dice restart at every load, so the first baby of a play session repeats
          that child's genes and face parts (only the sex is rolled again): shown from that child's own DNA and its
          stored faces, which the game keeps for both sexes."""
        from ts2gen import genetics as G
        self.job = {"pct": 2, "text": "Reading the game's 3D files"}
        # the custom content of this game: Downloads, beside the Neighborhoods folder the parents are in
        on_disk = [f for f in (file_a, file_b) if isinstance(f, str)]
        if on_disk:
            game = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(on_disk[0])))))
        self.install.ready(discovery.downloads_of(game))
        rig, rule_why = self.rig(game)
        catalog = genetics_catalog(self.install.idx)
        self.job = {"pct": 8, "text": "Reading the parents' faces"}
        A = self._load_parent(file_a, genes_a, rig)
        self.job = {"pct": 16, "text": "Reading the parents' faces"}
        B = self._load_parent(file_b, genes_b, rig)
        # parent 1 = the Sim who carries the baby; only parent 2's dominant face parts are favoured
        if A["sex"] == "m" and B["sex"] == "m":
            p1_is_a = carrier != "b"
        else:
            p1_is_a = not (A["sex"] != "f" and B["sex"] == "f")
        P1, P2 = ((A, genes_a, "A"), (B, genes_b, "B")) if p1_is_a else ((B, genes_b, "B"), (A, genes_a, "A"))
        same = os.path.normcase(file_a) == os.path.normcase(file_b) if len(on_disk) == 2 else file_a is file_b
        s1, s2, opposite = G.birth_parents(bool(P1[1].get("no_genes")), bool(P2[1].get("no_genes")), same)
        pick = {1: P1, 2: P2}
        slots = {1: pick[s1], 2: pick[s2]}
        single = None   # the game makes the baby from one parent alone: who, and why
        if s1 == s2:
            gone = P2 if s1 == 1 else P1
            single = {"on": True, "from": pick[s1][2], "why": "no_genes" if gone[1].get("no_genes") else "same"}
        if rig is None:
            raise ValueError(rule_why)
        if any(slots[k][0].get("no_face") for k in (1, 2)):
            raise ValueError("The game hasn't saved a face for this Sim.")
        db = self._hair_db()
        outfit = outfit if outfit in OUTFIT_CATS else "everyday"
        copy = None
        if copy_of:
            self.job = {"pct": 18, "text": "Reading their first child's face"}
            C = self.parent(copy_of[0], rig)
            if not C.get("shapes"):
                raise ValueError("The game hasn't saved this child's face shapes, so the copy can't be shown.")
            copy, twins = (C, copy_of[1]), False
        kids = []
        for k in range(2 if twins else 1):
            self.job = {"pct": 20 + 35 * k, "text": "Making the %s" % ("second twin" if k else "baby")}
            kids.append(self._one_child(seed + k, slots, opposite, sex if k == 0 else None, rig, catalog, style, outfit,
                                        oseed + k if oseed else 0, pin, db, A, B, 20 + 35 * k, 35 if twins else 70, copy))
        self.job = {"pct": 95, "text": "Adding the parents"}
        orng = random.Random(oseed or seed * 7 + 1)
        parents = [None if P.get("no_face") else self._parent_face(P, genes, seed, outfit, orng, rig)
                   for P, genes in ((A, genes_a), (B, genes_b))]
        out = dict(kids[0], parents=parents, outfit=outfit, styles=self.styles(kids[0]["sex"]),
                   expressions=self.expressions(), poses=sorted(self.head_poses()),
                   parent1=P1[2], single_parent=single or {"on": False}, first_born=bool(copy),
                   portrait=self.portrait(game),
                   weight_rule=rig.get("weightRule"), weight_rule_why=rule_why,
                   assumptions=["Parent 1 is the Sim who carries the baby (the mother; in an alien pregnancy, the man who was abducted).",
                                "The game's dice can't be read from a save, so this is one possible baby, made with the game's own rules."])
        if twins and len(kids) > 1:
            out["twin"] = kids[1]
        return out

    def _one_child(self, seed, slots, opposite, sex_choice, rig, catalog, style, outfit, oseed, pin, db, A, B, pct0, pct_span,
                   copy=None):
        from ts2gen import genetics as G
        from ts2gen.reference import ci_find
        (Q1, g1, w1), (Q2, g2, w2) = slots[1], slots[2]
        srnd = random.Random(seed ^ 0x5EED)    # its own dice: choosing a sex never changes the colours or face
        if opposite and not copy:
            sex = "m" if slots[opposite][0]["sex"] == "f" else "f"
        elif sex_choice in ("m", "f"):
            sex = sex_choice
        else:
            sex = srnd.choice("mf")
        sex01 = 1 if sex == "f" else 0

        def dna(g):
            out = {}
            for k, v in (g.get("raw") or {}).items():
                if str(k).isdigit() and isinstance(v, list) and len(v) == 2:
                    out[int(k)] = [str(v[0] or ""), str(v[1] or "")]
            return out
        d1, d2 = dna(g1), dna(g2)
        if copy:   # First-Born mode: the eldest child's own genes (its face parts are in its stored faces)
            baby = {str(k): v for k, v in dna(copy[1]).items()}
            from1 = {r: True for r in G.REGION_TABLE}
        else:
            sim = G.simulate(seed & 0xFFFFFFFF, d1, d2, catalog=catalog)
            baby, from1 = sim["dna"], dict(sim["from_parent1"])
        pinned = False
        for i, r in enumerate(G.REGION_TABLE if not copy else ()):
            if pin and len(pin) == 6 and pin[i] in "12":
                from1[r] = pin[i] == "1"; pinned = True
        dom1, dom2 = (d1.get(5) or [""])[0], (d2.get(5) or [""])[0]
        if pinned:   # a part is the baby's dominant one when the parent it came from had it dominant
            cur = baby.get("5") or ["", ""]
            baby["5"] = ["".join(r + "," for r in G.REGION_TABLE
                                 if (ci_find(dom1, r) >= 0 if from1[r] else ci_find(dom2, r) >= 0)), cur[1]]
        items = {k: {it["id"].lower(): it for it in v} for k, v in catalog.items()}
        item = lambda kind, gid: items[kind].get((gid or "").lower())
        name = lambda kind, gid, dflt: (item(kind, gid) or {}).get("name") or ("Custom" if gid else dflt)
        hair = baby.get("1") or ["", ""]
        eyes = baby.get("3") or ["", ""]
        shown = (baby.get("6") or [""])[0]
        custom = {}
        hair_name = name("hair", hair[0], "Brown")
        colour = {"Black": "black", "Brown": "brown", "Blond": "blond", "Red": "red", "Grey": "grey"}.get(hair_name)
        if not colour:
            colour, custom["hair"] = "brown", True     # a custom colour: drawn brown
        eye_name = name("eye", eyes[0], "Dark Brown")
        eye_tex = EYE_TEX.get(eye_name)
        if not eye_tex:
            eye_tex, custom["eyes"] = "dkbrown", True
        sk = item("skin", shown)
        skin_name = (sk or {}).get("name") or ("Custom" if shown else "Medium")
        m = re.fullmatch(r"0000000([1-4])-0000-0000-0000-000000000000", (shown or "").lower())
        if m:
            tone = int(m.group(1))
        else:
            if shown:
                custom["skin"] = True
            g = (sk or {}).get("genetic") or 0.0
            tone = min((1, 2, 3, 4), key=lambda t: abs((0.1, 0.3, 0.6, 0.9)[t - 1] - g)) if g > 0 else 2
            for P in (Q1, Q2):   # a parent's own custom skin: their face skin's tone
                if shown and P.get("skin_guid") == shown.lower() and P.get("tex") and re.match(r"[a-z]{2}face-s\d", bare(P["tex"][0])):
                    tone = min(4, int(bare(P["tex"][0]).split("-s")[1][0]))
        brow = random.Random(seed ^ 0xB80).choice(BROW_STYLES)   # the game's brow style isn't inherited
        need = [a for a, _ in DRAWN_STAGES]   # no baby picture: every newborn has the same plain baby head
        f1 = {(a, sex01): self._shape(Q1, a, sex01, rig) for a in need}
        f2 = {(a, sex01): self._shape(Q2, a, sex01, rig) for a in need}
        if copy:
            faces = {a: copy[0]["shapes"][(a, sex01)] for a in need if (a, sex01) in copy[0]["shapes"]}
            logs = {}
        else:
            faces, logs = G.child_faces(rig, {k: v for k, v in f1.items() if v}, {k: v for k, v in f2.items() if v}, from1, sex01,
                                        ages=tuple(need))
        prefer = db["by_stem"].get(style) if style else (A["style"] if A["sex"] == sex else B["style"] if B["sex"] == sex else None)
        plan = self.hair_plan(sex, colour if colour != "grey" else "brown", prefer, srnd)
        orng = random.Random(oseed or seed * 7 + 1)   # its own roll, so new outfits keep the same child
        stages = []
        for k, (age, label) in enumerate(DRAWN_STAGES):
            self.job = {"pct": pct0 + round(pct_span * k / len(DRAWN_STAGES)), "text": "Making the %s" % label.lower()}
            href = rig["heads"].get((age, sex)) if rig.get("heads") else self.model.head(age, sex)
            V = faces.get(age)
            if not href or V is None or len(V) != len(href.v):
                continue
            V = [list(v) for v in V]
            fp = HEAD_PFX[age] if age in (0, 1) else HEAD_PFX[age] + sex
            fp = "af" if fp == "tf" else fp       # the game has no teen-girl skin; it uses the adult one
            hcol = "grey" if age == 4 else colour
            names = ["%sface-s%d" % (fp, tone), "uuface-eye-" + eye_tex, "uuface-brow%s-%s" % (brow, hcol)]
            pose_info = {}
            self._turns = self._pose_turns(age, sex, pose_info)   # (Whole body: this age's body pose)
            N = face_normals(href, V, self._keep_normals(rig, age, sex01))
            try:
                Vp, Np = turn_head(href, V, N, self.__dict__.get("_turns"))
            except Exception:  # noqa: BLE001 - a head without bone data: shown straight on
                Vp, Np = V, N
            try:
                morph = face_morphs(href, V, self.__dict__.get("_turns"))
            except Exception:  # noqa: BLE001
                morph = None
            stage = dict({"age": label, "face": dict(mesh_json(Vp, href.uv, href.t, Np), morph=morph),
                          "tex": self._layers(names), "hair": None}, **pose_info)
            if getattr(self._turns, "skin", False):   # (an animation: the face's bone data)
                stage["face"]["rig"] = skin_json(href)
            for part in plan.get(age, [])[:12]:
                try:
                    stage["hair"] = self._hair_entry(self.hair_names()[part], part, scalp=scalp_texture(age, sex, tone))
                except Exception:  # noqa: BLE001 - an odd hair part: the next one is tried
                    continue
                if stage["hair"]:
                    break
            choices = self.outfit_choices(age, sex, outfit) or self.outfit_choices(age, sex, "everyday")
            for okey in ([choices[orng.randrange(len(choices))]] if choices else []) + choices[:3]:
                try:
                    stage["body"] = self.body(okey, age, sex, tone, href)
                except Exception:  # noqa: BLE001 - an outfit that can't be drawn: the next one is tried
                    stage["body"] = None
                if stage["body"]:
                    break
            stages.append(stage)
        if self.__dict__.get("_whole"):
            self._turns = self.__dict__.get("_head_turns")
        # as a baby: every newborn has the same plain baby head in the game, so only its colours tell babies apart
        baby_look = {"skin": [skin_name, self._swatch("%sface-s%d" % (HEAD_PFX[5], tone))],
                     "eyes": [eye_name, self._swatch("uuface-eye-" + eye_tex, eye=True)]}
        who = {True: w1, False: w2}
        regions = {} if copy else {r: who[v] for r, v in from1.items()}
        if regions:
            regions["cheekbones"], regions["cheeks"] = regions["eyes"], regions["mouth"]
        carried = lambda kind, pair, dflt: name(kind, pair[1], dflt) if pair[1] and pair[1].lower() != pair[0].lower() else ""
        rng2 = baby.get("2") or ["", ""]
        return {"seed": seed, "sex": sex, "hair": hair_name, "eyes": eye_tex, "eye_name": eye_name, "skin": tone, "baby": baby_look,
                "skin_name": skin_name, "brow": brow, "custom": custom,
                "carries": {"hair": carried("hair", hair, ""), "eyes": carried("eye", eyes, "")},
                "style": db["label"].get(prefer) if style else None,
                "regions": regions, "region_slots": {} if copy else {r: 1 if v else 2 for r, v in from1.items()},
                "dominant": [r for r in (baby.get("5") or [""])[0].lower().split(",") if r],
                "dna": {"hair": [hair_name, name("hair", hair[1], "")], "eyes": [eye_name, name("eye", eyes[1], "")],
                        "skin": skin_name, "skin_range": [name("skin", rng2[0], ""), name("skin", rng2[1], "")]},
                "stages": stages, "log": {str(a): v for a, v in logs.items()}}

    def _swatch(self, name, eye=False):
        """"#rrggbb": the colour of a game texture, for a colour chip: a skin's average colour where it's solid, or
        an eye texture's iris. An eye texture also holds the eyelids and the white of the eye, the same in every
        eye colour, so the iris is where it differs from another eye colour's texture (dark brown's, or dark
        blue's for dark brown itself). None if the texture can't be had."""
        cache = self.__dict__.setdefault("_swatches", {})
        if (name, eye) not in cache:
            got = None
            try:
                t = self.tex.rgba(name, 128)
                if t:
                    px = t[2]
                    ref = None
                    if eye:
                        other = "uuface-eye-dkblue" if name.endswith("-dkbrown") else "uuface-eye-dkbrown"
                        r2 = self.tex.rgba(other, 128)
                        ref = r2[2] if r2 and r2[:2] == t[:2] else None
                    acc, n = [0.0, 0.0, 0.0], 0
                    for k in range(0, len(px), 4):
                        if px[k + 3] < 128:
                            continue
                        if ref is not None and sum(abs(px[k + c] - ref[k + c]) for c in range(3)) < 30:
                            continue   # the same in both: eyelid, white or pupil, not the iris
                        acc[0] += px[k]; acc[1] += px[k + 1]; acc[2] += px[k + 2]; n += 1
                    if n:
                        got = "#%02x%02x%02x" % tuple(round(c / n) for c in acc)
            except Exception as e:  # noqa: BLE001 - no chip colour: the page shows the name alone
                log.info("3D faces: no colour for %s: %s", name, e)
            cache[(name, eye)] = got
        return cache[(name, eye)]

    def _face_pieces(self, charfile, age):
        """A Sim's stored beard or moustache meshes for this life stage (stored_pieces), ready for the page like a
        hair's extra pieces ({"mesh", "tex", "beard": True}, one for each texture), each group drawn with its own
        material, turned with the head pose and carrying the face's expression shapes (the game's beards have
        them, so they move with a smile). Only the game's facial hair for people is drawn (its parts are named
        "<age><sex>face...": "amfacebeardfull-grey", "umfaceeyebrowswispy-red"); the accessories the game keeps
        the same way (glasses, whose lenses are untextured see-through grey, sunglasses, bracelets and necklaces,
        which hang on the arms and body the tracker poses its own way) are left out rather than drawn wrong, as
        is a piece with a group that has no texture."""
        out = []
        turns = self.__dict__.get("_turns")
        for mesh, by_group in stored_pieces(charfile).get(age, []):
            try:
                mats, tids, skip = {}, {}, set()
                for g in mesh.groups:
                    mat = by_group.get(g.lower())
                    if g.lower() not in by_group or (mat and _txmt_type(mat) == "Null"):   # a group the game doesn't draw
                        skip.add(g.lower())
                        continue
                    tname = self._texname(_txmt_texture(mat)) if mat and _txmt_texture(mat) else None
                    if not tname:
                        raise ValueError("group %s has no texture" % g)
                    if not re.match(r"[bpctyaeu][mfu]face", tname.split(":")[-1]):   # an accessory, or a pet's fur
                        raise ValueError("%s isn't facial hair" % tname)
                    if tname not in tids:
                        tids[tname] = self._tid("h", tname)
                        if not self._png(tids[tname], lambda t=tname: self.tex.raw(t, TEXTURE_SIZE)):
                            raise ValueError("no texture %s" % tname)
                    # simHairFlag counts only in the game's Sim materials (a moustache's "SimStandardMaterial");
                    # a full beard's "StandardMaterial" blends like other plain materials (see _txmt_kind)
                    kind = _txmt_kind(mat)
                    sim_hair = _txmt_sim_hair(mat) and _txmt_blended(mat) and not kind
                    test = 61 if sim_hair else _txmt_alpha_test(mat)   # the game's sim hair always cuts at 60
                    mats[g.lower()] = (tname, _txmt_blended(mat), test, sim_hair, kind)
                if not mats:
                    continue
                first = next(mats[g.lower()][0] for g in mesh.groups if g.lower() in mats)
                main = hair_json(mesh, turns, mats, first, skip)
                morph = face_morphs(mesh, mesh.v, turns)
                for tname, piece in [(first, main)] + main.pop("more", []):
                    if not piece["tri"]:
                        continue
                    piece.pop("after", None)   # (a beard is drawn before the hair, all of it)
                    if morph:
                        piece["morph"] = morph
                    out.append({"mesh": piece, "tex": tids[tname], "beard": True})
            except Exception as e:  # noqa: BLE001 - an odd piece (glasses, custom content) is left out, the face still shows
                log.info("3D faces: %s: a piece on the face isn't drawn: %s", os.path.basename(charfile), e)
        return out

    def _parent_face(self, P, genes, seed, outfit="everyday", orng=None, rig=None, age=None, other_age=False, others=None):
        """A parent's own face as the game stored it for their age (an elder's elder face), skin, eyes, brows and
        hairstyle, to show beside the children. None if it can't be made. age (the 3D faces view, 7.74): the Sim's
        own life stage (0 toddler ... 4 elder, 5 baby), drawn from their stored face shapes and saved face for it.
        others (plan 254, Other outfits): how many times it's been pressed. The game's outfits of that kind in turn, then
        their own again. Without it their own saved outfit comes first. "outfit_note" says what couldn't be as asked."""
        try:
            sex = P["sex"]
            if other_age and age in (0, 1, 2, 3, 4, 5):   # (Studio) their own colouring at an age the game hasn't saved a face for
                fs = P.get("faces") or {}
                names = list(fs.get(age) or (fs.get(7) if age == 3 else None) or other_age_face(P, genes, age))   # (7: a young adult's saved face)
            elif age is not None and age not in (3, 4):
                skin0 = "%sface-s3" % (HEAD_PFX[age] if age in (0, 1, 5) else "af" if sex == "f" else "tm")
                names = list((P.get("faces") or {}).get(age) or [skin0, "uuface-eye-dkbrown", "uuface-browcombed-brown"])
            else:
                names = list(P["tex"] or ["a%sface-s3" % sex, "uuface-eye-dkbrown", "uuface-browcombed-brown"])
                # an elder's saved face is the elder one (wrinkled skin, grey brows): grey hair to match, as in the game
                age = 4 if bare(names[0])[:2] in ("ef", "em") else 3
            pose_info = {}
            self._turns = self._pose_turns(age, sex, pose_info)   # (Whole body: their body pose)
            href = (rig or {}).get("heads", {}).get((age, sex)) or self.model.head(age, sex)
            V = self._shape(P, age, 1 if sex == "f" else 0, rig) if rig else None
            if (not V or len(V) != len(href.v)) and age not in (3, 4):   # a younger Sim without stored shapes: the plain head
                href = self.model.head(age, sex) or href
                V = [list(v) for v in href.v]
            if not V or len(V) != len(href.v):
                href = self.model.head(3, sex)
                own = P.get("own")
                off = own if own and len(own) == len(href.v) else self.model.project(P["fit"], 3, sex) if P.get("fit") else None
                V = place(href, off) if off and len(off) == len(href.v) else [list(v) for v in href.v]
            V = [list(v) for v in V]
            N, shown = None, None
            # The game keeps the face it shows for the Sim's age in their file: drawn as it is (points and normals)
            # when it's the same face as their stored shapes (they differ by up to 0.1 mm, the shapes' rounding).
            # A face from an age they've since left differs more and isn't used.
            for a in ((3, 7) if age == 3 else (age,)) if P.get("file") else ():
                m = stored_faces(P["file"]).get(a)
                if m and len(m.v) == len(V) and len(m.n) == len(V) and \
                        max(abs(x - y) for p, q in zip(m.v, V) for x, y in zip(p, q)) < 1e-4:
                    V, N, shown = [list(v) for v in m.v], [list(n) for n in m.n], a
                    break
            if N is None:
                N = face_normals(href, V, self._keep_normals(rig, age, 1 if sex == "f" else 0))
            Vp, Np = turn_head(href, V, N, self.__dict__.get("_turns"))
            entry = {"age": "Parent", "face": dict(mesh_json(Vp, href.uv, href.t, Np), morph=face_morphs(href, V, self.__dict__.get("_turns"))),
                     "tex": self._layers(names), "hair": None}
            if getattr(self._turns, "skin", False):   # (an animation: the face's bone data)
                entry["face"]["rig"] = skin_json(href)
            colour = {"Black": "black", "Brown": "brown", "Blond": "blond", "Red": "red"}.get((genes.get("hair") or ["Brown"])[0], "brown")
            # the outfits saved for the life stage shown (an elder's saved face is shown with their elder clothes)
            want = AGE_BITS.get(age, 8 | 64)
            own = next((v for a, v in (P.get("outfits_by_age") or {}).items() if a & want and v), None) or P.get("outfits") or {}
            if other_age:   # (Studio) nothing saved for that age: the game's own clothes and hair for it, never their current ones
                own = next((v for a, v in (P.get("outfits_by_age") or {}).items() if a & want and v), None) or {}
            # their own hair as the game saved it (custom hair too); else one of the game's in their colour
            saved = list(dict.fromkeys(t.get(1) for t in (own.get(OUTFIT_CATS.get(outfit, 1), {}), own.get(1, {})) if t.get(1)))
            if re.match(r"[a-z]{2}face-s\d", bare(names[0])):
                tone = int(bare(names[0]).split("-s")[1][0])
            else:   # a custom skin: the body skin of the game's tone nearest it, from their genes
                tone = SKIN_NUM.get((genes.get("skin") or ["Medium"])[0], 2)
            tries = [("own", k) for k in saved if k in self.install.idx["gzps"]]
            for k in saved:
                if k not in self.install.idx["gzps"]:
                    log.info("3D faces: %s: their own hair part %s isn't in the game or its Downloads folder",
                             os.path.basename(P.get("file") or ""), k)
            tries += [("plan", part) for part in self.hair_plan(sex, colour, P["style"], random.Random(seed)).get(age, [])[:12]]
            for how, part in tries:
                try:
                    hair = self._hair_entry(part if how == "own" else self.hair_names()[part],
                                            self.install.idx["gzps"][part][0] if how == "own" else part,
                                            scalp=scalp_texture(age, sex, tone), own=how == "own")
                    if hair:
                        entry["hair"] = hair
                        break
                except Exception as e:  # noqa: BLE001 - an odd hair part (custom content): the next one is tried
                    log.info("3D faces: hair %s isn't drawn: %s", part, e)
                    continue
            # their own hairstyle was saved but couldn't be drawn (custom hair that's missing or can't be read):
            # the page says so beside the game's hairstyle shown instead
            if saved and not (entry["hair"] or {}).get("own"):
                entry["own_hair_missing"] = True
            # (Phase 5, P16) and when it isn't in the game or Downloads at all (missing custom content, as the Downloads
            # check's "Sims' missing custom content" finds it), the page says so under the face, with the way there
            missing = ["hair"] if saved and not (entry["hair"] or {}).get("own") and not any(k in self.install.idx["gzps"] for k in saved) else []
            # a full beard or moustache: a mesh the game keeps fitted to the face it shows (only with that face)
            for piece in self._face_pieces(P["file"], shown) if shown is not None else []:
                entry["hair"] = entry["hair"] or {"more": []}
                entry["hair"].setdefault("more", []).append(piece)
            # (Studio 0.70c) a photo Sim's glasses and jewellery, fitted to this face the game's way: P["extras"]
            # (href, V, age) gives them as hair pieces; nothing else has it
            for piece in P["extras"](href, V, age) if callable(P.get("extras")) else []:
                entry["hair"] = entry["hair"] or {"more": []}
                entry["hair"].setdefault("more", []).append(piece)
            tries = [own.get(OUTFIT_CATS.get(outfit, 1), {}), own.get(1, {})]
            # (0.72) their body as saved: fat, pregnant, fit (Body Flags, sent with the genes as "body")
            shape = body_shape((genes or {}).get("body") if not other_age else 0)   # (only at the age they are; see body_flags)
            if shape[1] and (own.get(MATERNITY) or {}).get(8):   # showing: the maternity outfit the game puts them in
                tries = [own[MATERNITY]] + tries
            keys = [t.get(8) or t.get(4) for t in tries if t]   # (0.72c: their own outfits, the maternity one included, before any made-up choice)
            theirs, kind = {k for k in keys if k}, own.get(OUTFIT_CATS.get(outfit, 1), {})
            choices = self.outfit_choices(age, sex, outfit) or self.outfit_choices(age, sex, "everyday")
            rng = orng or random.Random(seed)
            keys += [choices[rng.randrange(len(choices))]] if choices else []
            if others is not None:
                pool = [k for k in self.outfit_choices(age, sex, outfit) if k not in theirs]
                random.Random(len(pool)).shuffle(pool)   # (the same order each time, not every colour of one outfit in a row)
                at = others % (len(pool) + (1 if theirs else 0)) if pool else 0
                if at < len(pool):
                    keys = (pool[at:] + pool[:at])[:8] + keys
                if not pool:
                    entry["outfit_note"] = "no others"
            if age == 5 and self.__dict__.get("_studio"):   # (Studio 0.95) a baby's body: the game's one baby body, hidden from Create-a-Sim
                keys += [k for k, v in self.install.idx.get("outfits", {}).items() if v[0].startswith(BABY_BODY)][:1]
            for okey in keys:
                # (their own saved bottom with their own top, for the whole body)
                low = next((t.get(16) for t in tries if t and t.get(4) == okey and t.get(16)), None)
                entry["body"] = self.body(okey, age, sex, tone, href, P.get("skin_guid", ""), bottom=low,
                                          shape=shape if any(shape[:2]) or shape[2] else None) if okey else None
                if entry["body"]:
                    entry["body"]["own"] = okey in theirs
                    if okey in theirs and "outfit_note" not in entry and not shape[1] and outfit != "everyday":
                        day, mine = own.get(1) or {}, kind.get(8) or kind.get(4)   # (none saved of that kind, or the same clothes)
                        if not mine or all(kind.get(p) == day.get(p) for p in (4, 8, 16)):
                            entry["outfit_note"] = "same" if mine else "everyday"
                    break
            own_keys = list(theirs) if others is None else []   # (Phase 5, P16) their own outfit, missing from the game and Downloads
            if own_keys and not (entry.get("body") or {}).get("own") and not any(k in self.install.idx.get("outfits", {}) for k in own_keys):
                missing.append("clothes")
            if missing:
                entry["missing_cc"] = missing
            entry.update(pose_info)
            return entry
        except Exception:  # noqa: BLE001 - the children still show without their parents
            return None
        finally:
            if self.__dict__.get("_whole"):
                self._turns = self.__dict__.get("_head_turns")


def other_age_face(P, genes, age):
    """(Sims 2 Tracker Studio, 0.56) The face texture layers for a life stage the game hasn't saved one for (it keeps
    the Sim's current age and the ones still to come, never the ones before): the stage's own skin in the Sim's skin
    tone, an alien's green (tone 5) included, their own eye colour, and their own brows in their own colour (an elder
    face's grey brows take the colour of their hair genes instead, unless the Sim is drawn as an elder). Make-up, stubble
    and face paint are left off a younger face. Skin names as the game's saved faces have them, checked across every
    Sim in six neighbourhoods: pu (toddler), cu (child), tm for a teen boy and af for a teen girl (the game gives teen
    girls the women's face), a/e with f or m for adults and elders, bu for a baby."""
    sex = P.get("sex") or "f"
    faces = {a: v for a, v in (P.get("faces") or {}).items() if v}
    near = sorted(faces, key=lambda a: (a == 4 and age != 4, abs((3.5 if a == 7 else a) - age)))   # (the nearest saved age, an elder's last)
    skins = [bare(faces[a][0]) for a in near]
    tone = next((int(m.group(1)) for m in (re.match(r"[a-z]{2}face-s(\d)", k) for k in skins) if m), None)
    if tone is None:   # (a custom skin: the game's tone nearest it, from their genes)
        tone = SKIN_NUM.get((genes.get("skin") or ["Medium"])[0], 2)
    pfx = {0: "pu", 1: "cu", 5: "bu", 2: "tm" if sex == "m" else "af", 3: "a" + sex, 4: "e" + sex}[age]
    layers = [n for a in near for n in faces[a][1:]]
    eye = next((n for n in layers if bare(n).startswith("uuface-eye-")), None)
    if not eye:
        eye = "uuface-eye-" + EYE_TEX.get((genes.get("eyes") or ["Dark Brown"])[0], "dkbrown")
    brows = [(a, bare(n)) for a in near for n in faces[a][1:] if re.match(r"uuface-brow(combed|bushy|tweased)-", bare(n))]
    custom = next((n for a in near if a != 4 for n in faces[a][1:] if "brow" in bare(n) and not re.match(r"uuface-brow(combed|bushy|tweased)-", bare(n))), None)
    colour = {"Black": "black", "Brown": "brown", "Blond": "blond", "Red": "red"}.get((genes.get("hair") or ["Brown"])[0], "brown")
    style = brows[0][1].split("-")[1] if brows else "uuface-browcombed".split("-")[1]
    if age == 4:
        brow = "uuface-%s-grey" % style
    else:
        young = next((b for a, b in brows if a != 4), None)
        brow = young or custom or "uuface-%s-%s" % (style, colour)   # (custom brows kept as they are)
    return ["%sface-s%d" % (pfx, tone), eye, brow]


def _mend_shapes(shapes, rig, charfile=""):
    """A few of Maxis's own Sims (two elder women in the Legacy Collection's saves, checked 2026-12-02) store one
    face shape (their young-adult one) with points saved at exactly 0, 0, 0: offsets that cancel the plain head,
    which no real face has. Those points would pull a child's face to the floor, so they are put back where the
    plain head has them (an unchanged point); the rest of the shape stays as the game saved it."""
    for key, pts in (shapes or {}).items():
        base = (rig or {}).get("vertexBase", {}).get("%d|%d|0|0" % key)
        if not pts or not base or len(base) != len(pts):
            continue
        bad = [j for j, p in enumerate(pts) if p[0] == 0.0 and p[1] == 0.0 and p[2] == 0.0]
        if bad:
            log.info("3D faces: %s: %d points of its stored %s face are at 0, 0, 0; the plain head's used there",
                     os.path.basename(charfile), len(bad), key)
            for j in bad:
                pts[j] = [float(c) for c in base[j]]


_STORED = {}   # (character file, time, size) -> its stored face meshes (see stored_faces)


def stored_faces(charfile):
    """{life stage: Mesh} of the face meshes the game keeps in a character file ("...!age<N>_0_gmdc": 5 baby,
    0 toddler... 7 young adult), the faces it shows. Those of the Sim's age and later match their stored face
    shapes; one from an age they've left is the face they had then. {} if the file can't be read."""
    try:
        st = os.stat(charfile)
    except OSError:
        return {}
    key = (charfile, st.st_mtime_ns, st.st_size)
    if key not in _STORED:
        out = {}
        try:
            for t, g, i, i2, off, size, comp in _package_index(charfile):
                if t == T_GMDC:
                    d = read_res(charfile, off, size, comp)
                    m = re.search(rb"!age(\d)_0_gmdc", d[:400])
                    if m:
                        out[int(m.group(1))] = Mesh(d)
        except (OSError, ValueError, struct.error, IndexError, KeyError):
            out = {}
        while len(_STORED) > 40:
            _STORED.pop(next(iter(_STORED)))
        _STORED[key] = out
    return _STORED[key]


_CHAR_FILES = {}   # hood folder -> {guid: character file}, from the last full look (see character_file)
_CHAR_LOCK = threading.Lock()


_PIECES = {}   # (character file, time, size) -> its stored face pieces (see stored_pieces)


def stored_pieces(charfile):
    """{life stage: [(Mesh, {mesh group: material bytes or None})]}: the pieces the game keeps fitted to a Sim's
    face in their file beside the face itself ("...!age<N>_<k>_gmdc", k from 1: a full beard or moustache, which
    the game makes as a mesh, like hair, or glasses; checked 2026-12-02 in both games' saves: 44 of 3,851 Sims
    wear a beard or moustache, mostly elder men), each group with the material its shape gives it (a
    "...custompart..." material in the same file; a group the shape doesn't name isn't drawn, so it isn't
    listed, and one with a "Null" material isn't drawn either, see _txmt_type). A mesh no shape uses any more
    (taken off) is left out. Like the face, the piece for the Sim's current age is the one the game shows. {} if
    unreadable."""
    try:
        st = os.stat(charfile)
    except OSError:
        return {}
    key = (charfile, st.st_mtime_ns, st.st_size)
    if key not in _PIECES:
        out = {}
        try:
            meshes, shapes, mats = {}, {}, {}
            for t, g, i, i2, off, size, comp in _package_index(charfile):
                if t not in (T_GMDC, T_SHPE, T_MATD):
                    continue
                d = read_res(charfile, off, size, comp)
                if t == T_GMDC:
                    m = re.search(rb"!age(\d)_([1-9]\d*)_gmdc", d[:400])
                    if m:
                        meshes[(int(m.group(1)), int(m.group(2)))] = d
                elif t == T_SHPE:
                    m = re.search(rb"!age(\d)_([1-9]\d*)_gmnd", d)
                    if m:   # which material each of the piece's mesh groups is drawn with ("beard!ss_custompart_..._cmpm")
                        shapes[(int(m.group(1)), int(m.group(2)))] = {
                            a.decode().lower(): b.decode().lower() for a, b in re.findall(rb"([A-Za-z0-9_]+)!(ss_custompart_[A-Za-z0-9_]+)", d)}
                else:
                    m = re.search(rb"!(ss_custompart_[A-Za-z0-9_]+?)(?:_txmt)?[!\x00-\x1f]", d[:300], re.I)
                    if m:
                        mats[m.group(1).decode().lower()] = d
            for (age, k), d in sorted(meshes.items()):
                if (age, k) not in shapes:   # no shape draws it any more (taken off): the game doesn't show it
                    continue
                groups = shapes[(age, k)]
                mesh = Mesh(d)
                by_group = {g.lower(): mats.get(groups[g.lower()]) for g in mesh.groups if g.lower() in groups}
                if mesh.v and mesh.uv and any(by_group.values()):
                    out.setdefault(age, []).append((mesh, by_group))
        except (OSError, ValueError, struct.error, IndexError, KeyError):
            out = {}
        while len(_PIECES) > 40:
            _PIECES.pop(next(iter(_PIECES)))
        _PIECES[key] = out
    return _PIECES[key]


def _file_guid(f):
    """The Sim GUID in a character file (8 hex digits), or None."""
    for t, g, i, i2, off, size, comp in _package_index(f):
        if t == T_OBJD:
            d = read_res(f, off, size, comp, limit=0x80)
            return "%08x" % struct.unpack_from("<I", d, 0x5C)[0] if len(d) >= 0x60 else None
    return None


def hood_characters(hood_dir):
    """{guid (8 hex digits): character file} for every Sim in a neighbourhood."""
    out = {}
    for f in glob.glob(os.path.join(hood_dir, "Characters", "*.package")):
        try:
            for t, g, i, i2, off, size, comp in _package_index(f):
                if t == T_OBJD:
                    d = read_res(f, off, size, comp, limit=0x80)
                    if len(d) >= 0x60:
                        out["%08x" % struct.unpack_from("<I", d, 0x5C)[0]] = f
                    break
        except (OSError, ValueError, struct.error):
            continue
    with _CHAR_LOCK:
        _CHAR_FILES[os.path.normcase(os.path.abspath(hood_dir))] = dict(out)
    return out


def _aged_sex(d, props=None):
    """"f" or "m" from a Sim's AGED record (its "gender": 1 female, 2 male), binary or XML; None if it has none."""
    if d[:64].lstrip().startswith(b"<"):
        g = (props if props is not None else gz_props(d)).get("gender")
        return None if not isinstance(g, int) else "f" if g == 1 else "m"
    k = d.find(b"gender")
    if k < 0 or k + 10 > len(d):
        return None
    return "f" if struct.unpack_from("<I", d, k + 6)[0] == 1 else "m"


def character_sex(charfile):
    for t, g, i, i2, off, size, comp in _package_index(charfile):
        if t == T_AGED:
            sex = _aged_sex(read_res(charfile, off, size, comp))
            if sex:
                return sex
    return "m"


# ---- (Phase 4b, 2c) trying custom content on before it's installed: a copy of the index with a few packages from a
# holding folder laid on last (as later custom content is), drawn by a planner of its own. Nothing here changes the
# shared index, its caches on disk or the main planner's lists.
def overlay_index(idx, found, pkgs):
    """A copy of index idx with packages pkgs (their findings in found, from _scan_packages) laid on after everything
    else, as _merge_index lays later custom content: they win over the game and over Downloads. idx is untouched."""
    out = {k: (dict(v) if isinstance(v, dict) else v) for k, v in idx.items()}
    base = list(idx.get("pkgs") or [])
    for n, path in enumerate(pkgs):
        pi = len(base) + n
        for kind, items in (found.get(path) or {}).items():
            dest = out.setdefault(kind, {})
            if kind == "genetics":
                for k, v in items.items():
                    dest[k] = list(v)
                continue
            slot = 1 if kind in ("gzps", "outfits", "overlays", "skinfaces") else 0
            for k, v in items.items():
                if kind == "idr":
                    k = "%d:%s" % (pi, k)
                v = list(v); v[slot] = pi
                dest[k] = v
    out["pkgs"] = base + list(pkgs)
    out["sig"] = list(idx.get("sig") or []) + [["trial:" + p, 0, 0] for p in pkgs]
    return out


class TrialInstall(Install):
    """The install as the main planner reads it, but with a fixed index (overlay_index's): ready() changes nothing."""

    def __init__(self, main, idx):   # noqa: super() not called: everything is the main install's, but the index
        self.__dict__.update(main.__dict__)
        self.idx, self.building, self.on_new_index, self._lock = idx, False, [], threading.Lock()

    def ready(self, downloads=None):
        return self.idx


class TrialModel(FaceModel):
    """The main planner's head model, but reading meshes through the trial install: one the trial packages replace or
    add comes from them and is kept here; any other is the main model's own (shared, as it's the same file)."""

    def __init__(self, main, install):   # noqa: super() not called: the bases and regions are the main model's
        self.__dict__.update(main.__dict__)
        self.ins, self.meshes, self._main = install, {}, main

    def mesh(self, name):
        key = name.lower() + "_tslocator_gmdc"
        loc = self._main.ins.idx.get("gmdc", {}).get(key)
        if loc is not None and self.ins.idx.get("gmdc", {}).get(key) == loc:   # (one the main index hasn't: never asked of it)
            return self._main.mesh(name)
        return FaceModel.mesh(self, name)


def part_has_mesh(planner, v, key):
    """(Phase 4b, 2c) Whether an outfit part (the index's outfits entry v, by key) finds its shape and that shape's
    mesh in the planner's index: custom clothes often need a mesh from another download."""
    d = planner.install.get("idr", "%d:%s" % (v[1], key))
    if not d or len(d) < 12:
        return False
    refs = _idr_refs(d)
    shp = next((r for r in refs if r[0] == T_SHPE), None)
    sd = planner.install.ref(*shp[:3]) if shp else None
    names = _gmnd_names(sd) if sd else []
    return bool(names) and planner._mesh(sorted(names, key=lambda n: "lod" in n)[0]) is not None


def trial_planner(planner, idx, prefix="t-"):
    """A planner drawing from index idx (overlay_index's) with lists and textures of its own; the game's head model,
    the face rig and the work lock are the main planner's. Its textures' ids start with prefix, so the page never
    mixes them up with the main planner's (or with a picture it keeps from before)."""
    tp = Planner.__new__(Planner)
    keep = ("rig_file", "objects_file", "_lookalikes_dir", "_work")
    tp.__dict__.update({k: v for k, v in planner.__dict__.items() if k in keep})
    tp.install = TrialInstall(planner.install, idx)
    tp.model = TrialModel(planner.model, tp.install)
    tp.tex = Textures(tp.install)
    tp.parents, tp.pngs, tp._hair_names, tp.job, tp._lookalikes, tp._made_from = {}, {}, None, None, None, idx
    tp._tid = lambda kind, name, size=TEXTURE_SIZE: prefix + Planner._tid(kind, name, size)   # (8 characters at most)
    return tp


class Lookalikes:
    """How alike Sims' faces are (for rating similar faces at once).

    Each Sim's stored adult face is fitted as a mix of the game's 27 face templates and 59 sliders, as for
    the Baby Planner's parents, then turned into a "shape": numbers whose distance apart is how far apart
    the two faces are in 3D (the root of the summed squared vertex differences, on one head for everyone,
    so men's and women's faces compare too). The adult face is the one the game stores for every Sim, elders
    included. Shapes are kept per character file (path, time, size) in
    the tracker's data folder, so only new or changed Sims are worked out again."""
    VERSION = 3   # 3: from the game's stored face shapes (elder women's faces were left out before)

    def __init__(self, model, data_dir, game_running=None):
        self.model = model
        self.game_running = game_running
        self.path = os.path.join(data_dir, "face_shapes.json")
        self.lock = threading.Lock()
        self._cache = None
        self._rows = None

    def _sig(self):
        """What the shapes depend on: the game's own packages and the head meshes the face model reads (custom
        content that replaces one of those counts; other custom content doesn't), audit SC2. Adding hair or
        clothes no longer means working out every Sim's shape again."""
        idx = self.model.ins.idx
        game = set(idx.get("pkgs", [])[:idx.get("cc_from", 0)])
        heads = sorted([k, idx["pkgs"][v[0]], v[1], v[2]] for k, v in (idx.get("gmdc") or {}).items()
                       if HEAD_MESHES.search(k) and v[0] >= idx.get("cc_from", 0))
        return [self.VERSION, BASES_VERSION, INDEX_VERSION, [s for s in idx.get("sig") or [] if s[0] in game], heads]

    def _load(self):
        try:
            with open(self.path, encoding="utf-8") as f:
                d = json.load(f)
            # 7.18 and before signed the shapes with the whole index: still good if it's this one
            old = [self.VERSION, BASES_VERSION, INDEX_VERSION, self.model.ins.idx.get("sig")]
            self._cache = d["files"] if d.get("sig") in (self._sig(), old) else {}
        except (OSError, ValueError, KeyError, TypeError):
            self._cache = {}

    def _save(self):
        keep = {k: v for k, v in self._cache.items() if os.path.exists(k.split("|")[0])}
        self._cache = keep
        safefile.write_json(self.path, {"sig": self._sig(), "files": keep})

    def _lower(self):
        """Rows of L transposed, where the face basis' Gram matrix G = L L^T (Cholesky)."""
        if self._rows is None:
            names, cols, G = self.model.basis(3, "f")
            n = len(G); t = sum(G[i][i] for i in range(n)) / n
            A = [[G[i][j] + (1e-6 * t if i == j else 0.0) for j in range(n)] for i in range(n)]
            L = [[0.0] * n for _ in range(n)]
            for j in range(n):
                s = A[j][j] - sum(L[j][k] ** 2 for k in range(j))
                L[j][j] = math.sqrt(max(s, 1e-12))
                for i in range(j + 1, n):
                    L[i][j] = (A[i][j] - sum(L[i][k] * L[j][k] for k in range(j))) / L[j][j]
            self._rows = (names, [[L[k][i] for k in range(n)] for i in range(n)])
        return self._rows

    def shape(self, w):
        names, rows = self._lower()
        x = [w.get(nm, 0.0) for nm in names]
        return [round(1000 * math.sumprod(r, x), 3) for r in rows]   # in thousandths, so rounding keeps the detail

    def _stored_adult(self, charfile, sex):
        """A Sim's adult face offsets from the plain adult head, from the face shapes the game stores for every age
        (so elders compare by their adult face too), or None if the file hasn't got them."""
        from ts2gen import lxnr
        href = self.model.head(3, sex)
        sex01 = 1 if sex == "f" else 0
        key = "3|%d|0|0" % sex01
        mini = {"vertexBase": {key: [list(v) for v in href.v]}, "vertexUv": {key: [list(u) for u in href.uv]},
                "corners": {key: [c for t in href.t for c in t]}}
        for t, g, i, i2, off, size, comp in _package_index(charfile):
            if t == T_LXNR:
                v = lxnr.face_vertices(lxnr.parse(read_res(charfile, off, size, comp))["shapes"], mini, 3, sex01)
                return [[p[k] - h[k] for k in range(3)] for p, h in zip(v, href.v)] if v else None
        return None

    def _one(self, charfile):
        try:
            sex = character_sex(charfile)
            try:
                off = self._stored_adult(charfile, sex)
            except ValueError:   # damaged face shapes: the stored face meshes instead
                off = None
            if off is None:
                faces = self.model.baked(charfile, sex)
                age = 3 if 3 in faces else 7 if 7 in faces else None   # an elder's face has other points
                if age is None:
                    return None
                off = faces[age]
            return self.shape(self.model.settings(sex, off, 3))
        except Exception:  # noqa: BLE001 - one odd character file shouldn't stop the rest
            return None

    def shapes(self, hood_dir, progress=None):
        """{guid: shape} for every Sim in the neighbourhood with a stored adult face."""
        with self.lock:
            if self._cache is None:
                self._load()
            files = hood_characters(hood_dir)
            if _fill_shapes_in_parallel(self, files, progress) and progress:
                report = progress
                progress = lambda f: report(0.9 + 0.1 * f)   # the helpers did the work: the rest is quick
            out, dirty = {}, 0
            for k, (guid, f) in enumerate(sorted(files.items())):
                try:
                    st = os.stat(f)
                except OSError:
                    continue
                key = f"{f}|{st.st_mtime_ns}|{st.st_size}"
                if key not in self._cache:
                    self._cache[key] = self._one(f)
                    dirty += 1
                if self._cache[key]:
                    out[guid] = self._cache[key]
                if progress and k % 8 == 0:
                    progress(k / max(len(files), 1))
                if dirty >= 40:
                    self._save(); dirty = 0
            if dirty:
                self._save()
            return out


HEAD_MESHES = re.compile(r"face_tslocator|arch|^uumod|^uumask")   # the meshes the face model reads for similar faces


def _shape_helper_start(gmdc, pkgs, sig, bases_path):
    """In a helper process: a face model of its own, from the parent's install index (just the heads,
    templates and sliders) and the face bases it saved, at Windows' idle priority."""
    _lowest_priority()
    global _HELPER_LOOKS

    class _Ins:
        pass
    ins = _Ins()
    ins.idx = {"gmdc": gmdc, "pkgs": pkgs, "sig": sig}
    ins.get = lambda kind, key, limit=None: Install.get(ins, kind, key, limit)
    model = FaceModel(ins, bases_path)
    model.only_ages = {3}   # similar faces use the adult face only: the other ages' bases aren't loaded
    _HELPER_LOOKS = Lookalikes(model, "")   # never saves: the parent keeps the results


def _shape_helper(files):
    return [(f, _HELPER_LOOKS._one(f)) for f in files]


_HELPER_LOOKS = None


def _fill_shapes_in_parallel(self, files, progress=None):
    """Work out the shapes of many new character files with helper processes (see helper_count), at idle
    priority; anything that goes wrong leaves them to be worked out one by one as before. True if the
    helpers did it."""
    todo = []
    for guid, f in sorted(files.items()):
        try:
            st = os.stat(f)
        except OSError:
            continue
        key = f"{f}|{st.st_mtime_ns}|{st.st_size}"
        if key not in self._cache:
            todo.append((key, f))
    workers = helper_count(self.game_running, "shapes") if len(todo) >= 40 else 1
    if workers < 2:
        return False
    try:
        import concurrent.futures
        import multiprocessing
        for age, sex in ((3, "f"), (3, "m")):   # the helpers read these from the saved bases file
            self.model.basis(age, sex)
        idx = self.model.ins.idx
        gmdc = {k: v for k, v in idx["gmdc"].items() if HEAD_MESHES.search(k)}
        batches = [todo[k::workers * 3] for k in range(workers * 3)]
        done = 0
        pool = concurrent.futures.ProcessPoolExecutor(
            workers, mp_context=multiprocessing.get_context("spawn"), initializer=_shape_helper_start,
            initargs=(gmdc, idx["pkgs"], idx.get("sig"), self.model.saved_path))
        _POOLS.add(pool)
        try:
            keys = {f: key for key, f in todo}
            for result in pool.map(_shape_helper, [[f for _, f in b] for b in batches if b], timeout=900):
                for f, shape in result:
                    self._cache[keys[f]] = shape
                done += 1
                if progress:
                    progress(0.9 * done / len(batches))
            pool.shutdown(wait=True)
        finally:   # (audit of 8.47, item 22) finished already, or one took too long
            _end_pool(pool)
        self._save()
        return True
    except Exception as e:  # noqa: BLE001 - one by one always works
        log.warning("3D faces: similar faces worked out one by one instead (%s)", e)
        return False


PAIRS_SAMPLE = 1500   # above this many Sims, how alike counts as "alike" is worked out from this many of them


def nearest(shapes, guid, limit=60):
    """[[guid, distance]] of the faces nearest this Sim's, nearest first, and the distances that count as
    very alike / alike / a bit alike in this neighbourhood (the closest 2%, 6% and 15% of all pairs)."""
    me = shapes.get(guid)
    if me is None:
        return None, None
    near = sorted((math.dist(me, v), g) for g, v in shapes.items() if g != guid)[:limit]
    vals = list(shapes.values())
    if len(vals) > PAIRS_SAMPLE:   # every pair of thousands of Sims is millions of distances: an even spread of them (SC2)
        vals = [shapes[g] for g in sorted(shapes)[::-(-len(vals) // PAIRS_SAMPLE)]]
    pairs = sorted(math.dist(vals[i], vals[j]) for i in range(len(vals)) for j in range(i + 1, len(vals)))
    pick = lambda q: pairs[min(len(pairs) - 1, int(q * len(pairs)))] if pairs else 0.0
    return [[g, round(d, 4)] for d, g in near], {"very": round(pick(0.02), 4), "alike": round(pick(0.06), 4), "bit": round(pick(0.15), 4)}


def character_file(hood_dir, guid):
    """The character file of the Sim with this GUID (8 hex digits), or None. Remembered from the last look at
    the folder and checked again each time (reading one record), so the 3D faces don't search hundreds of
    files per request; a Sim who moved file or is new makes it look again."""
    guid = guid.lower()
    with _CHAR_LOCK:
        known = _CHAR_FILES.get(os.path.normcase(os.path.abspath(hood_dir)), {}).get(guid)
    try:
        if known and _file_guid(known) == guid:
            return known
    except (OSError, ValueError, struct.error):
        pass
    return hood_characters(hood_dir).get(guid)
