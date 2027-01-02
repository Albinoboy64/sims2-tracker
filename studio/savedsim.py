"""Studio 0.73b: a photo Sim as a saved Sim, a package for the game's SavedSims folder that Create-a-Sim's Sim Bin
lists, as Body Shop's saved Sims are (gates g1-g6 in STAGE_LEDGER.md; rules in studio/README.md, Saved Sims).

How one is made. Nothing here writes a file: make() returns the package's bytes, and only MadeFolder.save (dbpf_write)
writes, after the checker (cc_check.check_saved_sim) has passed them.
- The start is one of the game's own premade Sims of the same life stage, sex and skin tone, from
  Catalog\\Bins\\globalcatbin.bundle.package: its 14 records (the AGED, the baked face 0xCCCEF852, the skin part, the
  face mesh pieces, its material, three part lists and the catalogue entry), moved to the file's own group
  0xFFFFFFFF as every Body Shop saved Sim is. Their names stay (every saved Sim shares them; g2).
- The baked face is the photo Sim's: for each of its 24 keys (six life stages, both sexes, near and far detail) the
  premade's own corners and texture places are kept and each corner's offset is the photo Sim's, built by the game's
  formula (face3d.GameFaces: templates and sliders, the same values at every age). The far-detail (LOD15) keys use the
  game's far-detail heads, templates and sliders the same way. Slider values have Create-a-Sim's dead zone
  (|v| < 0.075 is 0), as a Sim saved from Create-a-Sim would have them; the game keeps only the shape, never the values.
- The face meshes the Sim Bin's preview draws are moved by the same amounts (g1: the preview draws the file's mesh,
  play uses the baked face, so they must agree).
- Skin tone (the premade already has it), eye colour, brows, facial hair and make-up are set in the face's material
  and the AGED the way Create-a-Sim writes them; hair and clothes are the game's (or Downloads') own parts, linked by
  their keys and never copied.
- The catalogue entry is filed as Body Shop files a saved Sim (the "saved Sims" collection).
"""
import hashlib
import logging
import math
import os
import re
import struct

import ccscan
import dbpf
import face3d
from ts2gen import lxnr

log = logging.getLogger("tracker")
T_AGED, T_IDR, T_GZPS, T_BINX = 0xAC598EAC, 0xAC506764, 0xEBCF3E27, 0x0C560F39
T_GMDC, T_GMND, T_CRES, T_SHPE, T_TXMT, T_FACE = 0xAC4F8687, 0x7BA3838C, 0xE519C933, 0xFC6EB1F7, 0x49596978, lxnr.T_LXNR
T_OVERLAY = 0x2C1FD8A1
GROUP = 0xFFFFFFFF                                  # a package's own group, as every Body Shop saved Sim uses
# (research r74, 18 Dec 2026, exact) the Sim Bin's picture of a saved Sim is keyed on its group, and the game gives a
# FFFFFFFF saved Sim a group by load order (0x6F000000 + n), so a Sim put in showed whichever picture an earlier Sim
# left in that slot. With this on, each Sim (and each change of it) is written in a group of its own, 0x7F000000 plus
# 24 bits of a hash of its name and contents (two Sims who look the same still differ). (r78, 18 Dec) Only the Sim's
# own records go in it (description, baked face, skin part, catalogue entry, part lists and their links to those);
# the face set (model, shape, mesh nodes, meshes, material) stays exactly as the game writes a saved Sim: index,
# scene-graph names and links all 0xffffffff, and the part list's link to the model too. Two earlier tries failed in
# the 18 Dec sittings: everything in the own group with the names too (r76) drew the Sim Bin face blank, and the
# links inside the face records as well (r77) crashed the game as the Sim Bin opened (the model found, its shape
# not). On since the 18 Dec sitting (r80): each Sim's own picture with a face in the Sim Bin at every age and with a
# made tone, head pictures, moved in, saved and reloaded (the game merges the file into one group), a changed Sim put
# in again with a new picture, and other files added or taken out.
OWN_GROUP_IN_GAME = True
OWN_GROUP_BASE = 0x7F000000


def own_group(stem, sha256):
    """(r74) The group a saved Sim is written in: 0x7F000000 plus 24 bits of the SHA-256 of its file name (without
    the tag) and its contents' SHA-256."""
    return OWN_GROUP_BASE | int(hashlib.sha256(("%s|%s" % (stem, sha256)).encode("utf-8")).hexdigest()[:6], 16)


FACE_SET = (T_CRES, T_SHPE, T_GMND, T_GMDC, T_TXMT)   # (r78) the face's scene-graph records: always 0xffffffff


def in_group(res, group):
    """(r74, r78) A saved Sim's resources [(type, GROUP, i, i2, bytes)] with its own records moved to `group`: every
    entry but the face set's, and every link in its part lists to one of those. The face set, its names and its links
    stay 0xffffffff; no record's bytes change but the part lists'."""
    out = []
    for t, g, i, i2, d in res:
        if t in FACE_SET:
            out.append((t, g, i, i2, d))
            continue
        if t == T_IDR:
            head, refs = read_parts(d)
            d = part_list([(tt, group if gg == GROUP and tt not in FACE_SET else gg, ii, jj) for tt, gg, ii, jj in refs], head)
        out.append((t, group if g == GROUP else g, i, i2, d))
    return out
SAVED_BIN = (0x6C4F359D, 0x0FFEFEFE, 0x0FFE0001)    # the "saved Sims" collection a Body Shop saved Sim is filed in
BINS = ("Catalog", "Bins", "globalcatbin.bundle.package")
# the records a premade (and so a saved Sim) has, by kind: 3 part lists, 2 meshes and 2 mesh nodes
KINDS = sorted([T_FACE, T_AGED, T_IDR, T_GZPS, T_GMDC, T_GMND, T_GMDC, T_CRES, T_IDR, T_SHPE, T_BINX, T_IDR, T_TXMT, T_GMND])
AGES = {"Child": (2, 1), "Teen": (4, 2), "Adult": (8, 3), "Elder": (16, 4)}   # AGED age flag, face stage
HAIR_TONES = ("black", "brown", "blond", "red", "grey")   # the game's hair tones 1-5
ZERO_GUID = "00000000-0000-0000-0000-000000000000"
# Create-a-Sim snaps |v| < 0.075 to 0. (N4, 2 Jan 2027) What's drawn goes in, up to the most a photo Sim's record holds
# (studio_server.SLIDER_LIMIT): it was brought in to 1 before, so a slider moved further showed in Studio and not in the game
DEAD_ZONE, LIMIT = 0.075, 2.0
# the parts a Sim wears, by their AGED key: hair, face (their own skin part), top, whole body, bottom
K_HAIR, K_FACE, K_TOP, K_BODY, K_BOTTOM = 0x10001, 0x10002, 0x10004, 0x10008, 0x10010
# (1096) a key is the kind of wear (its high half, the category bits a part of clothes has) and the part of the body. The game's own Sims in a
# neighbourhood have hair, face and clothes under each kind, hair and face as the everyday ones (672 of them read). Clothes that aren't for
# every day (1, 2 or 4) go under the first of these they're made for: under everyday, the game swapped them for something of its own.
EVERYDAY, WEAR_KINDS = face3d.EVERYDAY_CATS, face3d.WEAR_CATS
# (N3, 2 Jan 2027) the kinds a photo Sim may have clothes of their own for beside everyday ones ("wears"), all at once; the game's own marks
WEARS = {"formal": 32, "underwear": 64, "pyjamas": 16, "swimwear": 8, "athletic": 512, "outerwear": 4096}

