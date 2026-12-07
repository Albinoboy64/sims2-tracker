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
import hashlib
import json
import os
import re
import struct
import threading
import time

import safefile
from studio import cc_check

GROUP = cc_check.GROUP
PREFIX = cc_check.PREFIX
T = cc_check.T
FOLDER = "Sims 2 Tracker made"
MANIFEST = "manifest.json"


class Refused(Exception):
    """Why something wasn't written or undone, as a plain sentence for the player."""


# ---------------------------------------------------------------- the package

def package_bytes(resources):
    """A whole package from [(type, group, instance, instance2, bytes)]."""
    seen, rows = set(), []
    for res in resources:
        if len(res) != 5:
            raise ValueError("each resource is (type, group, instance, instance2, bytes)")
        t, g, i, i2, data = res
        if not all(isinstance(x, int) and 0 <= x <= 0xFFFFFFFF for x in (t, g, i, i2)):
            raise ValueError("a resource ID isn't a 32-bit number")
        if not isinstance(data, (bytes, bytearray)) or not 1 <= len(data) <= cc_check.MAX_RESOURCE:
            raise ValueError("a resource is empty, too big or not bytes")
        if (t, g, i, i2) in seen:
            raise ValueError("the same resource twice")
        seen.add((t, g, i, i2))
        rows.append((t, g, i, i2, bytes(data)))
    if not 1 <= len(rows) <= cc_check.MAX_RESOURCES:
        raise ValueError("a package holds 1 to %d resources" % cc_check.MAX_RESOURCES)
    rows.sort(key=lambda r: r[:4])
    body, index, at = [], [], 96
    for t, g, i, i2, data in rows:
        index.append(struct.pack("<6I", t, g, i, i2, at, len(data)))
        body.append(data)
        at += len(data)
    if at + 24 * len(rows) > cc_check.MAX_PACKAGE:
        raise ValueError("the package would be too big")
    head = bytearray(96)
    head[:4] = b"DBPF"
    struct.pack_into("<2I", head, 4, 1, 1)                          # version 1.1, as the game writes
    struct.pack_into("<I", head, 0x20, 7)                           # index version 7
    struct.pack_into("<3I", head, 0x24, len(rows), at, 24 * len(rows))
    struct.pack_into("<I", head, 0x3C, 2)                           # index type 2: four IDs an entry
    return bytes(head) + b"".join(body) + b"".join(index)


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
    """A text list (STR#, CTSS): [(language, text, note)]."""
    out = title.encode("latin1")[:63].ljust(64, b"\0") + struct.pack("<2H", 0xFFFD, len(lines))
    for lang, text, note in lines:
        out += bytes([lang]) + text.encode("latin1") + b"\0" + note.encode("latin1") + b"\0"
    return out


def mesh(name, groups, joints=()):
    """A GMDC (version 4). groups: [{"name", "pos": [(x,y,z)], "norm": [...], "uv": [(u,v)], "faces": [i, ...],
    "bones": [joint numbers], "assign": [(b0,b1,b2,b3)] (0xFF unused), "weights": [(w0,w1,w2)]}], one linkage
    each; joints: [((qx,qy,qz,qw), (tx,ty,tz))]. Every bone gets an empty shape."""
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
        gbytes += struct.pack("<%dH" % len(g["faces"]), *g["faces"]) + struct.pack("<II", 0xFFFFFFFF, len(g.get("bones", ())))
        gbytes += struct.pack("<%dH" % len(g.get("bones", ())), *g.get("bones", ()))
    body = struct.pack("<I", len(els)) + b"".join(els) + struct.pack("<I", len(links)) + b"".join(links)
    body += struct.pack("<I", len(groups)) + gbytes
    body += struct.pack("<I", len(joints)) + b"".join(struct.pack("<7f", *q, *t) for q, t in joints)
    body += struct.pack("<I", 0)                       # no blend shapes
    body += struct.pack("<I", 0)                       # no bounding shape
    body += struct.pack("<I", len(joints)) + struct.pack("<I", 0) * len(joints)
    k, data = rcol(T["GMDC"], name, 4, body)
    return k + (data,)


def animation(name, skeleton, ticks, channels, data_version=7):
    """An animation for `skeleton` ("auskel"), `ticks` milliseconds long, with plain-float keys.
    channels: [(bone, kind, [[(tick, value), ...] for each part])]; kind 3 turns (x, y, z degrees... as the game
    keys them), 4 positions, 0 a single value. Laid out as the game's writer (FUN_00e13490) writes it."""
    if not 1 <= len(channels) <= 4096:
        raise ValueError("an animation moves 1 to 4096 channels")
    sk = skeleton.encode("latin1")
    slot = struct.pack("<I", cc_check.SLOT)             # the game's writer puts this wherever a pointer lives
    hdr = struct.pack("<3H2BI", ticks, 1, 0, 0, data_version, len(sk) << 24) + slot * 4 + struct.pack("<9f", *([0.0] * 9))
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
    for bone, kind, parts in channels:
        for keys in parts:
            body += struct.pack("<HBB", len(keys), 1 | (4 << 2), 0) + slot   # timed keys, plain floats
    for bone, kind, parts in channels:
        for keys in parts:
            for t, v in keys:
                body += struct.pack("<Hf", t, v) + b"\0\0"                      # time, value, a flat tangent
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


