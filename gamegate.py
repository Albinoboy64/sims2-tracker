"""One gate into the game (end-of-work plan, phase 4c): the same checks for everything that goes in, whichever way it
goes: Make for the game, shared items, saved Sims, songs, the mod installer and updates, files put back from the mod
archive or a copy of the mod list, TS2 Extender, and later online finds and Lot maker lots.

Each route keeps its own record and Undo (they're listed together in Tracker's changes, gamechanges.gather, which
the crash explanation also reads for "added before this crash"). What they share is here:

- inspect(): what a package holds that matters to the game's memory and loading, read by seeking (a file is never
  read whole): every texture's header, every mesh's unpacked size, how many parts, and any compressed part listed as
  unpacking to 16 MB or more, which the game refuses (research E10, r9).
- written_problems(): the rules for textures the tracker writes or rewrites (r9): sides powers of two, every smaller
  size down to 1 by 1, DXT1 or DXT5 (or Make for the game's full-colour choice, kept as tested in the game), and no
  compressed part past 16 MB. A package breaking one is refused.
- cost(): the memory a set of packages adds once on screen, from research r9: each distinct texture at the player's
  Material Detail (only power-of-two textures over 32 by 32 that have smaller sizes shrink), each distinct mesh at its
  unpacked size, and 28 bytes for each part in Downloads. Copies don't count twice.
- gauge(): the breaking-point line: the measured peak of the last session (server.memory_peak, never a constant) plus
  what's added, against the game's limit (4,096 MB with the large-address flag, 2,048 without).
- check(): all of it for one route, as one report the page shows the same way everywhere.

Read only: nothing here writes anything."""
import os
import re
import struct

import dbpf
import safefile
import texshrink

T_TXTR = texshrink.T_TXTR
T_LIFO = texshrink.T_LIFO
T_GMDC = 0xAC4F8687
INDEX_BYTES = 28             # what each part in Downloads costs the game's index (research E10)
NEAR = 0.9                   # stability.NEAR_LIMIT: from 90% of the limit the game may run out
SMALL = 1024                 # pixels: a texture this size or smaller is never shrunk by Material Detail (r9 rule 2)
HEAD = 1024                  # bytes of a texture read for its header
# Bytes a pixel on the card, by TXTR format (r9 2a, FUN_00eab9e0; 24-bit widened to 32 on Direct3D 9 cards).
PIXEL = {1: 4, 2: 4, 9: 4, 3: 1, 6: 1, 7: 2}
BLOCK = {4: 8, 5: 16, 8: 16}  # DXT1, DXT3, DXT5: bytes a 4 by 4 block
WRITE_FORMATS = (3, 4, 8)     # DXT1, DXT5: what the tracker writes (r9); 3, 8-bit alpha: a made decor's ground shadow, as the game's own (17 Dec)
FULL_COLOUR = 1               # 32-bit: Make for the game's full-colour choice and the 0.77 colour, tested in the game
ROUTES = {"made": "Make for the game", "shared": "a shared item", "savedsim": "a saved Sim", "song": "a song",
          "install": "the mod installer", "update": "an update", "archive": "the mod archive",
          "copy": "a saved mod list", "extender": "TS2 Extender", "shrink": "smaller textures",
          "online": "an online find", "lot": "the Lot maker"}
MAX_FILES = 2000              # packages one check looks inside (the rest are counted by size only)
# Making a Downloads file's textures smaller (texshrink, the Downloads check's Make smaller): switched on after Sitting A
# (16 Dec 2026), where shrunk textures loaded and looked right on a bar stool at High and Medium and Undo put every
# original back. Off, the check and the page are as before 8.04; /api/shrink only plans.
SHRINK_IN_GAME = True


def _pow2(n):
    return n >= 1 and n & (n - 1) == 0


