"""Minimal reader for Sims 2 DBPF .package files.

Read-only: the tracker never writes to game files.

Handles index types 1 and 2 (7.1 and 7.2) and QFS/RefPack-compressed resources, by the game's own loader's rules
(research G8, from the decompiled game; docs/TECHNICAL.md's "How the game opens a package" has them in plain words):
- the header is checked as the game checks it (version, where the index and the spare-space list sit, how many of
  each), and a package the game refuses is refused here too;
- 24-byte index entries only for index type 2, 20-byte for type 1; 0.x and 1.0 packages always use 20 bytes;
- an entry that runs past the end of the file breaks only that part, as in the game;
- a part is compressed only when the game's own compression list (one DIR record, with the game's own group and
  instance) lists it at a size bigger than it's stored at, and its block must unpack to exactly that size;
- both compression signatures the game reads (0x10FB and 0x11FB);
- a package wrapped inside another file is found the way the game finds one (its marker, G8 follow-up 6).
"""
import struct
import safefile

T_DIR = 0xE86B1EEF
DIR_KEY = (T_DIR, 0xE86B1EEF, 0x286B1F03, 0)   # the only compression list the game reads (G8 8.5)
COUNT_LIMIT = 0x7FFFFFF   # the game refuses an index or spare-space list claiming this many entries or more (G8 8.2)
# An index claiming more memory than the file holds: the game sets the room aside first (plain operator new), and a
# failed allocation crashes it. From 256 MB it may fail; from 2 GB it always does, since the 4 GB address space has
# no hole that big (G8 8.3, follow-up 4).
CRASH_BYTES = 256 << 20
CRASH_SURE = 2 << 30
# The 16 bytes the game looks for when a header fails its check: a package wrapped inside another file starts at
# the "DBPF" right after them (G8 8.2, follow-up 6).
MARKER = bytes((0x80, 0x9D, 0x88, 0xEC, 0x8F, 0x24, 0x03, 0x6C, 0xC9, 0xA6, 0x31, 0x56, 0x5B, 0xCF, 0x77, 0x22))
SCAN_CHUNK = 1 << 20
QFS_MAX = 0x1000000       # the biggest part the game unpacks (16 MB, G8 8.6; r9: a 2,048 32-bit texture with mips is refused)


class Damaged(ValueError, IndexError, struct.error):
    """A package or compressed block that's cut short or doesn't add up. A ValueError, and also the IndexError and
    struct.error a damaged file used to cause, so every caller that coped with those copes with this.
    `why` says what the game does with it: "refused" (the game won't open the package), "crash" (it can crash the
    game while it loads), "game" (made for another game), "part" (only that part can't be read), "limit" (more
    than the tracker looks inside; the game may be fine with it)."""

    def __init__(self, msg="", why="refused"):
        super().__init__(msg)
        self.why = why

    def __reduce__(self):    # (kept whole when it crosses to or from a helper process)
        return type(self), (str(self), self.why)


MAX_ENTRIES = 2_000_000   # far more than any real package holds: the tracker's own limit, not the game's


# CRC-32/MPEG-2 (polynomial 0x04C11DB7, start 0xFFFFFFFF, no reflection, no final XOR): the game's hash for a
# scene-graph name's second instance (ccscan.name_key) and for the bones and points a clip's reach chains name
# (face3d.crc_name, Studio's _hand_binds). One table for the whole tracker; Studio's voices keep their own (they
# carry a running value between calls).
_CRC32 = []
for _n in range(256):
    _c = _n << 24
    for _ in range(8):
        _c = ((_c << 1) ^ 0x04C11DB7) & 0xFFFFFFFF if _c & 0x80000000 else (_c << 1) & 0xFFFFFFFF
    _CRC32.append(_c)
del _n, _c


def crc32_mpeg2(data):
    """CRC-32/MPEG-2 of some bytes (the caller picks the text's encoding)."""
    crc = 0xFFFFFFFF
    for b in data:
        crc = ((crc << 8) & 0xFFFFFFFF) ^ _CRC32[((crc >> 24) ^ b) & 0xFF]
    return crc


