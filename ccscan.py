"""Custom content checker (read-only): everything in one game's Downloads folder.

Looks for what the Sims 2 community's own tools look for (HCDU Plus and SG Checker from Sims2Tools,
SimPE's scans, Delphy's Download Organiser), from the files alone:
- files the game can't use: damaged packages, packages for The Sims 3 or 4, .sims2pack files that
  were never installed, archives never unpacked, program files (.asi, .dll, .exe) in the wrong folder;
- mods that change the same game behaviour (BHAV and friends in a shared group) in different ways:
  only one of them works: the one the game reads last (Windows folder order, loadorder.key);
- the same file twice, the same item in two files, two objects with the same ID (GUID);
- missing parts: recolours whose mesh isn't installed, materials whose texture isn't, models whose
  pieces aren't, objects whose model isn't (checked against Downloads and the game's own files);
- heavy items: very large textures and very detailed meshes;
- what replaces or changes the game itself (global mods, default replacements): worth knowing when
  something odd happens after a pack or patch.

Names become resource IDs the way the game does it (checked on downloaded custom content,
2026-12-01): instance = CRC-24 (OpenPGP) of the lower-case name | 0xFF000000, second instance =
CRC-32/MPEG-2 of it, group from a "##0x1C050000!" prefix when there is one (Sims2Tools' Hashes).
It never changes, moves or deletes a file.
"""
import array
import hashlib
import os
import re
import struct
import sys
import time
import zlib
from concurrent.futures import ThreadPoolExecutor

import ccfolder
import dbpf
import safefile
from dbpf import qfs_decompress
import face3d
import knownmods
import loadorder
from winwords import why
import safefile

T = {"BHAV": 0x42484156, "BCON": 0x42434F4E, "TTAB": 0x54544142, "TTAs": 0x54544173, "TRCN": 0x5452434E,
     "OBJf": 0x4F424A66, "OBJD": 0x4F424A44, "STR#": 0x53545223, "GLOB": 0x474C4F42, "TPRP": 0x54505250,
     "TXTR": 0x1C4A276C, "TXMT": 0x49596978, "GMDC": 0xAC4F8687, "GMND": 0x7BA3838C, "SHPE": 0xFC6EB1F7,
     "CRES": 0xE519C933, "LIFO": 0xED534136, "GZPS": 0xEBCF3E27, "MMAT": 0x4C697E5A, "3IDR": 0xAC506764,
     "XOBJ": 0xCCA8E925, "XMOL": 0x0C1FE246, "DIR": 0xE86B1EEF, "MATSHAD": 0xCD7FE87A}
NAMES = {v: k for k, v in T.items()}
BEHAVIOUR = {T[k] for k in ("BHAV", "BCON", "TTAB", "TTAs", "TRCN", "OBJf", "OBJD", "STR#", "GLOB", "TPRP")}
SCENE = {T[k] for k in ("TXTR", "TXMT", "GMDC", "GMND", "SHPE", "CRES", "LIFO", "GZPS", "MMAT", "XOBJ", "XMOL")}
RCOL = {T[k] for k in ("TXTR", "TXMT", "GMDC", "GMND", "SHPE", "CRES", "LIFO")}
WANTED = BEHAVIOUR | SCENE
LOCAL = 0xFFFFFFFF
MESHES = {0xE519C933, 0xFC6EB1F7, 0x7BA3838C, 0xAC4F8687}   # CRES, SHPE, GMND, GMDC: without these an item can't show at all
WHAT = {T["TXTR"]: "texture", T["LIFO"]: "texture", T["TXMT"]: "material", T["GMDC"]: "mesh", T["GMND"]: "mesh",
        T["SHPE"]: "shape", T["CRES"]: "model", T["GZPS"]: "outfit or hair part", T["MMAT"]: "object recolour"}
ARCHIVES = (".zip", ".rar", ".7z", ".tar", ".gz")
PROGRAMS = (".asi", ".dll", ".exe", ".bat", ".cmd", ".msi", ".ps1", ".vbs")
OFF = (".noload", ".disabled", ".off", ".bak", ".old")
BIG_TEXTURE = 2048        # the r/sims2help wiki calls 2K textures a big cause of pink flashing
DETAILED_MESH = 20000     # triangles; the game's own hair and clothes are a few thousand
LONG_PATH = 250           # Windows' classic limit is 260 characters for a whole path
CHUNK = 1 << 20           # whole files are hashed this much at a time (audit CS2)
MAX_PART = 64 << 20       # a part bigger than this is hashed but not looked inside: no real one comes near it
CACHE_VERSION = 4         # raise when read_package's record changes: older cached records are then read again
#                           (2: the game's own loader rules, research G8; 3: packages wrapped in other files and
#                           parts listed twice, G8 follow-up; 4: material shaders, for knownmods' shader fixes)
MAX_TWICE = 50            # parts listed twice in one package kept in its record, at most
MAX_SHADERS = 200         # material shaders kept in one package's record, at most (the game has about 1,100 in all)
SAVE_EVERY = 30           # seconds between saves of the per-file cache during a check (a Stop keeps what's done)
STATES = ("ok", "broken", "crash", "wrong_game", "too_big")
# What to do about a damaged file, by what the game does with it (research G8: the game refuses a package whose
# header or index doesn't add up, but opens one with a damaged part and only that part fails).
FIX_REFUSED = "Download it again from where you got it, or remove it. The game won't open it, so nothing in it can show up."
FIX_CRASH = "Remove it, or download it again from where you got it. Damage like this can crash the game while it loads."
FIX_PARTS = ("Download it again from where you got it. The game opens the rest of the file, but whatever uses these "
             "parts may be missing or look wrong.")
FIX_LOCKED = "Close any program that might be using it, then check again."
# How long the parts of a check take, for a progress bar that moves evenly (measured on a Ryzen 7 with an NVMe drive;
# only the proportions matter). Reading from the drive and hashing let go of Python's lock, so packages are read
# ahead on READERS threads: that helps most the first time, when the files come off the drive.
READERS = max(2, min(8, (os.cpu_count() or 2)))
COST_GAME_PACKAGE = 0.0015   # seconds to read the index of one of the game's packages
COST_FILE = 0.002            # seconds per file in Downloads, read or not
READ_RATE = 80e6             # bytes a second, reading packages that changed since the last check
COST_FINDINGS = 0.0003       # seconds per package to work the findings out at the end
INDEX_MAGIC = b"S2T-GAMEINDEX-1:"
HEAD_ONLY = {T[k] for k in ("GMDC", "GMND", "CRES", "LIFO")}   # only their links and name are read: at the start
HEAD = 16384              # bytes: room for the most links a file may have (500) and its name after them


# ---------------------------------------------------------------- names -> resource IDs

def crc24(data):
    crc = 0xB704CE
    for b in data:
        crc ^= b << 16
        for _ in range(8):
            crc <<= 1
            if crc & 0x1000000:
                crc ^= 0x1864CFB
    return crc & 0xFFFFFF


crc32_mpeg2 = dbpf.crc32_mpeg2   # (one table for the whole tracker, in dbpf; ccscan.crc32_mpeg2 stays its name here)


SUFFIX = {T["TXTR"]: "_txtr", T["TXMT"]: "_txmt", T["CRES"]: "_cres", T["SHPE"]: "_shpe", T["GMND"]: "_gmnd", T["GMDC"]: "_gmdc"}


def guid_from(seed, taken):
    """A GUID not in `taken` from `seed` (a made thing's name): the same name gives the same one while it's free. None if none is."""
    g = zlib.crc32(seed.encode("latin1")) & 0xFFFFFFFF
    for k in range(64):
        cand = (g + k * 0x9E3779B1) & 0xFFFFFFFF
        if cand not in taken and cand not in (0, 0xFFFFFFFF) and cand & 0xFF000000 != 0xFF000000:
            return cand
    return None


def name_key(name, t):
    """(group or None, instance, second instance) of a scene-graph resource called `name`."""
    group = None
    m = re.match(r"##0x([0-9a-fA-F]{8})!(.*)$", name.strip())
    if m:
        group, name = int(m.group(1), 16), m.group(2)
    base = name.strip().lower()
    suffix = SUFFIX[t]
    if not base.endswith(suffix):
        base += suffix
    data = base.encode("latin1", "replace")
    return group, crc24(data) | 0xFF000000, crc32_mpeg2(data)


# ---------------------------------------------------------------- small readers

def _s7(d, o):
    """A length-prefixed string (7 bits a byte for the length, like .NET's BinaryReader)."""
    n = shift = 0
    while True:
        b = d[o]
        o += 1
        n |= (b & 0x7F) << shift
        shift += 7
        if not b & 0x80:
            break
    return d[o:o + n].decode("latin1"), o + n


def rcol_links(d):
    """The resources a model, mesh or material file says it uses: [(type, group, instance, instance2)]."""
    count = struct.unpack_from("<I", d, 0)[0]
    versioned = count == 0xFFFF0001
    o = 4
    if versioned:
        count = struct.unpack_from("<I", d, 4)[0]
        o = 8
    if count > 500:
        raise ValueError("not a scene-graph file")
    out = []
    for _ in range(count):
        if versioned:
            g, i, i2, t = struct.unpack_from("<4I", d, o)
            o += 16
        else:
            g, i, t = struct.unpack_from("<3I", d, o)
            i2 = None
            o += 12
        out.append((t, g, i, i2))
    return out, o


