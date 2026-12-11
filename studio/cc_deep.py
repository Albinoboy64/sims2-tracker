r"""Studio 0.78: the deep check, for the tracker's Downloads check (ccscan, when the player asks for it).

The Downloads check reads only the parts of a package it needs (names, links, IDs). The deep check reads every
resource: each compressed one is unpacked, and every texture, mesh and animation is read to its end with the
counts and numbers inside it checked. The game's own loader checks none of these (cc_check's notes), so a damaged
one can crash the game or draw nonsense.

These readers are not cc_check's: that checker is for what the tracker makes, and refuses much that is fine in
other people's files (big textures kept in another file, picture formats the tracker never writes, meshes without
texture places). Here only damage counts: data that runs past its end, a triangle or bone that points at nothing, a
picture whose size doesn't add up. Measured on the Legacy game's own 4,468 packages: every texture, mesh and
animation passes, each read to its last byte (tools/deep_survey.py). The readers never raise anything but Bad, whatever the bytes (the fuzz
tests in tests/test_cc_deep.py)."""
import struct

try:
    from studio.cc_check import Bad, R, T
except ImportError:          # (run from the studio folder itself)
    from cc_check import Bad, R, T
import dbpf

MAX_SIDE = 8192              # pixels: nothing real is bigger
MAX_LEVELS = 16
MAX_LIST = 1 << 20           # any one count inside a resource: past this it's damage, not content
BYTES_PER_PIXEL = {1: 4, 2: 3, 6: 1, 7: 1}     # 32-bit, 24-bit, alpha only, grey (the game's own, measured)
BLOCK_BYTES = {4: 8, 5: 16, 8: 16}             # DXT1, DXT3, DXT5: 4 by 4 blocks
KINDS = {T["TXTR"]: "texture", T["GMDC"]: "mesh", T["ANIM"]: "animation"}
CAUGHT = (Bad, struct.error, ValueError, IndexError, OverflowError, MemoryError, RecursionError, UnicodeDecodeError)


def _nice(name):
    """A resource's name as a player would know it: without the group prefix or the type ending."""
    name = name.rsplit("!", 1)[-1]
    head, _, tail = name.rpartition("_")
    return (head if head and tail.lower() in ("anim", "txtr", "tslc", "cres", "gmdc", "shpe", "txmt") else name)[:80]


def _rcol_head(r, block):
    """The scene-graph wrapper: links, block list, the block's name and version, and its resource name."""
    n = r.u32()
    if n == 0xFFFF0001:
        r.raw(16 * r.count(256, "links"))
    elif n <= 256:
        r.raw(12 * n)
    else:
        raise Bad(f"The {r.what} has a damaged list of links.")
    r.raw(4 * r.count(64, "parts"))
    if r.s7(64) != block:
        raise Bad(f"The {r.what} isn't the kind of resource its type says.")
    r.u32()
    ver = r.u32()
    if r.s7(64) != "cSGResource":
        raise Bad(f"The {r.what} isn't laid out the way the game writes it.")
    r.raw(8)
    name = _nice(r.s7())
    return ver, name


