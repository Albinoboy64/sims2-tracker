"""The writer for custom content the tracker makes (Studio 0.66). See "Mods the tracker makes" in CLAUDE.md.

- package_bytes() lays a package out the one way the checker accepts: header version 1.1, index type 2 (24-byte
  entries, what SimPE calls 7.2 and the Mod The Sims wiki 7.1), the resources in key order straight after the
  header with no gaps, the index at the end, nothing compressed (so no DIR), dates and spare fields 0. The same
  resources always give the same bytes.
- Small builders give the resources Studio needs in the layouts the game's own files use (checked against them
  by cc_check's strict readers): textures, materials, property sets, part lists, text lists, meshes, animations.
- MadeFolder.save() is the only way a package reaches the disk: game closed, checked in memory, written to a
  temporary file in `Downloads\\Sims 2 Tracker made`, read back and checked again, then given its name (never
  over another file), with a manifest in the tracker's data folder. Undo moves it out of Downloads (the game
  loads every .package in there, at any depth) into the data folder; nothing is ever deleted.
"""
import contextlib
import hashlib
import json
import math
import os
import re
import secrets
import struct
import threading
import time

import safefile
from studio import cc_check
from winwords import why

GROUP = cc_check.GROUP
PREFIX = cc_check.PREFIX
T = cc_check.T
FOLDER = "Sims 2 Tracker made"
MANIFEST = "manifest.json"


class Refused(Exception):
    """Why something wasn't written or undone, as a plain sentence for the player."""


class NoCopy(Refused):
    """(1059) The kept copy is gone, or not as it was: trying again can't help."""


# ---------------------------------------------------------------- the package

# (phase 4c) Moved into core (pkgwrite.py); kept here by name.
from pkgwrite import package_bytes  # noqa: E402,F401


def key(name, t):
    """(type, group, instance, instance2) of a scene-graph resource the tracker names `name` (without the prefix)."""
    g, i, i2 = cc_check.name_key(PREFIX + name, t)
    return t, g, i, i2


# ---------------------------------------------------------------- builders

def s7(text):
    b = text.encode("latin1")
    if len(b) > cc_check.MAX_TEXT:
        raise ValueError("a name is too long")
    n, out = len(b), bytearray()
    while True:
        out.append((n & 0x7F) | (0x80 if n > 0x7F else 0))
        n >>= 7
        if not n:
            return bytes(out) + b


def _name(base, suffix):
    if not re.fullmatch(r"s2t_[a-z0-9_\-.]{1,100}", base):
        raise ValueError("names start s2t_ and are lower-case letters, digits, '-', '_' and '.'")
    return PREFIX + (base if base.endswith(suffix) else base + suffix)


def rcol(t, name, version, body, links=()):
    """A one-block scene-graph resource: the versioned link list, the block, its cSGResource and `body`."""
    block, suffix = cc_check.RCOL_TYPES[t]
    full = _name(name, suffix)
    out = struct.pack("<2I", 0xFFFF0001, len(links)) + b"".join(struct.pack("<4I", g, i, i2, lt) for lt, g, i, i2 in links)
    out += struct.pack("<2I", 1, t) + s7(block) + struct.pack("<2I", t, version)
    out += s7("cSGResource") + struct.pack("<2I", 0, 2) + s7(full)
    return key(full[len(PREFIX):], t), out + body


def texture(name, width, height, fmt, levels):
    """A texture (version 9) with every level inside it; `levels` smallest first, as the game stores them."""
    body = struct.pack("<4I", width, height, fmt, len(levels)) + struct.pack("<f2I", 1.0, 1, 0) + s7("")
    body += struct.pack("<I", len(levels))
    for lv in levels:
        body += b"\0" + struct.pack("<I", len(lv)) + bytes(lv)
    body += struct.pack("<2I", 0xFFFFFFFF, 0x41200000)
    k, data = rcol(T["TXTR"], name, 9, body)
    return k + (data,)


def material(name, kind, props, textures=(), description=""):
    """A material (version 11): its type ("SimSkin", "StandardMaterial"...), properties in the order given, and
    the texture names it uses."""
    body = s7(description or name) + s7(kind) + struct.pack("<I", len(props))
    for k, v in props:
        body += s7(k) + s7(v)
    body += struct.pack("<I", len(textures)) + b"".join(s7(x) for x in textures)
    k, data = rcol(T["TXMT"], name, 11, body)
    return k + (data,)


def shape(name, node):
    """A shape (version 8) drawing one mesh node by name, with no material of its own, as the game's face templates
    have it (CASFace.package, 328 of 685)."""
    body = s7("cReferentNode") + struct.pack("<2I", 0, 1) + s7("cObjectGraphNode") + struct.pack("<3I", 0, 4, 0) + s7("")
    body += struct.pack("<2I", 0, 1) + bytes([0, 0, 0, 0, 1]) + s7(node) + struct.pack("<I", 0)
    k, data = rcol(T["SHPE"], name, 8, body)
    return k + (data,)


def geometry_node(name, mesh_key):
    """A mesh node (GMND) drawing the mesh mesh_key (type, group, instance, instance2), in the face templates' layout."""
    full = _name(name, "_gmnd")
    k = key(full[len(PREFIX):], T["GMND"])
    return k + (cc_check.node_bytes(full, mesh_key[1:]),)


def model(name, short, shape_key):
    """A model (CRES) using the shape shape_key, its node called `short`, in the face templates' layout."""
    full = _name(name, "_cres")
    k = key(full[len(PREFIX):], T["CRES"])
    return k + (cc_check.model_bytes(full, short, shape_key[1:]),)


def face_template(name, age, gender, family, mesh_groups):
    """The resources of a Create-a-Sim face template (plan I1): its property set and list of parts (the same ID),
    and the shape -> mesh node -> mesh chain with a model, all from `name` (s2t_...). age: 1, 2, 4, 8 or 16;
    gender: 1 female, 2 male, 255 both; family: a GUID string shared by one template's ages and sexes;
    mesh_groups: mesh()'s groups, laid out as the stage's head (the game matches corners by texture place)."""
    m = mesh(name + "_tslocator", mesh_groups)
    n = geometry_node(name + "_tslocator", m[:4])
    sh = shape(name, _name(name + "_tslocator", "_gmnd"))
    mo = model(name, name, sh[:4])
    inst = sh[2]   # (the template's own ID: its shape's, which the checker has already proved is no one else's)
    props = property_set({"type": "facearchetype", "name": name, "age": age, "gender": gender, "family": family,
                          "flags": 0, "genetic": 0.0, "shapekeyidx": 0, "species": 1,
                          "creator": "00000000-0000-0000-0000-000000000000"})
    face = (T["FACE"], GROUP, inst, 0, props)
    parts = (T["3IDR"], GROUP, inst, 0, part_list([sh[:4]]))
    return [face, parts, sh, n, m, mo]


