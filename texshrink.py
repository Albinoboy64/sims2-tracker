"""Shrink oversized textures in a custom content package (end-of-work plan, phase 4c).

Textures of 2,048 pixels a side and up are a common cause of the game running out of memory (ccscan.BIG_TEXTURE
flags them). plan() says what shrinking a package would do, reading only; shrink() writes a copy of the package with
each such texture halved until it's under the limit. The source package is never changed.

How a texture is halved:
- Most textures already hold every smaller size (their mip levels, smallest first). Halving one then means leaving
  out its biggest level: the rest are the creator's own, kept byte for byte, and nothing is decoded. This is quick
  and loses nothing.
- A texture without enough smaller sizes is decoded (face3d.dxt_decode), made smaller and given new mip levels
  (studio.recolour.mip_levels), then encoded again in its own format (studio.paint.dxt): DXT1 (keeping its
  cut-out texels), DXT3, DXT5, 32-bit or 24-bit. This is slow in plain Python (13.5 s for a 2,048 DXT5
  texture on the owner's PC, about four times that for 4,096) and Studio has to be present; without it such
  textures are listed as skipped.

Large levels can be kept in their own resources (LIFO, "cLevelInfo"), which the texture names. A LIFO whose level
was left out, and which nothing else in the package names any more, is left out of the copy too: that's where most
of the memory goes. A LIFO the package doesn't hold is never needed for the quick way.

Everything else is copied as stored, compressed parts still compressed. Rewritten textures are stored uncompressed,
so they're taken off the package's compression list (the DIR record); every other line of it is kept. The copy is
laid out by studio.dbpf_write.package_bytes (index type 2, resources in key order).

Core code: imports without Studio, and plan() works without it. Studio's helpers are imported only inside the
functions that need them; without Studio, shrink() makes an exact copy when there's nothing to shrink and otherwise
refuses (CantShrink), since the copy is laid out by Studio's writer.
"""
import os
import struct

import dbpf
import safefile

T_TXTR = 0x1C4A276C
T_LIFO = 0xED534136
BLOCK_BYTES = {4: 8, 5: 16, 8: 16}             # DXT1, DXT3, DXT5: bytes per 4 by 4 block
PIXEL_BYTES = {1: 4, 2: 3, 6: 1, 7: 1}         # 32-bit, 24-bit, alpha only, grey (as studio.cc_deep)
REMAKE = (1, 2, 4, 5, 8)                       # the formats a texture can be made again in
MAX_SIDE = 16384


class CantShrink(ValueError):
    """A package that can't be rewritten (not damage), as a plain sentence."""