def header(h, total):
    """The header fields the game uses, checked as the game checks them (G8 8.2, `FUN_00daaeb0`): a dict, or
    Damaged. `h` is the first 96 bytes and `total` the file's length."""
    if len(h) < 96 or h[:4] != b"DBPF":
        raise Damaged("not a DBPF package, or cut short before its index")
    major, minor = struct.unpack_from("<2I", h, 4)
    cnt, off, isize, hcnt, hoff, hsize, itype = struct.unpack_from("<7I", h, 0x24)
    if major >= 2:
        raise Damaged(f"it's package version {major}, made for another game", "game")
    if not (major == 1 and minor != 0):
        itype = 1          # 0.x and 1.0: the game always reads five numbers per entry
    if itype == 0:         # (3 and up pass the header check: read_index deals with them)
        raise Damaged(f"its index is of a kind the game can't read (type {itype})")
    if cnt >= COUNT_LIMIT or hcnt >= COUNT_LIMIT:
        raise Damaged("its header claims an impossible number of parts")
    if not (off < total and off + isize <= total):
        raise Damaged("its index runs past the end of the file")
    if not (hoff < total and hoff + hsize <= total):
        raise Damaged("its list of spare space runs past the end of the file")
    return {"major": major, "minor": minor, "count": cnt, "offset": off, "type": itype,
            "holes": hcnt, "hole_offset": hoff, "hole_size": hsize}


def embedded(read, total):
    """Where a package wrapped inside another file starts, as the game finds it when the file's own header fails
    (`FUN_00da69c0`, G8 follow-up 6): the "DBPF" right after the 16-byte MARKER, read through the whole file. None if
    there's no such marker."""
    at, tail = 0, b""
    while at < total:
        chunk = read(at, SCAN_CHUNK)
        if not chunk:
            break
        buf, start = tail + chunk, at - len(tail)
        k = buf.find(MARKER)
        while k >= 0:
            if read(start + k + 16, 4) == b"DBPF":
                return start + k + 16
            k = buf.find(MARKER, k + 1)
        tail, at = buf[-(len(MARKER) - 1):], at + len(chunk)
    return None


