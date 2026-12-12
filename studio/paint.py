"""Make for the game (stage 1): how a recolour's pictures are painted, and the smaller picture format.

A recipe says how each of a part's textures is coloured (recipe_from reads one strictly):
- a style: "even" (one colour all over, the 0.77 recolour), "streaks" (bands of a second colour falling down the
  hair), "ombre" (one colour fading into the second from top to bottom) or "tips" (the second colour at the ends);
- the colours, and how much of the second ("amount", 5 to 95);
- an optional layer: a picture the page made of the texture (a pattern, a placed picture, paint by hand), its
  see-through parts leaving the colour below. It is painted with the part's own shading kept, so folds and strands
  stay as the game drew them;
- or "keep": that texture's material stays the game's own (a hat's band on a hat hairstyle, say).

Ombré, tips and streaks follow the part's own shape: each texel's height on the Sim and its direction around them
come from the part's meshes (uv_maps), so a fade runs down the hair whatever the texture's layout. Without meshes
(a stand-in in the tests) the texture's rows stand in for height.

The smaller picture format: DXT1 for a texture with nothing see-through, DXT5 for one with (the formats the game's own
textures use, and cc_check.TEXTURE_FORMATS allows), about an eighth and a quarter of 32-bit's size."""
import math
import struct
import zlib

STYLES = ("even", "streaks", "ombre", "tips")
MAX_LAYER = 1024           # a layer's sides: a power of two up to this
MAX_LAYER_BYTES = 6 << 20  # (a 1024 by 1024 picture as PNG is at most about 4 MB)
MAP = 128                  # the side of a texture's height-and-direction map
BANDS = 24                 # streaks: bands round the head, at most one streak in each
FADE = 0.16                # ombré: how much of the height the fade takes
TIP_EDGE = 0.06


class PaintError(Exception):
    """Why a recipe can't be used, in the player's words."""


# ---------------------------------------------------------------- reading a recipe

def _colour(v):
    if isinstance(v, (list, tuple)) and len(v) == 3 and all(type(c) is int and 0 <= c <= 255 for c in v):
        return tuple(v)
    raise PaintError("one of the colours isn't one the tracker can use")


def recipe_from(obj, textures):
    """[recipe per texture] from a request's recipe for a part with `textures` textures: a colour (all of them even
    in it, as 0.77), or {"textures": [...]} with one entry each: "keep" or {"style", "colour", "second", "amount",
    "layer"}. layer: PNG bytes or None (the page's data URL is turned into bytes by the caller). PaintError."""
    if isinstance(obj, (list, tuple)):
        c = _colour(obj)
        return [{"style": "even", "colour": c, "second": c, "amount": 50, "layer": None}] * textures
    if not isinstance(obj, dict) or set(obj) != {"textures"} or not isinstance(obj["textures"], list):
        raise PaintError("the recipe isn't one the tracker reads")
    got = obj["textures"]
    if len(got) != textures:
        raise PaintError("the recipe doesn't cover each of the part's pictures")
    out = []
    for r in got:
        if r == "keep":
            out.append("keep")
            continue
        if not isinstance(r, dict) or not set(r) <= {"style", "colour", "second", "amount", "layer"} or "colour" not in r:
            raise PaintError("the recipe isn't one the tracker reads")
        style = r.get("style", "even")
        if style not in STYLES:
            raise PaintError("that style of colour isn't one the tracker makes")
        colour = _colour(r["colour"])
        second = _colour(r.get("second", colour))
        amount = r.get("amount", 50)
        if type(amount) is not int or not 5 <= amount <= 95:
            raise PaintError("the amount of the second colour must be from 5 to 95")
        layer = r.get("layer")
        if layer is not None:
            if not isinstance(layer, (bytes, bytearray)) or len(layer) > MAX_LAYER_BYTES:
                raise PaintError("the picture on it is too large")
            layer = png_read(bytes(layer))
        out.append({"style": style, "colour": colour, "second": second, "amount": amount, "layer": layer})
    if all(r == "keep" for r in out):
        raise PaintError("every picture is kept as the game's, so there's nothing new to make")
    return out


