"""Minimal reader for Sims 2 DBPF .package files.

Read-only: the tracker never writes to game files.

Handles index versions 7.0 and 7.1 and QFS/RefPack-compressed resources.
"""
import struct

T_DIR = 0xE86B1EEF


class Damaged(ValueError, IndexError, struct.error):
    """A package or compressed block that's cut short or doesn't add up. A ValueError, and also the IndexError and
    struct.error a damaged file used to cause, so every caller that coped with those copes with this."""


def qfs_decompress(data, limit=None):
    """Decompress a Sims 2 QFS (RefPack) block. `data` starts at the 9-byte
    header: uint32 compressed size, 0x10FB magic, 24-bit BE uncompressed size.
    With `limit`, stop once about that many bytes are out (for reading just a header). Without it, a block that
    is cut short or points outside itself raises Damaged rather than giving bytes padded with zeros."""
    if len(data) < 9 or data[4] != 0x10 or data[5] != 0xFB:
        raise ValueError("not QFS")
    out_len = (data[6] << 16) | (data[7] << 8) | data[8]
    stop = min(out_len, limit + 64) if limit else out_len   # a little past the limit: the last command may run over it
    out = bytearray(stop)
    o = 0
    i = 9
    n = len(data)
    strict = not limit
    while i < n and o < stop:
        c0 = data[i]
        need = 2 if c0 < 0x80 else 3 if c0 < 0xC0 else 4 if c0 < 0xE0 else 1
        if i + need > n:
            if strict:
                raise Damaged("compressed block cut short")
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
            raise Damaged("compressed block cut short" if i + plain > n else "compressed block points before its start")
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
            break
    if strict and o != out_len:
        raise Damaged(f"compressed block gives {o} bytes, not {out_len}")
    return bytes(out[:o]) if limit else bytes(out)


class Package:
    def __init__(self, path, raw=None):
        """A package read from a file, or from bytes already in memory (`raw`, e.g. out of a backup zip)."""
        if raw is None:
            with open(path, "rb") as f:
                raw = f.read()
        self.raw = raw
        self._unpacked = {}   # offset -> decompressed resource (each is unpacked only once)
        raw = self.raw
        if raw[:4] != b"DBPF":
            raise ValueError(f"{path}: not a DBPF package")
        idx_count, idx_off = struct.unpack_from("<2I", raw, 0x24)   # index entry count and offset
        idx_minor = struct.unpack_from("<I", raw, 0x3C)[0]
        self.has_inst2 = idx_minor >= 2
        esz = 24 if self.has_inst2 else 20
        if idx_off + idx_count * esz > len(raw):
            raise Damaged(f"{path}: its index runs past the end of the file")
        self.entries = []  # (type, group, inst, inst2, offset, size)
        for k in range(idx_count):
            p = idx_off + k * esz
            if self.has_inst2:
                t, g, i, i2, off, sz = struct.unpack_from("<6I", raw, p)
            else:
                t, g, i, off, sz = struct.unpack_from("<5I", raw, p)
                i2 = 0
            self.entries.append((t, g, i, i2, off, sz))
        self.compressed = set()
        for e in self.entries:
            if e[0] == T_DIR:
                d = raw[e[4]:e[4] + e[5]]
                rs = 20 if self.has_inst2 else 16
                for q in range(0, len(d) - rs + 1, rs):
                    if self.has_inst2:
                        t, g, i, i2, _ = struct.unpack_from("<5I", d, q)
                    else:
                        t, g, i, _ = struct.unpack_from("<4I", d, q)
                        i2 = 0
                    self.compressed.add((t, g, i, i2))

    def data(self, e):
        t, g, i, i2, off, sz = e
        if off + sz > len(self.raw):
            raise Damaged("a resource runs past the end of the file")
        if (t, g, i, i2) not in self.compressed:
            return self.raw[off:off + sz]
        d = self._unpacked.get(off)
        if d is None:
            d = self._unpacked[off] = qfs_decompress(self.raw[off:off + sz])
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