def level_bytes(fmt, w, h):
    """Bytes one level of a texture takes, or None for a format the tracker doesn't know."""
    if fmt in BLOCK_BYTES:
        return ((w + 3) // 4) * ((h + 3) // 4) * BLOCK_BYTES[fmt]
    if fmt in PIXEL_BYTES:
        return w * h * PIXEL_BYTES[fmt]
    return None


def chain_bytes(fmt, w, h, levels):
    """Bytes of `levels` levels of a texture whose biggest is w by h."""
    return sum(level_bytes(fmt, max(1, w >> k), max(1, h >> k)) for k in range(levels))


# ---------------------------------------------------------------- reading textures

class _Odd(Exception):
    """A resource laid out in a way this module doesn't read (kept as it is, listed as skipped)."""


class _R:
    def __init__(self, d):
        self.d, self.o = d, 0

    def take(self, fmt):
        n = struct.calcsize(fmt)
        if self.o + n > len(self.d):
            raise _Odd("it's cut short")
        v = struct.unpack_from(fmt, self.d, self.o)
        self.o += n
        return v

    def u32(self):
        return self.take("<I")[0]

    def raw(self, n):
        if n < 0 or self.o + n > len(self.d):
            raise _Odd("it's cut short")
        self.o += n
        return self.d[self.o - n:self.o]

    def s7(self):
        n = shift = 0
        while True:
            b = self.raw(1)[0]
            n |= (b & 0x7F) << shift
            shift += 7
            if not b & 0x80:
                break
            if shift > 28:
                raise _Odd("a name inside it is damaged")
        return bytes(self.raw(n)).decode("latin1")


def _rcol_head(r, block):
    """Read the scene-graph wrapper up to the block's own data: (version, resource name)."""
    n = r.u32()
    if n == 0xFFFF0001:
        n = r.u32()
        if n > 4096:
            raise _Odd("its list of links is damaged")
        r.raw(16 * n)
    elif n <= 4096:
        r.raw(12 * n)
    else:
        raise _Odd("its list of links is damaged")
    if r.u32() != 1:
        raise _Odd("it holds more than one block")
    r.raw(4)
    if r.s7() != block:
        raise _Odd("it isn't the kind of resource its type says")
    r.raw(4)
    ver = r.u32()
    if r.s7() != "cSGResource":
        raise _Odd("it isn't laid out the way the game writes it")
    r.raw(8)
    return ver, r.s7()


def _read_txtr(d):
    """A texture (cImageData version 9, as 37,108 of the game's 37,190 are) read to its last byte:
    {"name", "w", "h", "fmt", "at": where width starts, "pictures": [(start, levels, end)]}, each level
    ("data", start, end, bytes) or ("lifo", start, end, name), smallest first. Raises _Odd."""
    r = _R(d)
    ver, name = _rcol_head(r, "cImageData")
    if ver != 9:
        raise _Odd("it's in an older layout")
    at = r.o
    w, h, fmt, _mips = r.take("<4I")
    if not (1 <= w <= MAX_SIDE and 1 <= h <= MAX_SIDE):
        raise _Odd("its size can't be right")
    r.raw(4)
    count = r.u32()
    r.u32()
    r.s7()
    if not 1 <= count <= 64:
        raise _Odd("its number of pictures can't be right")
    pictures = []
    for _ in range(count):
        start = r.o
        n = r.u32()
        if not 1 <= n <= 16:
            raise _Odd("its number of sizes can't be right")
        levels = []
        for k in range(n):
            lw, lh = max(1, w >> (n - 1 - k)), max(1, h >> (n - 1 - k))
            q = r.o
            if r.raw(1)[0] == 0:
                size = r.u32()
                want = level_bytes(fmt, lw, lh)
                if want is not None and size != want:
                    raise _Odd(f"a size inside it is {size:,} bytes where {lw} by {lh} needs {want:,}")
                levels.append(("data", q, q + 5 + size, r.raw(size)))
            else:
                ref = r.s7()
                levels.append(("lifo", q, r.o, ref))
        r.raw(8)                      # (each picture ends with its creator's ID and 10.0)
        pictures.append((start, levels, r.o))
    if r.o != len(d):
        raise _Odd("it has bytes after its end")
    return {"name": name, "w": w, "h": h, "fmt": fmt, "at": at, "pictures": pictures}


def _read_lifo(d):
    """(name, width, height, level bytes) of a large level kept on its own. Raises _Odd."""
    r = _R(d)
    _ver, name = _rcol_head(r, "cLevelInfo")
    w, h, _z, size = r.take("<4I")
    return name, w, h, r.raw(size)


def _bare(name):
    return name.rsplit("!", 1)[-1].strip().lower()


# ---------------------------------------------------------------- what would change

def _load(path):
    return dbpf.Package(path)      # (read with safefile.read_shared, so the game can still rename the file)


def _data(pkg, e):
    """A resource's bytes; any damage is the whole package's (shrink() copies every part)."""
    return pkg.data(e)


def _survey(pkg, min_side, remake_ok):
    """What shrinking would do: (report, work). work holds, for each texture to shrink, what shrink() needs."""
    seen = set()
    for e in pkg.entries:
        if e[4] + e[5] > len(pkg.raw):
            raise dbpf.Damaged("a part runs past the end of the file", "part")
        if e[:4] in seen:
            raise CantShrink("it lists the same part twice, which the tracker doesn't rewrite")
        seen.add(e[:4])
    lifos = None
    textures, skipped, work = [], [], []
    for e in pkg.of_type(T_TXTR):
        d = _data(pkg, e)
        try:
            tx = _read_txtr(d)
        except _Odd as why:
            name = _peek_name(d)
            if _peek_big(d, min_side):
                skipped.append({"name": name, "reason": f"Couldn't read it: {why}."})
            continue
        w, h, fmt = tx["w"], tx["h"], tx["fmt"]
        if max(w, h) < min_side:
            continue
        k = 0
        while max(max(1, w >> k), max(1, h >> k)) >= min_side:
            k += 1
        nw, nh = max(1, w >> k), max(1, h >> k)
        if level_bytes(fmt, w, h) is None:
            skipped.append({"name": tx["name"], "reason": f"Its picture format ({fmt}) isn't one the tracker knows."})
            continue
        counts = {len(p[1]) for p in tx["pictures"]}
        if len(counts) != 1:
            skipped.append({"name": tx["name"], "reason": "Its pictures have different numbers of sizes."})
            continue
        n = counts.pop()
        before = chain_bytes(fmt, w, h, n) * len(tx["pictures"])
        if n > k:
            levels_after, remade = n - k, False
        else:
            if fmt not in REMAKE:
                skipped.append({"name": tx["name"], "reason": "It has no smaller sizes, and its picture format "
                                f"({fmt}) isn't one the tracker can make again."})
                continue
            if not remake_ok:
                skipped.append({"name": tx["name"], "reason": "It has no smaller sizes, and making them needs Studio."})
                continue
            if lifos is None:
                lifos = _lifo_names(pkg)
            missing = [lv[3] for _s, lvs, _e in tx["pictures"] for lv in lvs[-1:] if lv[0] == "lifo"
                       and _find_lifo(lifos, lv[3]) is None]
            if missing:
                skipped.append({"name": tx["name"], "reason": "It has no smaller sizes, and its biggest size is kept "
                                "in another file."})
                continue
            levels_after, remade = _full_chain(nw, nh), True
        after = chain_bytes(fmt, nw, nh, levels_after) * len(tx["pictures"])
        textures.append({"name": tx["name"], "width": w, "height": h, "format": _fmt_name(fmt), "new_width": nw,
                         "new_height": nh, "bytes_before": before, "bytes_after": after, "remade": remade})
        work.append((e, tx, k, remade))
    report = {"textures": textures, "bytes_before": sum(t["bytes_before"] for t in textures),
              "bytes_after": sum(t["bytes_after"] for t in textures), "skipped": skipped}
    return report, work


def _full_chain(w, h):
    n = 1
    while w > 1 or h > 1:
        w, h, n = max(1, w // 2), max(1, h // 2), n + 1
    return n


def _fmt_name(fmt):
    return {1: "raw", 2: "raw", 4: "DXT1", 5: "DXT3", 6: "raw", 7: "raw", 8: "DXT5"}.get(fmt, f"format {fmt}")


def _peek_name(d):
    """The resource name of a texture this module couldn't read, if it can be found."""
    k = d.find(b"cSGResource")
    if k < 0:
        return ""
    try:
        r = _R(d)
        r.o = k + 11 + 8
        return r.s7()
    except _Odd:
        return ""


def _peek_big(d, min_side):
    """Whether a texture this module couldn't read says it's at least min_side (so it's worth listing)."""
    import ccscan
    try:
        size = ccscan.texture_size(d)
    except (struct.error, IndexError, ValueError):
        return False
    return bool(size) and max(size) >= min_side


def _lifo_names(pkg):
    """{full name lower: [entry], bare name: [entry]} of the package's LIFOs that can be read."""
    out = {}
    for e in pkg.of_type(T_LIFO):
        try:
            name = _read_lifo(_data(pkg, e))[0]
        except _Odd:
            continue
        out.setdefault(("full", name.strip().lower()), []).append(e)
        out.setdefault(("bare", _bare(name)), []).append(e)
    return out


def _find_lifo(lifos, ref):
    """The one LIFO entry a texture's level names, or None (missing, or more than one could be meant)."""
    for key in (("full", ref.strip().lower()), ("bare", _bare(ref))):
        hits = lifos.get(key, [])
        if len(hits) == 1:
            return hits[0]
        if hits:
            return None
    return None


def _studio_present():
    try:
        import studio.paint  # noqa: F401
        import studio.recolour  # noqa: F401
        import studio.dbpf_write  # noqa: F401
    except ImportError:
        return False
    return True


def plan(path, min_side=2048):
    """Read only. What shrink() would do to the package at `path`: {"textures": [{"name", "width", "height",
    "format", "new_width", "new_height", "bytes_before", "bytes_after", "remade"}], "bytes_before",
    "bytes_after", "skipped": [{"name", "reason"}]}. Bytes are the textures' own (every level and picture), the
    memory they take as stored. "remade" is true for a texture that has to be decoded and encoded again (slow).
    Raises dbpf.Damaged for a damaged package and CantShrink for one that can't be rewritten."""
    report, _ = _survey(_load(path), min_side, _studio_present())
    return report


# ---------------------------------------------------------------- making the copy

def _level_data(pkg, lifos, lv, fmt, w, h):
    """The bytes of a texture's level, from inside it or from its LIFO."""
    if lv[0] == "data":
        return lv[3]
    e = _find_lifo(lifos, lv[3])
    try:
        _name, lw, lh, data = _read_lifo(_data(pkg, e))
    except _Odd as why:
        raise CantShrink(f"a large texture's biggest size can't be read: {why}") from None
    if (lw, lh) != (w, h) or len(data) != level_bytes(fmt, w, h):
        raise CantShrink("a large texture's biggest size doesn't match the texture")
    return data


def _to_rgba(fmt, w, h, data):
    if fmt in BLOCK_BYTES:
        import face3d
        return face3d.dxt_decode(data, w, h, fmt)
    n = w * h
    out = bytearray(n * 4)
    bpp = PIXEL_BYTES[fmt]
    out[0::4], out[1::4], out[2::4] = data[2::bpp], data[1::bpp], data[0::bpp]
    out[3::4] = data[3::4] if bpp == 4 else bytes([255]) * n
    return bytes(out)


def _565(v):
    r, g, b = v >> 11 & 31, v >> 5 & 63, v & 31
    return (r << 3 | r >> 2, g << 2 | g >> 4, b << 3 | b >> 2)


def _blocks_alpha(w, h, bgra):
    """Each 4 by 4 block's 16 alpha values, in block order (edges repeat their last texel, as paint.dxt does)."""
    for by in range(0, h, 4):
        for bx in range(0, w, 4):
            yield [bgra[4 * (min(h - 1, by + (k >> 2)) * w + min(w - 1, bx + (k & 3))) + 3] for k in range(16)]


def _dxt1_cutouts(w, h, bgra, blocks):
    """DXT1 blocks with texels under half alpha given the cut-out colour (three-colour mode, c0 <= c1)."""
    out = bytearray(blocks)
    for b, al in enumerate(_blocks_alpha(w, h, bgra)):
        if min(al) >= 128:
            continue
        o = 8 * b
        c0, c1 = struct.unpack_from("<HH", out, o)
        if c0 > c1:
            c0, c1 = c1, c0
        a, z = _565(c0), _565(c1)
        pal = [a, z, tuple((x + y) // 2 for x, y in zip(a, z))]
        by, bx = divmod(b, (w + 3) // 4)
        bits = 0
        for k in range(16):
            if al[k] < 128:
                i = 3
            else:
                q = 4 * (min(h - 1, 4 * by + (k >> 2)) * w + min(w - 1, 4 * bx + (k & 3)))
                p = (bgra[q + 2], bgra[q + 1], bgra[q])
                i = min(range(3), key=lambda j: sum((p[c] - pal[j][c]) ** 2 for c in range(3)))
            bits |= i << 2 * k
        struct.pack_into("<HHI", out, o, c0, c1, bits)
    return bytes(out)


def _dxt3_alpha(w, h, bgra, blocks):
    """DXT5 blocks with their alpha half swapped for DXT3's: 4 bits a texel, as they are."""
    out = bytearray(blocks)
    for b, al in enumerate(_blocks_alpha(w, h, bgra)):
        v = 0
        for k in range(16):
            v |= ((al[k] * 15 + 127) // 255) << 4 * k
        out[16 * b:16 * b + 8] = v.to_bytes(8, "little")
    return bytes(out)


def _encode(fmt, w, h, bgra):
    from studio import paint
    if fmt == 1:
        return bgra
    if fmt == 2:
        out = bytearray(w * h * 3)
        out[0::3], out[1::3], out[2::3] = bgra[0::4], bgra[1::4], bgra[2::4]
        return bytes(out)
    if fmt == 4:
        blocks = paint.dxt(w, h, bgra, False)
        return _dxt1_cutouts(w, h, bgra, blocks) if paint.see_through(bgra) else blocks
    blocks = paint.dxt(w, h, bgra, True)
    return _dxt3_alpha(w, h, bgra, blocks) if fmt == 5 else blocks


def _remade_levels(pkg, lifos, tx, levels, k):
    """A picture's new levels, smallest first, made from its biggest."""
    from studio import recolour
    w, h, fmt = tx["w"], tx["h"], tx["fmt"]
    top = _level_data(pkg, lifos, levels[-1], fmt, w, h)
    bgra = recolour.mip_levels(w, h, _to_rgba(fmt, w, h, top))[:-k]
    n = len(bgra)
    nw, nh = max(1, w >> k), max(1, h >> k)
    return [_encode(fmt, max(1, nw >> (n - 1 - j)), max(1, nh >> (n - 1 - j)), lv) for j, lv in enumerate(bgra)]


def _rebuilt(pkg, lifos, tx, k, remade, d):
    """The texture's new bytes, and the LIFO names its new levels still use."""
    w, h, fmt, at = tx["w"], tx["h"], tx["fmt"], tx["at"]
    nw, nh = max(1, w >> k), max(1, h >> k)
    pics, used, count = [], set(), None
    for start, levels, end in tx["pictures"]:
        if remade:
            new = _remade_levels(pkg, lifos, tx, levels, k)
            body = b"".join(b"\0" + struct.pack("<I", len(lv)) + lv for lv in new)
        else:
            new = levels[:len(levels) - k]
            body = b"".join(d[lv[1]:lv[2]] for lv in new)
            used.update(lv[3] for lv in new if lv[0] == "lifo")
        count = len(new)
        pics.append(struct.pack("<I", count) + body + d[end - 8:end])
    first = tx["pictures"][0][0]
    out = d[:at] + struct.pack("<4I", nw, nh, fmt, count) + d[at + 16:first] + b"".join(pics)
    return bytes(out), used


def _lifo_refs(tx):
    return {lv[3] for _s, levels, _e in tx["pictures"] for lv in levels if lv[0] == "lifo"}


def _same_file(a, b):
    try:
        return os.path.samefile(a, b)
    except OSError:
        return os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))


def shrink(src, dst, min_side=2048):
    """Write a copy of `src` to `dst` with each texture whose longer side is min_side or more halved until it's
    under min_side, its mip levels kept or made again, alpha kept, in the same format. Every other resource is kept
    byte for byte. `src` is never changed; `dst` is written under a temporary name, then renamed (an existing
    file there is replaced). Returns the same report as plan(). A damaged package raises dbpf.Damaged and one
    that can't be rewritten CantShrink; either way nothing is written."""
    if os.path.exists(dst) and _same_file(src, dst):
        raise CantShrink("the copy can't be written over the package itself")
    pkg = _load(src)
    studio = _studio_present()
    report, work = _survey(pkg, min_side, studio)
    if not work:
        safefile.write_bytes(dst, pkg.raw)          # nothing to shrink: an exact copy
        return report
    if not studio:
        raise CantShrink("shrinking textures needs Studio, which is switched off in this copy")
    from studio import dbpf_write
    lifos = _lifo_names(pkg) if pkg.of_type(T_LIFO) else {}
    changed, dropped_refs, kept_refs = {}, set(), set()
    for e, tx, k, remade in work:
        data, used = _rebuilt(pkg, lifos, tx, k, remade, _data(pkg, e))
        changed[e[:4]] = data
        dropped_refs |= _lifo_refs(tx) - used
        kept_refs |= used
    # Every texture not rewritten still names its LIFOs, wherever they are.
    shrunk = set(changed)
    for e in pkg.of_type(T_TXTR):
        if e[:4] not in shrunk:
            try:
                kept_refs |= _lifo_refs(_read_txtr(_data(pkg, e)))
            except _Odd:
                pass
    drop = set()
    for ref in dropped_refs:
        if any(_bare(ref) == _bare(k) for k in kept_refs):
            continue
        e = _find_lifo(lifos, ref)
        if e is not None:
            drop.add(e[:4])
    resources, dir_entry = [], None
    for e in pkg.entries:
        key = e[:4]
        if key == dbpf.DIR_KEY:
            dir_entry = e
            continue
        if key in drop:
            continue
        if key in changed:
            resources.append(key + (changed[key],))
        else:
            resources.append(key + (pkg.raw[e[4]:e[4] + e[5]],))
    if dir_entry is not None:
        listing = _dir_listing(pkg.raw[dir_entry[4]:dir_entry[4] + dir_entry[5]], pkg.has_inst2)
        keep = {key for key in (r[:4] for r in resources) if key not in changed}
        rows = [struct.pack("<5I", *key, size) for key, size in listing if key in keep]
        if rows:
            resources.append(dbpf.DIR_KEY + (b"".join(rows),))
    try:
        out = dbpf_write.package_bytes(resources)
    except ValueError as why:
        raise CantShrink(f"the copy can't be laid out: {why}") from None
    _check(out, resources, changed)
    safefile.write_bytes(dst, out)
    return report


def _dir_listing(d, has_inst2):
    """[(key, unpacked size)] of a compression list, in its own order."""
    rs = 20 if has_inst2 else 16
    out = []
    for q in range(0, len(d) - rs + 1, rs):
        if has_inst2:
            t, g, i, i2, size = struct.unpack_from("<5I", d, q)
        else:
            t, g, i, size = struct.unpack_from("<4I", d, q)
            i2 = 0
        out.append(((t, g, i, i2), size))
    return out


def _check(out, resources, changed):
    """Read the copy back as the tracker reads packages: every part where it should be, each texture readable."""
    entries, _compressed, _ = dbpf.read_index(lambda o, n: out[o:o + n], len(out))
    got = {e[:4]: out[e[4]:e[4] + e[5]] for e in entries}
    if len(got) != len(resources) or any(got.get(r[:4]) != r[4] for r in resources):
        raise CantShrink("the copy didn't read back the same")
    for key in changed:
        try:
            _read_txtr(got[key])
        except _Odd as why:
            raise CantShrink(f"a rewritten texture didn't read back: {why}") from None