def property_set(props):
    """A binary property set (as Body Shop writes): {key: str | bool | int (unsigned 32-bit) | float}."""
    out = bytearray(b"\xe0\x50\xe7\xcb") + struct.pack("<HI", 2, len(props))
    for k, v in props.items():
        kb = k.encode("latin1")
        if isinstance(v, bool):
            out += struct.pack("<II", 0xCBA908E1, len(kb)) + kb + bytes([v])
        elif isinstance(v, int):
            out += struct.pack("<II", 0xEB61E4F7, len(kb)) + kb + struct.pack("<I", v)
        elif isinstance(v, float):
            out += struct.pack("<II", 0xABC78708, len(kb)) + kb + struct.pack("<f", v)
        else:
            vb = str(v).encode("latin1")
            out += struct.pack("<II", 0x0B8BEA18, len(kb)) + kb + struct.pack("<I", len(vb)) + vb
    return bytes(out)


def part_list(refs):
    """A 3IDR list (version 2): [(type, group, instance, instance2)]."""
    return struct.pack("<3I", 0xDEADBEEF, 2, len(refs)) + b"".join(struct.pack("<4I", *r) for r in refs)


def text_list(lines, title=""):
    """A text list (STR#, CTSS): [(language, text, note)], the text as UTF-8, as the game's own is."""
    out = title.encode("latin1")[:63].ljust(64, b"\0") + struct.pack("<2H", 0xFFFD, len(lines))
    for lang, text, note in lines:
        out += bytes([lang]) + text.encode("utf-8") + b"\0" + note.encode("utf-8") + b"\0"
    return out


def click_shape(groups):
    """The bounding shape of a mesh's solid parts, as the game's own objects have it: every triangle but the shadows'. The game finds what's
    under the pointer by it, so an object without one can be bought and placed but never clicked, picked up or sold (seen on the Legacy copy,
    22 Dec 2026; every game table, chair and sofa looked at has exactly its solid triangles here)."""
    pos, faces = [], []
    for g in groups:
        if g.get("opacity", 0xFFFFFFFF) == 0xFFFFFFFF:
            faces += [len(pos) + k for k in g["faces"]]
            pos += g["pos"]
    if not pos:
        return struct.pack("<I", 0)
    return struct.pack("<2I", len(pos), len(faces)) + b"".join(struct.pack("<3f", *p) for p in pos) + struct.pack("<%dH" % len(faces), *faces)


def bone_shapes(groups, joints):
    """click_shape for a piece with moving parts (28 Dec 2026): none for the whole, and one for each bone, of the solid triangles it moves, in
    the bone's own space, as the game's wardrobes and dressers have it. Each triangle's corners move with one bone, and no bone is turned."""
    out = []
    for n, (q, t) in enumerate(joints):
        mine = []
        for g in groups:
            if g.get("opacity", 0xFFFFFFFF) == 0xFFFFFFFF:
                own = [k for k in range(0, len(g["faces"]), 3) if g["bones"][g["assign"][g["faces"][k]][0]] == n]
                mine.append({"pos": [tuple(a + b for a, b in zip(g["pos"][f], t)) for k in own for f in g["faces"][k:k + 3]], "faces": list(range(3 * len(own)))})
        out.append(click_shape(mine))
    return struct.pack("<I", 0), out


def mesh(name, groups, joints=(), click=False):
    """A GMDC (version 4). groups: [{"name", "pos": [(x,y,z)], "norm": [...], "uv": [(u,v)], "faces": [i, ...],
    "bones": [joint numbers], "assign": [(b0,b1,b2,b3)] (0xFF unused), "weights": [(w0,w1,w2)], "opacity" (the
    game's 3 for a shadow; 0xFFFFFFFF if not given)}], one linkage each; joints: [((qx,qy,qz,qw), (tx,ty,tz))]. Every bone gets an empty shape.
    click: with click_shape's bounding shape, as every object needs (what's worn has none), or bone_shapes' when it has joints."""
    els, links, gbytes = [], [], b""

    def element(ident, block_fmt, set_fmt, values, fmt):
        data = b"".join(struct.pack(fmt, *v) for v in values)
        els.append(struct.pack("<6I", len(values), ident, 0, block_fmt, set_fmt, len(data)) + data + struct.pack("<I", 0))
        return len(els) - 1
    for li, g in enumerate(groups):
        idx = [element(0x5B830781, 2, 0, g["pos"], "<3f"), element(0x3B83078B, 2, 1, g["norm"], "<3f"),
               element(0xBB8307AB, 1, 2, g["uv"], "<2f")]
        if g.get("assign"):
            idx.append(element(cc_check.E_BONES, 4, 3, g["assign"], "<4B"))
            idx.append(element(cc_check.E_WEIGHTS, 2, 3, g["weights"], "<3f"))
        links.append(struct.pack("<I", len(idx)) + b"".join(struct.pack("<H", k) for k in idx)
                     + struct.pack("<2I", len(g["pos"]), len(idx)) + struct.pack("<3I", 0, 0, 0))
        gbytes += struct.pack("<2I", 2, li) + s7(g["name"]) + struct.pack("<I", len(g["faces"]))
        gbytes += struct.pack("<%dH" % len(g["faces"]), *g["faces"]) + struct.pack("<II", g.get("opacity", 0xFFFFFFFF), len(g.get("bones", ())))
        gbytes += struct.pack("<%dH" % len(g.get("bones", ())), *g.get("bones", ()))
    body = struct.pack("<I", len(els)) + b"".join(els) + struct.pack("<I", len(links)) + b"".join(links)
    body += struct.pack("<I", len(groups)) + gbytes
    body += struct.pack("<I", len(joints)) + b"".join(struct.pack("<7f", *q, *t) for q, t in joints)
    body += struct.pack("<I", 0)                       # no blend shapes
    whole, each = bone_shapes(groups, joints) if click and joints else (click_shape(groups) if click else struct.pack("<I", 0), [struct.pack("<I", 0)] * len(joints))   # (0: no bounding shape)
    body += whole + struct.pack("<I", len(joints)) + b"".join(each)
    k, data = rcol(T["GMDC"], name, 4, body)
    return k + (data,)


