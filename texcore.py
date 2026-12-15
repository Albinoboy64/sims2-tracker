"""Textures in the game's own formats, for everything the tracker writes or rewrites (end-of-work plan, phase 4c).

Moved here from Studio (studio/paint.py's DXT encoder and studio/recolour.py's mip levels) so the core checks and
texshrink.py can make textures without Studio; Studio imports them from here, and the writer fingerprints
(tests/test_writer_prints.py) prove its output is unchanged.

- mip_levels: every size of a picture, each half the last, as the game stores them (smallest first).
- dxt / dxt_levels: the smaller picture format, DXT1 for a texture with nothing see-through, DXT5 for one with.
- resize: a picture made a new size (each output texel the average of the source texels it covers), for textures
  of odd sizes made a power of two, so the player's Material Detail can shrink them (research r9).
"""
import struct


def mip_levels(width, height, rgba):
    """Every size of a texture, smallest first, each half the last (2 by 2 averaged), as BGRA (the game's 32-bit
    order)."""
    levels = [(width, height, rgba)]
    while width > 1 or height > 1:
        nw, nh = max(1, width // 2), max(1, height // 2)
        src = levels[-1][2]
        out = bytearray(nw * nh * 4)
        for y in range(nh):
            for x in range(nw):
                xs = (2 * x, min(width - 1, 2 * x + 1)) if width > 1 else (0, 0)
                ys = (2 * y, min(height - 1, 2 * y + 1)) if height > 1 else (0, 0)
                q = 4 * (y * nw + x)
                for j in range(4):
                    out[q + j] = sum(src[4 * (yy * width + xx) + j] for yy in ys for xx in xs) // 4
        levels.append((nw, nh, bytes(out)))
        width, height = nw, nh
    bgra = []
    for lw, lh, px in reversed(levels):
        b = bytearray(px)
        b[0::4], b[2::4] = px[2::4], px[0::4]
        bgra.append(bytes(b))
    return bgra


def _565(c):
    return (c[0] * 31 + 127) // 255 << 11 | (c[1] * 63 + 127) // 255 << 5 | (c[2] * 31 + 127) // 255


def _from565(v):
    r, g, b = v >> 11 & 31, v >> 5 & 63, v & 31
    return (r << 3 | r >> 2, g << 2 | g >> 4, b << 3 | b >> 2)


def _colour_block(px):
    """8 bytes of DXT colour for 16 RGB(A) texels (four-colour mode: c0 > c1, so no texel is cut out)."""
    n = len(px)
    mr, mg, mb = (sum(p[j] for p in px) / n for j in range(3))
    # the line through the colours: the covariance's main direction (a few power steps)
    cov = [[0.0] * 3 for _ in range(3)]
    for p in px:
        d = (p[0] - mr, p[1] - mg, p[2] - mb)
        for i in range(3):
            for j in range(3):
                cov[i][j] += d[i] * d[j]
    v = [1.0, 1.0, 1.0]
    for _ in range(6):
        v = [sum(cov[i][j] * v[j] for j in range(3)) for i in range(3)]
        m = max(abs(x) for x in v)
        if m < 1e-9:
            v = [1.0, 1.0, 1.0]
            break
        v = [x / m for x in v]
    proj = [(p[0] - mr) * v[0] + (p[1] - mg) * v[1] + (p[2] - mb) * v[2] for p in px]
    lo, hi = px[proj.index(min(proj))], px[proj.index(max(proj))]
    best = _fit(px, _565(hi), _565(lo))
    if best[3] <= 48 * len(px):   # (close already, about 4 a channel: most blocks of a real texture)
        return struct.pack("<HHI", *best[:3])
    # then the two end colours that best fit the texels' choices (least squares), kept if they do better
    weights = (1.0, 0.0, 2 / 3, 1 / 3)
    ws = [weights[best[2] >> 2 * k & 3] for k in range(len(px))]
    a2 = sum(x * x for x in ws)
    b2 = sum((1 - x) * (1 - x) for x in ws)
    ab = sum(x * (1 - x) for x in ws)
    det = a2 * b2 - ab * ab
    if abs(det) > 1e-9:
        ends = []
        for j in range(3):
            ax = sum(x * p[j] for x, p in zip(ws, px))
            bx = sum((1 - x) * p[j] for x, p in zip(ws, px))
            ends.append((min(255, max(0, round((ax * b2 - bx * ab) / det))), min(255, max(0, round((bx * a2 - ax * ab) / det)))))
        again = _fit(px, _565(tuple(e[0] for e in ends)), _565(tuple(e[1] for e in ends)))
        if again[3] < best[3]:
            best = again
    return struct.pack("<HHI", *best[:3])


def _fit(px, c0, c1):
    """(c0, c1, index bits, squared error) of the texels on the line between two 565 colours, c0 > c1 (so no texel
    is cut out: four-colour mode)."""
    if c0 < c1:
        c0, c1 = c1, c0
    if c0 == c1:   # (one colour: every texel takes c0; c1 a step below so four-colour mode holds)
        if c0 == 0:
            c0, c1, bits = 1, 0, 0x55555555
        else:
            c1, bits = c0 - 1, 0
        pal = _from565(c0 if bits == 0 else c1)
        return c0, c1, bits, sum((p[0] - pal[0]) ** 2 + (p[1] - pal[1]) ** 2 + (p[2] - pal[2]) ** 2 for p in px)
    a, b = _from565(c0), _from565(c1)
    pal = [a, b, tuple((2 * x + y) // 3 for x, y in zip(a, b)), tuple((x + 2 * y) // 3 for x, y in zip(a, b))]
    bits = err = 0
    for k, p in enumerate(px):
        d = [(p[0] - c[0]) ** 2 + (p[1] - c[1]) ** 2 + (p[2] - c[2]) ** 2 for c in pal]
        i = d.index(min(d))
        bits |= i << 2 * k
        err += d[i]
    return c0, c1, bits, err


def _alpha_block(al):
    """8 bytes of DXT5 alpha for 16 texels (eight-step mode, a0 > a1)."""
    a0, a1 = max(al), min(al)
    if a0 == a1:
        return bytes((a0, a1)) + b"\0" * 6
    pal = [a0, a1] + [((6 - k) * a0 + (k + 1) * a1) // 7 for k in range(6)]
    bits = 0
    for k, a in enumerate(al):
        bits |= min(range(8), key=lambda i: abs(a - pal[i])) << 3 * k
    return bytes((a0, a1)) + bits.to_bytes(6, "little")


def dxt(width, height, bgra, see_through):
    """One level (the game's BGRA order, as mip_levels gives) as DXT5 if see_through else DXT1."""
    out = bytearray()
    memo = {}
    for by in range(0, height, 4):
        for bx in range(0, width, 4):
            px = []
            for k in range(16):
                x, y = min(width - 1, bx + (k & 3)), min(height - 1, by + (k >> 2))
                q = 4 * (y * width + x)
                px.append((bgra[q + 2], bgra[q + 1], bgra[q], bgra[q + 3]))
            key = tuple(px) if see_through else tuple(p[:3] for p in px)
            got = memo.get(key)
            if got is None:
                got = _colour_block(px)
                if see_through:
                    got = _alpha_block([p[3] for p in px]) + got
                if len(memo) < 200000:
                    memo[key] = got
            out += got
    return bytes(out)


def see_through(bgra):
    """Whether any texel isn't solid."""
    return bgra[3::4].count(255) != len(bgra) // 4


def dxt_levels(width, height, levels):
    """(format, levels) for the smaller picture format: levels smallest first as mip_levels gives them."""
    clear = see_through(levels[-1])
    fmt = 8 if clear else 4
    out = []
    n = len(levels)
    for k, lv in enumerate(levels):
        lw, lh = max(1, width >> (n - 1 - k)), max(1, height >> (n - 1 - k))
        out.append(dxt(lw, lh, lv, clear))
    return fmt, out



def power_of_two(n):
    """Whether n is 1, 2, 4, 8..."""
    return n >= 1 and n & (n - 1) == 0


def nearest_power_of_two(n, most=1024):
    """The power of two closest to n (by ratio; a tie goes up), at most `most`: 1000 gives 1024, 700 gives 512."""
    p = 1
    while p * 2 <= n:
        p *= 2
    up = p * 2
    best = up if up <= most and up / n <= n / p else p
    return max(1, min(most, best))


def resize(width, height, rgba, new_width, new_height):
    """A picture of 4 bytes a texel (any channel order, kept) made new_width by new_height: each new texel is the
    average of the source area it covers (each source texel weighted by how much of it is covered), so shrinking
    keeps fine detail as an average and growing repeats texels smoothly enough for a texture."""
    if (width, height) == (new_width, new_height):
        return bytes(rgba)
    if len(rgba) != width * height * 4 or new_width < 1 or new_height < 1:
        raise ValueError("the picture's size doesn't match its bytes")

    def spans(n, m):   # for each of m new texels: [(source texel, weight)], weights adding up to 1
        out, scale = [], n / m
        for k in range(m):
            a, b = k * scale, (k + 1) * scale
            row, j = [], int(a)
            while j < n and j < b:
                w = min(b, j + 1) - max(a, j)
                if w > 1e-9:
                    row.append((j, w / scale))
                j += 1
            out.append(row)
        return out
    xs, ys = spans(width, new_width), spans(height, new_height)
    rows = []   # first across, every source row
    for y in range(height):
        src = rgba[4 * y * width:4 * (y + 1) * width]
        line = bytearray(new_width * 4)
        for x, sp in enumerate(xs):
            for c in range(4):
                line[4 * x + c] = min(255, int(sum(src[4 * j + c] * w for j, w in sp) + 0.5))
        rows.append(line)
    out = bytearray(new_width * new_height * 4)
    for y, sp in enumerate(ys):
        for x in range(new_width * 4):
            out[y * new_width * 4 + x] = min(255, int(sum(rows[j][x] * w for j, w in sp) + 0.5))
    return bytes(out)