def texture(d):
    """Read a texture to its last picture; raise Bad for damage."""
    r = R(d, "texture")
    ver, name = _rcol_head(r, "cImageData")
    if ver != 9:
        return name               # (older layouts, 82 of the game's 37,190: not read, never reported)
    w, h, fmt, mips = r.take("4I")
    if not (1 <= w <= MAX_SIDE and 1 <= h <= MAX_SIDE):
        raise Bad(f"The texture “{name}” says it's {w:,} by {h:,} pixels, which can't be right.")
    if not 1 <= mips <= MAX_LEVELS:
        raise Bad(f"The texture “{name}” says it has {mips:,} sizes, which can't be right.")
    r.raw(4)
    pictures = r.count(64, "pictures")       # (more than one: an animated texture's frames)
    r.u32()
    r.s7()
    for _ in range(pictures):
        levels = r.count(MAX_LEVELS, "sizes")
        for k in range(levels):
            if r.u8() == 0:
                size = r.u32()
                lw, lh = max(1, w >> (levels - 1 - k)), max(1, h >> (levels - 1 - k))
                want = (((lw + 3) // 4) * ((lh + 3) // 4) * BLOCK_BYTES[fmt] if fmt in BLOCK_BYTES
                        else lw * lh * BYTES_PER_PIXEL[fmt] if fmt in BYTES_PER_PIXEL else None)
                if want is not None and size != want:
                    raise Bad(f"A picture in the texture “{name}” is {size:,} bytes where {lw} by {lh} needs {want:,}.")
                r.raw(size)
            else:
                r.s7()            # (kept in another file: a large texture, by name)
        r.raw(8)                  # (each picture ends with its creator's ID and 10.0)
    if r.o != len(d):
        raise Bad(f"The texture “{name}” has {len(d) - r.o:,} bytes after its end.")
    return name


def mesh(d):
    """Read a mesh's elements, linkages, groups and bones; raise Bad for damage."""
    r = R(d, "mesh")
    ver, name = _rcol_head(r, "cGeometryDataContainer")
    if ver != 4:
        return name               # (older layouts, 550 of the game's 34,990: not read, never reported)
    item = 2
    els = []
    for _ in range(r.count(512, "vertex elements")):
        number, _ident, _rep, _fmt, _set, size = r.take("6I")
        r.raw(size)
        items = r.count(MAX_LIST, "changed vertices")
        r.raw(item * items)
        els.append(number)
    links = []
    for _ in range(r.count(512, "linkages")):
        idx = [r.u16() for _ in range(r.count(512, "linkage elements"))]
        verts = r.u32()
        r.u32()
        for _ in range(3):
            r.raw(2 * r.count(MAX_LIST, "vertex aliases"))
        if any(k >= len(els) for k in idx):
            raise Bad(f"A part of the mesh “{name}” points at vertex data it hasn't got.")
        links.append(verts)
    groups = []
    for _ in range(r.count(512, "groups")):
        _prim, li = r.take("2I")
        gname = r.s7()
        n = r.count(MAX_LIST, "corners")
        faces = struct.unpack("<%dH" % n, r.raw(2 * n))
        r.u32()
        n = r.count(MAX_LIST, "bones")
        bones = struct.unpack("<%dH" % n, r.raw(2 * n))
        if li >= len(links):
            raise Bad(f"The mesh “{name}” has a group, “{gname}”, that points at a part it hasn't got.")
        if faces and max(faces) >= links[li]:
            raise Bad(f"A triangle in the mesh “{name}” uses a corner its group “{gname}” hasn't got.")
        groups.append((gname, bones))
    joints = r.count(MAX_LIST, "bones")
    r.raw(28 * joints)
    for gname, bones in groups:
        if bones and max(bones) >= joints:
            raise Bad(f"The mesh “{name}” has a group, “{gname}”, that uses a bone it hasn't got.")
    for _ in range(r.count(MAX_LIST, "blend shape names")):
        r.s7()
        r.s7()

    def shape():                  # (a plain outline: corner count, and only then the triangle count, corners, triangles)
        n = r.count(MAX_LIST, "outline corners")
        if n:
            t = r.count(MAX_LIST, "outline triangles")
            r.raw(12 * n)
            tri = struct.unpack("<%dH" % t, r.raw(2 * t))
            if tri and max(tri) >= n:
                raise Bad(f"An outline in the mesh “{name}” uses a corner it hasn't got.")
    shape()
    for _ in range(r.count(MAX_LIST, "bone outlines")):
        shape()
    if r.o != len(d):
        raise Bad(f"The mesh “{name}” has {len(d) - r.o:,} bytes after its end.")
    return name


def animation(d):
    """Read an animation to its last key, IK chain and event; raise Bad for damage."""
    r = R(d, "animation")
    ver, name = _rcol_head(r, "cAnimResourceConst")
    size = r.u32()
    start = r.o
    if size != len(d) - start:
        raise Bad(f"The animation “{name}” says it's {size:,} bytes long, but {len(d) - start:,} are there.")
    ticks, ntargets, nevents = r.take("3H")
    r.raw(2)
    flags = r.u32()
    r.raw(16 + 36)
    sec = r.o
    r.cstr(4096)
    r.cstr(4096)
    r.raw((r.o - sec) % 4)
    targets = []
    for _ in range(ntargets):
        r.raw(8)
        _, nch = r.take("2H")
        nik, _ = r.take("2B")
        r.raw(2 + 12)
        targets.append([nch, nik, []])
    sec = r.o
    for _ in targets:
        r.cstr(4096)
    r.raw((r.o - sec) % 4)
    for tg in targets:
        for _ in range(tg[0]):
            r.raw(16)
            tg[2].append(r.u32())
            r.raw(4)
    sec = r.o
    for tg in targets:
        for _ in tg[2]:
            r.cstr(4096)
    r.raw((r.o - sec) % 4)
    comps = []
    for tg in targets:
        for cflags in tg[2]:
            for _ in range((cflags >> 29) & 7):
                nk, packed, _ = r.take("HBB")
                r.raw(4)
                comps.append((nk, packed, (cflags & 0x7FFF) or ticks))
    for nk, packed, dur in comps:
        curve, plain = packed & 3, bool(packed & 0x10)
        if curve == 3:
            raise Bad(f"The animation “{name}” has keys of a kind the game can't read.")
        value = 4 if plain else 2
        r.raw(nk * (value if curve == 0 else 2 + value + (2 if curve == 1 else 4)))
    chains = []
    for tg in targets:
        for _ in range(tg[1]):
            chains.append(struct.unpack_from("<H", r.raw(0x46), 0xA)[0])
    for n in chains:
        r.raw(0x2B * n)
    names = []
    for _ in range(nevents):
        r.raw(8)
        names.append(r.u16())
        r.raw(4)
    for _ in names:
        r.cstr(4096)
    del flags
    if len(d) - r.o > 3:          # (up to 3 bytes of padding)
        raise Bad(f"The animation “{name}” has {len(d) - r.o:,} bytes after its end.")
    return name


READERS = {T["TXTR"]: texture, T["GMDC"]: mesh, T["ANIM"]: animation}


def _unpack_words(ex):
    """What the game does with a compressed part that doesn't unpack (dbpf.qfs_decompress's reason; G8 follow-up 5)."""
    m = str(ex)
    if "cut short" in m or "points before its start" in m:
        return ("is damaged: the game reads past it, so it comes out wrong (a picture with noise, or a broken item) "
                "and, rarely, crashes the game.")
    if "ends early" in m:
        return ("is only partly filled: a picture shows noise there, and other kinds of part can break the item or "
                "crash the game.")
    return "is damaged: the game can't read it, so whatever uses it will be missing."


def problems(path_or_raw, limit=5):
    """The deep check of one package (a path, or its bytes): a list of plain-words problems, at most `limit`
    (empty when nothing is wrong). Never raises for a bad file: a package that can't be opened at all is the normal
    check's to report, so it gives nothing here."""
    try:
        pkg = dbpf.Package("", raw=path_or_raw) if isinstance(path_or_raw, (bytes, bytearray)) else dbpf.Package(path_or_raw)
    except (OSError, ValueError):
        return []
    out = []
    for e in pkg.entries:
        if len(out) >= limit:
            break
        try:
            d = pkg.data(e)
        except (ValueError, IndexError, MemoryError, struct.error) as ex:
            out.append(f"A part of it (type {e[0]:08X}) " + _unpack_words(ex))
            continue
        read = READERS.get(e[0])
        if read is None:
            continue
        try:
            read(d)
        except CAUGHT as ex:
            msg = str(ex) if isinstance(ex, Bad) else ""
            if not msg or "more than the" in msg:
                msg = f"A {KINDS[e[0]]} in it is cut short or damaged inside."
            out.append(msg)
    return out