def material_textures(d):
    """Texture names a material (TXMT) uses: its properties ending in "TextureName" and its texture list."""
    _, o = rcol_links(d)
    nblocks = struct.unpack_from("<I", d, o)[0]
    o += 4 + 4 * nblocks
    _, o = _s7(d, o)            # "cMaterialDefinition"
    o += 4
    o += 4                      # its version
    _, o = _s7(d, o)            # "cSGResource"
    o += 8
    _, o = _s7(d, o)            # its own name
    _, o = _s7(d, o)            # description
    _, o = _s7(d, o)            # material type
    out = []
    n = struct.unpack_from("<I", d, o)[0]
    o += 4
    for _ in range(min(n, 500)):
        k, o = _s7(d, o)
        v, o = _s7(d, o)
        if k.endswith("TextureName") and k.startswith("stdMatBase") and v and v.lower() not in ("null", "none"):
            out.append(v)
    return out


# Material names the game makes while it runs (lot walls, roofs and terrain, "n004_lot2!roofmaterial") or that
# its own shapes name without having (bounding boxes, "file1material"): 2,184 of the 45,406 material names in
# the game's own shapes aren't in its files, and nearly all are these. Not worth reporting in custom content.
RUNTIME_MATERIAL = re.compile(r"^(?!##)[^!]*!|boundingbox|^file\d+material$", re.I)


def shape_materials(d):
    """Material names a shape (SHPE) gives its parts. Read to the last byte on all 22,186 of the game's own
    shapes (versions 6, 7 and 8; 6 has no level-of-detail list, and only 8 names a mesh for each item)."""
    _, o = rcol_links(d)
    nblocks = struct.unpack_from("<I", d, o)[0]
    o += 4 + 4 * nblocks
    _, o = _s7(d, o)            # "cShape"
    o += 4
    ver = struct.unpack_from("<I", d, o)[0]
    o += 4
    _, o = _s7(d, o)            # "cSGResource"
    o += 8
    _, o = _s7(d, o)            # its own name
    _, o = _s7(d, o)            # "cReferentNode"
    o += 8
    _, o = _s7(d, o)            # "cObjectGraphNode"
    o += 4
    graph_ver = struct.unpack_from("<I", d, o)[0]
    n = struct.unpack_from("<I", d, o + 4)[0]
    o += 8 + 6 * n              # extensions: enabled, depends, index
    if graph_ver > 3:
        _, o = _s7(d, o)
    if ver != 6:
        n = struct.unpack_from("<I", d, o)[0]
        o += 4 + 4 * n          # levels of detail
    n = struct.unpack_from("<I", d, o)[0]
    o += 4
    if n > 100:
        raise ValueError("not a shape")
    for _ in range(n):          # items: which mesh at which level of detail
        if ver >= 8:
            _, o = _s7(d, o + 5)
        else:
            o += 10
    n = struct.unpack_from("<I", d, o)[0]
    o += 4
    if n > 500:
        raise ValueError("not a shape")
    out = []
    for _ in range(n):          # parts: the mesh group's name, its material's name, 9 more bytes
        _, o = _s7(d, o)
        m, o = _s7(d, o)
        o += 9
        if m:
            out.append(m)
    if o > len(d):
        raise ValueError("cut short")
    return out


def texture_size(d):
    """(width, height) of a texture (TXTR), from the start of its image block."""
    k = d.find(b"cSGResource")
    if k < 0:
        return None
    _, o = _s7(d, k + 11 + 8)
    w, h = struct.unpack_from("<ii", d, o)
    return (w, h) if 0 < w <= 16384 and 0 < h <= 16384 else None


def property_set(d):
    """{name: value} of a property set (MMAT, GZPS...), binary or XML."""
    out = {}
    if d[:4] == b"\xe0\x50\xe7\xcb":
        o = 6
        n = struct.unpack_from("<I", d, o)[0]
        o += 4
        for _ in range(min(n, 400)):
            typ, ln = struct.unpack_from("<II", d, o)
            o += 8
            key = d[o:o + ln].decode("latin1")
            o += ln
            if typ == 0x0B8BEA18:      # text
                vl = struct.unpack_from("<I", d, o)[0]
                out[key] = d[o + 4:o + 4 + vl].decode("latin1")
                o += 4 + vl
            elif typ == 0xCBA908E1:    # yes/no
                out[key] = bool(d[o])
                o += 1
            else:                       # numbers
                out[key] = struct.unpack_from("<I", d, o)[0]
                o += 4
        return out
    text = d.decode("latin1", "replace")
    for m in re.finditer(r'<AnyString key="([^"]+)"[^>]*>([^<]*)</AnyString>', text):
        out[m.group(1)] = m.group(2)
    return out


def idr_refs(d):
    ver, n = struct.unpack_from("<II", d, 4)
    o, size = 12, (16 if ver == 2 else 12)
    out = []
    for _ in range(min(n, 2000)):
        if ver == 2:
            t, g, i, i2 = struct.unpack_from("<4I", d, o)
        else:
            (t, g, i), i2 = struct.unpack_from("<3I", d, o), None
        out.append((t, g, i, i2))
        o += size
    return out


def _resource_name(d):
    """Behaviour resources start with a 64-byte name."""
    n = d[:64].split(b"\0", 1)[0]
    return n.decode("latin1", "replace").strip()


# ---------------------------------------------------------------- what a file is

AGES = [(0x20, "baby"), (0x01, "toddler"), (0x02, "child"), (0x04, "teen"), (0x40, "young adult"), (0x08, "adult"), (0x10, "elder")]
GENDER = {1: "female", 2: "male", 3: "female and male"}
OUTFIT = {1: "Hair", 2: "Face", 4: "Top", 8: "Outfit", 16: "Bottom", 32: "Accessory", 64: "Shoes"}


TEXTURE_SIDE = 8192   # pixels: nothing real is bigger (as cc_deep.MAX_SIDE)