def slope_u16(v):
    """A curve slope (change a millisecond) as the game stores it (R11, face3d._slope): sign bit 15, exponent bits
    10-14, mantissa bits 0-9, +/- 2^(e-21) * m/1024 with no hidden bit; the smallest exponent that holds it, so the
    most precise. Steeper than the format holds is clamped (about 1,023 a millisecond)."""
    if not v or not math.isfinite(v):
        return 0
    sign, a = (0x8000 if v < 0 else 0), abs(v)
    for e in range(32):
        m = round(a * 1024 / math.ldexp(1.0, e - 21))
        if m <= 1023:
            return sign | (e << 10) | m if m else 0
    return sign | (31 << 10) | 1023


def _neighbours(keys, i):
    """The nearest keys before and after key i at another time (keys in time order), or None (as cc_check's)."""
    t = keys[i][0]
    j = i - 1
    while j >= 0 and keys[j][0] == t:
        j -= 1
    k = i + 1
    while k < len(keys) and keys[k][0] == t:
        k += 1
    return (keys[j] if j >= 0 else None), (keys[k] if k < len(keys) else None)


def _f32(v):
    """A value as the file stores it (float32), so slopes are worked out from the numbers the checker reads back."""
    return struct.unpack("<f", struct.pack("<f", v))[0]


def _segments(keys):
    """Each key's segment slopes to the nearest key before and after at another time (None at an end), from the
    values as stored."""
    out = []
    for i, (t, v) in enumerate(keys):
        a, b = _neighbours(keys, i)
        v = _f32(v)
        out.append(((v - _f32(a[1])) / (t - a[0]) if a else None, (_f32(b[1]) - v) / (b[0] - t) if b else None))
    return out


def bounded_slopes(keys, slopes):
    """(Studio 1.06) Slopes held to the checker's rule (cc_check.curve_ok): a key's out slope no steeper than 3 times
    the segment after it and its in slope no more than 3 times the segment before, so the curve can't swing past the
    keys over a hold. A little under the limit, for the stored slopes' rounding. Given [(in, out)] a millisecond."""
    out = []
    for (d0, d1), (a, b) in zip(_segments(keys), slopes):
        lim0 = 2.97 * abs(d0) if d0 is not None else 0.0
        lim1 = 2.97 * abs(d1) if d1 is not None else 0.0
        out.append((max(-lim0, min(lim0, a)), max(-lim1, min(lim1, b))))
    return out


def curve_slopes(keys):
    """Slopes for timed keys the way that keeps the curve smooth and never past the keys (Fritsch and Carlson's
    monotone curve): flat at a key where the curve turns back or a neighbouring segment is flat, else the two
    neighbouring segments' slopes averaged, at most 3 times the gentler one; one-sided at the ends. Worked out from
    the values as stored. Gives [(in, out)] a millisecond. (1.04-1.05 averaged by length with no limit, which
    swung a little past a hold after a quick move.)"""
    out = []
    for d0, d1 in _segments(keys):
        if d0 is None or d1 is None:
            v = d1 if d0 is None else d0
            v = v or 0.0
        elif d0 * d1 <= 0:
            v = 0.0
        else:
            v = (d0 + d1) / 2
            lim = 3 * min(abs(d0), abs(d1))
            v = max(-lim, min(lim, v))
        out.append((v, v))
    return bounded_slopes(keys, out)


def animation(name, skeleton, ticks, channels, data_version=7):
    """An animation for `skeleton` ("auskel"), `ticks` milliseconds long, with plain-float timed keys.
    channels: [(bone, kind, [[(tick, value), ...] for each part])]; kind 3 turns (x, y, z degrees... as the game
    keys them), 4 positions, 0 a single value. Laid out as the game's writer (FUN_00e13490) writes it.
    (Studio 1.04, plan 1g) Keys carry real curve slopes, since the game draws a Hermite curve between timed keys (R11,
    R16): a part's keys may bring their own as `.slopes` [(in, out)] (face3d.Keys), else curve_slopes works them
    out; one slope a key (kind 0x11) where in and out agree, else two (0x12). Until 1.04 every slope was 0, which the
    game would draw as a stop at every key. Header float 7, the stretch the clip was made at, is 1.0 (as the game's
    adult clips; 0 before 1.04, which the game divides by when it fits a clip to a Sim's size)."""
    if not 1 <= len(channels) <= 4096:
        raise ValueError("an animation moves 1 to 4096 channels")
    sk = skeleton.encode("latin1")
    slot = struct.pack("<I", cc_check.SLOT)             # the game's writer puts this wherever a pointer lives
    f9 = [0.0] * 9
    f9[7] = 1.0                                         # the reference stretch (read_anim's "ref")
    hdr = struct.pack("<3H2BI", ticks, 1, 0, 0, data_version, len(sk) << 24) + slot * 4 + struct.pack("<9f", *f9)
    body = hdr
    sec = len(body)
    body += sk + b"\0" + b"\0"                          # skeleton tag, then an empty animation name
    body += bytes(range((len(body) - sec) % 4))
    body += slot * 2 + struct.pack("<2H2BH", 0, len(channels), 0, 0, len(sk)) + slot * 3
    sec = len(body)
    body += sk + b"\0"
    body += bytes(range((len(body) - sec) % 4))
    for bone, kind, parts in channels:
        flags = ((len(parts) & 7) << 29) | (15 << 25) | ((kind & 7) << 22) | (1 << 15)   # bits 15 and 25-28 as in nearly all the game's
        body += slot * 2 + struct.pack("<I", 0) + slot + struct.pack("<I", flags) + slot
    sec = len(body)
    for bone, kind, parts in channels:
        body += bone.encode("latin1") + b"\0"
    body += bytes(range((len(body) - sec) % 4))
    parts_slopes = []
    for bone, kind, parts in channels:
        for keys in parts:
            sl = getattr(keys, "slopes", None)
            sl = bounded_slopes(keys, [tuple(x) for x in sl]) if sl and len(sl) == len(keys) else curve_slopes(keys)
            sl = [(slope_u16(a), slope_u16(b)) for a, b in sl]
            two = any(a != b for a, b in sl)
            parts_slopes.append((keys, sl, two))
            body += struct.pack("<HBB", len(keys), (2 if two else 1) | (4 << 2), 0) + slot   # timed keys, plain floats
    for keys, sl, two in parts_slopes:
        for (t, v), (a, b) in zip(keys, sl):
            body += struct.pack("<Hf", t, v) + (struct.pack("<2H", a, b) if two else struct.pack("<H", a))
    k, data = rcol(T["ANIM"], name, 7, struct.pack("<I", len(body)) + body)
    return k + (data,)