def level_bytes(fmt, w, h):
    """Memory one level of a texture takes in the game (r9 2a). Unknown formats count as 32-bit."""
    if fmt in BLOCK:
        return ((w + 3) // 4) * ((h + 3) // 4) * BLOCK[fmt]
    return w * h * PIXEL.get(fmt, 4)


def levels_kept(w, h, levels, reduction):
    """How many of a texture's largest sizes the game drops at a Material Detail (0 High, 1 Medium, 2 Low), as its
    loader does (r9 2b): none for a picture of 32 by 32 or less or with one size; never more than all but one; and
    it stops at the first size whose sides aren't both powers of two."""
    if not reduction or levels <= 1 or w * h <= SMALL:
        return 0
    drop = 0
    while drop < min(reduction, levels - 1) and _pow2(max(1, w >> drop)) and _pow2(max(1, h >> drop)):
        drop += 1
    return drop


def texture_memory(t, reduction=0):
    """Bytes a texture (inspect's record) takes in the game at a Material Detail."""
    w, h, n = t["w"], t["h"], t["levels"]
    drop = levels_kept(w, h, n, reduction)
    return t["pictures"] * sum(level_bytes(t["fmt"], max(1, w >> k), max(1, h >> k)) for k in range(drop, n))


def shrinkable(t):
    """Whether Material Detail can shrink a texture at all (r9): power-of-two sides, over 32 by 32, smaller sizes."""
    return t["levels"] > 1 and _pow2(t["w"]) and _pow2(t["h"])


# ---------------------------------------------------------------- reading

def inspect(read, total):
    """What one package holds, read by seeking (`read(offset, size)` gives bytes): {"parts", "textures":
    [{"key", "name", "w", "h", "fmt", "pictures", "levels"}], "meshes": [{"key", "bytes"}], "over": [keys of
    compressed parts listed at 16 MB or more], "unread": textures whose header couldn't be read}. Raises
    dbpf.Damaged for a package the game won't open."""
    entries, comp, _ = dbpf.read_index(read, total, bad_entry="keep")
    out = {"parts": 0, "textures": [], "meshes": [], "over": [], "unread": 0}
    seen = set()
    for t, g, i, i2, off, size in entries:
        key = (t, g, i, i2)
        if key in seen or key == dbpf.DIR_KEY:
            continue
        seen.add(key)
        out["parts"] += 1
        packed = comp.get(key, 0)
        if packed >= dbpf.QFS_MAX:
            out["over"].append(key)
            continue
        if off + size > total:
            continue
        if t == T_GMDC:
            out["meshes"].append({"key": key, "bytes": packed or size})
        elif t == T_TXTR:
            try:
                head = read(off, min(size, 4 * HEAD if packed else HEAD))
                if packed:   # (only the start: a header needs a few hundred bytes)
                    head = bytes(dbpf.qfs_decompress(head, limit=HEAD))
                tx = texshrink.txtr_header(head)
            except (texshrink._Odd, dbpf.Damaged, struct.error, IndexError, ValueError):
                out["unread"] += 1
                continue
            out["textures"].append(dict(tx, key=key))
    return out


def inspect_bytes(raw):
    return inspect(lambda o, n: raw[o:o + n], len(raw))


def inspect_file(path):
    """inspect() of a file on disk, opened so the game or Windows can still rename it (safefile.open_shared)."""
    with safefile.open_shared(path) as f:
        total = os.fstat(f.fileno()).st_size

        def read(o, n):
            f.seek(o)
            return f.read(n)
        return inspect(read, total)


# ---------------------------------------------------------------- the rules for what the tracker writes

def written_problems(facts, full_colour=False):
    """Why a package the tracker writes or rewrites breaks r9's rules, in plain words ([] when it doesn't)."""
    out = []
    if facts["over"]:
        out.append("a part of it is 16 MB or more unpacked, which the game refuses")
    if facts["unread"]:
        out.append("a texture in it couldn't be read")
    for t in facts["textures"]:
        name = t["name"].rsplit("!", 1)[-1] or "a texture"
        if not (_pow2(t["w"]) and _pow2(t["h"])):
            out.append(f"the texture {name} is {t['w']} by {t['h']}, and the game needs sides such as 256, 512 or 1,024")
            continue
        full = max(t["w"], t["h"]).bit_length()
        if t["levels"] != full:
            out.append(f"the texture {name} has {t['levels']} of its {full} sizes")
        if t["fmt"] not in WRITE_FORMATS and not (full_colour and t["fmt"] == FULL_COLOUR):
            out.append(f"the texture {name} isn't in DXT1 or DXT5")
    return out


# ---------------------------------------------------------------- memory

def cost(facts_list, reduction=0, skip=frozenset()):
    """The memory a set of packages adds once what's in them is on screen: {"bytes", "textures" (bytes),
    "meshes" (bytes), "index" (bytes), "count": distinct textures, "stuck": distinct textures Material Detail can't
    shrink, "stuck_bytes"}. Each texture and mesh counts once however many packages hold it (by its key), and keys
    in `skip` (already in the game or Downloads) not at all."""
    tex, mesh, parts = {}, {}, 0
    for f in facts_list:
        parts += f["parts"]
        for t in f["textures"]:
            if t["key"] not in skip:
                tex[t["key"]] = t
        for m in f["meshes"]:
            if m["key"] not in skip:
                mesh[m["key"]] = m["bytes"]
    t_bytes = sum(texture_memory(t, reduction) for t in tex.values())
    stuck = [t for t in tex.values() if not shrinkable(t) and t["w"] * t["h"] > SMALL]
    return {"bytes": t_bytes + sum(mesh.values()) + INDEX_BYTES * parts, "textures": t_bytes, "meshes": sum(mesh.values()),
            "index": INDEX_BYTES * parts, "count": len(tex), "stuck": len(stuck),
            "stuck_bytes": sum(texture_memory(t, reduction) for t in stuck)}


def _mb(n):
    return n / (1 << 20)


def _size(mb):
    if mb >= 1024:
        return f"{mb / 1024:.1f} GB".replace(".0 GB", " GB")
    return f"{max(1, round(mb))} MB" if mb >= 0.5 else "under 1 MB"


def _adds(mb):
    """(322) "about 5 MB", or "under 1 MB" (it read "about under 1 MB")."""
    size = _size(mb)
    return size if size.startswith("under") else "about " + size


def gauge(peak, added, added_medium=None, reduction=0):
    """The breaking-point line. peak: server.memory_peak's record ({"mb", "limit_mb"}) or None; added: cost()'s
    bytes at the player's Material Detail (`reduction`); added_medium: the same at Medium, to say what it would save.
    {"line", "known", "near", "pct", "pct_before", "mb", "limit_mb", "added_mb"}."""
    add_mb = _mb(added)
    if not peak or not peak.get("mb") or not peak.get("limit_mb"):
        line = (f"This adds {_adds(add_mb)} of memory when it's on screen. " if added else "") + \
            "Play once with the tracker open, so it can tell how close the game comes to its memory limit."
        return {"line": line, "known": False, "near": False, "added_mb": round(add_mb, 1)}
    limit = peak["limit_mb"]
    after = peak["mb"] + add_mb
    pct, before = round(100 * after / limit), round(100 * peak["mb"] / limit)
    near = after >= NEAR * limit
    if added and pct > before:
        line = f"This would take the game to about {pct}% of its memory ({_size(after)} of {_size(limit)}), from {before}% the last time you played."
    elif added:
        line = f"This adds {_adds(add_mb)}, which barely moves the game's memory: it was at {before}% of its limit the last time you played."
    else:
        line = f"The last time you played, the game reached {before}% of its memory ({_size(peak['mb'])} of {_size(limit)})."
    if added and added_medium is not None and reduction < 1 and _mb(added - added_medium) >= 8:
        at_medium = round(100 * (peak["mb"] + _mb(added_medium)) / limit)
        line += (f" With Material Detail at Medium, it would be about {at_medium}%. A change in the game's Options shows"
                 " here once you've quit the game from the neighbourhood screen.")
    if near:
        line += " That's close enough to the limit for the game to crash."
    return {"line": line, "known": True, "near": near, "pct": pct, "pct_before": before, "mb": round(after),
            "limit_mb": limit, "added_mb": round(add_mb, 1)}


# Material Detail in the user folder's Config\userProps.xml (research r9b): the number between the tags, as the game's
# Graphics Rules.sgr names them (1 Low, 2 Medium, 3 High), and the texture reduction each gives on load.
_DETAIL = re.compile(rb'<AnyUint32\s+key="optionMaterialDetail"[^>]*>\s*(\d+)\s*</AnyUint32>')
REDUCTION = {1: 2, 2: 1, 3: 0}
PROPS_MOST = 1 << 20


def material_detail(user_dir):
    """The player's Material Detail as the game's reduction (0 High, 1 Medium, 2 Low), or None when it can't be read
    (the gauge then assumes High, Legacy's default, r9). A file without the line counts as High: a fresh install
    has none until the game has been left once (r9b). Options' Apply changes memory only and a crash skips the write
    (r9b, 15 Dec). Seen in the Legacy copy (Sitting A, 16 Dec): the game writes the file as it starts and when it's
    quit from the neighbourhood screen, not when it's quit from a lot, so a change made on a lot and quit there is
    lost. So this is the setting as of the last start or quit from the neighbourhood screen."""
    try:
        with safefile.open_shared(os.path.join(user_dir, "Config", "userProps.xml")) as f:
            text = f.read(PROPS_MOST + 1)
    except OSError:
        return None
    if len(text) > PROPS_MOST:
        return None
    got = _DETAIL.search(text)
    if not got:
        return 0
    return REDUCTION.get(int(got.group(1)))


# ---------------------------------------------------------------- one check for a route

def check(route, facts_list, peak=None, reduction=None, written=False, full_colour=False, skip=frozenset(),
          names=None):
    """The gate's report for one route: {"route", "ok", "problems": [refusals], "notes": [plain lines],
    "gauge", "fixable": [file names whose textures could be fixed: too big, odd sizes or no smaller sizes]}.
    facts_list: inspect() of each package (None for one that couldn't be read: a problem). written: the tracker
    wrote it, so r9's texture rules refuse it rather than note it."""
    if route not in ROUTES:
        raise ValueError("unknown route")
    names = names or [f"file {k + 1}" for k in range(len(facts_list))]
    problems, notes, fixable, good = [], [], [], []
    for name, f in zip(names, facts_list):
        if f is None:
            problems.append(f"{name} couldn't be read as a package")
            continue
        good.append(f)
        if written:
            problems += [f"{name}: {p}" for p in written_problems(f, full_colour)]
            continue
        if f["over"]:
            problems.append(f"{name} has a part that is 16 MB or more unpacked, which the game refuses: "
                            "whatever uses it shows blank or pink")
        odd = [t for t in f["textures"] if t["w"] * t["h"] > SMALL and (not shrinkable(t) or max(t["w"], t["h"]) >= 2048)]
        if odd:
            fixable.append(name)
    r = 0 if reduction is None else reduction
    now = cost(good, r, skip)
    medium = cost(good, 1, skip)["bytes"] if r < 1 else None
    g = gauge(peak, now["bytes"], medium, r)
    if now["stuck"]:
        notes.append(f"{now['stuck']} of its textures keep full size whatever Material Detail is set to (odd sizes or "
                     "no smaller sizes). With sides such as 512 or 1,024 and every smaller size, the game can shrink them.")
    if reduction is None and now["textures"]:
        notes.append("The tracker can't read your Material Detail setting, so it counted High, the game's default.")
    return {"route": route, "ok": not problems, "problems": problems, "notes": notes, "gauge": g,
            "fixable": fixable, "cost": now}
