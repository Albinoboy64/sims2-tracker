"""QR codes for the phone view's link, made here (the link holds the phone view's private key, so it is never
sent to an online QR service).

A small encoder following the QR Code standard (ISO/IEC 18004): byte mode, error correction level M (about
15% of the code can be damaged and it still scans), versions 1 to 6 (up to 106 characters, plenty for a link
such as http://192.168.1.23:8780/abcdefghjkmn/). The layout follows the standard step by step; tests check the
error correction against the standard's worked example and read every code back.
"""

# version -> (codewords in the symbol, error correction codewords per block, blocks), level M
_VERSIONS = {1: (26, 10, 1), 2: (44, 16, 1), 3: (70, 26, 1), 4: (100, 18, 2), 5: (134, 24, 2), 6: (172, 16, 4)}
_ALIGN = {1: [], 2: [6, 18], 3: [6, 22], 4: [6, 26], 5: [6, 30], 6: [6, 34]}
_LEVEL_M = 0    # the format information's bits for level M
_REMAINDER = {1: 0, 2: 7, 3: 7, 4: 7, 5: 7, 6: 7}

# ---- arithmetic in GF(256) with the QR polynomial x^8 + x^4 + x^3 + x^2 + 1
_EXP, _LOG = [0] * 512, [0] * 256
_x = 1
for _i in range(255):
    _EXP[_i], _LOG[_x] = _x, _i
    _x <<= 1
    if _x & 0x100:
        _x ^= 0x11D
for _i in range(255, 512):
    _EXP[_i] = _EXP[_i - 255]


def _mul(a, b):
    return 0 if a == 0 or b == 0 else _EXP[_LOG[a] + _LOG[b]]


def rs_ecc(data, n):
    """The n Reed-Solomon error correction codewords for these data codewords."""
    gen = [1]
    for i in range(n):   # (x - a^0)(x - a^1)...(x - a^(n-1))
        gen = [a ^ _mul(b, _EXP[i]) for a, b in zip(gen + [0], [0] + gen)]
    rem = [0] * n
    for d in data:
        f = d ^ rem[0]
        rem = rem[1:] + [0]
        for k in range(n):
            rem[k] ^= _mul(gen[k + 1], f)
    return rem


