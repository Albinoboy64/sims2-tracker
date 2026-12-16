"""A small baseline JPEG writer for pictures made of 8 by 8 blocks of one colour each (the lot bin's plan pictures):
each block keeps only its average, so no transform is needed and the same blocks always give the same bytes. Standard
Huffman tables (the JPEG standard's Annex K), no subsampling, quality fixed."""
import struct

# Annex K.3: the luminance and chrominance DC tables, and the AC tables (only their end-of-block code is used)
DC_L = ([0, 1, 5, 1, 1, 1, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0], list(range(12)))
DC_C = ([0, 3, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 0, 0, 0, 0], list(range(12)))
AC_L = ([0, 2, 1, 3, 3, 2, 4, 3, 5, 5, 4, 4, 0, 0, 1, 0x7D], bytes.fromhex(
    "01020300041105122131410613516107227114328191a1082342b1c11552d1f02433627282090a161718191a25262728292a3435363738393a"
    "434445464748494a535455565758595a636465666768696a737475767778797a838485868788898a92939495969798999aa2a3a4a5a6a7a8a9"
    "aab2b3b4b5b6b7b8b9bac2c3c4c5c6c7c8c9cad2d3d4d5d6d7d8d9dae1e2e3e4e5e6e7e8e9eaf1f2f3f4f5f6f7f8f9fa"))
AC_C = ([0, 2, 1, 2, 4, 4, 3, 4, 7, 5, 4, 4, 0, 1, 2, 0x77], bytes.fromhex(
    "000102031104052131061241510761711322328108144291a1b1c109233352f0156272d10a162434e125f11718191a262728292a3536373839"
    "3a434445464748494a535455565758595a636465666768696a737475767778797a82838485868788898a92939495969798999aa2a3a4a5a6a7"
    "a8a9aab2b3b4b5b6b7b8b9bac2c3c4c5c6c7c8c9cad2d3d4d5d6d7d8d9dae2e3e4e5e6e7e8e9eaf2f3f4f5f6f7f8f9fa"))
Q = 8          # every quantiser step: a flat block's average then comes out as its own value less 128


def _codes(table):
    """{symbol: (code, length)} from a table's counts by length and its symbols (Annex C)."""
    counts, symbols = table
    out, code, k = {}, 0, 0
    for length, n in enumerate(counts, 1):
        for _ in range(n):
            out[symbols[k]] = (code, length)
            code += 1
            k += 1
        code <<= 1
    return out


class _Bits:
    def __init__(self):
        self.out, self.acc, self.n = bytearray(), 0, 0

    def put(self, code, length):
        self.acc = (self.acc << length) | code
        self.n += length
        while self.n >= 8:
            self.n -= 8
            b = (self.acc >> self.n) & 0xFF
            self.out.append(b)
            if b == 0xFF:
                self.out.append(0)    # (a 0xFF in the data is followed by 0)
        self.acc &= (1 << self.n) - 1

    def end(self):
        if self.n:
            self.put((1 << (8 - self.n)) - 1, 8 - self.n)   # (padded with ones)
        return bytes(self.out)


def _dht(cls, ident, table):
    counts, symbols = table
    body = bytes([cls << 4 | ident]) + bytes(counts) + bytes(symbols)
    return b"\xff\xc4" + struct.pack(">H", len(body) + 2) + body


def ycc(rgb):
    """The JPEG's Y, Cb and Cr (0-255) of an (r, g, b)."""
    r, g, b = rgb
    return (round(0.299 * r + 0.587 * g + 0.114 * b),
            round(-0.168736 * r - 0.331264 * g + 0.5 * b + 128),
            round(0.5 * r - 0.418688 * g - 0.081312 * b + 128))


def blocks_jpeg(width, height, colour):
    """A width x height baseline JPEG whose 8 by 8 block at (bx, by) is colour(bx, by), an (r, g, b) of 0-255."""
    if not (1 <= width <= 2048 and 1 <= height <= 2048):
        raise ValueError("a picture from 1 to 2,048 pixels a side")
    dc = [_codes(DC_L), _codes(DC_C), _codes(DC_C)]
    eob = [_codes(AC_L)[0], _codes(AC_C)[0], _codes(AC_C)[0]]
    bits, last = _Bits(), [0, 0, 0]
    for by in range((height + 7) // 8):
        for bx in range((width + 7) // 8):
            for c, v in enumerate(ycc(colour(bx, by))):
                d = min(255, max(0, v)) - 128 - last[c]
                last[c] += d
                size = abs(d).bit_length()
                bits.put(*dc[c][size])
                if size:
                    bits.put(d if d > 0 else d + (1 << size) - 1, size)
                bits.put(*eob[c])
    head = b"\xff\xd8" + b"\xff\xe0" + struct.pack(">H5sBBBHHBB", 16, b"JFIF\0", 1, 1, 0, 1, 1, 0, 0)
    for k in (0, 1):
        head += b"\xff\xdb" + struct.pack(">HB", 67, k) + bytes([Q] * 64)
    head += b"\xff\xc0" + struct.pack(">HBHHB", 17, 8, height, width, 3) + bytes([1, 0x11, 0, 2, 0x11, 1, 3, 0x11, 1])
    head += _dht(0, 0, DC_L) + _dht(1, 0, AC_L) + _dht(0, 1, DC_C) + _dht(1, 1, AC_C)
    head += b"\xff\xda" + struct.pack(">HB", 12, 3) + bytes([1, 0x00, 2, 0x11, 3, 0x11]) + bytes([0, 63, 0])
    return head + bits.end() + b"\xff\xd9"