# ---------------------------------------------------------------- the made folder

def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _place(tmp, final):
    """Give a finished temporary file its name, never over a file already there."""
    if os.name == "nt":
        os.rename(tmp, final)            # Windows refuses when `final` exists
    else:
        os.link(tmp, final)              # fails if `final` exists
        os.remove(tmp)


SAFE_FILE = re.compile(r"[A-Za-z0-9][A-Za-z0-9 _\-]{0,80}\.package")
STATES = ("pending", "saved", "damaged")
LOCK_WAIT = 10.0          # seconds to wait for another copy of the tracker that's saving or undoing
# (Part 9) a save's temporary file, as save and save_song name it: <final>.<pid>.<8 hex>.tracker-part
_PART = re.compile(r".+\.(?:package|mp3|wav)\.(\d{1,10})\.[0-9a-f]{8}" + re.escape(safefile.TEMP))


def _reason(text):
    """A checker's sentence as the reason in "Couldn't X: reason." (its first letter small, except The Sims 2)."""
    text = str(text).strip()
    if not text.startswith(("The Sims 2", "Windows")):
        text = text[:1].lower() + text[1:]
    return text if text.endswith(".") else text + "."


def _running(pid):
    """(Part 9) Whether a process with this id is running (True when that can't be told, so its files are kept)."""
    if os.name != "nt":
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return False
        except OSError:
            return True
        return True
    import ctypes
    from ctypes import wintypes
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.OpenProcess.restype = wintypes.HANDLE
    k32.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    k32.GetExitCodeProcess.argtypes = (wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD))
    k32.CloseHandle.argtypes = (wintypes.HANDLE,)
    h = k32.OpenProcess(0x1000, False, pid)   # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return ctypes.get_last_error() != 87  # ERROR_INVALID_PARAMETER: no such process
    try:
        code = wintypes.DWORD()
        return not k32.GetExitCodeProcess(h, ctypes.byref(code)) or code.value == 259   # STILL_ACTIVE
    finally:
        k32.CloseHandle(h)


def _sweep_parts(folder):
    """(Part 9) Temporary files a save cut short (the tracker or the PC stopped mid-way) left in a place the tracker
    writes to: only names of its own (_PART), straight in that folder, and only those of a copy that isn't running
    (or of this one: the locks are held, so none of its own saves is under way there). Call with the locks held."""
    try:
        names = os.listdir(folder)
    except OSError:
        return
    for n in names:
        m = _PART.fullmatch(n)
        if not m or (int(m.group(1)) != os.getpid() and _running(int(m.group(1)))):
            continue
        path = os.path.join(folder, n)
        try:
            if os.path.isfile(path) and not os.path.islink(path):
                os.remove(path)
        except OSError:
            pass


@contextlib.contextmanager
def _game_lock(user_folder, what, wait):
    """(Part 9) A lock on the game's own user folder, named by its real path, through any link (a Windows mutex, so nothing is written
    there): two copies of the tracker with different data folders, working on the same game, still take turns. A
    copy that stopped while holding it lets it go (Windows says "abandoned"), so it's taken then too."""
    if os.name != "nt":
        yield
        return
    import ctypes
    from ctypes import wintypes
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateMutexW.restype = wintypes.HANDLE
    k32.CreateMutexW.argtypes = (ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR)
    k32.WaitForSingleObject.restype = wintypes.DWORD
    k32.WaitForSingleObject.argtypes = (wintypes.HANDLE, wintypes.DWORD)
    k32.ReleaseMutex.argtypes = (wintypes.HANDLE,)
    k32.CloseHandle.argtypes = (wintypes.HANDLE,)
    key = hashlib.sha1(os.path.normcase(os.path.realpath(user_folder)).encode("utf-8")).hexdigest()[:24]
    h = k32.CreateMutexW(None, False, "Local\\Sims2Tracker-made-" + key)
    if not h:
        raise Refused(f"Couldn't {what}: Windows didn't give the tracker its lock for the game's folder. Try again.")
    try:
        if k32.WaitForSingleObject(h, int(wait * 1000)) not in (0, 0x80):   # WAIT_OBJECT_0, WAIT_ABANDONED
            raise Refused(f"Couldn't {what}: another copy of the tracker is busy with the same folder. Try again.")
        try:
            yield
        finally:
            k32.ReleaseMutex(h)
    finally:
        k32.CloseHandle(h)


def _good_name(file_name):
    """A file name the tracker may make: letters, digits, spaces, '-' and '_' only, no trailing space, not one of
    Windows' own device names."""
    stem = file_name[:-8] if isinstance(file_name, str) and file_name.endswith(".package") else ""
    return bool(SAFE_FILE.fullmatch(file_name or "")) and not stem.endswith(" ") and \
        not re.fullmatch(r"(con|prn|aux|nul|com\d|lpt\d)", stem, re.I)


PLACES = ("downloads", "savedsims", "music", "lotcatalog")   # where a made file goes: Downloads\Sims 2 Tracker made,
#   (0.73b) SavedSims, (0.76) a station's folder in the game's Music folder (a song), or (Phase 6) the lot bin
LOT_FILE = re.compile(r"cx_(\d{8})\.package", re.I)   # (Phase 6: a bin lot's file name, r12; never cx_Character_...)
MAX_LOTS = 9999
MAX_PUT_BACK = 64 * 1024 * 1024   # (8.37: the largest kept copy Put it back reads; the gate refuses more than 16 MB compressed)
KINDS = ("recolour", "furniture", "makeup", "eyes", "skin", "hairstyle", "covering", "lot", "table", "decor", "accessories", "clothes", "petcoat")    # (0.77) what a made file in Downloads is, where the record says (none:
#   older records; "furniture" from stage 1 of Make for the game, "makeup" and "eyes" from stage 2, "skin" from Phase 4b
#   group 3, which cc_check holds back until its game test); "table": a made table, Phase 6 stage 5; "decor": decor
#   from a photo, stage 6; "hairstyle" added 16 Dec 2026 (it was in the made list's kinds but not here); "accessories"
#   (glasses and jewellery) added after Sitting A, 16 Dec 2026: their records kept no kind, so Undo couldn't find them
SAFE_SONG = re.compile(r"[A-Za-z0-9][A-Za-z0-9 _\-]{0,80}\.(mp3|wav)")


def _good_song(file_name):
    """(0.76) A song's file name: as a package's, ending .mp3 or .wav."""
    stem = file_name[:-4] if isinstance(file_name, str) else ""
    return bool(SAFE_SONG.fullmatch(file_name or "")) and not stem.endswith(" ") and \
        not re.fullmatch(r"(con|prn|aux|nul|com\d|lpt\d)", stem, re.I)