CPF = bytes.fromhex("e050e7cb")   # a binary property set starts so
U32, STR, BOOL, F32, S32 = 0xEB61E4F7, 0x0B8BEA18, 0xCBA908E1, 0xABC78708, 0x0C264712


class Cannot(ValueError):
    """Why a saved Sim couldn't be made, as a plain sentence."""


# ---------------------------------------------------------------- property sets, field by field
XML_KINDS = {"AnyUint32": U32, "AnyString": STR, "AnySint32": S32, "AnyBoolean": BOOL, "AnyFloat32": F32}


def _xml_fields(d):
    """An XML property set (some of the game's own are) as fields, each of the kind its tag says."""
    import xml.etree.ElementTree as ElementTree
    if b"<!" in d:
        raise Cannot("a premade's record isn't a property set the tracker reads")
    try:
        root = ElementTree.fromstring(d.decode("utf-8"))
    except (ElementTree.ParseError, UnicodeDecodeError, ValueError):
        raise Cannot("a premade's record isn't a property set the tracker reads") from None
    out = []
    for el in root:
        t, text = XML_KINDS.get(el.tag), (el.text or "").strip()
        if t is None or not el.get("key"):
            raise Cannot("a premade's record isn't a property set the tracker reads")
        try:
            v = (text if t == STR else text.lower() in ("true", "1") if t == BOOL else float(text) if t == F32
                 else int(text, 0))
            out.append((t, el.get("key"), raw_of(t, v)))
        except (ValueError, struct.error):
            raise Cannot("a premade's record isn't a property set the tracker reads") from None
    return out


def fields(d):
    """A property set as [(type, key, raw value bytes)] in file order (kinds kept exactly). An XML one (some of the
    game's catalogue entries) is read as the binary one Body Shop writes."""
    if d[:5] == b"<?xml":
        return _xml_fields(d)
    if d[:4] != b"\xe0\x50\xe7\xcb" or struct.unpack_from("<H", d, 4)[0] != 2:
        raise Cannot("a premade's record isn't a property set the tracker reads")
    o, out = 10, []
    for _ in range(struct.unpack_from("<I", d, 6)[0]):
        t, n = struct.unpack_from("<II", d, o)
        o += 8
        k = d[o:o + n].decode("latin1")
        o += n
        size = struct.unpack_from("<I", d, o)[0] + 4 if t == STR else 1 if t == BOOL else 4
        out.append((t, k, d[o:o + size]))
        o += size
    if o != len(d):
        raise Cannot("a premade's record isn't a property set the tracker reads")
    return out


def value(f):
    t, _, raw = f
    if t == STR:
        return raw[4:].decode("latin1")
    if t == BOOL:
        return bool(raw[0])
    if t == F32:
        return struct.unpack("<f", raw)[0]
    return struct.unpack("<i" if t == S32 else "<I", raw)[0]


def props(d):
    return {k: value((t, k, raw)) for t, k, raw in fields(d)}


def raw_of(t, v):
    if t == STR:
        b = str(v).encode("latin1")
        return struct.pack("<I", len(b)) + b
    if t == BOOL:
        return bytes([1 if v else 0])
    if t == F32:
        return struct.pack("<f", v)
    return struct.pack("<i" if t == S32 else "<I", v)


def property_set(fs):
    """Bytes from [(type, key, raw)], the keys in the game's order (sorted, as every premade's are)."""
    fs = sorted(fs, key=lambda f: f[1])
    body = b"".join(struct.pack("<II", t, len(k)) + k.encode("latin1") + raw for t, k, raw in fs)
    return b"\xe0\x50\xe7\xcb" + struct.pack("<HI", 2, len(fs)) + body


def with_values(d, changes, drop=()):
    """A property set with some values changed or added ({key: (type, value)}) and keys matching `drop` left out."""
    fs = [f for f in fields(d) if f[1] not in changes and not any(re.fullmatch(p, f[1]) for p in drop)]
    fs += [(t, k, raw_of(t, v)) for k, (t, v) in changes.items()]
    return property_set(fs)


def part_list(refs, head=0xDEADBEEF):
    return struct.pack("<3I", head, 2, len(refs)) + b"".join(struct.pack("<4I", *r) for r in refs)


def read_parts(d):
    head, ver, n = struct.unpack_from("<3I", d)
    if ver != 2 or len(d) != 12 + 16 * n:
        raise Cannot("a premade's part list isn't one the tracker reads")
    return head, [struct.unpack_from("<4I", d, 12 + 16 * k) for k in range(n)]


# ---------------------------------------------------------------- the game's premades and overlays
_PREMADES, _OVERLAYS = {}, {}


def bins_files(install):
    """The globalcatbin packages of an install (the base game's and each pack's), in the game's order."""
    out = []
    for root, dirs, files in os.walk(install):
        dirs.sort()
        here = os.path.normcase(root)
        if here.endswith(os.path.normcase(os.path.join(*BINS[:2]))):
            out += [os.path.join(root, f) for f in sorted(files) if f.lower() == BINS[2]]
    return out


def game_packages(install):
    """The install's packages for the saved-Sim checker's world (cc_check.World.from_install). The game's own
    UserData and NeighborhoodTemplate folders are left out: their character files are copies of the premades, sharing
    the saved Sims' own resource numbers by design, so they aren't resources a saved Sim could replace."""
    out = []
    for root, dirs, files in os.walk(install):
        dirs[:] = sorted(d for d in dirs if d.lower() not in ("userdata", "neighborhoodtemplate"))
        out += [os.path.join(root, f) for f in sorted(files) if f.lower().endswith(".package")]
    return out