def texture_picture(d, want=128):
    """PNG of a texture (TXTR) at the largest stored size no wider than `want`, or None (a texture kept in
    another file, a format the tracker doesn't read, or a damaged one)."""
    import face3d
    k = d.find(b"cSGResource")
    if k < 0:
        return None
    _, o = _s7(d, k + 11 + 8)
    w, h, fmt, mips = struct.unpack_from("<4I", d, o)
    if not (1 <= w <= TEXTURE_SIDE and 1 <= h <= TEXTURE_SIDE):
        return None   # damaged: decoding would reserve gigabytes before reading a byte (audit P9)
    o += 28
    _, o = _s7(d, o)
    count = struct.unpack_from("<I", d, o)[0]
    o += 4
    levels = []
    for _ in range(min(count, 16)):
        if d[o] != 0:
            return None           # the picture is in a separate file (LIFO)
        size = struct.unpack_from("<I", d, o + 1)[0]
        levels.append(d[o + 5:o + 5 + size])
        o += 5 + size
    for n in range(len(levels) - 1, -1, -1):   # the last level is the full-size picture
        lw, lh = max(1, w >> (len(levels) - 1 - n)), max(1, h >> (len(levels) - 1 - n))
        if (lw > want or lh > want) and n:
            continue
        data = levels[n]
        step = max(1, -(-max(lw, lh) // want))
        if step > 1 and lw // step and lh // step:   # only one size stored, a big one (I-CC5): read just the pixels kept
            return _shrunk(data, lw, lh, fmt, step)
        if fmt in (4, 5, 8):
            if len(data) < ((lw + 3) // 4) * ((lh + 3) // 4) * (8 if fmt == 4 else 16):
                return None   # shorter than its size says: damaged
            rgba = face3d.dxt_decode(data, lw, lh, fmt)
        else:
            bpp = len(data) // max(1, lw * lh)
            if bpp not in (3, 4):
                return None
            out = bytearray(lw * lh * 4)
            for q in range(lw * lh):
                b = q * bpp
                out[4 * q:4 * q + 4] = bytes((data[b + 2], data[b + 1], data[b], data[b + 3] if bpp == 4 else 255))
            rgba = bytes(out)
        step = max(1, -(-max(lw, lh) // want))   # only one size stored: shrink it (nearest pixel)
        if step > 1:
            sw, sh = lw // step, lh // step
            rgba = b"".join(rgba[4 * ((y * step) * lw + x * step):4 * ((y * step) * lw + x * step) + 4] for y in range(sh) for x in range(sw))
            lw, lh = sw, sh
        return face3d.png(lw, lh, rgba)
    return None


def _shrunk(data, lw, lh, fmt, step):
    """The nearest-pixel shrink of a texture (every `step`-th pixel), reading only those pixels: for DXT, only
    the 4x4 blocks they're in are decoded (each block stands alone). Same pixels as decoding it all and then
    shrinking. None for data that's too short or a format the tracker doesn't read."""
    import face3d
    sw, sh = lw // step, lh // step
    if fmt in (4, 5, 8):
        bs, bw = (8 if fmt == 4 else 16), (lw + 3) // 4
        picked = bytearray()
        for y in range(sh):
            for x in range(sw):
                b = ((y * step) // 4 * bw + (x * step) // 4) * bs
                if b + bs > len(data):
                    return None
                picked += data[b:b + bs]
        small, w4 = face3d.dxt_decode(bytes(picked), 4 * sw, 4 * sh, fmt), 4 * sw
        at = lambda y, x: 4 * ((4 * y + (y * step) % 4) * w4 + 4 * x + (x * step) % 4)   # noqa: E731
        rgba = b"".join(small[at(y, x):at(y, x) + 4] for y in range(sh) for x in range(sw))
    else:
        bpp = len(data) // max(1, lw * lh)
        if bpp not in (3, 4):
            return None
        out = bytearray()
        for y in range(sh):
            for x in range(sw):
                b = ((y * step) * lw + x * step) * bpp
                out += bytes((data[b + 2], data[b + 1], data[b], data[b + 3] if bpp == 4 else 255))
        rgba = bytes(out)
    return face3d.png(sw, sh, rgba)


def describe(path):
    """What a package is, in words, with a picture from its own biggest texture:
    {"kind", "title", "details": [...], "names": [...], "picture": PNG bytes or None}."""
    import face3d
    entries = face3d._package_index(path)
    types = {e[0] for e in entries}
    kind, details, names, ages, genders, outfits = "", [], [], 0, set(), set()
    picture, biggest = None, None
    with safefile.open_shared(path, buffering=0) as fh:
        def read(e, limit=None):
            fh.seek(e[4])
            raw = fh.read(e[5])
            return qfs_decompress(raw, limit) if e[6] else (raw[:limit] if limit else raw)
        for e in entries:
            t = e[0]
            try:
                if t == T["GZPS"]:
                    pr = property_set(read(e))
                    ages |= pr.get("age", 0) if isinstance(pr.get("age"), int) else 0
                    if isinstance(pr.get("gender"), int):
                        genders.add(pr["gender"])
                    if isinstance(pr.get("outfit"), int):
                        outfits.add(pr["outfit"])   # (its "name" is usually a copy of a Maxis one: not shown)
                elif t == T["OBJD"]:
                    n = _resource_name(read(e, 0x80))
                    if n:
                        names.append(n)
                elif t in (T["BHAV"], T["BCON"]) and e[1] != LOCAL and len(names) < 8:
                    n = _resource_name(read(e, 64))   # what a mod changes, e.g. "Tuning - Class Generals"
                    if n:
                        names.append(n)
                elif t == T["TXTR"] and (biggest is None or e[5] > biggest[5]):
                    biggest = e
            except (ValueError, IndexError, struct.error):
                continue
        if biggest is not None:
            try:
                picture = texture_picture(read(biggest))
            except (ValueError, IndexError, struct.error, MemoryError):
                picture = None
    if T["GZPS"] in types:
        parts = [OUTFIT.get(o, "Clothing") for o in sorted(outfits)] or ["Clothing"]
        kind = "Hair" if parts == ["Hair"] else " and ".join(dict.fromkeys(parts))
        who = [label for bit, label in AGES if ages & bit]
        g = 3 if genders >= {1, 2} or 3 in genders else (genders.pop() if len(genders) == 1 else 0)
        if who:
            details.append("For " + (", ".join(who[:-1]) + " and " + who[-1] if len(who) > 1 else who[0]) + " Sims")
        if GENDER.get(g):
            details.append(GENDER[g].capitalize())
        details.append("Create-a-Sim item" + (" (a recolour)" if T["GMDC"] not in types and T["CRES"] not in types else " with its own mesh"))
    elif T["OBJD"] in types:
        kind = "Object"
        details.append("A new object for Buy or Build mode" if T["GMDC"] in types or T["CRES"] in types else "An object (uses another object's look)")
    elif T["MMAT"] in types:
        kind = "Recolour"
        details.append("A new colour or pattern for an object")
    elif types & {T["BHAV"], T["BCON"], T["TTAB"], T["TRCN"]}:
        kind = "Mod"
        details.append("Changes how the game behaves (a hack or global mod)")
    elif types & {T["GMDC"], T["CRES"]}:
        kind = "Mesh"
        details.append("A 3D shape that recolours use")
    elif T["TXTR"] in types:
        kind = "Texture"
        details.append("Pictures used by other items (or a replacement for the game's own)")
    else:
        kind = "Other"
    return {"kind": kind, "details": details, "names": list(dict.fromkeys(names))[:8], "picture": picture}


# ---------------------------------------------------------------- the game's own resources

class GameIndex:
    """Every behaviour and scene-graph resource the installed game has, as packed numbers (it's built
    for one check and then let go: about 30 MB while it's in use). Names only give a resource's
    instance numbers, so scene-graph parts are looked up by type and instance to find what's missing; but
    only an item with the same type, group and instance replaces one of the game's (`replaces`): a recolour's
    texture in its creator's own group never does, whatever its instance."""

    def __init__(self, packages_fn, cache=None):
        self.packages_fn, self.cache = packages_fn, cache
        self.loose2 = self.behaviour = self.scene = None
        self._pkgs = self._sig = None
        self.found = None   # whether the game's packages were found (False: the install wasn't, audit P9)
        self._hit = False

    def plan(self, progress=None):
        """Lists the game's packages and, with a `cache` file that still matches them, loads the index from it.
        Returns the seconds ready() will take, for the progress bar; `progress` follows the look at each package."""
        self._pkgs = self.packages_fn()
        self.found = bool(self._pkgs)
        if self.cache:
            sig = hashlib.sha1()
            for k, p in enumerate(self._pkgs):   # the name, size and time of each package: a patch changes them
                if progress and k % 200 == 0:
                    progress(k / len(self._pkgs))
                try:
                    st = os.stat(p)
                except OSError:
                    continue
                sig.update(f"{p}|{st.st_size}|{st.st_mtime_ns};".encode("utf-8", "surrogatepass"))
            self._sig = sig.hexdigest().encode()
            self._hit = self._load()
        return 0.0 if self._hit else COST_GAME_PACKAGE * len(self._pkgs)

    def ready(self, progress=None):
        if self._pkgs is None:
            self.plan()
        if self._hit:
            return self
        pkgs = self._pkgs
        loose2, beh, scene = set(), set(), set()

        for k, p in enumerate(pkgs):
            if progress and k % 50 == 0:
                progress(k / max(1, len(pkgs)))
            try:
                for t, g, i, *_ in face3d._package_index(p):
                    if t in WANTED:
                        loose2.add((t << 32) | i)
                        (beh if t in BEHAVIOUR else scene).add((t << 64) | (g << 32) | i)
            except (OSError, ValueError, IndexError, struct.error):
                continue
        self.loose2, self.behaviour, self.scene = loose2, beh, scene
        if self.cache:
            self._save()
        return self

    def _save(self):
        """The index as packed numbers: the type and the rest of each key apart, as the arrays hold 64 bits at most."""
        def pack(keys):
            hi, lo = array.array("I", (k >> 64 for k in keys)), array.array("Q", (k & 0xFFFFFFFFFFFFFFFF for k in keys))
            return struct.pack("<I", len(keys)) + _le(hi) + _le(lo)
        try:
            loose = array.array("Q", self.loose2)
            data = INDEX_MAGIC + self._sig + struct.pack("<I", len(loose)) + _le(loose) + pack(self.behaviour) + pack(self.scene)
            safefile.write_bytes(self.cache, data)
        except OSError:
            pass   # only slower next time

    def _load(self):
        try:
            with open(self.cache, "rb") as f:
                d = f.read()
        except OSError:
            return False
        try:
            o = len(INDEX_MAGIC)
            if d[:o] != INDEX_MAGIC or d[o:o + 40] != self._sig:
                return False
            o += 40

            def arr(code, n):
                nonlocal o
                a = array.array(code)
                a.frombytes(d[o:o + n * a.itemsize])
                if len(a) != n:
                    raise ValueError("cut short")
                if sys.byteorder != "little":
                    a.byteswap()
                o += n * a.itemsize
                return a

            def count():
                nonlocal o
                n, = struct.unpack_from("<I", d, o); o += 4
                return n
            loose2 = set(arr("Q", count()))
            sets = []
            for _ in range(2):
                n = count(); hi = arr("I", n); lo = arr("Q", n)
                sets.append({(h << 64) | v for h, v in zip(hi, lo)})
            if o != len(d):
                return False
        except (ValueError, struct.error):
            return False
        self.loose2, (self.behaviour, self.scene) = loose2, sets
        return True

    def replaces(self, t, g, i):
        """True if the game has a scene-graph item with exactly this type, group and instance."""
        return ((t << 64) | (g << 32) | i) in self.scene

    def has(self, t, i):
        return ((t << 32) | i) in self.loose2

    def changes(self, t, g, i):
        return ((t << 64) | (g << 32) | i) in self.behaviour


def _le(a):
    """An array's bytes, little-endian whatever the machine."""
    if sys.byteorder != "little":
        a = array.array(a.typecode, a); a.byteswap()
    return a.tobytes()


# ---------------------------------------------------------------- one Downloads folder

def _files(folder, got=None):
    """Every file in the folder, in the game's reading order (loadorder.key). From the shared reading of the folder
    (ccfolder, phase 5.5), as its own os.walk gave it."""
    got = got or ccfolder.reading(folder)
    return sorted(got.files(), key=lambda p: loadorder.key(os.path.relpath(p, folder)))


def _skipped(low):
    """True for a file the check notes by its name alone, without reading it."""
    return low.endswith((".sims2pack",) + ARCHIVES + PROGRAMS + OFF) or ".package." in low or not low.endswith(".package")


UNSORTED_DRIVES = {"FAT", "FAT12", "FAT16", "FAT32", "EXFAT"}   # drives Windows doesn't list in name order


def drive_format(folder):
    """The file system of the drive a folder is on ("NTFS", "FAT32", "exFAT", ...), or "" if Windows doesn't say.
    Only NTFS lists a folder in name order; FAT32 and exFAT (memory sticks, some external drives) list files in
    about the order they were added, and that's the order the game reads them in (G8 follow-up 2)."""
    if os.name != "nt":
        return ""
    import ctypes
    from ctypes import wintypes
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.GetVolumePathNameW.argtypes = [wintypes.LPCWSTR, wintypes.LPWSTR, wintypes.DWORD]
    k.GetVolumeInformationW.argtypes = [wintypes.LPCWSTR, wintypes.LPWSTR, wintypes.DWORD, ctypes.c_void_p,
                                        ctypes.c_void_p, ctypes.c_void_p, wintypes.LPWSTR, wintypes.DWORD]
    root = ctypes.create_unicode_buffer(1024)
    if not k.GetVolumePathNameW(os.path.abspath(folder), root, 1024):
        return ""
    fs = ctypes.create_unicode_buffer(64)
    if not k.GetVolumeInformationW(root.value, None, 0, None, None, None, fs, 64):
        return ""
    return fs.value


def plan(folder, cache=None, overlay=None, without=()):
    """What scan() will do with this folder: the files in the game's load order with their sizes, which packages
    must be read (not in `cache`, or changed since) and the seconds it should take, so a progress bar can move
    evenly (a folder of new files takes far longer than one the cache already knows)."""
    if not os.path.isdir(folder):
        return {"exists": False, "pairs": [], "stats": {}, "read": [], "seconds": 0.0}
    cache = cache if isinstance(cache, dict) else {}
    skip = {os.path.normcase(r) for r in list(without) + list(overlay or {})}
    got = ccfolder.reading(folder)
    pairs = [(p, os.path.relpath(p, folder)) for p in _files(folder, got)]
    pairs = [(p, r) for p, r in pairs if os.path.normcase(r) not in skip] + [(p, r) for r, p in (overlay or {}).items()]
    pairs.sort(key=lambda pr: loadorder.key(pr[1]))   # the game's load order
    elsewhere = {os.path.normcase(p) for p in (overlay or {}).values()}
    stats, read, seconds, packages = {}, [], 0.0, 0
    for path, rel in pairs:
        try:
            st = stats[path] = os.stat(path) if os.path.normcase(path) in elsewhere else got.stat(path)
        except OSError:
            continue
        seconds += COST_FILE
        if _skipped(rel.lower()):
            continue
        packages += 1
        old = cache.get(rel) if os.path.normcase(path) not in elsewhere else None
        if not (isinstance(old, dict) and old.get("size") == st.st_size and old.get("mtime") == st.st_mtime_ns):
            read.append(path)
            seconds += st.st_size / READ_RATE
    return {"exists": True, "pairs": pairs, "stats": stats, "read": read, "seconds": seconds + COST_FINDINGS * packages}


def _read(path):
    """read_package for a worker thread: ("ok", record) or ("oserror", the error)."""
    try:
        return "ok", read_package(path)
    except MemoryError:
        return "ok", {"state": "too_big"}
    except OSError as e:
        return "oserror", e


def scan(folder, game, progress=None, stop=None, overlay=None, without=(), cache=None, save=None, planned=None, copy=None):
    """A report on one Downloads folder. `game` is a ready GameIndex (or None to skip the game checks).
    A preview of the folder after an update: `overlay` {path inside Downloads: file elsewhere} adds files
    (or stands in for ones there) and `without` leaves files out, without changing anything on disk.
    `cache` {path inside Downloads: {"size", "mtime", "rec"}} holds what an earlier check read from each package;
    one whose size and modified time still match isn't read again (audit CS1). `save(cache)` is called every
    SAVE_EVERY seconds, on Stop and at the end with the records for this folder (never for a preview).
    `progress(fraction)` follows plan()'s estimate; `planned` is that plan, if the caller already made it.
    `copy` is what's known about the copy of the game this folder belongs to, for knownmods.find (its edition and the
    mod program files next to it)."""
    pl = planned or plan(folder, cache, overlay, without)
    rep = {"folder": folder, "exists": pl["exists"], "files": 0, "packages": 0, "size": 0, "findings": []}
    if not rep["exists"]:
        return rep
    find = rep["findings"]
    try:
        rep["drive"] = drive_format(folder)
    except (OSError, AttributeError, ValueError):
        rep["drive"] = ""
    unsorted = rep["drive"].upper() in UNSORTED_DRIVES

    def add(kind, level, files, detail, what, **extra):
        find.append({"kind": kind, "level": level, "files": files, "detail": detail, "what": what, **extra})

    if game is not None and getattr(game, "found", None) is False:   # the install wasn't found: nothing to check against (audit P9)
        game = None
        add("no_game", "note", [], "The tracker couldn't find where The Sims 2 is installed, so it can't tell which parts are missing "
            "or which of the game's own items a mod replaces.",
            "If the game is installed somewhere the tracker doesn't look, add it in Settings under Installed games, then check again.")

    pairs = pl["pairs"]
    paths = [p for p, _ in pairs]
    rels = {p: r for p, r in pairs}
    rep["files"] = len(paths)
    order = {}                              # load order: the game's reading order (loadorder.key)
    digests = {}                            # whole-file hash -> files
    behaviour = {}                          # (t, g, i) -> [(file, data hash, name)]
    scene = {}                              # (t, g, i, i2) -> [(file, data hash)]
    shaders = {}                            # file -> {material shader hashes} (knownmods' shader fixes)
    keys_loose2 = set()                    # (type, instance) of everything in Downloads
    local = {}                              # file -> {(t, i, i2)} of its own local-group resources
    guids = {}                              # object GUID -> [(file, name)]
    needs = []                              # (file, type, group, instance, instance2, label)
    big_tex, big_mesh = [], []
    broken, unread, wrong_game, too_big = [], [], [], []
    twice = []                              # (file, parts it lists more than once)
    pkgs = []
    cache = cache if isinstance(cache, dict) else {}
    if overlay or without:
        save = None                      # a preview: what's cached stays as the real folder has it
    from_elsewhere = {os.path.normcase(p) for p in (overlay or {}).values()}
    kept, saved_at = {}, time.monotonic()
    total, done, shown = max(pl["seconds"], 1e-9), 0.0, time.monotonic()
    pool = ThreadPoolExecutor(READERS)
    reading = {p: pool.submit(_read, p) for p in pl["read"]}   # read ahead on several threads, used in load order
    try:
        for path in paths:
            if stop and stop():
                if save:
                    save({**cache, **kept})
                raise InterruptedError("stopped")
            if save and time.monotonic() - saved_at > SAVE_EVERY:
                save({**cache, **kept})
                saved_at = time.monotonic()
            st = pl["stats"].get(path)
            if st is None:
                continue
            done += COST_FILE + (st.st_size / READ_RATE if path in reading else 0.0)
            if progress and time.monotonic() - shown > 0.2:
                progress(min(1.0, done / total)); shown = time.monotonic()
            rel = rels[path]
            low = rel.lower()
            size = st.st_size
            rep["size"] += size
            if len(path) >= LONG_PATH:
                add("long_path", "note", [rel], f"Its name with its folders is {len(path)} characters long.",
                    "Windows programs as old as The Sims 2 may skip files with very long paths. Move it to a shorter folder or give it a shorter name.")
            if low.endswith(".sims2pack"):
                add("sims2pack", "problem", [rel], "A .sims2pack file is an installer package: the game doesn't read it from Downloads.",
                    "Install it with the Sims2Pack Clean Installer (it puts the real files where they belong), then remove the .sims2pack file.")
                continue
            if low.endswith(ARCHIVES):
                add("archive", "problem", [rel], "The game can't read inside archives, so nothing in this one is in your game.",
                    "Unpack it (right-click → Extract All), keep the .package files in Downloads and remove the archive.")
                continue
            if low.endswith(PROGRAMS):
                add("program", "problem", [rel], "Programs and game add-ons (.asi, .dll) don't work from Downloads.",
                    "Game fixes such as .asi and .dll files go in the game's TSBin folder (follow the mod's own instructions); other programs don't belong here.")
                continue
            if low.endswith(OFF) or ".package." in low:
                add("off", "info", [rel], "This file is turned off: the game only reads files ending in .package.", "Nothing to do, unless you meant to use it.")
                continue
            if not low.endswith(".package"):
                continue
            rep["packages"] += 1
            order[rel] = len(order)
            mine = os.path.normcase(path) not in from_elsewhere
            rec = None
            old = cache.get(rel) if mine else None
            if isinstance(old, dict) and old.get("size") == size and old.get("mtime") == st.st_mtime_ns:
                try:
                    rec = _record(old.get("rec"))
                except (TypeError, ValueError, KeyError, IndexError, AttributeError):
                    rec = None               # a damaged or unexpected cache entry: read the file again
            if rec is None:
                got, raw_rec = (reading.pop(path).result() if path in reading else _read(path))
                if got == "oserror":         # locked or gone for now: not cached, so the next check tries again
                    unread.append((rel, why(raw_rec).replace("one of the files", "it").replace("access to a file", "access to it")))
                    continue
                rec = _record(raw_rec)
                if mine:
                    kept[rel] = {"size": size, "mtime": st.st_mtime_ns, "rec": raw_rec}
            elif mine:
                kept[rel] = old
            state, fault, digest, r = rec
            if digest:
                digests.setdefault(digest, []).append(rel)
            if state in ("broken", "crash"):
                broken.append((rel, fault, FIX_CRASH if state == "crash" else FIX_REFUSED))
                continue
            if state == "wrong_game":
                wrong_game.append(rel)
                continue
            if state == "too_big":
                too_big.append(rel)
                continue
            pkgs.append(rel)
            loc = local.setdefault(rel, set())
            for t, i in r["loose"]:
                keys_loose2.add((t, i))
            loc.update(r["local"])
            for t, g, i, d, name in r["beh"]:
                behaviour.setdefault((t, g, i), []).append((rel, d, name))
            for t, g, i, i2, d in r["scene"]:
                scene.setdefault((t, g, i, i2), []).append((rel, d))
            if r["shader"]:
                shaders[rel] = {d for *_, d in r["shader"]}
            for guid, name in r["guids"]:
                guids.setdefault(guid, []).append((rel, name))
            needs.extend((rel, *x) for x in r["needs"])
            big_tex.extend((rel, *x) for x in r["tex"])
            big_mesh.extend((rel, *x) for x in r["mesh"])
            if r["twice"]:
                twice.append((rel, r["twice"]))
            if r["bad"] or r["cut"]:
                fault = " ".join(x for x in (
                    f"{r['cut']} of its parts run past the end of the file (it's cut short)." if r["cut"] else "",
                    f"{r['bad']} of its parts can't be read." if r["bad"] else "") if x)
                broken.append((rel, fault, FIX_PARTS))
    finally:
        pool.shutdown(wait=False, cancel_futures=True)
    if save:
        save(kept)                       # only files still there: the cache never grows past the folder

    if progress:
        progress(min(1.0, done / total))
    # ---- files the game can't use
    for rel, fault, fix in broken:
        add("broken", "problem", [rel], fault, fix)
    for rel, reason in unread:   # (621) it may be a good file: not damaged, and nothing to set aside
        add("unread", "note", [rel], f"Windows couldn't read it ({reason}), so it wasn't checked.", FIX_LOCKED)
    for rel in wrong_game:
        add("wrong_game", "problem", [rel], "This package was made for The Sims 3 or The Sims 4, so The Sims 2 can't use it.", "Remove it.")
    for rel in too_big:
        add("too_big", "note", [rel], "This file is too big for the tracker to look inside, so it wasn't checked.",
            "Nothing to do if the game runs fine with it. Very big merged files can be slow to load: unmerging it (with the tool that merged it) lets the tracker check each part.")
    for rel, parts in twice:
        differ = [x for x in parts if not x[4]]
        label = lambda x: NAMES.get(x[0], "%08x" % x[0]) + f" (group {x[1]:08X}, {x[2]:04X})"
        n = len(differ) or len(parts)
        s = "s" if n > 1 else ""
        if differ:
            which = ("The game uses only the first copy of each, so the other is ignored." if all(x[5] for x in differ) else
                     "The game uses only one copy of each: usually the first, but in a file this big it can be either.")
            add("twice_inside", "note", [rel], f"This file lists {n} part{s} twice, with different contents. {which}",
                "Usually nothing to do. If the item looks or acts wrong in game, the file may have been put together by mistake: download it again, or ask its creator for a fixed version.",
                items=[label(x) for x in differ][:12])
        else:
            add("twice_inside", "info", [rel], f"This file lists {n} part{s} twice, exactly the same both times.",
                "Nothing to do: the game uses one copy and ignores the other.", items=[label(x) for x in parts][:12])
    # ---- the same file twice (anything else these copies share follows from that, so it isn't listed again)
    twin = {}
    by_folders = {}   # copies spread over the same folders (a set installed twice) make one finding
    for k, files in enumerate(digests.values()):
        if len(files) > 1:
            by_folders.setdefault(tuple(sorted({os.path.dirname(f) for f in files})), []).append(files)
            for f in files:
                twin[f] = k
    for folders, sets in by_folders.items():
        files = [f for group in sets for f in group]
        # Which copy stays: the one in the folder with the most files (the whole set, not the repeat), then the
        # first the game reads; the others are the extra copies.
        per_folder = {}
        for f in order:
            per_folder[os.path.dirname(f)] = per_folder.get(os.path.dirname(f), 0) + 1
        keep = lambda f: (-per_folder.get(os.path.dirname(f), 0), order.get(f, 0))
        extra = [f for group in sets for f in sorted(group, key=keep)[1:]]
        if len(sets) == 1:
            add("same_file", "note", files, f"These {len(files)} files are exactly the same.", "Keep one and remove the others: the extra copies only slow loading.", extra=extra)
        else:
            where = " and ".join(f"“{d or 'Downloads'}”" for d in folders)
            add("same_file", "note", files, f"{len(sets)} files are in {where} more than once, exactly the same: it looks like the same set was installed twice.",
                "Keep one copy of the set and remove the others: the extra copies only slow loading.",
                items=sorted({os.path.basename(group[0]) for group in sets})[:12], extra=extra)

    def winner(files):
        """Why the last of these files (in load order) wins, in words."""
        files = sorted(files, key=lambda f: order.get(f, 0))
        last, before = files[-1], files[-2]
        folders = len({os.path.dirname(f).lower() for f in files}) > 1
        why = ("The game reads your Downloads folder in name order, as Windows lists it (capitals don't matter, and _ and [ come "
               "after letters" + ("; each folder counts at its own name's place" if folders else "") + "). When two files change "
               f"the same thing, the one it reads last is the one you get. {last} comes after {before}."
               + (f" But your Downloads folder is on a {rep['drive']} drive, which Windows doesn't list in name order, so "
                  "the game may read them in another order." if unsorted else ""))
        how = ("To let another one win instead, press Load last on it: the tracker puts z_ in front of its name so it comes later "
               "(with the game closed), and Undo puts the name back. Two mods that change the same thing usually can't both work, so this only swaps which one you get.")
        return {"order": files, "why": why, "how": how}

    def copies_only(files):
        return len(files) > 1 and len({twin.get(f, ("own", f)) for f in files}) == 1
    # ---- careers and majors from custom content, by name (audit WC8): the page shows these in place of "Unknown"
    rep["custom_names"] = {}
    for guid, owners in guids.items():
        name = next((o[1] for o in owners if o[1]), "")
        if name.startswith(("JobData", "Major - ")) and len(rep["custom_names"]) < 500:
            rep["custom_names"]["%08x" % guid] = name.split(" - ")[-1].strip()[:60]
    # ---- mods the tracker knows by their contents (audit TM1; knownmods.py)
    per_file = {rel: (set(), set(), set(shaders.get(rel, ()))) for rel in pkgs}   # keys, GUIDs, part hashes
    for (t, g, i), owners in behaviour.items():
        for o in owners:
            per_file[o[0]][0].add((t, g, i))
            per_file[o[0]][2].add(o[1])
    for guid, owners in guids.items():
        for o in owners:
            per_file[o[0]][1].add(guid)
    rep["known"] = knownmods.find(per_file, game, copy)
    same_job = []   # file sets two known mods doing the same job cover: their clash is told once, in plain words
    for kind, level, files, detail, what, extra in knownmods.findings(rep["known"], order):
        if kind == "same_job":
            same_job.append(set(files))
            extra = {**extra, **winner(files)}
        add(kind, level, files, detail, what, **extra)
    known_files = {f for e in rep["known"] for f in e["files"]}
    # ---- mods changing the same game behaviour
    by_files = {}
    for (t, g, i), owners in behaviour.items():
        files = list(dict.fromkeys(o[0] for o in owners))
        if len(files) < 2:
            continue
        same = len({o[1] for o in owners}) == 1
        item = NAMES.get(t, "%08x" % t) + (f" “{owners[0][2]}”" if owners[0][2] else "") + f" (group {g:08X}, {i:04X})"
        entry = by_files.setdefault(tuple(sorted(files, key=lambda f: order.get(f, 0))), {"differ": [], "same": []})
        entry["same" if same else "differ"].append(item)
    for files, e in by_files.items():
        if copies_only(files) or any(set(files) <= sj for sj in same_job):
            continue
        n = len(e["differ"])
        if n:
            also = (f" ({len(e['same'])} more part{'s are' if len(e['same']) > 1 else ' is'} changed the same way in "
                    f"{'both' if len(files) == 2 else 'all of them'}.)") if e["same"] else ""
            add("conflict", "problem", list(files), f"These mods change the same {n} part{'s' if n > 1 else ''} of the game in different ways, so only one of them works: "
                f"{files[-1]}, which the game reads last.{also}",
                "First pick the one you want with Load last. If that's not enough, check for updates: a newer version is often made to work with the other mod (the mods' pages often list conflicts). Set one aside only if neither helps.",
                items=e["differ"][:12], **winner(files))
        else:
            add("same_change", "note", list(files), f"These files make exactly the same change to {len(e['same'])} part{'s' if len(e['same']) > 1 else ''} of the game, so one of them is enough.",
                "Keep one of them.", items=e["same"][:12])
    # ---- the same item in two files, and replacements of the game's own items
    pairs, replaced = {}, {}
    for key, owners in scene.items():
        files = list(dict.fromkeys(o[0] for o in owners))
        in_game = game is not None and key[1] != LOCAL and game.replaces(key[0], key[1], key[2])
        if len(files) > 1:
            same = len({o[1] for o in owners}) == 1
            pairs.setdefault((tuple(files), same, in_game), []).append(key)
        elif in_game:
            replaced.setdefault(files[0], []).append(key)
    for (files, same, in_game), keys in pairs.items():
        if copies_only(files):
            continue
        kinds = sorted({WHAT.get(k[0], NAMES.get(k[0], "item")) for k in keys})
        if in_game and not same:
            add("replace_conflict", "problem", list(files), f"These files each replace the same {', '.join(kinds)} of the game, so only one shows: the one in {files[-1]}, which the game reads last.",
                "Pick the one you like best with Load last, check for updates if it still looks wrong, and put the other aside only if you don't want it at all.", **winner(files))
        elif same:
            add("same_item", "note", list(files), f"The same {', '.join(kinds)} ({len(keys)}) is in each of these files, so it's loaded more than once.",
                "Usually harmless, but often one file is an older copy of the other. Keep the newest.")
        else:
            add("two_versions", "note", list(files), f"These files hold different versions of the same {', '.join(kinds)} ({len(keys)}): only one is used, from {files[-1]}, which the game reads last.",
                "Pick the one you want with Load last, or update the older one. If something looks wrong in game, this is a good place to start.", **winner(files))
    for rel, keys in replaced.items():
        kinds = sorted({WHAT.get(k[0], "item") for k in keys})
        add("replaces_game", "info", [rel], f"Replaces {len(keys)} of the game's own {', '.join(kinds)} items (a default replacement).",
            "Fine to keep. If the game looks odd after a pack or patch, try without it.")
    changed = {}
    for (t, g, i), owners in behaviour.items():
        if game is not None and t != T["STR#"] and game.changes(t, g, i):
            for o in owners:
                changed.setdefault(o[0], set()).add((t, g, i))
    for rel, keys in changed.items():
        if rel in known_files:   # already told about by name
            continue
        add("global_mod", "info", [rel], f"Changes {len(keys)} of the game's own behaviour{'s' if len(keys) > 1 else ''} (a global mod or hack).",
            "Hacks are made for particular packs and patches: if your Sims act oddly, check the mod's page says it works with your game.")
    # ---- two objects with one ID
    shared = {}
    for guid, owners in guids.items():
        files = tuple(dict.fromkeys(o[0] for o in owners))
        if guid and len(files) > 1 and not copies_only(files):
            names = ", ".join(sorted({o[1] for o in owners if o[1]})) or "no name"
            shared.setdefault(files, []).append(f"ID {guid:08X} ({names})")
    for files, items in shared.items():
        add("guid", "problem", list(files), f"{len(items)} object{'s' if len(items) > 1 else ''} in these files share{'' if len(items) > 1 else 's'} an ID, so one of them may vanish from the catalogue or turn into the other.",
            "Usually one file is a copy or an older version of the other: keep one. If they're different objects, ask the creator for a fixed version.", items=items[:12])
    # ---- missing parts
    if game is not None:
        missing = {}
        for rel, t, g, i, i2, label in needs:
            if g == LOCAL:   # in the same file
                own = local.get(rel, set())
                if (t, i, i2) in own or (not i2 and any(k[0] == t and k[1] == i for k in own)):
                    continue
            # anywhere else in Downloads or the game, by instance numbers (names don't give the group)
            if (t, i) in keys_loose2 or game.has(t, i):   # by instance alone: the game's own files often give a different second number
                continue
            missing.setdefault((rel, t in MESHES), []).append(label)
        same_need = {}   # recolours of one mesh you don't have (a set of colours) make one finding
        for (rel, mesh), labels in missing.items():
            labels = list(dict.fromkeys(labels))
            if mesh:
                same_need.setdefault(tuple(labels), []).append(rel)
        for labels, rels in same_need.items():
            many = len(labels) > 1
            add("missing_mesh", "problem", rels, (f"These {len(rels)} files each need" if len(rels) > 1 else "Needs")
                + " a mesh that isn't in your Downloads folder or the game"
                + (f" ({len(labels)} of its parts are missing): " if many else ": ")
                + ("they're recolours (or parts) of something you don't have." if len(rels) > 1 else "it's a recolour (or part) of something you don't have."),
                "Download the mesh they need (the item's page usually links it). Until then they show invisible or don't show at all."
                if len(rels) > 1 else "Download the mesh it needs (the item's page usually links it). Until then it shows invisible or doesn't show at all.",
                items=list(labels)[:12])
        for (rel, mesh), labels in missing.items():
            labels = list(dict.fromkeys(labels))
            many = len(labels) > 1
            if mesh:
                continue
            else:
                add("missing_texture", "note", [rel], f"Probably needs {len(labels)} texture{'s' if many else ''} or material{'s' if many else ''} that {'aren' if many else 'isn'}'t in your Downloads folder or the game.",
                    "If it looks blank, flashes or shows the wrong colour in game, download it again from where you got it (some files come with a separate texture or mesh file).",
                    items=labels[:12])
    # ---- heavy items
    for rel, name, w, h in big_tex:
        add("big_texture", "note", [rel], f"A {w}×{h} texture{(' (' + name + ')') if name else ''}: that's very large for this game.",
            "Large textures are a common cause of pink flashing and slow loading. Fine for a few items; if the game struggles, look for a smaller version.")
    for rel, name, tris in big_mesh:
        add("big_mesh", "note", [rel], f"A very detailed mesh: {tris:,} triangles{(' (' + name + ')') if name else ''}.",
            "Very detailed meshes slow the game down where many are on screen. Fine for a few items.")
    if unsorted and pkgs:
        add("unsorted_drive", "note", [], f"Your Downloads folder is on a {rep['drive']} drive (a memory stick or some external "
            "drives). Windows lists files there in about the order they were copied, not by name, so when two mods clash the "
            "game may use a different one from the one shown here, and Load last may not change it.",
            "Nothing to do unless mods clash. If they do, keep only the one you want, or move the game's folder in Documents to a "
            "drive formatted as NTFS, such as your main drive.")
    if rep["packages"] > 8000 or rep["size"] > 6e9:
        add("many", "note", [], f"{rep['packages']:,} files, {rep['size'] / 1e9:.1f} GB.",
            "A big Downloads folder makes the game slow to load and uses more memory. Removing what you don't use helps; merged files load faster.")
    rank = {"problem": 0, "note": 1, "info": 2}
    find.sort(key=lambda x: (rank[x["level"]], x["kind"], x["files"][0].lower() if x["files"] else ""))
    rep["counts"] = {lv: sum(1 for x in find if x["level"] == lv) for lv in rank}
    if progress:
        progress(1.0)
    return rep


def file_in(folder, rel):
    """The full path of `rel` if it's a file inside `folder` (for "Show in File Explorer"), else None."""
    if not safefile.plain_relative(rel):   # a network path is never looked up (readiness review)
        return None
    root = os.path.realpath(folder)
    full = os.path.realpath(os.path.join(root, rel))
    try:
        inside = os.path.commonpath([root, full]) == root and full != root
    except ValueError:                       # another drive
        return None
    return full if inside and os.path.isfile(full) else None


def read_package(path):
    """What the check needs from one package, as a record that can be kept as JSON (audit CS1/CS2). The file is
    never read whole: its hash is taken 1 MB at a time, then the header, the index and only the parts the check
    looks at are read by seeking. Every place and size comes from dbpf's checked index reader, and a part over
    MAX_PART is hashed but not looked inside, so a damaged or made-up file can't make it use much memory."""
    rec = {"state": "ok", "why": "", "digest": "", "beh": [], "scene": [], "loose": [], "local": [], "guids": [],
           "needs": [], "tex": [], "mesh": [], "bad": 0, "cut": 0, "twice": [], "shader": []}
    with safefile.open_shared(path, buffering=0) as f:
        total = os.fstat(f.fileno()).st_size
        if total == 0:
            return {**rec, "state": "broken", "why": "The file is empty."}
        h = hashlib.blake2b(digest_size=16)
        while True:
            chunk = f.read(CHUNK)
            if not chunk:
                break
            h.update(chunk)
        rec["digest"] = h.hexdigest()

        def read(o, n):
            f.seek(o)
            return f.read(n)
        head = read(0, 8)
        if head[:4] == b"DBPF" and len(head) >= 8 and struct.unpack_from("<I", head, 4)[0] in (2, 3):   # The Sims 2 writes 1; 3 and 4 write 2
            return {**rec, "state": "wrong_game"}
        try:   # (not starting with DBPF isn't the end: the game looks for a package wrapped inside, and so does this)
            entries = _index(read, total)
        except dbpf.Damaged as e:
            if e.why == "limit":
                return {**rec, "state": "too_big"}
            if head[:4] != b"DBPF" and "not a DBPF package" in str(e):
                return {**rec, "state": "broken", "why": "It isn't a Sims package at all (damaged, or renamed from something else)."}
            return {**rec, "state": "crash" if e.why == "crash" else "broken", "why": _words(e)}
        rec["twice"] = _twice(read, total, entries)
        guids, needs, big_tex, big_mesh, seen = {}, [], [], [], set()
        left = 2 * total + PART_BYTES
        for t, g, i, i2, off, sz, comp in entries:
            if (t, g, i, i2) in seen:    # a part listed twice: the game reads only one copy (follow-up 1)
                continue
            seen.add((t, g, i, i2))
            if off + sz > total:         # the game opens the file; only this part can't be read (G8 8.3)
                rec["cut"] += 1
                continue
            if t not in WANTED and t not in (T["3IDR"], T["MATSHAD"]):
                continue
            if sz > MAX_PART and comp:   # a compressed part holds at most 16 MB: this one can't be real
                rec["bad"] += 1
                continue
            left -= sz
            if left < 0:                 # far more to read than the file holds: its index is made up
                return {**rec, "state": "too_big"}
            if sz > MAX_PART:
                d = hashlib.blake2b(digest_size=12)
                for o in range(off, off + sz, CHUNK):
                    d.update(read(o, min(CHUNK, off + sz - o)))
                stored, digest, look = read(off, 64), d.hexdigest(), False
            else:
                stored = read(off, sz)
                digest, look = hashlib.blake2b(stored, digest_size=12).hexdigest(), True
            if comp and _block_size(stored) != comp:   # the game refuses a block that isn't the size listed (G8 8.6)
                rec["bad"] += 1
                continue
            if t == T["MATSHAD"]:        # a material shader: only its key and hash, to know shader fixes (knownmods)
                if len(rec["shader"]) < MAX_SHADERS:
                    rec["shader"].append([t, g, i, i2, digest])
                continue
            rec["loose"].append([t, i])
            if g == LOCAL:
                rec["local"].append([t, i, i2])
            if t in BEHAVIOUR and g != LOCAL:
                name = ""
                if t != T["STR#"]:
                    try:
                        name = _resource_name(qfs_decompress(stored, 64) if comp else stored)
                    except (ValueError, IndexError):
                        rec["bad"] += 1
                rec["beh"].append([t, g, i, digest, name])
            elif t in SCENE and t not in (T["GZPS"], T["XOBJ"], T["XMOL"]):
                rec["scene"].append([t, g, i, i2, digest])
            if not look:
                continue
            try:
                _inspect(t, g, i, i2, stored, comp, "", guids, needs, big_tex, big_mesh)
            except (ValueError, IndexError, struct.error, UnicodeError):
                if t in (T["TXMT"], T["3IDR"]):
                    rec["bad"] += 1
    rec["guids"] = [[guid, name] for guid, owners in guids.items() for _, name in owners]
    rec["needs"] = [list(x[1:]) for x in needs]
    rec["tex"] = [list(x[1:]) for x in big_tex]
    rec["mesh"] = [list(x[1:]) for x in big_mesh]
    return rec


def _part_digest(read, total, off, sz):
    """A hash of one part's stored bytes, read 1 MB at a time (a part running past the end gives its place)."""
    if off + sz > total:
        return f"cut {off} {sz}"
    d = hashlib.blake2b(digest_size=12)
    for o in range(off, off + sz, CHUNK):
        d.update(read(o, min(CHUNK, off + sz - o)))
    return d.hexdigest()


PART_BYTES = 256 << 20   # parts read in one file beyond twice its size: an index listing one place under many
                         # keys can't make a check read for minutes (audit 20 Dec)
TWICE_COPIES, TWICE_BYTES = 16, 256 << 20   # most copies of one part, and bytes in one file, hashed (audit P9)


def _same_bytes(read, total, places, budget):
    """Whether every (offset, size) copy holds the same bytes. Copies of different sizes differ without reading;
    hashing stops at the first copy that differs. A damaged index listing one part over and over (more than
    TWICE_COPIES copies, or past the file's `budget` [bytes left] of reading) counts as differing rather than
    being read for minutes (audit P9)."""
    if len({sz for _, sz in places}) > 1:
        return False
    if len(places) > TWICE_COPIES or places[0][1] * len(places) > budget[0]:
        return False
    first = _part_digest(read, total, *places[0])
    budget[0] -= places[0][1]
    for o, sz in places[1:]:
        budget[0] -= sz
        if _part_digest(read, total, o, sz) != first:
            return False
    return True


def _twice(read, total, entries):
    """Parts a package lists more than once, as [type, group, inst, inst2, same, first]: `same` when every copy
    holds the same bytes, `first` when the game surely uses the first copy. Research G8 follow-up 1: the game
    sorts a package's index before looking parts up. With under 64 entries the first copy wins if there are 33
    or fewer; with 64 or more it wins if that type and group have 32 or fewer entries. Past that the sort
    reorders equal entries, so which copy the game uses can't be told."""
    copies, groups = {}, {}
    for t, g, i, i2, off, sz, _ in entries:
        copies.setdefault((t, g, i, i2), []).append((off, sz))
        groups[(t, g)] = groups.get((t, g), 0) + 1
    out, n, budget = [], len(entries), [TWICE_BYTES]
    for key, places in copies.items():
        if len(places) < 2:
            continue
        if len(out) == MAX_TWICE:
            break
        places = list(dict.fromkeys(places))
        same = len(places) == 1 or _same_bytes(read, total, places, budget)
        first = n <= 33 if n < 64 else groups[key[:2]] <= 32
        out.append([*key, same, first])
    return out


def _record(rec):
    """(state, why, digest, parts) from a read_package record, checked field by field: a cached record is only
    trusted as far as it has the right shape (anything else raises, and the file is read again)."""
    state = rec["state"]
    if state not in STATES:
        raise ValueError("unknown state")
    why = str(rec.get("why") or "")[:300]
    digest = rec.get("digest") or ""
    if not isinstance(digest, str) or len(digest) > 64:
        raise ValueError("bad digest")
    if state != "ok":
        return state, why or "The file can't be read.", digest, None
    n = int
    o = lambda x: None if x is None else int(x)   # a name without a group prefix gives no group
    s = lambda x, cap=300: x[:cap] if isinstance(x, str) else str(x)[:cap]
    parts = {
        "loose": [(n(t), n(i)) for t, i in rec["loose"]],
        "local": {(n(t), n(i), n(i2)) for t, i, i2 in rec["local"]},
        "beh": [(n(t), n(g), n(i), s(d, 64), s(nm, 120)) for t, g, i, d, nm in rec["beh"]],
        "scene": [(n(t), n(g), n(i), n(i2), s(d, 64)) for t, g, i, i2, d in rec["scene"]],
        "guids": [(n(guid), s(nm, 120)) for guid, nm in rec["guids"]],
        "needs": [(n(t), o(g), n(i), o(i2), s(label)) for t, g, i, i2, label in rec["needs"]],
        "tex": [(s(nm, 120), n(w), n(h)) for nm, w, h in rec["tex"]],
        "mesh": [(s(nm, 120), n(tris)) for nm, tris in rec["mesh"]],
        "bad": n(rec["bad"]),
        "cut": n(rec["cut"]),
        "twice": [(n(t), n(g), n(i), n(i2), bool(same), bool(first)) for t, g, i, i2, same, first in rec["twice"][:MAX_TWICE]],
        "shader": [(n(t), n(g), n(i), n(i2), s(d, 64)) for t, g, i, i2, d in rec.get("shader", [])[:MAX_SHADERS]],
    }
    return state, why, digest, parts


def _entries(raw):
    """The package's index through dbpf's one reader (audit D9): [type, group, inst, inst2, offset, size,
    compressed?], parts past the end of the file left out. A package the game won't open raises ValueError with
    the scan's own plain words."""
    try:
        got = _index(lambda o, n: raw[o:o + n], len(raw))
    except dbpf.Damaged as e:
        raise ValueError(_words(e)) from None
    return [[t, g, i, i2, o, s, bool(c)] for t, g, i, i2, o, s, c in got if o + s <= len(raw)]


def _index(read, total):
    """Every index entry of a file read by seeking (`read(offset, size)` gives bytes, `total` is the file's
    length), as [type, group, inst, inst2, offset, size, unpacked size if compressed else 0]. Parts past the end
    of the file are kept, for the caller to count; a package the game won't open raises dbpf.Damaged."""
    entries, comp, _ = dbpf.read_index(read, total, bad_entry="keep")
    return [[t, g, i, i2, o, s, comp.get((t, g, i, i2), 0) if s < comp.get((t, g, i, i2), 0) else 0]
            for t, g, i, i2, o, s in entries]


def _block_size(stored):
    """The unpacked size a compressed part's own header gives, or None if it isn't a block the game reads."""
    try:
        return dbpf.qfs_size(stored)[0]
    except dbpf.Damaged:
        return None


def _words(e):
    """The scan's plain words for a package dbpf.read_index refused (a dbpf.Damaged)."""
    m = str(e)
    if e.why == "crash" and "kind the game can't read" in m:
        return "Its list of contents is of a kind The Sims 2 can't read, and reading it anyway may crash the game."
    if e.why == "crash":
        return ("It claims to hold far more parts than the file can. The game makes room for all of them before it "
                "looks, so it " + ("runs out of memory and crashes." if "will run out" in m else "may run out of memory and crash."))
    if e.why == "game":
        return "It's a kind of package The Sims 2 can't open."
    if "kind the game can't read" in m:
        return "Its list of contents is of a kind The Sims 2 can't read."
    if "spare space" in m:
        return "Its list of free space is damaged."
    if "not a DBPF package" in m:
        return "The file is cut short."
    return "Its list of contents is cut short or damaged."


def _inspect(t, g, i, i2, stored, comp, rel, guids, needs, big_tex, big_mesh):
    """Read what one resource needs or what it weighs."""
    whole = []

    def data(limit=None):
        if limit:
            return qfs_decompress(stored, limit) if comp else stored[:limit]
        if not whole:                    # a mesh is looked at twice (triangles, then links): decompress it once
            whole.append(qfs_decompress(stored) if comp else stored)
        return whole[0]
    if t == T["OBJD"]:
        d = data(0x80)
        if len(d) >= 0x60:
            guids.setdefault(struct.unpack_from("<I", d, 0x5C)[0], []).append((rel, _resource_name(d)))
    elif t == T["TXTR"]:
        d = data(600)
        size = texture_size(d)
        if size and max(size) >= BIG_TEXTURE:
            big_tex.append((rel, face3d._sgname(d) or "", *size))
    elif t == T["GMDC"] and len(stored) > 250_000:
        d = data()
        try:
            tris = sum(len(gr[2]) // 3 for gr in face3d.parse_gmdc(d)["groups"])
        except (struct.error, IndexError, ValueError):
            tris = 0
        if tris >= DETAILED_MESH:
            big_mesh.append((rel, face3d._sgname(d) or "", tris))
    if t in RCOL and t != T["TXTR"]:
        d = None
        if t in HEAD_ONLY and not whole:
            try:                         # the links and the name are at the start: big meshes aren't decompressed whole
                d = data(HEAD)
                rcol_links(d)
            except (ValueError, IndexError, struct.error):
                d = None
        d = d if d is not None else data()
        links, _ = rcol_links(d)
        for lt, lg, li, li2 in links:
            if lt in SCENE:
                needs.append((rel, lt, lg, li, li2, f"{WHAT.get(lt, 'part')} needed by {WHAT.get(t, 'a part')} “{face3d._sgname(d) or '?'}”"))
        if t == T["TXMT"]:
            for name in material_textures(d):
                grp, ii, ii2 = name_key(name, T["TXTR"])
                needs.append((rel, T["TXTR"], grp, ii, ii2, f"texture “{name.split('!')[-1]}”"))
        elif t == T["SHPE"]:
            for name in dict.fromkeys(shape_materials(d)):
                if not RUNTIME_MATERIAL.search(name):
                    grp, ii, ii2 = name_key(name, T["TXMT"])
                    needs.append((rel, T["TXMT"], grp, ii, ii2, f"material “{name.split('!')[-1]}” for shape “{face3d._sgname(d) or '?'}”"))
    elif t == T["3IDR"]:
        for lt, lg, li, li2 in idr_refs(data()):
            if lt in (T["CRES"], T["SHPE"], T["TXMT"], T["TXTR"], T["GMND"], T["GMDC"]):
                needs.append((rel, lt, lg, li, li2, f"{WHAT.get(lt, 'part')} (ID {lg:08X}-{li:08X})"))
    elif t == T["MMAT"]:
        props = property_set(data())
        model = props.get("modelName")
        if isinstance(model, str) and model:
            grp, ii, ii2 = name_key(model, T["CRES"])
            needs.append((rel, T["CRES"], grp, ii, ii2, f"the object “{model.split('!')[-1]}” this recolours"))
        mat = props.get("name")
        if isinstance(mat, str) and mat:
            grp, ii, ii2 = name_key(mat, T["TXMT"])
            needs.append((rel, T["TXMT"], grp, ii, ii2, f"material “{mat.split('!')[-1]}”"))


# ---------------------------------------------------------------- the deep check (Studio 0.78, when asked for)
# Studio's deep check (studio/cc_deep.py) reads every resource of every package: each compressed one unpacked and
# every texture, mesh and animation read to its end. The game's loader checks none of these, so a damaged one can
# crash the game or draw nonsense. It's offered only where Studio's folder is there, and only on the player's
# click: it takes minutes on a big folder the first time (each file's answer is kept, so later checks are quick).
DEEP_CACHE_VERSION = 2   # (2: parts unpacked by the game's own loader rules, research G8)
DEEP_LIMIT = 256 << 20       # a package bigger than this isn't looked inside (the normal check notes it)


def deep_available():
    try:
        from studio import cc_deep  # noqa: F401
    except ImportError:
        return False
    return True


def _deep_one(path):
    """(problems, error) for one package, in a helper process."""
    try:
        from studio import cc_deep
        return cc_deep.problems(path), None
    except MemoryError:
        return [], "memory"
    except Exception as e:  # noqa: BLE001 - one file's trouble never stops the check
        return [], type(e).__name__


def deep(rep, planned, progress=None, stop=None, cache=None, workers=None):
    """Add the deep check's findings to a scan() report `rep` (made from `planned`, plan()'s result). `cache` is
    {path inside Downloads: {"size", "mtime", "found"}}; returns the new cache (only the files there now). Files
    the normal check already found broken, for another game or too big are left out."""
    from studio import cc_deep  # noqa: F401  (only offered where it's there)
    cache = cache if isinstance(cache, dict) else {}
    skip = {f for x in rep["findings"] if x["kind"] in ("broken", "unread", "wrong_game", "too_big") for f in x["files"]}
    todo, kept, found = [], {}, {}
    for path, rel in planned["pairs"]:
        st = planned["stats"].get(path)
        if st is None or _skipped(rel.lower()) or not rel.lower().endswith(".package") or rel in skip or st.st_size > DEEP_LIMIT:
            continue
        old = cache.get(rel)
        if isinstance(old, dict) and old.get("size") == st.st_size and old.get("mtime") == st.st_mtime_ns \
                and isinstance(old.get("found"), list) and all(isinstance(x, str) for x in old["found"]):
            kept[rel] = old
            found[rel] = old["found"][:5]
        else:
            todo.append((path, rel, st))
    todo.sort(key=lambda t: -t[2].st_size)      # (the biggest first, so the helpers finish together)
    total = max(1.0, sum(st.st_size for _, _, st in todo))
    done = 0.0

    def took(path, rel, st, got):
        nonlocal done
        problems, err = got
        if err is None:      # (a file that couldn't be read at all isn't kept: it's tried again next time)
            kept[rel] = {"size": st.st_size, "mtime": st.st_mtime_ns, "found": [str(x)[:300] for x in problems[:5]]}
            found[rel] = kept[rel]["found"]
        done += st.st_size
        if progress:
            progress(min(1.0, done / total))
    workers = workers or max(1, min(8, (os.cpu_count() or 2) - 1))
    pool = None
    if workers > 1 and len(todo) > 4:
        try:
            import concurrent.futures
            import multiprocessing
            pool = concurrent.futures.ProcessPoolExecutor(workers, mp_context=multiprocessing.get_context("spawn"),
                                                          initializer=face3d._lowest_priority)
            face3d._POOLS.add(pool)
        except Exception:  # noqa: BLE001 - one core always works
            pool = None
    try:
        if pool:
            futures = {pool.submit(_deep_one, p): (p, rel, st) for p, rel, st in todo}
            for fut in concurrent.futures.as_completed(futures):
                if stop and stop():
                    raise InterruptedError("stopped")
                try:
                    got = fut.result()
                except Exception as e:  # noqa: BLE001 - a helper that died: that file is tried again next time
                    got = ([], type(e).__name__)
                took(*futures[fut], got)
        else:
            for p, rel, st in todo:
                if stop and stop():
                    raise InterruptedError("stopped")
                took(p, rel, st, _deep_one(p))
    finally:
        if pool:
            face3d._end_pool(pool)   # stopped part way: helpers still reading are ended, not waited for (item 22)
    for rel in sorted(found, key=str.lower):
        got = found[rel]
        if got:
            more = f" It has {len(got) - 1} more problem{'s' if len(got) > 2 else ''} like this." if len(got) > 1 else ""
            rep["findings"].append({"kind": "damaged_inside", "level": "problem", "files": [rel], "detail": got[0] + more,
                                    "what": "The game reads these parts without checking them, so it may crash or draw something wrong. "
                                            "Download the file again from where it came from, or set it aside.",
                                    "items": got if len(got) > 1 else []})
    rank = {"problem": 0, "note": 1, "info": 2}
    rep["findings"].sort(key=lambda x: (rank[x["level"]], x["kind"], x["files"][0].lower() if x["files"] else ""))
    rep["counts"] = {lv: sum(1 for x in rep["findings"] if x["level"] == lv) for lv in rank}
    rep["deep"] = {"files": len(kept), "found": sum(1 for v in found.values() if v)}
    return kept