def _good_record(r):
    if not isinstance(r, dict):
        return False
    music = r.get("place") == "music"
    if music and not (_good_song(r.get("file")) and isinstance(r.get("station"), str)
                      and re.fullmatch(r"[a-z]{2,20}", r["station"])):
        return False
    # (1585) one a later version put somewhere this one doesn't know is kept as it is, and so is the rest of the record: going back a
    # version called it all damaged, and nothing could be undone
    place = r.get("place", "downloads")
    later = isinstance(place, str) and place not in PLACES and re.fullmatch(r"[a-z]{1,20}", place) is not None \
        and isinstance(r.get("file"), str) and re.fullmatch(r"[^\\/:]{1,200}", r["file"]) is not None
    return ((music or later or _good_name(r.get("file"))) and r.get("state") in STATES
            and (later or isinstance(place, str) and place in PLACES)
            and isinstance(r.get("sha256"), str) and re.fullmatch(r"[0-9a-f]{64}", r["sha256"]) is not None
            and (r.get("undone") is None or isinstance(r["undone"], dict))
            and (r.get("kind") is None or isinstance(r["kind"], str) and re.fullmatch(r"[a-z]{1,20}", r["kind"]) is not None)
            and (r.get("sha256_on_disk") is None or isinstance(r["sha256_on_disk"], str)))


def gate_problems(raw, rep, lot=False, full_colour=False):
    """The one gate's rules for what the tracker writes (gamegate.written_problems) on a package its checker has passed
    (rep): what's wrong, in words, or []."""
    import dbpf
    import gamegate
    try:
        facts = gamegate.inspect_bytes(raw)
        if lot:   # (8.44: a lot's distance model keeps each picture in one plain size, as the game's own do; the lot check
            # has just held each to exactly that, lotmodel.strip)
            model = {(r["type"], r["group"], r["instance"], r["instance2"]) for r in rep.resources if r.get("kind") == "MODEL"}
            facts["textures"] = [t for t in facts["textures"] if t["key"] not in model]
        elif any(r["type"] == cc_check.T["GROUND"] for r in rep.resources):   # (1590: a ground paint's second picture is DXT3, as the game's own
            # are, and its checker has just held it to exactly that, cc_outdoors: this refused every ground paint made since it had one, 22 Dec)
            facts["textures"] = [t for t in facts["textures"] if not (t["fmt"] == 5 and t["name"].lower().endswith("_detail_txtr"))]
        return gamegate.written_problems(facts, full_colour)
    except dbpf.Damaged as e:
        return [f"it couldn't be read back as a package ({e})"]