def premades(install):
    """Every human premade with the full record set: [{"path", "group", "age", "gender", "tone"}], read once per
    install (keyed by the files' sizes and times)."""
    paths = bins_files(install)
    sig = []
    for p in paths:
        try:
            st = os.stat(p)
            sig.append((p, st.st_size, st.st_mtime_ns))
        except OSError:
            continue
    got = _PREMADES.get(install)
    if got and got[0] == sig:
        return got[1]
    out = []
    for p, _, _ in sig:
        try:
            pkg = dbpf.Package(p)
        except (OSError, ValueError):
            continue
        by = {}
        for e in pkg.entries:
            by.setdefault(e[1], []).append(e)
        for g, ents in sorted(by.items()):
            aged = [e for e in ents if e[0] == T_AGED and e[2] == 1]
            if not aged or sorted(e[0] for e in ents) != KINDS:
                continue
            try:
                a = props(pkg.data(aged[0]))
            except (Cannot, struct.error, ValueError, IndexError, UnicodeError):
                continue
            tone = str(a.get("skincolor", ""))
            if a.get("species") != 1 or not re.fullmatch(r"0000000[1-4]-0000-0000-0000-000000000000", tone)                     or not _usable(pkg, ents, a):
                continue
            binary = all(pkg.data(e)[:4] == CPF for e in ents if e[0] in (T_AGED, T_GZPS, T_BINX))
            out.append({"path": p, "group": g, "age": a.get("age"), "gender": a.get("gender"), "tone": int(tone[7]),
                        "binary": binary})
    out.sort(key=lambda x: not x["binary"])   # (those stored as Body Shop stores them first: the in-game gates used them)
    _PREMADES[install] = (sig, out)
    return out


def _usable(pkg, ents, a):
    """Whether a premade is laid out exactly as the checker (cc_check.check_saved_sim) wants a saved Sim: its
    description and skin part with the fields every plain premade has, and its meshes, shape and material readable
    by the strict readers. (Some premades carry extra fields or an older layout: those are left alone.)"""
    from studio import cc_check
    try:
        if {k for k in a if not re.fullmatch(r"l[eks]\d+(_0)?", k)} != cc_check.AGED_FIELDS or a.get("age") not in cc_check.SAVED_STAGES:
            return False
        if (a["activecat"], a["fitness"], a["validparts"], a["skeletonkeyidx"], a["creatorid"]) != (1, 0, 65535, 2, ZERO_GUID):
            return False
        for e in ents:
            d = pkg.data(e)
            if e[0] == T_GZPS:
                sk = props(d)
                if set(sk) != set(cc_check.SKIN_FIELDS) or any(sk[k] != v for k, v in cc_check.SKIN_FIELDS.items()
                                                                if k not in ("age", "gender", "hairtone", "skintone")):
                    return False
            elif e[0] in (T_TXMT, T_SHPE, T_GMDC):
                r = cc_check.read_rcol(d, e[0])
                if e[0] == T_TXMT and not re.fullmatch(r"#0x[0-9a-f]{8}!ss_customFace_0x[0-9a-f]{8}_[0-5]_[01]_cmpm_txmt", r["name"]):
                    return False
        return True
    except (cc_check.Bad, Cannot, struct.error, ValueError, KeyError, IndexError, UnicodeError):
        return False