class MadeFolder:
    """Packages the tracker made for one game: written into `downloads`\\Sims 2 Tracker made, recorded in
    `data_dir`\\made\\manifest.json, undone into `data_dir`\\made\\undone."""

    def __init__(self, downloads, data_dir, game_open):
        self.downloads = os.path.abspath(downloads)
        self.folder = os.path.join(self.downloads, FOLDER)
        self.home = os.path.join(os.path.abspath(data_dir), "made")
        self.game_open = game_open
        self.lock = threading.Lock()

    def _closed(self, what):
        if self.game_open():
            raise Refused(f"Couldn't {what}: The Sims 2 is open, and it reads Downloads while it runs. Try again once the game is closed.")

    def manifest(self):
        try:
            with open(os.path.join(self.home, MANIFEST), encoding="utf-8") as f:
                m = json.load(f)
            return m if isinstance(m, dict) and isinstance(m.get("made"), list) else {"made": []}
        except (OSError, ValueError):
            return {"made": []}

    def _write_manifest(self, m):
        os.makedirs(self.home, exist_ok=True)
        safefile.write_json(os.path.join(self.home, MANIFEST), m, indent=1)

    def save(self, file_name, raw, world, what="the item"):
        """Write a checked package as `file_name`.package. Returns its manifest record; raises Refused."""
        with self.lock:
            if (not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 _\-]{0,80}", file_name or "") or file_name.endswith(" ")
                    or re.fullmatch(r"(con|prn|aux|nul|com\d|lpt\d)", file_name, re.I)):   # (Windows' own device names)
                raise Refused(f"Couldn't save {what}: its file name can only have letters, digits, spaces, '-' and '_'.")
            if not os.path.isdir(self.downloads):
                raise Refused(f"Couldn't save {what}: the game's Downloads folder isn't there.")
            self._closed(f"save {what}")
            rep = cc_check.check(raw, world)
            if not rep.ok:
                raise Refused(f"Couldn't save {what}: {rep.problems[0]}")
            final = os.path.join(self.folder, file_name + ".package")
            if os.path.lexists(final):
                raise Refused(f"Couldn't save {what}: a file called “{file_name}.package” is already there, and the tracker never replaces one.")
            os.makedirs(self.folder, exist_ok=True)
            tmp = final + safefile.TEMP           # not ".package", so the game never loads a half-written file
            digest = hashlib.sha256(raw).hexdigest()
            try:
                with open(tmp, "xb") as f:
                    f.write(raw)
                    f.flush()
                    os.fsync(f.fileno())
                with open(tmp, "rb") as f:
                    back = f.read(cc_check.MAX_PACKAGE + 1)
                if back != raw:
                    raise Refused(f"Couldn't save {what}: the file read back from the disk wasn't what was written.")
                rep = cc_check.check_file(tmp, world)
                if not rep.ok:
                    raise Refused(f"Couldn't save {what}: on the disk, {rep.problems[0][0].lower()}{rep.problems[0][1:]}")
                self._closed(f"save {what}")
                _place(tmp, final)
            except FileExistsError:
                raise Refused(f"Couldn't save {what}: a file with that name appeared meanwhile, so nothing was replaced.") from None
            except OSError as e:
                raise Refused(f"Couldn't save {what}: {e.strerror or e}.") from None
            finally:
                if os.path.exists(tmp):
                    try:
                        os.remove(tmp)            # (only ever our own temporary file)
                    except OSError:
                        pass
            if sha256(final) != digest:
                raise Refused(f"Couldn't save {what}: the saved file doesn't match. It's in “{FOLDER}”; Undo moves it out.")
            rec = {"file": file_name + ".package", "sha256": digest, "size": len(raw), "made": round(time.time()),
                   "what": what, "resources": [[r["type"], r["group"], r["instance"], r["instance2"]] for r in rep.resources],
                   "needs_downloads": [list(n) for n in rep.needs_downloads], "undone": None}
            m = self.manifest()
            m["made"].append(rec)
            self._write_manifest(m)
            return rec

    def undo(self, file_name):
        """Move a package the tracker made out of Downloads into the data folder. Raises Refused."""
        with self.lock:
            m = self.manifest()
            rec = next((r for r in reversed(m["made"]) if r.get("file") == file_name and not r.get("undone")), None)
            if rec is None:
                raise Refused("Couldn't undo it: the tracker has no record of making that file.")
            self._closed("undo it")
            src = os.path.join(self.folder, file_name)
            if not os.path.isfile(src):
                raise Refused(f"Couldn't undo it: “{file_name}” isn't in “{FOLDER}” any more.")
            if sha256(src) != rec["sha256"]:
                raise Refused(f"Couldn't undo it: “{file_name}” has changed since the tracker made it, so it was left alone.")
            dest_dir = os.path.join(self.home, "undone", time.strftime("%Y-%m-%d %H.%M.%S"))
            dest = os.path.join(dest_dir, file_name)
            os.makedirs(dest_dir, exist_ok=True)
            if os.path.lexists(dest):
                raise Refused("Couldn't undo it: try again in a second.")
            import modchanges
            try:
                modchanges._move_checked(src, dest)
            except OSError as e:
                raise Refused(f"Couldn't undo it: {e.strerror or e}. Try again.") from None
            rec["undone"] = {"when": round(time.time()), "kept": os.path.relpath(dest, self.home)}
            self._write_manifest(m)
            return rec