class MadeFolder:
    """Packages the tracker made for one game: written into `downloads`\\Sims 2 Tracker made, recorded in
    `data_dir`\\made\\manifest.json (with a backup of the one before), undone into `data_dir`\\made\\undone.
    Saving and Undo hold a lock file in `data_dir`\\made, so two copies of the tracker never change it at once, and
    (Part 9) a lock named by the game's user folder (_game_lock), so copies with different data folders take turns too.
    (0.73b) A photo Sim as a saved Sim goes into the game's SavedSims folder instead (next to Downloads), checked by
    cc_check.check_saved_sim, with the same record and Undo."""

    def __init__(self, downloads, data_dir, game_open, tracker_data=None):
        self.tracker_data = tracker_data   # (2374) the tracker's own data folder, where what's set aside from Downloads is noted
        self.downloads = os.path.abspath(downloads)
        self.folder = os.path.join(self.downloads, FOLDER)
        self.saved_sims = os.path.join(os.path.dirname(self.downloads), "SavedSims")
        self.music = os.path.join(os.path.dirname(self.downloads), "Music")   # (0.76) the game's stations' folders
        self.lot_bin = os.path.join(os.path.dirname(self.downloads), "LotCatalog")   # (Phase 6) the game's lot bin
        self.home = os.path.join(os.path.abspath(data_dir), "made")
        self.game_open = game_open
        self.lock = threading.Lock()

    def _closed(self, what, place="downloads"):
        if self.game_open():
            where = {"savedsims": "its SavedSims folder", "music": "its Music folder", "lotcatalog": "its lot bin"}.get(place, "Downloads")
            raise Refused(f"Couldn't {what}: The Sims 2 is open, and it reads {where} while it runs. Try again once the game is closed.")

    def _place_of(self, place, station=None):
        """(folder, its name for messages, the checker, the checker for a file) of a place."""
        if place == "music":
            return os.path.join(self.music, station), f"Music\\{station}", None, None
        if place == "savedsims":
            return self.saved_sims, "SavedSims", cc_check.check_saved_sim, cc_check.check_saved_sim_file
        if place == "lotcatalog":
            return self.lot_bin, "LotCatalog", cc_check.check_lot, cc_check.check_lot_file
        return self.folder, FOLDER, cc_check.check, cc_check.check_file

    @contextlib.contextmanager
    def _locked(self, what):
        """This process's lock, the game folder's lock (_game_lock), then the lock file (other processes); Refused if
        another copy holds one too long."""
        with self.lock, _game_lock(os.path.dirname(self.downloads), what, LOCK_WAIT):
            try:
                os.makedirs(self.home, exist_ok=True)
                f = open(os.path.join(self.home, "made.lock"), "a+b")
            except OSError as e:
                raise Refused(f"Couldn't {what}: {_reason(why(e))} Try again.") from None
            try:
                end = time.monotonic() + LOCK_WAIT
                while True:
                    try:
                        _lock_file(f, True)
                        break
                    except OSError:
                        if time.monotonic() > end:
                            raise Refused(f"Couldn't {what}: another copy of the tracker is busy with the same folder. Try again.") from None
                        time.sleep(0.05)
                try:
                    yield
                finally:
                    _lock_file(f, False)
            finally:
                f.close()

    def manifest(self):
        """The record of what was made. Refused if it's there but can't be read: saving over it would lose it."""
        import madefiles
        path = os.path.join(self.home, MANIFEST)
        if not os.path.exists(path):
            return {"made": []}
        try:
            with open(path, encoding="utf-8") as f:
                m = json.load(f)
            if not isinstance(m, dict) or not isinstance(m.get("made"), list) or not all(_good_record(r) for r in m["made"]):
                raise ValueError("not a record of made files")
            madefiles.back_in_the_game(m["made"], self.folder)
            return m
        except (OSError, ValueError, UnicodeError):
            raise Refused("Couldn't go on: the tracker's record of the files it made (manifest.json in the made folder of its data) "
                          "is damaged, so nothing was changed. To put it right, close the tracker, "
                          "delete manifest.json and rename manifest.json.bak to manifest.json (the copy "
                          "from before the last change).") from None

    def _write_manifest(self, m, what):
        path = os.path.join(self.home, MANIFEST)
        try:
            os.makedirs(self.home, exist_ok=True)
            if os.path.exists(path):
                with open(path, "rb") as f:
                    safefile.write_bytes(path + ".bak", f.read())
            safefile.write_json(path, m, indent=1)
        except OSError as e:
            raise Refused(f"Couldn't {what}: the record of made files couldn't be written ({why(e)}).") from None
        import notices   # (phase 5.4: a made item added or undone; the record changes before and after each file moves)
        notices.notify(notices.MADE, record=path, game=os.path.dirname(self.downloads))
        notices.notify(notices.DOWNLOADS, folder=self.folder, why="made")

    def save(self, file_name, raw, world, what="the item", place="downloads", tag=None, kind=None, full_colour=False, uses=()):
        """Write a checked package as `file_name`.package. Returns its manifest record; raises Refused. What it
        wrote into Downloads is added to `world`, so a second package with the same IDs is refused. place
        "savedsims" (0.73b): a saved Sim, into the game's SavedSims folder. (phase 4c) It goes through the one gate's
        rules for written textures first (gamegate.written_problems: powers of two, every smaller size, DXT1 or DXT5,
        nothing compressed past 16 MB); full_colour: the player chose full colour (32-bit), tested in the game. uses: the
        names of the in-game switches it was made with, kept in its record for Put it back to ask again."""
        doing = f"save {what}"
        if place not in ("downloads", "savedsims", "lotcatalog"):   # (songs go through save_song)
            raise Refused(f"Couldn't {doing}: the tracker only saves packages into Downloads, SavedSims or the lot bin.")
        folder, label, check, check_file = self._place_of(place)
        lot = place == "lotcatalog"   # (Phase 6: `world` is the lot template's parts; the name is the lowest free number)
        if lot and file_name is not None:
            raise Refused(f"Couldn't {doing}: the game numbers the lots in its lot bin itself.")
        if not lot and (not isinstance(file_name, str) or not _good_name(file_name + ".package")):
            raise Refused(f"Couldn't {doing}: its file name can only have letters, digits, spaces, '-' and '_'.")
        if lot and not os.path.isdir(self.lot_bin):
            raise Refused(f"Couldn't {doing}: the game's lot bin folder (LotCatalog) isn't there. Start the game once, then try again.")
        if not os.path.isdir(self.downloads if place == "downloads" else os.path.dirname(self.downloads)):
            # (plan 275: a new install has no Downloads folder, and the game doesn't make one either)
            raise Refused(f"Couldn't {doing}: the game's Downloads folder isn't there. Make a folder called Downloads in {os.path.dirname(self.downloads)}, then try again."
                          if place == "downloads" else f"Couldn't {doing}: the game's user folder isn't there.")
        self._closed(doing, place)
        rep = check(raw, world)
        if not rep.ok:   # (Part 9: as "Couldn't X: reason.", with "Try again." where a file couldn't be read)
            raise Refused(f"Couldn't {doing}: {_reason(rep.problems[0])}" + (" Try again." if "couldn't be read" in rep.problems[0] else ""))
        waiting = [r["type"] for r in rep.resources if r["type"] in cc_check.AWAITING_GAME_TEST]
        if cc_check.T["OBJD"] in {r["type"] for r in rep.resources}:   # (Phase 6 stage 5: a made table's model is the game's,
            waiting = [t for t in waiting if t == cc_check.T["OBJD"]]   # copied: it waits only on made tables' own test)
        held = next((cc_check.AWAITING_OVERLAYS[r["what"]] for r in rep.resources if r.get("what") in cc_check.AWAITING_OVERLAYS), None)
        if place == "downloads" and held:
            raise Refused(f"Couldn't {doing}: {held}.")
        if place == "downloads" and waiting:
            what = next((cc_check.WAITING_WHAT[t] for t in waiting if t in cc_check.WAITING_WHAT), None)
            raise Refused(f"Couldn't {doing}: " + (f"{what} goes into the game only after it's been tested in it." if what
                          else "face templates go into the game only after they've been tested in it."))
        gate = gate_problems(raw, rep, lot, full_colour)
        if gate:
            raise Refused(f"Couldn't {doing}: {_reason(gate[0])}")
        with self._locked(doing):
            m = self.manifest()
            if lot:
                file_name = self.next_lot()
                if file_name is None:
                    raise Refused(f"Couldn't {doing}: the lot bin is full.")
                file_name = file_name[:-len(".package")]
            final = os.path.join(folder, file_name + ".package")
            if os.path.lexists(final):
                raise Refused(f"Couldn't {doing}: a file called “{file_name}.package” is already there, and the tracker never replaces one.")
            # a name of its own: never one a crashed save left, and never another save's (not ".package": the game skips it)
            _sweep_parts(folder)   # (Part 9: one a crash left there goes)
            tmp = f"{final}.{os.getpid()}.{secrets.token_hex(4)}{safefile.TEMP}"
            digest = hashlib.sha256(raw).hexdigest()
            rec, placed = None, False
            try:
                os.makedirs(folder, exist_ok=True)
                with open(tmp, "xb") as f:
                    f.write(raw)
                    f.flush()
                    os.fsync(f.fileno())
                with open(tmp, "rb") as f:
                    if f.read(cc_check.MAX_PACKAGE + 1) != raw:
                        raise Refused(f"Couldn't {doing}: the file read back from the disk wasn't what was written.")
                rep = check_file(tmp, world)
                if not rep.ok:
                    raise Refused(f"Couldn't {doing}: on the disk, {_reason(rep.problems[0])}")
                self._closed(doing, place)
                rec = {"file": file_name + ".package", "sha256": digest, "size": len(raw), "made": round(time.time()),
                       "what": what, "state": "pending", **({"place": place} if place != "downloads" else {}),
                       **({"tag": tag} if isinstance(tag, str) and re.fullmatch(r"[0-9a-f]{16}", tag) else {}),
                       **({"kind": kind} if kind in KINDS else {}), **({"uses": sorted(uses)} if uses else {}),
                       "resources": [[r["type"], r["group"], r["instance"], r["instance2"]] for r in rep.resources],
                       "needs_downloads": [list(n) for n in rep.needs_downloads], "undone": None}
                m["made"].append(rec)
                self._write_manifest(m, doing)    # recorded before it has its name: Undo can always find it
                _place(tmp, final)
                placed = True
            except FileExistsError:
                raise Refused(f"Couldn't {doing}: a file with that name appeared meanwhile, so nothing was replaced.") from None
            except OSError as e:
                raise Refused(f"Couldn't {doing}: {_reason(why(e))} Try again.") from None
            finally:
                if os.path.exists(tmp):
                    try:
                        os.remove(tmp)            # (only this save's own temporary file)
                    except OSError:
                        pass
                if rec is not None and not placed:   # (Part 9: not "final isn't there": another file may have its name)
                    m["made"].remove(rec)         # never placed: drop the pending record again
                    try:
                        self._write_manifest(m, doing)
                    except Refused:
                        pass                      # (a pending record without its file is harmless)
            try:
                on_disk = sha256(final)
            except OSError as e:   # (placed but not read back: kept pending, so Undo still finds it)
                raise Refused(f"Couldn't {doing}: the saved file couldn't be read back ({why(e)}). It's in “{label}”; Undo moves it out.") from None
            rec["state"] = "saved" if on_disk == digest else "damaged"
            if on_disk != digest:
                rec["sha256_on_disk"] = on_disk
            if place == "downloads":
                for k in rec["resources"]:
                    world.add_download(tuple(k), os.path.join(FOLDER, rec["file"]))
                if hasattr(world, "wrote"):   # (audit of 8.47, item 34: so the kept world is brought up to date, not built again)
                    try:
                        st = os.stat(final)
                        world.wrote.append((os.path.normcase(final), st.st_size, st.st_mtime_ns))
                    except OSError:
                        world.wrote.append((os.path.normcase(final), -1, -1))
            self._write_manifest(m, doing)
            if on_disk != digest:
                raise Refused(f"Couldn't {doing}: the saved file doesn't match what was written. It's in “{label}”; Undo moves it out.")
            return rec

    def next_lot(self):
        """(Phase 6) The file name the next lot in the lot bin takes: the lowest free cx_%08d.package from 1, as the
        game numbers them (r12: gaps are filled, never renumbered). None when all MAX_LOTS are taken."""
        try:
            taken = {int(m.group(1)) for m in map(LOT_FILE.fullmatch, os.listdir(self.lot_bin)) if m}
        except OSError:
            taken = set()
        n = next((k for k in range(1, MAX_LOTS + 1) if k not in taken), None)
        return None if n is None else "cx_%08d.package" % n

    def save_song(self, file_name, raw, station, what="the song"):
        """(0.76) Write a checked song (gamemusic.check_song) as `file_name` (.mp3 or .wav) into the game's
        Music\\<station> folder, which the game must have made. Recorded and undone like a package (place "music")."""
        from studio import gamemusic
        doing = f"put {what} in the game"
        if not isinstance(file_name, str) or not _good_song(file_name):
            raise Refused(f"Couldn't {doing}: its file name can only have letters, digits, spaces, '-' and '_'.")
        if not isinstance(station, str) or not gamemusic.STATION.fullmatch(station) or \
                station not in {k for k, _ in gamemusic.stations(self.music)}:
            raise Refused(f"Couldn't {doing}: the game has no station called that. Start the game once, then try again.")
        try:
            kind, _ = gamemusic.check_song(raw)
        except gamemusic.SongError as e:
            raise Refused(f"Couldn't {doing}: {e}.") from None
        if not file_name.lower().endswith("." + kind):
            raise Refused(f"Couldn't {doing}: it's {'a WAV' if kind == 'wav' else 'an MP3'}, so its name must end .{kind}.")
        folder, label, _, _ = self._place_of("music", station)
        self._closed(doing, "music")
        with self._locked(doing):
            m = self.manifest()
            final = os.path.join(folder, file_name)
            if os.path.lexists(final):
                raise Refused(f"Couldn't {doing}: a file called “{file_name}” is already in that station, and the tracker never replaces one.")
            _sweep_parts(folder)   # (Part 9: one a crash left there goes)
            tmp = f"{final}.{os.getpid()}.{secrets.token_hex(4)}{safefile.TEMP}"   # (not .mp3 or .wav: the game skips it)
            digest = hashlib.sha256(raw).hexdigest()
            rec, placed = None, False
            try:
                with open(tmp, "xb") as f:
                    f.write(raw)
                    f.flush()
                    os.fsync(f.fileno())
                with open(tmp, "rb") as f:
                    back = f.read(gamemusic.MAX_SONG + 1)
                if back != raw:
                    raise Refused(f"Couldn't {doing}: the file read back from the disk wasn't what was written.")
                try:
                    gamemusic.check_song(back)
                except gamemusic.SongError as e:
                    raise Refused(f"Couldn't {doing}: on the disk, {e}.") from None
                self._closed(doing, "music")
                rec = {"file": file_name, "sha256": digest, "size": len(raw), "made": round(time.time()), "what": what,
                       "state": "pending", "place": "music", "station": station, "resources": [], "needs_downloads": [],
                       "undone": None}
                m["made"].append(rec)
                self._write_manifest(m, doing)    # recorded before it has its name: Undo can always find it
                _place(tmp, final)
                placed = True
            except FileExistsError:
                raise Refused(f"Couldn't {doing}: a file with that name appeared meanwhile, so nothing was replaced.") from None
            except OSError as e:
                raise Refused(f"Couldn't {doing}: {_reason(why(e))} Try again.") from None
            finally:
                if os.path.exists(tmp):
                    try:
                        os.remove(tmp)
                    except OSError:
                        pass
                if rec is not None and not placed:
                    m["made"].remove(rec)
                    try:
                        self._write_manifest(m, doing)
                    except Refused:
                        pass
            try:
                on_disk = sha256(final)
            except OSError as e:
                raise Refused(f"Couldn't {doing}: the saved file couldn't be read back ({why(e)}). It's in “{label}”; Undo moves it out.") from None
            rec["state"] = "saved" if on_disk == digest else "damaged"
            if on_disk != digest:
                rec["sha256_on_disk"] = on_disk
            self._write_manifest(m, doing)
            if on_disk != digest:
                raise Refused(f"Couldn't {doing}: the saved file doesn't match what was written. It's in “{label}”; Undo moves it out.")
            return rec

    def undo(self, file_name, place="downloads", station=None):
        """Move a package the tracker made out of Downloads (or SavedSims) into the data folder. Raises Refused.
        A song is found by its station too (end plan 1.4: the same name can be in two stations). A file that's no longer
        there (taken out by hand) is recorded as undone, with "gone", so it leaves the list."""
        good = _good_song if place == "music" else _good_name
        if not isinstance(file_name, str) or not good(file_name) or place not in PLACES:
            raise Refused("Couldn't undo it: the tracker has no record of making that file.")
        with self._locked("undo it"):
            m = self.manifest()
            rec = next((r for r in reversed(m["made"]) if r["file"] == file_name and r.get("place", "downloads") == place
                        and not r.get("undone") and (station is None or r.get("station") == station)), None)
            if rec is None:
                raise Refused("Couldn't undo it: the tracker has no record of making that file.")
            folder, label, _, _ = self._place_of(place, rec.get("station"))
            self._closed("undo it", place)
            src = os.path.join(folder, file_name)
            if not os.path.lexists(src):
                import modchanges
                if place == "downloads" and self.tracker_data and modchanges.Changes(self.tracker_data).set_aside(src):   # (2374: recorded as gone, it came back with no Undo)
                    raise Refused(f"Couldn't undo it: “{file_name}” is set aside in the Downloads check. Put it back there first, then take it out here.")
                rec["undone"] = {"when": round(time.time()), "gone": True}
                self._write_manifest(m, "record the undo")
                return rec
            if not os.path.isfile(src):
                raise Refused(f"Couldn't undo it: “{file_name}” in “{label}” isn't a file.")
            try:
                now = sha256(src)
            except OSError as e:   # (Part 9: said plainly, not "Something went wrong")
                raise Refused(f"Couldn't undo it: “{file_name}” couldn't be read ({why(e)}). Try again.") from None
            if now not in {rec["sha256"], rec.get("sha256_on_disk")}:
                raise Refused(f"Couldn't undo it: “{file_name}” has changed since the tracker made it, so it was left alone.")
            dest_dir = os.path.join(self.home, "undone", time.strftime("%Y-%m-%d %H.%M.%S") + "." + secrets.token_hex(3))
            dest = os.path.join(dest_dir, file_name)
            import modchanges
            try:
                os.makedirs(dest_dir)
                modchanges._move_checked(src, dest)
            except (OSError, ValueError) as e:   # (Part 9: ValueError is check_space's "not enough free disk space")
                try:
                    os.rmdir(dest_dir)    # (only when nothing reached it)
                except OSError:
                    pass
                if isinstance(e, OSError):
                    raise Refused(f"Couldn't undo it: {_reason(why(e))} Try again.") from None
                raise Refused(f"Couldn't undo it: {_reason(e)}") from None
            rec["undone"] = {"when": round(time.time()), "kept": os.path.relpath(dest, self.home)}
            self._write_manifest(m, "record the undo")
            return rec

    def _undone_rec(self, m, file_name, place, station=None, sha=None):
        """The undone record of that name with a kept copy; sha says which when two share one (a lot takes the lot bin's
        lowest free number, so the next one made after an Undo has the same name), else the newest."""
        return next((r for r in reversed(m["made"]) if r["file"] == file_name and r.get("place", "downloads") == place
                     and (station is None or r.get("station") == station) and (sha is None or r.get("sha256") == sha)
                     and isinstance(r.get("undone"), dict) and isinstance(r["undone"].get("kept"), str)
                     and not r["undone"].get("back")), None)

    def has_undone(self, file_name, place="downloads", station=None):
        """(8.44) Whether Undo kept a copy of this file that hasn't been put back since (one taken out by hand has none)."""
        rec = self._undone_rec(self.manifest(), file_name, place, station) if isinstance(file_name, str) else None
        return rec is not None and os.path.isfile(os.path.join(self.home, rec["undone"]["kept"]))

    def undone_of(self, file_name, sha):
        """(1453) The record of a file of this name and these bytes that Undo keeps a copy of, not put back since; None when there isn't."""
        rec = self._undone_rec(self.manifest(), file_name, "downloads", None, sha)
        return rec if rec is not None and os.path.isfile(os.path.join(self.home, rec["undone"]["kept"])) else None

    def undone_bytes(self, file_name, place="downloads", station=None, sha=None):
        """(8.37, item 27) Put it back: (a copy of the record, the bytes) of a file Undo moved into the data folder, for
        the caller to save again through save() (checked twice and against the game as if new). Raises Refused when
        there's no kept copy, or it has changed since. Nothing is moved or written here."""
        good = _good_song if place == "music" else _good_name
        if not isinstance(file_name, str) or not good(file_name) or place not in PLACES:
            raise NoCopy("Couldn't put it back: the tracker has no copy of it kept.")
        with self._locked("put it back"):
            rec = self._undone_rec(self.manifest(), file_name, place, station, sha)
            if rec is None:
                raise NoCopy("Couldn't put it back: the tracker has no copy of it kept.")
            root = os.path.join(self.home, "undone")
            path = os.path.normpath(os.path.join(self.home, rec["undone"]["kept"]))
            if not path.startswith(root + os.sep) or os.path.basename(path) != file_name or not os.path.isfile(path):
                raise NoCopy("Couldn't put it back: its kept copy isn't there any more.")
            try:
                with open(path, "rb") as f:
                    raw = f.read(MAX_PUT_BACK + 1)
            except OSError as e:
                raise Refused(f"Couldn't put it back: its kept copy couldn't be read ({why(e)}). Try again.") from None
            if len(raw) > MAX_PUT_BACK or hashlib.sha256(raw).hexdigest() not in {rec["sha256"], rec.get("sha256_on_disk")}:
                raise NoCopy("Couldn't put it back: its kept copy has changed since Undo, so it was left alone.")
            return dict(rec), raw

    def note_put_back(self, file_name, new_file, place="downloads", station=None, sha=None):
        """(8.37) Note on the undone record that it was put back, as `new_file`, so it isn't offered again."""
        with self._locked("record putting it back"):
            m = self.manifest()
            rec = self._undone_rec(m, file_name, place, station, sha)
            if rec is not None:
                rec["undone"]["back"] = {"when": round(time.time()), "file": new_file}
                self._write_manifest(m, "record putting it back")


def _lock_file(f, on):
    """Take (on) or let go of a lock on the first byte of an open file; OSError when another process has it."""
    if os.name == "nt":
        import msvcrt
        f.seek(0)
        msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK if on else msvcrt.LK_UNLCK, 1)
    else:
        import fcntl
        fcntl.flock(f.fileno(), (fcntl.LOCK_EX | fcntl.LOCK_NB) if on else fcntl.LOCK_UN)