def overlay_families(install):
    """{face texture, with _ for - ("uuface_eye_dkblue"): family GUID} of the install's face overlays, read once. Each overlay in the Skins
    packages is followed to its material and so to the texture it paints, when the install has that texture. (2428: thirteen pieces of
    make-up have records named another way than their textures, so looking them up by name alone found nothing.) The records' own names
    are in it too, for an overlay whose material can't be read."""
    from studio import cc_check
    from studio.makeup import game_refs
    got = _OVERLAYS.get(install)
    if got is not None:
        return got
    out, found, models = {}, [], []   # found: [(hidden from Create-a-Sim, its material's (group, instance), family)]
    for root, dirs, files in os.walk(install):
        dirs.sort()
        if os.path.basename(root).lower() in ("3d", "sims3d"):
            models += [os.path.join(root, f) for f in sorted(files) if f.lower().endswith(".package")]
        for f in sorted(files):
            if f.lower() != "skins.package":
                continue
            try:
                pkg = dbpf.Package(os.path.join(root, f))
            except (OSError, ValueError):
                continue
            lists = {e[1:3]: e for e in pkg.entries if e[0] == T_IDR}
            for e in pkg.entries:
                if e[0] != T_OVERLAY:
                    continue
                try:
                    d = pkg.data(e)
                    p = props(d) if d[:4] == b"\xe0\x50\xe7\xcb" else dict(re.findall(r'key="([^"]+)"[^>]*>([^<]*)<', d.decode("utf-8", "replace")))
                except (Cannot, struct.error, ValueError, IndexError, UnicodeError):
                    continue
                name, fam = str(p.get("name", "")).lower(), str(p.get("family", "")).lower()
                if name and re.fullmatch(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", fam):
                    out.setdefault(name, fam)
                    try:
                        ref = game_refs(pkg.data(lists[e[1:3]]))[int(p.get("materialkeyidx", 0))]
                        if str(p.get("species", 1)) == "1" and ref[0] == T_TXMT:
                            found.append((int(p.get("flags", 0)) & 1, ref[1:3], fam))
                    except (KeyError, IndexError, ValueError, TypeError, struct.error):
                        pass
    wanted, paints, pictures = {m for _, m, _ in found}, {}, set()
    for path in models:
        try:
            pkg = dbpf.Package(path)
        except (OSError, ValueError):
            continue
        for e in pkg.entries:
            if e[0] == cc_check.T["TXTR"]:
                pictures.add(e[2])
            elif e[0] == T_TXMT and e[1:3] in wanted:
                try:
                    paints[e[1:3]] = cc_check.read_rcol(pkg.data(e), T_TXMT)["block"]["props"].get("stdMatBaseTextureName", "").lower()
                except (cc_check.Bad, OSError, ValueError, struct.error):
                    continue
    by_texture = {}
    for _, m, fam in sorted(found, key=lambda x: x[0]):   # (one Create-a-Sim shows before a hidden one)
        if paints.get(m) and ccscan.name_key(paints[m], cc_check.T["TXTR"])[1] in pictures:
            by_texture.setdefault(paints[m].replace("-", "_"), fam)
    _OVERLAYS[install] = {**out, **by_texture}
    return _OVERLAYS[install]


# ---------------------------------------------------------------- the face
def written_fit(fit):
    """A photo Sim's face values as a Sim saved from Create-a-Sim has them: templates 0..1, sliders within -2..2
    with the dead zone. (values, how many were brought in)."""
    out, held = {}, 0
    for k, v in fit.items():
        v = float(v)
        if re.fullmatch(r"uumod[a-z]+", k):
            w = 0.0 if abs(v) < DEAD_ZONE else max(-LIMIT, min(LIMIT, v))
        else:
            w = max(0.0, min(1.0, v))
        held += abs(w - v) > 1e-6
        if w:
            out[k] = w
    return out, held


def _head_name(age, s01, lod15=False):
    pf = face3d.HEAD_PFX[age]
    pf = pf if len(pf) == 2 else pf + ("f" if s01 else "m")
    return pf + "Face" + ("LOD15" if lod15 else "")


def _far_offsets(planner, gf, w, age, s01):
    """(head, offsets) on a stage's far-detail head (LOD15), by the same formula on the game's far-detail meshes
    (<stage>Arch<name>LOD15, <slider>LOD15); the hairneck points take no template term. None if the game hasn't the
    head. Measured on the premades: within 0.1 mm at the median and 2.2 mm at most of what the game stored."""
    model = planner.model
    H = model.mesh(_head_name(age, s01, True))
    if not H:
        return None
    n = len(H.v)
    st = gf.stages.get("%d|%d|0|0" % (3 if age == 7 else age, s01)) or {}
    hn = [p for p, h in zip(st.get("v", []), st.get("alpha", {}).get("hairneck") or []) if h]
    lock = {j for j, v in enumerate(H.v) if hn and min(math.dist(v, q) for q in hn) < 1e-3}
    at = {}
    for j, (u, v) in enumerate(H.uv):
        at.setdefault(face3d._key(u, v), []).append(j)
    off = [[0.0, 0.0, 0.0] for _ in range(n)]
    pf = _head_name(age, s01)[:-4]
    for t in gf.TEMPLATES:
        x = w.get(t, 0.0)
        m = model.mesh(pf + "Arch" + t + "LOD15") if x else None
        if not m:
            continue
        lut = {}
        for i, (u, v) in enumerate(m.uv):
            lut.setdefault(face3d._key(u, v), i)
        for j, (u, v) in enumerate(H.uv):
            i = lut.get(face3d._key(u, v))
            if i is not None and j not in lock:
                for c in range(3):
                    off[j][c] += x * (m.v[i][c] - H.v[j][c])
    if age != 5:
        af = model.mesh("afFaceLOD15")
        al = {}
        for i, (u, v) in enumerate(af.uv if af else ()):
            al.setdefault(face3d._key(u, v), i)
        for s in gf.names_sliders:
            x = w.get(s, 0.0)
            m = model.mesh(s + "LOD15") if x and af else None
            if not m:
                continue
            x *= gf.scale(s, age, x)
            done = set()   # (2430: a slider's far mesh has a point for each triangle's corner, so a texture place comes several times and counts once)
            for q, (u, v) in zip(m.v, m.uv):
                k = face3d._key(u, v)
                i, js = al.get(k), at.get(k)
                if i is None or js is None or k in done:
                    continue
                done.add(k)
                d = [af.v[i][c] - q[c] for c in range(3)]
                d = [y if abs(y) >= 1e-4 else 0.0 for y in d]
                if math.hypot(*d) < 1e-4:
                    continue
                for j in js:
                    for c in range(3):
                        off[j][c] += x * d[c]
    return H, off


def face_shapes(planner, w, base_raw, rest=None):
    """The baked face record (bytes) for face values `w`, on the corners and texture places of a premade's own
    record `base_raw`; and {key: (old {uv: offset}, new {uv: offset})} for moving the face meshes the same way.
    rest (N2, 2 Jan 2027): {key: {uv: offset}}, a copied Sim's face beyond what the sliders make, added at every age it has."""
    gf = planner.game_faces()
    if gf is None:
        raise Cannot("the game's face sliders aren't read yet")
    parsed = lxnr.parse(base_raw)
    shapes, keys = parsed["shapes"], list(parsed["shapes"])
    out, moved = {}, {}
    for key in keys:
        age, s01, lod = key & 0xFF, (key >> 8) & 0xFF, (key >> 16) & 0xFF
        if age not in (0, 1, 2, 3, 4, 5) or s01 not in (0, 1) or lod not in (0, 15):
            raise Cannot("a premade's face record has a key the tracker doesn't know")
        if lod == 0:
            st = gf.stages.get("%d|%d|0|0" % (age, s01))
            if not st:
                raise Cannot("the game's head for one of the ages isn't read")
            uvs, offs = st["uv"], gf.project(w, age, s01)
        else:
            got = _far_offsets(planner, gf, w, age, s01)
            uvs, offs = (got[0].uv, got[1]) if got else ([], [])
        lut = {}
        for uv, o in zip(uvs, offs):
            lut.setdefault(face3d._key(uv[0], uv[1]), o)
        vec, old, new, more = shapes[key], {}, {}, (rest or {}).get(key) or {}
        res = []
        for k in range(0, len(vec), 2):
            o, uv = vec[k], vec[k + 1]
            kk = face3d._key(uv[0], uv[1])
            x = lut.get(kk, (0.0, 0.0, 0.0))
            if kk in more:
                x = [a + b for a, b in zip(x, more[kk])]
            old.setdefault(kk, o)
            new.setdefault(kk, tuple(x))
            res += [tuple(x), uv]
        out[key] = res
        moved[key] = (old, new)
    return lxnr.build(parsed["version"], keys, out), moved


def _gmdc_positions(d):
    """(offset, count) of a face mesh's own positions (the one position element that isn't a blend shape)."""
    o = [0]

    def u32():
        v = struct.unpack_from("<I", d, o[0])[0]
        o[0] += 4
        return v

    def s7():
        n = shift = 0
        while True:
            b = d[o[0]]
            o[0] += 1
            n |= (b & 0x7F) << shift
            shift += 7
            if not b & 0x80:
                break
        o[0] += n
    if u32() != 0xFFFF0001:
        raise Cannot("a premade's face mesh isn't laid out as the tracker expects")
    n = u32()   # (not "o[0] += 16 * u32()": that would lose u32's own step forward)
    o[0] += 16 * n
    n = u32()
    o[0] += 4 * n
    s7(); u32(); ver = u32(); s7(); u32(); u32(); s7()
    found = []
    for _ in range(u32()):
        u32(); ident = u32(); rep = u32(); u32(); u32(); size = u32()
        at = o[0]
        o[0] += size
        ic = u32()
        o[0] += ic * (2 if ver == 4 else 4)
        if ident == face3d.E_POS and rep == 0 and size and not ic:   # (the empty ones are unused slots)
            found.append((at, size // 12))
    if len(found) != 1:
        raise Cannot("a premade's face mesh isn't laid out as the tracker expects")
    return found[0]


def move_mesh(d, old, new):
    """A face mesh with each point moved from its old offset to its new one (matched by texture place); points the
    record doesn't cover (inside the mouth) stay."""
    m = face3d.Mesh(d)
    at, n = _gmdc_positions(d)
    if n != len(m.v) or len(m.uv) != n:
        raise Cannot("a premade's face mesh isn't laid out as the tracker expects")
    out = bytearray(d)
    for j, (p, uv) in enumerate(zip(m.v, m.uv)):
        k = face3d._key(uv[0], uv[1])
        a, b = old.get(k), new.get(k)
        if a is None or b is None:
            continue
        struct.pack_into("<3f", out, at + 12 * j, *(p[c] - a[c] + b[c] for c in range(3)))
    return bytes(out)


# ---------------------------------------------------------------- the face's material
def s7(text):
    b = text.encode("latin1")
    n, out = len(b), bytearray()
    while True:
        out.append((n & 0x7F) | (0x80 if n > 0x7F else 0))
        n >>= 7
        if not n:
            return bytes(out) + b


def _material_body(m):
    out = s7(m["description"]) + s7(m["kind"]) + struct.pack("<I", len(m["props"]))
    for k, v in m["props"]:
        out += s7(k) + s7(v)
    return out + struct.pack("<I", len(m["textures"])) + b"".join(s7(t) for t in m["textures"])


def face_material(d, layers, families, stage, s01, tone, hair, skin=None, own_hair=None, worn=()):
    """The premade's face material with the photo Sim's layers (skin first; then eyes, make-up, facial hair and
    brows in the game's order), their overlay families, tones, stage and sex. Everything else stays. skin (17 Dec
    2026): a made skin tone's family, written in place of the game tone `tone`; own_hair (8.44) the same for hair;
    worn (656): the families of their glasses and jewellery, which have no layer."""
    from studio import cc_check
    m = cc_check.read_rcol(d, T_TXMT)["block"]
    old = dict(m)
    old["props"] = list(m["props"].items())
    body = _material_body(old)
    if not d.endswith(body):
        raise Cannot("a premade's face material isn't laid out as the tracker expects")
    fams = sorted({families[x.replace("-", "_")] for x in layers[1:]} | set(worn))
    tones = {"cafSkinTone": skin or "0000000%d-0000-0000-0000-000000000000" % tone,
             "cafHairTone": own_hair or "0000000%d-0000-0000-0000-000000000000" % hair}
    props, done = [], set()
    for k, v in m["props"].items():
        if re.fullmatch(r"baseTexture\d+", k):
            if "base" not in done:
                props += [("baseTexture%d" % n, t) for n, t in enumerate(layers)]
                done.add("base")
            continue
        if re.fullmatch(r"cafOverlay\d+", k):
            if "caf" not in done:
                props += [("cafOverlay%d" % n, g + ",") for n, g in enumerate(fams)]
                done.add("caf")
            continue
        v = {"cafNumOverlays": str(len(fams)), "numTexturesToComposite": str(len(layers)),
             "compositeBaseTextureName": composite_name(layers), "stdMatBaseTextureName": layers[0],
             "paramAge": str(stage), "paramGender": str(s01), **tones}.get(k, v)
        props.append((k, v))
    if done != {"base", "caf"}:
        raise Cannot("a premade's face material isn't laid out as the tracker expects")
    props.sort(key=lambda kv: kv[0])
    new = dict(m, props=props, textures=[layers[0], composite_name(layers)])
    return d[:-len(body)] + _material_body(new)


def composite_name(layers):
    return "_".join(x.replace("-", "_") for x in layers) + "-diffuse"


# ---------------------------------------------------------------- hair and clothes
def _ref(key):
    g, i = key.split(":")
    return (T_GZPS, int(g, 16), int(i, 16), 0)


def pick_hair(planner, style, premade_key, sex, stage, colour, seed=1):
    """The hair part (key) of the photo Sim's style for this age, sex and colour (elders grey); else the one Studio
    draws them in (B: the game's hairstyle plan for a photo Sim, seed 1 as studio_server.photo_face draws it), so the
    game gets what the player saw and never a hat; else the first style the game has for them. None if there's none.
    premade_key: kept for older callers, no longer used: a premade's own hair is often a hat (amhairhatcowboydome,
    g49), and the parts the hair list leaves out (hats, caps, berets) were then replaced by the alphabetically first
    style, which for men is Bigfoot's."""
    import random
    db = planner._hair_db()
    want, bit = ("grey" if stage == 4 else colour), face3d.AGE_BITS[stage]
    gz = planner.install.idx.get("gzps") or {}
    hats = hat_families(gz)

    def order(q):
        """(2432) Everyday's own first, and never a hat's set where the style has one without. The game keeps the same hair again under a hat's family, for
        when the hat is off: with that one Mortimer Goth wore a camouflage beret every day, and a low bun's Sim had earmuffs in winter."""
        v = gz.get(q["key"]) or ()
        return (len(v) > 6 and bool(v[6]) and not v[6] & 7, q.get("fam") in hats, q["clone"], q["name"])
    fits = [p for p in db["parts"] if p["ages"] & bit and p["sex"] in (sex, "u") and p["colour"] == want
            and len(part_tone(planner, p["key"]).strip("0-")) < 2]   # (2250: never one in a custom hair colour, which the game takes off: an elder's grey was a blue one's)
    p = db["by_key"].get(style or "")
    if p:
        same = sorted((q for q in fits if q["group"] == p["group"]), key=lambda q: (order(q)[0], q.get("fam") != p.get("fam")) + order(q))
        if same:
            return same[0]["key"]
    fits.sort(key=order, reverse=True)   # (the best of a name last, so it's the one kept)
    names = {q["name"]: q["key"] for q in fits}
    for nm in planner.hair_plan(sex, colour, None, random.Random(seed)).get(stage, []):
        if nm in names:
            return names[nm]
    fits.sort(key=order)
    return fits[0]["key"] if fits else None


def hat_families(gz):
    """(2432) The families (ids) of the index's hair parts with a hat, mask or earmuffs among them (flag 2): a Sim wearing any of their parts has the lot,
    the hat coming on with the kinds of clothes it's for."""
    return {v[2] for v in gz.values() if len(v) > 5 and isinstance(v[5], int) and v[5] & 2 and v[2]}


def part_tone(planner, key):
    """A hair part's hairtone as the 3D index read it, in small letters ("" when it wasn't read)."""
    v = (planner.install.idx.get("gzps") or {}).get(key) or ()
    return str(v[8] if len(v) > 8 and v[8] else "").lower()


def pick_own_hair(planner, style, sex, stage, family):
    """(8.44) The hair part (key) in a custom hair colour (its hairtone's GUID) for this age and sex, of the photo Sim's
    style if it comes in that colour, or None. Never for elders: the game keeps theirs grey (r82)."""
    if not family or stage == 4:
        return None
    db, bit = planner._hair_db(), face3d.AGE_BITS[stage]
    p = db["by_key"].get(style or "")
    same = sorted((q for q in db["parts"] if p and q["group"] == p["group"] and q["ages"] & bit and q["sex"] in (sex, "u")
                   and part_tone(planner, q["key"]) == family), key=lambda q: (q["clone"], q["name"]))
    return same[0]["key"] if same else None


def wear_kind(category):
    """(1096) What clothes of these categories are worn for: "" for every day, else one of WEAR_KINDS."""
    return "" if not category or category & EVERYDAY else next((k for k, bit in WEAR_KINDS.items() if category & bit), "")


def wears(raw):
    """(1143) The kind of wear a saved Sim (package bytes) has clothes of their own under beside the everyday ones, "" for none: records made
    before 8.82 don't say."""
    p = dbpf.Package("a saved Sim", raw)
    a = props(next(p.data(e) for e in p.entries if e[0] == T_AGED))
    kinds = {int(v) >> 16 for k, v in a.items() if re.fullmatch(r"lk\d+", k)}
    return next((n for n, bit in WEAR_KINDS.items() if bit in kinds), "")


def pick_clothes(planner, outfit, sex, stage, bottom=None, worn_as=0):
    """[(AGED part key, part key)] for the photo Sim's clothes at this age, under the kind of wear they're for (wear_kind): a whole outfit, or a
    top with a bottom to go with it (`bottom`, the one chosen for them, where it's made for this age, sex and kind of wear; else one picked).
    None if their outfit isn't made for this age and sex (the premade's own are kept then). worn_as (N3): one of WEARS' marks, worn for that
    whatever else they're for, as the game lets any Sim do."""
    outfits = planner.install.idx.get("outfits", {})
    v = outfits.get(outfit or "")
    fits = lambda p: (p[2] or 0) & (8 if stage == 3 else face3d.AGE_BITS[stage]) and (not p[3] or p[3] & face3d.GENDER_BITS[sex])   # noqa: E731
    if not v or not fits(v):
        return None
    part, low, kind = v[5], outfits.get(bottom or ""), worn_as or wear_kind(v[4])
    cats = worn_as or WEAR_KINDS.get(kind, EVERYDAY)
    at = lambda k: k & 0xFFFF | (cats if kind else 1) << 16   # noqa: E731
    if part == 8:
        return [(at(K_BODY), outfit)]
    if part == 4:
        if not (low and low[5] == 16 and fits(low) and (worn_as or not low[4] or low[4] & cats)):
            bottom = planner.bottom_for(outfit, stage, sex)   # (1129: as Scene draws)
        return [(at(K_TOP), outfit), (at(K_BOTTOM), bottom)] if bottom else None
    return None


def clothes_kept_off(planner, outfit, sex, stage, bottom=None):
    """(1123, 1124) Why these clothes can't go on them in the game at this age: "" where they can, "bottom" for a top with nothing to go
    with it, "gone" for clothes no longer in the game or Downloads (2388), else "age" (not made for this age)."""
    if pick_clothes(planner, outfit, sex, stage, bottom):
        return ""
    v = planner.install.idx.get("outfits", {}).get(outfit or "")
    if outfit and not v:
        return "gone"
    bit = 8 if stage == 3 else face3d.AGE_BITS[stage]
    return "bottom" if v and v[5] == 4 and (v[2] or 0) & bit and (not v[3] or v[3] & face3d.GENDER_BITS[sex]) else "age"


# ---------------------------------------------------------------- a made skin tone (17 Dec 2026)
TONE_SIG = ("age", "gender", "outfit", "fitness", "type", "species")   # (a tone's part for one place: Body Shop's
# copies, and so Make for the game's, have their own category and flags, so those aren't compared)


def _package_parts(path, cache):
    """{(group, instance): props} of every Create-a-Sim part (GZPS) in one package, read once per make."""
    if path not in cache:
        pk, got = dbpf.Package(path), {}
        for e in pk.entries:
            if e[0] == T_GZPS:
                try:
                    got[(e[1], e[2])] = props(pk.data(e))
                except (ValueError, struct.error, KeyError):
                    continue
        cache[path] = got
    return cache[path]


def worn_part_props(planner, ref, cache):
    """The props of a part a premade wears (ref: (type, group, instance, instance2)), read from the package that
    holds its list of parts in the 3D index (the bare-skin parts aren't in its hair or outfit lists), or None."""
    idx = planner.install.idx
    tail = ":%08x:%08x" % ref[1:3]
    for k in (idx.get("idr") or {}):
        if k.endswith(tail):
            got = _package_parts(idx["pkgs"][int(k.split(":")[0])], cache).get(ref[1:3])
            if got:
                return got
    return None


def made_tone_parts(planner, guid, cache, any_maker=False):
    """{TONE_SIG values: (group, instance)} of a skin tone made in Studio (every part named "s2t_..."), from the
    packages the 3D index lists its faces in. Cannot if there's no such tone or a part isn't one Studio made. any_maker
    (8.44, cc_check.CUSTOM_LOOKS): a tone from Downloads by anyone."""
    idx = planner.install.idx
    paths = sorted({idx["pkgs"][v[1]] for v in (idx.get("skinfaces") or {}).values()
                    if len(v) > 2 and isinstance(v[1], int) and v[2] == guid})
    out = {}
    for path in paths:
        for (g, i), pr in sorted(_package_parts(path, cache).items(), key=lambda kv: str(kv[1].get("name"))):
            if str(pr.get("skintone", "")).lower() != guid:
                continue
            if not any_maker and not str(pr.get("name", "")).startswith("s2t_"):
                raise Cannot("their skin tone wasn't made in Studio")
            out.setdefault(tuple(pr.get(k) for k in TONE_SIG), (g, i))
    if not out:
        raise Cannot("their skin tone isn't in Downloads")
    return out


# ---------------------------------------------------------------- the whole Sim
def file_stem(name, sha256=None):
    """The package's file name (without ".package"): "Sims 2 Tracker <name> <tag>", letters, digits and spaces only.
    (17 Dec sitting, research r49) The game keeps a Sim Bin picture per file name (Thumbnails\\CASThumbnails.package,
    never touched by the tracker), so a Sim put in again under an old name showed the old picture: the tag, the first
    six characters of the file's SHA-256, gives each different Sim a name the game hasn't drawn before."""
    from studio.plaintext import file_words
    clean = re.sub(r"[^A-Za-z0-9 ]+", " ", file_words(name or ""))   # (916: "Zoë's" is "Zoes", not "Zo s")
    clean = re.sub(r" +", " ", clean).strip()[:40].strip()
    tag = " " + sha256[:6] if isinstance(sha256, str) and re.fullmatch(r"[0-9a-f]{6,}", sha256) else ""
    return "Sims 2 Tracker " + (clean or "photo Sim") + tag


def make(planner, install, spec, photo_names, age=None, extra_families=None, skin_tone=None, any_maker=False, own_hair=None, hair_part=None, acc=None, rest=None):
    """A photo Sim (studio_server's spec) as a saved Sim package: {"raw": bytes, "file": stem, "age", "held": how many
    face values were brought within -2..2 or the dead zone, "kept_clothes": clothes_kept_off's word if their chosen clothes weren't made
    for this age, "bottom": the bottom put on with a top they chose (None without one), "hair": the hair part used}. photo_names(spec, stage): the face's texture layers. extra_families (Phase
    4b, 2b): {layer name: family} for layers photo_names adds that aren't the game's own (a photo Sim's face details),
    filled in by photo_names itself. skin_tone (17 Dec 2026, studio_server.MADE_TONE_IN_GAME): the family of a skin tone
    made in Studio, worn in place of the premade's game tone: its face, bald head and bare body parts, the AGED's
    skincolor, the skin part's and face material's tone; any_maker: it may be anyone's from Downloads. own_hair (8.44):
    a custom hair colour's GUID, worn if the Sim's style comes in it for this age ("own_hair" in the answer says so).
    An eye layer in extra_families is their eye colour, by its family. acc (656): their glasses and jewellery, (worn.chosen's
    list, worn.pieces' fit, and its made ones if any); "worn" in the answer is what cc_check must know of them, [] when they couldn't be fitted.
    rest: face_shapes'. Raises Cannot."""
    from studio import worn
    age = age if age in AGES else spec.get("age") if spec.get("age") in AGES else "Adult"
    flag, stage = AGES[age]
    sex = spec["sex"]
    gender, s01 = (1, 1) if sex == "f" else (2, 0)
    tone, colour = spec["tone"], spec["hair"]
    if spec.get("v") != 2:
        raise Cannot("this Sim was made before the tracker used the game's own face sliders; fit the face again first")
    base = next((p for p in premades(install) if (p["age"], p["gender"], p["tone"]) == (flag, gender, tone)), None)
    if base is None:
        raise Cannot("the game's own Sims of this age, sex and skin tone couldn't be read")
    pkg = dbpf.Package(base["path"])
    ents = [e for e in pkg.entries if e[1] == base["group"]]
    data = {(e[0], e[2], e[3]): pkg.data(e) for e in ents}
    one = lambda t, i=None: next(v for (tt, ii, _), v in data.items() if tt == t and (i is None or ii == i))   # noqa: E731
    w, held = written_fit(spec["fit"])
    face_raw, moved = face_shapes(planner, w, one(T_FACE, 1), rest)

    # the AGED's parts: hair, face, clothes, then the naked parts Create-a-Sim draws (as the premade has them)
    head, idr = read_parts(one(T_IDR, 1))
    a = props(one(T_AGED, 1))
    n = a["listcnt"]
    wear = [(int(a["lk%d" % k]), idr[a["le%d_0" % k]]) for k in range(n)]
    if any(int(a.get("ls%d" % k, 0) or 0) != 1 for k in range(n)) or idr[1] != (0, 0, 0, 0) or idr[0][0] != T_CRES:
        raise Cannot("a premade's list of parts isn't laid out as the tracker expects")
    own_colour = own_hair
    own_hair = next(("%08x:%08x" % r[1:3] for k, r in wear if k == K_HAIR), None)
    if hair_part:   # (657: a hairstyle made in Studio or from Downloads, which pick_hair's list doesn't have; studio_server._made_hair)
        tone_of = part_tone(planner, hair_part)
        own_colour = own_colour if tone_of == str(own_colour or "").lower() else None
        if not own_colour and tone_of.strip("0-") and not re.fullmatch(r"0000000[1-5]-0000-0000-0000-000000000000", tone_of):
            hair_part = None   # (in a colour of its own the Sim won't have: the game would take it off again)
    hair = hair_part or pick_own_hair(planner, spec.get("style"), sex, stage, own_colour)
    if not hair:
        own_colour, hair = None, pick_hair(planner, spec.get("style"), own_hair, sex, stage, colour)
    if hair is None:
        raise Cannot("the game has no hairstyle for this age in that colour")
    clothes = pick_clothes(planner, spec.get("outfit"), sex, stage, spec.get("bottom"))
    kind = clothes[0][0] >> 16 if clothes and clothes[0][0] >> 16 != 1 else 0   # (1096: not for every day: beside the premade's own, which stay on)
    special, clothes = (clothes, None) if kind else ([], clothes)
    sets, kept_off = {kind: special} if kind else {}, []   # {a kind of wear's mark: its clothes}
    for name, (top, low) in (spec.get("wears") or {}).items():   # (N3: an outfit for each occasion)
        got = pick_clothes(planner, top, sex, stage, low, WEARS[name])
        if got:
            sets[WEARS[name]] = got
        else:
            kept_off.append(name)
    out_wear = []
    for k, r in wear:
        if k == K_HAIR:
            out_wear.append((k, _ref(hair)))
        elif k in (K_TOP, K_BODY, K_BOTTOM):
            if clothes is None:
                out_wear.append((k, r))
        else:
            out_wear.append((k, r))
    if clothes is not None:
        at = next(n for n, (k, _) in enumerate(out_wear) if k == K_FACE) + 1
        out_wear[at:at] = [(k, _ref(x)) for k, x in clothes]
    if skin_tone:
        skin_tone = skin_tone.lower()
        cache, mine, theirs = {}, made_tone_parts(planner, skin_tone, {}, **({"any_maker": True} if any_maker else {})), str(a.get("skincolor", "")).lower()
        for n, (k, r) in enumerate(out_wear):
            pr = worn_part_props(planner, r, cache) if r[0] == T_GZPS else None
            if not pr or str(pr.get("skintone", "")).lower() != theirs:
                continue
            got = mine.get(tuple(pr.get(x) for x in TONE_SIG))
            if got is None:
                raise Cannot("their skin tone has no %s for this age" % ("face" if pr.get("outfit") == 2 else "bare body"))
            out_wear[n] = (k, (T_GZPS,) + got + (0,))
    neck, no_neck = worn.necklaces(install, acc[0], stage, s01) if acc else ([], [])   # (P7: no piece of its own, only its key below)
    faced = [x for x in acc[0] if x[0] != worn.NECKLACE] if acc else []
    try:
        fitted, unfitted = worn.pieces(planner, install, faced, stage, s01, moved[stage | s01 << 8][1], *acc[1:]) if faced else ([], [])
    except worn.Cannot as e:
        log.info("Studio: a photo Sim's glasses and jewellery were left off: %s", e)
        fitted, unfitted = [], [menu for menu, _ in faced]
    listed = [(k, [r]) for k, r in out_wear]
    if fitted:   # (656: their parts beside the face's own, and jewellery once more under its own key, after the clothes)
        at = next(n for n, (k, _) in enumerate(listed) if k == K_FACE)
        listed[at][1].extend((T_GZPS, GROUP, k + 1, 0) for k in range(1, len(fitted) + 1))
    jewels = [got["key"] for got, _ in fitted if got["jewellery"]] + [got["key"] for got in neck]
    if jewels:
        at = max(n for n, (k, _) in enumerate(listed) if k in (K_FACE, K_TOP, K_BODY, K_BOTTOM)) + 1
        listed.insert(at, (worn.K_JEWEL, jewels))
    if sets:   # (in the keys' order, as the game's are; hair, face and jewellery are the everyday ones, by the same places in the list)
        again = [(k & 0xFFFF | bit << 16, k) for bit in sets for k, _ in listed if k in (K_HAIR, K_FACE, worn.K_JEWEL)] + [(k, [_ref(x)]) for got in sets.values() for k, x in got]
        listed = sorted(listed + again, key=lambda x: x[0])
    new_idr = [idr[0], idr[1], idr[2]] + [r for _, rs in listed if isinstance(rs, list) for r in rs]
    new_idr = [(t, GROUP if g == base["group"] else g, i, i2) for t, g, i, i2 in new_idr]
    # (r82, 18 Dec) elders' hair is grey whatever the photo's colour, as their hairstyle (pick_hair), brows and beard
    # already were; a black-haired elder's description said black, and the game re-dressed him on moving in
    hair_tone = 5 if stage == 4 else HAIR_TONES.index(colour) + 1
    fams = overlay_families(install)
    eye = fams.get("uuface_eye_" + spec["eye"])
    layers = photo_names(spec, stage)
    if skin_tone:
        face_layer = planner.skin_face(skin_tone, stage, sex)
        if not face_layer:
            raise Cannot("their skin tone has no face for this age")
        layers = [face_layer] + list(layers[1:])
    fams = {**fams, **{k.replace("-", "_"): v for k, v in (extra_families or {}).items()}}
    eye = (extra_families or {}).get(layers[1], eye)
    missing = [x for x in layers[1:] if x.replace("-", "_") not in fams]
    if eye is None or missing:
        raise Cannot("the game's record for “%s” couldn't be found" % (missing[0] if missing else "uuface-eye-" + spec["eye"]))
    hair_guid = own_colour or "0000000%d-0000-0000-0000-000000000000" % hair_tone
    changes = {"eyecolor": (STR, eye), "haircolor": (STR, hair_guid),
               "listcnt": (U32, len(listed))}
    if skin_tone:
        changes["skincolor"] = (STR, skin_tone)
    at, places = 3, {}
    for k, (key, rs) in enumerate(listed):
        if isinstance(rs, list):
            places[key], at = list(range(at, at + len(rs))), at + len(rs)
        else:
            places[key] = places[rs]
        for n, place in enumerate(places[key]):
            changes["le%d_%d" % (k, n)] = (U32, place)
        changes["lk%d" % k] = (STR, str(key))
        changes["ls%d" % k] = (STR, str(len(places[key])))
    aged = with_values(one(T_AGED, 1), changes, drop=(r"le\d+_0", r"lk\d+", r"ls\d+"))
    skin = with_values(one(T_GZPS, 1), {"hairtone": (STR, hair_guid),
                                        **({"skintone": (STR, skin_tone)} if skin_tone else {})})

    res = []
    old_text = ("0x%08x" % base["group"]).encode()
    binx = next(k for k in data if k[0] == T_BINX)
    for (t, i, i2), d in sorted(data.items()):
        if t == T_FACE:
            d = face_raw
        elif t == T_AGED:
            d = aged
        elif t == T_GZPS:
            d = skin
        elif t == T_IDR and i == 1:
            d = part_list(new_idr, head)
        elif t == T_IDR and i == binx[1]:
            d = part_list([(0, 0, 0, 0), SAVED_BIN + (0,), (T_AGED, GROUP, 1, 0)], read_parts(d)[0])
        elif t == T_IDR:
            h, refs = read_parts(d)
            d = part_list([(tt, GROUP if g == base["group"] else g, ii, jj) for tt, g, ii, jj in refs], h)
        elif t == T_BINX:
            d = with_values(d, {"binidx": (U32, 1), "objectidx": (U32, 2)})
        elif t == T_GMDC:
            name = d[:400]
            m = re.search(rb"age(\d)_0(LOD15)?_gmdc", name)
            if not m or int(m.group(1)) != stage:
                raise Cannot("a premade's face mesh isn't the one for its age")
            key = stage | s01 << 8 | (0xF0000 if m.group(2) else 0)
            if key not in moved:
                raise Cannot("a premade's face record lacks its own age")
            d = move_mesh(d, *moved[key])
        elif t == T_TXMT:
            d = face_material(d, layers, fams, stage, s01, tone, hair_tone, skin_tone, own_colour, [got["family"] for got, _ in fitted] + [got["family"] for got in neck])
        d = d.replace(old_text, b"0xffffffff")   # (names carry the group as text, the same length)
        res.append((t, GROUP, i, i2, d))
    for k, (got, pts) in enumerate(fitted, 1):
        res += worn.make_piece(got, worn.model_for(install, stage), skin, stage, k, pts)
    from studio import dbpf_write
    raw = dbpf_write.package_bytes(res)
    sha = hashlib.sha256(raw).hexdigest()
    if OWN_GROUP_IN_GAME:   # (r74)
        raw = dbpf_write.package_bytes(in_group(res, own_group(file_stem(spec.get("name")), sha)))
        sha = hashlib.sha256(raw).hexdigest()
    return {"raw": raw, "file": file_stem(spec.get("name"), sha), "age": age, "held": held,
            "kept_clothes": bool(clothes is None and not special and spec.get("outfit")) and clothes_kept_off(planner, spec["outfit"], sex, stage, spec.get("bottom")), "bottom": next((x for k, x in clothes or special if k & 0xFFFF == K_BOTTOM & 0xFFFF), None),
            "wear": next((n for n, bit in WEAR_KINDS.items() if bit == kind), ""), "hair": hair, "wears": sorted(n for n in spec.get("wears") or {} if n not in kept_off), "unwears": kept_off, "sha256": sha, "own_hair": bool(own_colour),
            "worn": [worn.note(got) for got, _ in fitted] + [worn.note(got) for got in neck], "unworn": unfitted + no_neck,
            "base": "%08x" % base["group"]}