def recipe_key(recipes):
    """A short, steady text naming a recipe (for the made part's name): the same recipe gives the same text."""
    parts = []
    for r in recipes:
        if r == "keep":
            parts.append("k")
            continue
        layer = r["layer"]
        lk = "%08x" % (zlib.crc32(layer[2]) ^ layer[0] << 16 ^ layer[1]) if layer else "-"
        parts.append("%s:%02x%02x%02x:%02x%02x%02x:%d:%s" % ((r["style"],) + r["colour"] + r["second"] + (r["amount"], lk)))
    return "%06x" % (zlib.crc32("|".join(parts).encode()) & 0xFFFFFF)


def main_colour(recipes):
    """The colour a part is listed under (its hair colour): the first texture's not kept."""
    return next(r["colour"] for r in recipes if r != "keep")


# ---------------------------------------------------------------- a strict PNG reader (the page's own pictures)

def png_read(d):
    """(width, height, RGBA bytes) of an 8-bit RGB or RGBA PNG, not interlaced, sides a power of two up to
    MAX_LAYER, as the page's canvas writes them. PaintError for anything else."""
    bad = PaintError("the picture on it isn't one the tracker reads")
    if d[:8] != b"\x89PNG\r\n\x1a\n":
        raise bad
    o, idat, head = 8, [], None
    while True:
        if o + 12 > len(d):
            raise bad
        n, kind = struct.unpack_from(">I4s", d, o)
        body = d[o + 8:o + 8 + n]
        if len(body) != n or o + 12 + n > len(d) or struct.unpack_from(">I", d, o + 8 + n)[0] != zlib.crc32(kind + body) & 0xFFFFFFFF:
            raise bad
        o += 12 + n
        if kind == b"IHDR":
            if head is not None or n != 13:
                raise bad
            head = struct.unpack(">IIBBBBB", body)
        elif kind == b"IDAT":
            idat.append(body)
        elif kind == b"IEND":
            break
        elif kind[0] & 0x20 == 0:   # (an unknown chunk the reader must understand)
            raise bad
    if head is None:
        raise bad
    w, h, depth, ctype, comp, filt, inter = head
    if depth != 8 or ctype not in (2, 6) or comp or filt or inter:
        raise bad
    for side in (w, h):
        if not 1 <= side <= MAX_LAYER or side & (side - 1):
            raise PaintError("the picture on it must have sides of a power of two up to %d" % MAX_LAYER)
    bpp = 4 if ctype == 6 else 3
    stride = w * bpp
    z = zlib.decompressobj()
    try:
        raw = z.decompress(b"".join(idat), (stride + 1) * h + 1)
    except zlib.error:
        raise bad from None
    if len(raw) != (stride + 1) * h:
        raise bad
    out = bytearray(stride * h)
    prev = bytearray(stride)
    for y in range(h):
        f = raw[y * (stride + 1)]
        line = bytearray(raw[y * (stride + 1) + 1:(y + 1) * (stride + 1)])
        if f == 1:
            for i in range(bpp, stride):
                line[i] = (line[i] + line[i - bpp]) & 255
        elif f == 2:
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 255
        elif f == 3:
            for i in range(stride):
                line[i] = (line[i] + ((line[i - bpp] if i >= bpp else 0) + prev[i]) // 2) & 255
        elif f == 4:
            for i in range(stride):
                a = line[i - bpp] if i >= bpp else 0
                b, c = prev[i], prev[i - bpp] if i >= bpp else 0
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                line[i] = (line[i] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        elif f != 0:
            raise bad
        out[y * stride:(y + 1) * stride] = line
        prev = line
    if bpp == 3:
        rgba = bytearray(w * h * 4)
        rgba[0::4], rgba[1::4], rgba[2::4] = out[0::3], out[1::3], out[2::3]
        rgba[3::4] = b"\xff" * (w * h)
        out = rgba
    return w, h, bytes(out)


# ---------------------------------------------------------------- where each texel is on the Sim

def uv_maps(pieces, textures):
    """{texture index: (heights, across, along)}, each MAP by MAP floats (rows top first) from the part's meshes: pieces is
    [(positions, uvs, triangles, texture index)], positions x, y, z with z up (as the game's meshes have it:
    an adult's hair runs from about 1.5 to 1.9 m). Heights run 0 at the top of what uses that
    picture to 1 at its lowest point; across and along are the sine and cosine of the direction round the vertical
    through the part's middle (kept as a pair so they blend smoothly round the back of the head, where the turn
    wraps). A texel no triangle covers takes its nearest covered neighbour's values. Textures with no triangles are
    left out."""
    pts = [p for pos, _, tris, _ in pieces for t in tris for j in t for p in [pos[j]]]
    if not pts:
        return {}
    cx = sum(p[0] for p in pts) / len(pts)
    cy = sum(p[1] for p in pts) / len(pts)
    out = {}
    for k in range(textures):
        mine = [pos[j][2] for pos, _, tris, tex in pieces if tex == k for t in tris for j in t if j < len(pos)]
        if not mine:
            continue
        top, span = max(mine), max(1e-6, max(mine) - min(mine))   # (each picture its own: a hat's hair from under the hat)
        hs, an, got = [0.0] * (MAP * MAP), [0.0] * (MAP * MAP), bytearray(MAP * MAP)
        for pos, uv, tris, tex in pieces:
            if tex != k:
                continue
            for tri in tris:
                if max(tri) >= len(pos) or max(tri) >= len(uv):
                    continue
                us = [uv[j][0] for j in tri]
                vs = [uv[j][1] for j in tri]
                fu, fv = math.floor(sum(us) / 3), math.floor(sum(vs) / 3)   # (a part tiled past 0-1: its own tile)
                xs = [(u - fu) * MAP for u in us]
                ys = [(v - fv) * MAP for v in vs]
                hv = [(top - pos[j][2]) / span for j in tri]
                av = [math.atan2(pos[j][0] - cx, pos[j][1] - cy) / (2 * math.pi) for j in tri]
                for j in (1, 2):   # (round the back of the head the turn wraps from -0.5 to 0.5: keep it whole)
                    av[j] += round(av[0] - av[j])
                _raster(xs, ys, hv, av, hs, an, got)
        if not any(got):
            continue
        _fill(hs, an, got)
        out[k] = (hs, [math.sin(2 * math.pi * a) for a in an], [math.cos(2 * math.pi * a) for a in an])
    return out


def _raster(xs, ys, hv, av, hs, an, got):
    x0, x1 = max(0, int(math.floor(min(xs)))), min(MAP - 1, int(math.ceil(max(xs))))
    y0, y1 = max(0, int(math.floor(min(ys)))), min(MAP - 1, int(math.ceil(max(ys))))
    (ax, bx, cx), (ay, by, cy) = xs, ys
    den = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
    if abs(den) < 1e-12:
        return
    for py in range(y0, y1 + 1):
        sy = py + 0.5
        for px in range(x0, x1 + 1):
            sx = px + 0.5
            l1 = ((by - cy) * (sx - cx) + (cx - bx) * (sy - cy)) / den
            l2 = ((cy - ay) * (sx - cx) + (ax - cx) * (sy - cy)) / den
            l3 = 1 - l1 - l2
            if l1 < -1e-6 or l2 < -1e-6 or l3 < -1e-6:
                continue
            q = py * MAP + px
            hs[q] = l1 * hv[0] + l2 * hv[1] + l3 * hv[2]
            an[q] = l1 * av[0] + l2 * av[1] + l3 * av[2]
            got[q] = 1
    if not got[min(MAP - 1, max(0, int(sum(ys) / 3))) * MAP + min(MAP - 1, max(0, int(sum(xs) / 3)))]:
        # (a sliver thinner than a texel: its middle at least, so thin strands are never left out)
        px, py = min(MAP - 1, max(0, int(sum(xs) / 3))), min(MAP - 1, max(0, int(sum(ys) / 3)))
        q = py * MAP + px
        hs[q], an[q], got[q] = sum(hv) / 3, sum(av) / 3, 1


def _fill(hs, an, got):
    """Spread covered texels' values into the uncovered ones, nearest first (8 steps, then the mean)."""
    for _ in range(8):
        new = []
        for q in range(MAP * MAP):
            if got[q]:
                continue
            y, x = divmod(q, MAP)
            near = [n for n in (q - MAP if y else -1, q + MAP if y < MAP - 1 else -1, q - 1 if x else -1,
                                q + 1 if x < MAP - 1 else -1) if n >= 0 and got[n]]
            if near:
                new.append((q, sum(hs[n] for n in near) / len(near), sum(an[n] for n in near) / len(near)))
        if not new:
            break
        for q, h, a in new:
            hs[q], an[q], got[q] = h, a, 1
    covered = [q for q in range(MAP * MAP) if got[q]]
    mh = sum(hs[q] for q in covered) / len(covered)
    for q in range(MAP * MAP):
        if not got[q]:
            hs[q], an[q] = mh, 0.0


def rows_map():
    """The stand-in map without meshes: height down the texture's rows, direction across its columns."""
    hs = [(q // MAP + 0.5) / MAP for q in range(MAP * MAP)]
    an = [2 * math.pi * (q % MAP + 0.5) / MAP for q in range(MAP * MAP)]
    return hs, [math.sin(a) for a in an], [math.cos(a) for a in an]


# ---------------------------------------------------------------- the second colour's share of each texel

def _smooth(e0, e1, x):
    t = min(1.0, max(0.0, (x - e0) / (e1 - e0)))
    return t * t * (3 - 2 * t)


def _band(n, k):
    """Steady random number k (0-1) for streak band n: the same on every run."""
    return (zlib.crc32(b"band%d.%d" % (n, k)) & 0xFFFF) / 65535.0


def second_share(recipe, the_map, width, height):
    """width by height floats (rows top first): how much of the second colour each texel takes; None for "even"."""
    style, amount = recipe["style"], recipe["amount"] / 100.0
    if style == "even":
        return None
    hs = upscale(the_map[0], width, height)
    if style == "ombre":   # (amount: where the fade's middle sits, from the top)
        return [_smooth(amount - FADE, amount + FADE, h) for h in hs]
    if style == "tips":    # (amount: how much of the length the tips take)
        edge = 1.0 - amount
        return [_smooth(edge - TIP_EDGE, edge + TIP_EDGE, h) for h in hs]
    # streaks: up to one in each of BANDS bands round the head (a quarter of the bands have none), each at its own
    # place in its band and its own thickness about amount of the band (steady from run to run), soft at its sides
    # and wandering a little as it falls
    bands = [(0.3 + 0.4 * _band(n, 1), min(0.47, amount * (0.35 + 1.3 * _band(n, 2)) / 2) if _band(n, 3) >= 0.25 else -1.0)
             for n in range(BANDS)]
    out = []
    for h, sn, cs in zip(hs, upscale(the_map[1], width, height), upscale(the_map[2], width, height)):
        x = (math.atan2(sn, cs) / (2 * math.pi)) % 1.0 * BANDS + 0.3 * math.sin(h * 6.0)
        n = int(math.floor(x))
        mid, half = bands[n % BANDS]
        out.append(0.0 if half < 0 else 1.0 - _smooth(half - 0.06, half + 0.06, abs(x - n - mid)))
    return out


def _sample(m, x, y, w, h):
    """A map's value at texel (x, y) of a w by h texture (bilinear)."""
    fx, fy = (x + 0.5) * MAP / w - 0.5, (y + 0.5) * MAP / h - 0.5
    x0, y0 = int(math.floor(fx)), int(math.floor(fy))
    tx, ty = fx - x0, fy - y0
    x0c, x1c = min(MAP - 1, max(0, x0)), min(MAP - 1, max(0, x0 + 1))
    y0c, y1c = min(MAP - 1, max(0, y0)), min(MAP - 1, max(0, y0 + 1))
    a, b = m[y0c * MAP + x0c], m[y0c * MAP + x1c]
    c, d = m[y1c * MAP + x0c], m[y1c * MAP + x1c]
    return (a * (1 - tx) + b * tx) * (1 - ty) + (c * (1 - tx) + d * tx) * ty


def upscale(m, w, h):
    """A MAP by MAP map at a w by h texture's size, rows top first."""
    if w == MAP and h == MAP:
        return m
    return [_sample(m, x, y, w, h) for y in range(h) for x in range(w)]


# ---------------------------------------------------------------- painting a texture

_LIN = [(c / 255.0) / 12.92 if c / 255.0 <= 0.04045 else ((c / 255.0 + 0.055) / 1.055) ** 2.4 for c in range(256)]
_ENC_STEPS = 4096
_ENC = [max(0, min(255, round(255 * (12.92 * v if v <= 0.0031308 else 1.055 * v ** (1 / 2.4) - 0.055))))
        for v in (k / _ENC_STEPS for k in range(_ENC_STEPS + 1))]


def _mean_light(rgba):
    """The mean light (linear) of a texture's solid texels, from a sample of at most 4,096: the layer's shading is each texel's light against it."""
    n = len(rgba) // 4
    step = max(1, n // 4096)
    ys = []
    for k in range(0, n, step):
        p = rgba[4 * k:4 * k + 4]
        if p[3] >= 128:
            ys.append(0.2126 * _LIN[p[0]] + 0.7152 * _LIN[p[1]] + 0.0722 * _LIN[p[2]])
    mean = (sum(ys) / len(ys)) if ys else 0.0
    return mean


def layer_at(layer, w, h):
    """A layer's RGBA at a w by h texture's size (nearest texel: a layer is made at the texture's size or a power of
    two either side)."""
    lw, lh, px = layer
    if (lw, lh) == (w, h):
        return px
    out = bytearray(w * h * 4)
    for y in range(h):
        sy = y * lh // h
        for x in range(w):
            s = 4 * (sy * lw + x * lw // w)
            out[4 * (y * w + x):4 * (y * w + x) + 4] = px[s:s + 4]
    return bytes(out)


def paint(width, height, rgba, recipe, the_map, recolour_pixels):
    """The texture painted by one texture's recipe (not "keep"): the colours as recolour_pixels moves a texture to a
    colour (recolour.recolour_pixels, lightness scaled and colour shifted), the second colour where the style puts
    it, then the layer, shaded by the texture's own light and dark. Transparency stays the game's."""
    first, _ = recolour_pixels(width, height, rgba, recipe["colour"])
    out = bytearray(first)
    if recipe["style"] != "even" and recipe["second"] != recipe["colour"]:
        other, _ = recolour_pixels(width, height, rgba, recipe["second"])
        for q, s in enumerate(second_share(recipe, the_map, width, height)):
            if s <= 0.0:
                continue
            k = 4 * q
            if s >= 1.0:
                out[k:k + 3] = other[k:k + 3]
            else:
                for j in range(3):
                    out[k + j] = round(first[k + j] * (1 - s) + other[k + j] * s)
    if recipe["layer"]:
        lay = layer_at(recipe["layer"], width, height)
        mean = _mean_light(rgba)
        memo = {}
        for q in range(width * height):
            k = 4 * q
            a = lay[k + 3]
            if not a:
                continue
            c = rgba[k:k + 3]
            f = memo.get(c)
            if f is None:
                y = 0.2126 * _LIN[c[0]] + 0.7152 * _LIN[c[1]] + 0.0722 * _LIN[c[2]]
                f = memo[c] = min(1.8, max(0.3, y / mean)) if mean > 1e-4 else 1.0
            t = a / 255.0
            for j in range(3):
                v = _ENC[min(_ENC_STEPS, int(_LIN[lay[k + j]] * f * _ENC_STEPS + 0.5))]
                out[k + j] = round(out[k + j] * (1 - t) + v * t)
    return bytes(out)


# ---------------------------------------------------------------- the smaller picture format (DXT)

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