def read_index(read, total, bad_entry="raise"):
    """The index of a package: (entries, compressed, has_inst2). The one reader every part of the tracker uses
    (audit D9), following the game's loader (G8). `read(offset, size)` gives bytes of the file and `total` is its
    length. A package the game won't open raises Damaged. An entry that runs past the end of the file (the game
    opens the package, and only that part can't be read) raises Damaged with why "part" (bad_entry="raise"), is
    left out ("skip"), or is kept for the caller to check when it reads it ("keep").
    entries: [(type, group, inst, inst2, offset, size)]; compressed: {(type, group, inst, inst2): unpacked size} of
    every part the game reads as QFS-compressed. Offsets are from the start of the file, also for a package wrapped
    inside another file (whose own offsets count from its "DBPF")."""
    try:
        hd, base = header(read(0, 96), total), 0
    except Damaged:
        base = embedded(read, total) if total >= 96 else None
        if base is None:
            raise
        hd = header(read(base, 96), total)    # (the size checks still use the whole file; a second failure is final)
    cnt, off, has_inst2 = hd["count"], base + hd["offset"], hd["type"] == 2
    if hd["type"] not in (1, 2):   # the game gives such entries no room at all, then reads them anyway (follow-up)
        if cnt:
            raise Damaged(f"its index is of a kind the game can't read (type {hd['type']})", "crash")
        return [], {}, False
    esz = 24 if has_inst2 else 20
    if cnt * esz > total - off:    # the game sets aside room for every entry first, then refuses the short read
        if cnt * esz >= CRASH_BYTES:
            sure = "will" if cnt * esz >= CRASH_SURE else "may"
            raise Damaged(f"its index claims {cnt:,} parts, far more than the file holds: the game {sure} run out "
                          "of memory", "crash")
        raise Damaged("its index runs past the end of the file")
    if cnt > MAX_ENTRIES:
        raise Damaged(f"it has {cnt:,} parts, more than the tracker looks inside", "limit")
    raw = read(off, cnt * esz)
    if len(raw) < cnt * esz:
        raise Damaged("its index runs past the end of the file")
    hcnt, hoff = hd["holes"], hd["hole_offset"]
    if hcnt and not ((hoff == 0 or 0x60 <= hoff < total) and hcnt == hd["hole_size"] // 8):
        raise Damaged("its list of spare space doesn't add up")   # (G8 8.4)
    entries, stored, dir_entry = [], {}, None
    for k in range(cnt):
        if has_inst2:
            t, g, i, i2, o, s = struct.unpack_from("<6I", raw, k * esz)
        else:
            t, g, i, o, s = struct.unpack_from("<5I", raw, k * esz)
            i2 = 0
        o += base
        stored.setdefault((t, g, i, i2), s)   # (a part listed twice: the game uses the first copy, follow-up 1)
        if dir_entry is None and (t, g, i, i2) == DIR_KEY:
            dir_entry = (o, s)
        if o + s > total and bad_entry != "keep":
            if bad_entry == "raise":
                raise Damaged("a part runs past the end of the file", "part")
            continue
        entries.append((t, g, i, i2, o, s))
    compressed = {}
    if dir_entry and dir_entry[0] + dir_entry[1] <= total:
        rs = 20 if has_inst2 else 16
        d = read(*dir_entry)
        listed = {}
        for q in range(0, len(d) - rs + 1, rs):
            if has_inst2:
                t, g, i, i2, size = struct.unpack_from("<5I", d, q)
            else:
                t, g, i, size = struct.unpack_from("<4I", d, q)
                i2 = 0
            listed[(t, g, i, i2)] = size
        for key, size in listed.items():   # compressed only when stored smaller than its full size (G8 8.5)
            if key in stored and stored[key] < size:
                compressed[key] = size
    return entries, compressed, has_inst2


def qfs_size(data):
    """(unpacked size, where the commands start) of a QFS block, or Damaged ("part"). `data` starts at the
    package's 4-byte stored size, then the signature: 0x10FB with the 24-bit BE unpacked size at 6, or 0x11FB
    (a 24-bit packed size at 6, then the unpacked size at 9), the two the game reads (G8 8.6)."""
    if len(data) < 9 or data[5] != 0xFB or data[4] not in (0x10, 0x11) or (data[4] == 0x11 and len(data) < 12):
        raise Damaged("not QFS", "part")
    at = 6 if data[4] == 0x10 else 9
    return (data[at] << 16) | (data[at + 1] << 8) | data[at + 2], at + 3


def qfs_compress(data):
    """(phase 4c) QFS-compress `data` (back-references as well as literal runs), as the game's own files are: the
    game reads a part as compressed only when it's stored smaller than its full size (research G8), so a caller
    stores the result only when it is smaller. Raises ValueError from QFS_MAX up: the block's own size is 24 bits,
    and the game refuses a bigger part anyway (r9).
    Moved here from the tests' helpers (where the far 4-byte match was fixed, 13 Dec); qfs_decompress reads it back."""
    if len(data) >= QFS_MAX:
        raise ValueError("a compressed part can unpack to at most 16 MB")
    out, n, i, lit, last = bytearray(), len(data), 0, 0, {}

    def literals(upto):              # runs of 4 to 112 bytes; up to 3 are left for the next command to carry
        nonlocal lit
        while upto - lit >= 4:
            k = min(112, (upto - lit) // 4 * 4)
            out.append(0xE0 + (k - 4) // 4)
            out.extend(data[lit:lit + k])
            lit += k
    while i + 4 <= n:
        j = last.get(data[i:i + 4])
        last[data[i:i + 4]] = i
        if j is None or i - j > 131072:
            i += 1
            continue
        size = 4
        while i + size < n and size < 1028 and data[j + size] == data[i + size]:
            size += 1
        off = i - j - 1
        if size < 5 and off >= 16384:   # only the 4-byte form reaches this far, and it needs 5 or more
            i += 1
            continue
        literals(i)
        plain = i - lit
        if size <= 10 and off < 1024:
            out += bytes((((off >> 3) & 0x60) | ((size - 3) << 2) | plain, off & 0xFF))
        elif size <= 67 and off < 16384:
            out += bytes((0x80 | (size - 4), (plain << 6) | (off >> 8), off & 0xFF))
        else:
            out += bytes((0xC0 | ((off >> 16) << 4) | (((size - 5) >> 8) << 2) | plain, (off >> 8) & 0xFF, off & 0xFF, (size - 5) & 0xFF))
        out.extend(data[lit:i])
        i += size
        lit = i
    literals(n)
    out.append(0xFC + n - lit)
    out.extend(data[lit:])
    return struct.pack("<I", 9 + len(out)) + b"\x10\xfb" + n.to_bytes(3, "big") + bytes(out)


def qfs_decompress(data, limit=None, size=None):
    """Decompress a Sims 2 QFS (RefPack) block. `data` starts at its header (see qfs_size).
    With `limit`, stop once about that many bytes are out (for reading just a header). Without it, a block that
    is cut short or points outside itself raises Damaged rather than giving bytes padded with zeros. `size` is the
    unpacked size the package lists: the game refuses a block whose own size is different (G8 8.6)."""
    out_len, i = qfs_size(data)
    if size is not None and out_len != size:
        raise Damaged(f"compressed block holds {out_len} bytes, but the package lists {size}", "part")
    # (audit of 8.47, item 24) the densest command gives 1,028 bytes for 4: a block that claims more than its bytes can
    # hold is refused before room is made for it (thousands of twelve-byte parts claiming 16 MB each took hours)
    if out_len > (len(data) - i) * 257 + 3 and not limit:
        raise Damaged(f"compressed block can't hold the {out_len} bytes it says", "part")
    stop = min(out_len, limit + 64) if limit else out_len   # a little past the limit: the last command may run over it
    out = bytearray(stop)
    o = 0
    n = len(data)
    strict, ended = not limit, False
    while i < n and o < stop:
        c0 = data[i]
        need = 2 if c0 < 0x80 else 3 if c0 < 0xC0 else 4 if c0 < 0xE0 else 1
        if i + need > n:
            if strict:
                raise Damaged("compressed block cut short", "part")
            break
        if c0 < 0x80:
            c1 = data[i + 1]
            plain = c0 & 3
            copy = ((c0 & 0x1C) >> 2) + 3
            off = ((c0 & 0x60) << 3) + c1 + 1
            i += 2
        elif c0 < 0xC0:
            c1, c2 = data[i + 1], data[i + 2]
            plain = (c1 >> 6) & 3
            copy = (c0 & 0x3F) + 4
            off = ((c1 & 0x3F) << 8) + c2 + 1
            i += 3
        elif c0 < 0xE0:
            c1, c2, c3 = data[i + 1], data[i + 2], data[i + 3]
            plain = c0 & 3
            copy = ((c0 & 0x0C) << 6) + c3 + 5
            off = ((c0 & 0x10) << 12) + (c1 << 8) + c2 + 1
            i += 4
        elif c0 < 0xFC:
            plain = ((c0 & 0x1F) << 2) + 4
            copy = 0
            off = 0
            i += 1
        else:
            plain = c0 & 3
            copy = 0
            off = 0
            i += 1
        if strict and (i + plain > n or (copy and off > o + plain)):
            raise Damaged("compressed block cut short" if i + plain > n else "compressed block points before its start", "part")
        if plain:
            out[o:o + plain] = data[i:i + plain]
            i += plain
            o += plain
        if copy:
            src = o - off
            if off >= copy:
                out[o:o + copy] = out[src:src + copy]
            else:  # overlapping copy: the last `off` bytes repeat (a run)
                run = out[src:o]
                out[o:o + copy] = (run * (copy // off + 1))[:copy]
            o += copy
        if c0 >= 0xFC:
            ended = True
            break
    if strict and o != out_len:
        # What the game does with each (G8 follow-up 5): too much is a failed read (the part is missing); a stop
        # code before the full size leaves the rest unfilled but is used; running out of data reads stray memory.
        if o > out_len:
            raise Damaged(f"compressed block unpacks to more than its {out_len} bytes", "part")
        raise Damaged(f"compressed block ends early ({o} of {out_len} bytes)" if ended else "compressed block cut short", "part")
    return bytes(out[:o]) if limit else bytes(out)


class Package:
    def __init__(self, path, raw=None):
        """A package read from a file, or from bytes already in memory (`raw`, e.g. out of a backup zip)."""
        if raw is None:
            raw = safefile.read_shared(path)   # the game can still delete or rename the file while it's read
        self.raw = raw
        self._unpacked = {}   # offset -> decompressed resource (each is unpacked only once)
        raw = self.raw
        try:   # entries past the end are kept: data() refuses them when asked, so the rest still reads
            self.entries, self.compressed, self.has_inst2 = read_index(lambda o, n: raw[o:o + n], len(raw), bad_entry="keep")
        except Damaged as e:
            raise Damaged(f"{path}: {e}", e.why) from None

    def data(self, e):
        t, g, i, i2, off, sz = e
        if off + sz > len(self.raw):
            raise Damaged("a part runs past the end of the file", "part")
        size = self.compressed.get((t, g, i, i2))
        if size is None or sz >= size:     # (the game reads a part raw unless it's stored smaller than listed)
            return self.raw[off:off + sz]
        d = self._unpacked.get(off)
        if d is None:
            d = self._unpacked[off] = qfs_decompress(self.raw[off:off + sz], size=size)
        return d

    def of_type(self, t):
        return [e for e in self.entries if e[0] == t]


_open = {}   # path -> ((mtime_ns, size), Package): the last few packages read
_open_lock = __import__("threading").Lock()


def open_cached(path, keep=2):
    """The same Package for the same unchanged file, so the save reader and the health
    check share one read and one decompression per save."""
    import os
    st = os.stat(path)
    key = (st.st_mtime_ns, st.st_size)
    with _open_lock:
        hit = _open.get(path)
    if hit and hit[0] == key:
        return hit[1]
    pkg = Package(path)
    with _open_lock:   # the watcher and page requests use this from different threads
        _open.pop(path, None)
        _open[path] = (key, pkg)
        while len(_open) > keep:
            _open.pop(next(iter(_open)))
    return pkg