def _codewords(text):
    raw = text.encode("utf-8")
    for version, (total, ec, blocks) in _VERSIONS.items():
        data_len = total - ec * blocks
        if 4 + 8 + 8 * len(raw) <= 8 * data_len:
            break
    else:
        raise ValueError("That's too long for a QR code here.")
    bits = [0, 1, 0, 0] + [(len(raw) >> i) & 1 for i in range(7, -1, -1)]   # byte mode, then the length
    for b in raw:
        bits += [(b >> i) & 1 for i in range(7, -1, -1)]
    bits += [0] * min(4, 8 * data_len - len(bits))                         # the terminator
    bits += [0] * (-len(bits) % 8)
    data = [int("".join(map(str, bits[i:i + 8])), 2) for i in range(0, len(bits), 8)]
    pad = [0xEC, 0x11]
    while len(data) < data_len:
        data.append(pad[(len(data) - len(bits) // 8) % 2])
    # split into blocks (later blocks one longer when it doesn't divide evenly), add error correction, interleave
    short = data_len // blocks
    longer = data_len % blocks
    parts, at = [], 0
    for b in range(blocks):
        n = short + (1 if b >= blocks - longer else 0)
        parts.append(data[at:at + n])
        at += n
    eccs = [rs_ecc(p, ec) for p in parts]
    out = [p[i] for i in range(short + 1) for p in parts if i < len(p)]
    out += [e[i] for i in range(ec) for e in eccs]
    return version, out


def _format_bits(mask):
    bits = (_LEVEL_M << 3) | mask
    rem = bits
    for _ in range(10):
        rem = (rem << 1) ^ ((rem >> 9) * 0x537)
    return ((bits << 10) | rem) ^ 0x5412


_MASKS = [lambda x, y: (x + y) % 2 == 0, lambda x, y: y % 2 == 0, lambda x, y: x % 3 == 0, lambda x, y: (x + y) % 3 == 0,
          lambda x, y: (x // 3 + y // 2) % 2 == 0, lambda x, y: x * y % 2 + x * y % 3 == 0,
          lambda x, y: (x * y % 2 + x * y % 3) % 2 == 0, lambda x, y: ((x + y) % 2 + x * y % 3) % 2 == 0]


class _Symbol:
    def __init__(self, version):
        self.size = 17 + 4 * version
        self.dark = [[False] * self.size for _ in range(self.size)]
        self.fixed = [[False] * self.size for _ in range(self.size)]

    def put(self, x, y, on):
        self.dark[y][x], self.fixed[y][x] = on, True

    def function_patterns(self, version):
        n = self.size
        for i in range(n):   # timing patterns
            self.put(6, i, i % 2 == 0)
            self.put(i, 6, i % 2 == 0)
        for cx, cy in ((3, 3), (n - 4, 3), (3, n - 4)):   # finder patterns with their white separators
            for dy in range(-4, 5):
                for dx in range(-4, 5):
                    x, y = cx + dx, cy + dy
                    if 0 <= x < n and 0 <= y < n:
                        self.put(x, y, max(abs(dx), abs(dy)) not in (2, 4))
        pos = _ALIGN[version]
        for i, a in enumerate(pos):   # alignment patterns, except where a finder pattern is
            for j, b in enumerate(pos):
                if (i, j) in ((0, 0), (0, len(pos) - 1), (len(pos) - 1, 0)):
                    continue
                for dy in range(-2, 3):
                    for dx in range(-2, 3):
                        self.put(a + dx, b + dy, max(abs(dx), abs(dy)) != 1)
        self.format_info(0)   # reserves its places (written again once the mask is chosen)

    def format_info(self, mask):
        n, bits = self.size, _format_bits(mask)
        bit = lambda i: (bits >> i) & 1 == 1
        for i in range(6):
            self.put(8, i, bit(i))
        self.put(8, 7, bit(6))
        self.put(8, 8, bit(7))
        self.put(7, 8, bit(8))
        for i in range(9, 15):
            self.put(14 - i, 8, bit(i))
        for i in range(8):
            self.put(n - 1 - i, 8, bit(i))
        for i in range(8, 15):
            self.put(8, n - 15 + i, bit(i))
        self.put(8, n - 8, True)   # the dark module

    def cells(self):
        """Where the data goes, in order: two columns at a time from the bottom right, up then down,
        stepping over the vertical timing pattern."""
        n, right = self.size, self.size - 1
        while right >= 1:
            if right == 6:
                right = 5
            upward = ((right + 1) & 2) == 0
            for v in range(n):
                y = n - 1 - v if upward else v
                for x in (right, right - 1):
                    if not self.fixed[y][x]:
                        yield x, y
            right -= 2

    def penalty(self):
        n, d, score = self.size, self.dark, 0
        for lines in (d, [list(c) for c in zip(*d)]):   # runs of five or more of one colour
            for row in lines:
                run = 1
                for a, b in zip(row, row[1:]):
                    if a == b:
                        run += 1
                    else:
                        score += run - 2 if run >= 5 else 0
                        run = 1
                score += run - 2 if run >= 5 else 0
                text = "".join("1" if c else "0" for c in row)
                score += 40 * (text.count("10111010000") + text.count("00001011101"))   # look-alikes of a finder
        for y in range(n - 1):   # 2x2 blocks of one colour
            for x in range(n - 1):
                if d[y][x] == d[y][x + 1] == d[y + 1][x] == d[y + 1][x + 1]:
                    score += 3
        darks = sum(map(sum, d))
        score += 10 * (abs(darks * 20 - n * n * 10) // (n * n))   # far from half dark
        return score


def make(text):
    """The QR code for this text: a list of rows, True for a dark module (no quiet zone)."""
    version, words = _codewords(text)
    bits = [(w >> i) & 1 for w in words for i in range(7, -1, -1)] + [0] * _REMAINDER[version]
    best = None
    for mask in range(8):
        sym = _Symbol(version)
        sym.function_patterns(version)
        for (x, y), b in zip(sym.cells(), bits):
            sym.dark[y][x] = bool(b) != _MASKS[mask](x, y)
        sym.format_info(mask)
        score = sym.penalty()
        if best is None or score < best[0]:
            best = (score, sym.dark)
    return best[1]


def svg(text, scale=6, quiet=4):
    """The QR code as an SVG picture (black on white, with the white border scanners need)."""
    rows = make(text)
    n = len(rows) + 2 * quiet
    path = "".join(f"M{x + quiet},{y + quiet}h1v1h-1z" for y, row in enumerate(rows) for x, on in enumerate(row) if on)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {n} {n}" width="{n * scale}" height="{n * scale}" '
            f'shape-rendering="crispEdges"><rect width="{n}" height="{n}" fill="#fff"/><path d="{path}" fill="#000"/></svg>')
