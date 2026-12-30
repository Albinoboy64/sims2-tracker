"""Make for the game (E16): the garments in one picture. The game draws a full outfit, its top, its shorts and its shoes, as one
picture, so one colour used to tint them all. areas_of finds the pieces by their colour in the picture and how high up the Sim each part of it is worn
(a white shirt and white shoes are the same colour, but nothing between them is white), and paint_areas gives each its own colour
or leaves it as the game has it.

An area is {"lab": its colour (L*, a*, b*), "from", "to": how far down the outfit it reaches (0 its top, 1 its lowest point)}; the ones a
recipe carries have "colour" too, (r, g, b) or None for the game's own. Every pixel goes to the area nearest it, so the small picture
on the page and the full one in the game are divided the same way."""
import math

MOST = 6            # areas a picture is divided into
SEEDS = 7           # colours looked for before the like ones are put together
ALIKE = 18.0        # colours nearer than this are one (L* counts half: a fold is darker, not another garment)
GAP = 0.11          # a colour not worn anywhere in this much of the outfit's height is two garments
LEAST = 0.035       # an area smaller than this share of what shows joins the nearest other
AWAY = 90.0         # what being outside an area's heights costs, in colour distance for the outfit's whole height
SAMPLE = 6000
WAIST = (0.30, 0.45)   # what's above the first is a whole outfit's top, below the second its bottom
MEET, CHANGE, BELT = (0.12, 0.22, 0.47, 0.62), 6.0, 0.32   # (waist_of: the heights read, and those it can be between)
APART = 12.0        # (1575) a colour whose top and bottom are this far apart is two garments (a dark top, dark jeans: 17; a dress's: 0 to 6)
BOTH = 0.12         # and this much of the picture, or more, is each
BOOTS, BOOT, EDGE = (0.44, 0.95), 4.5, 0.08   # (2339) a bottom's shoes: where they can start, how different in colour, and how near the join that's seen
SHEER, PALE = 150, 32.0   # (2335) as see-through as this or more, and no stronger a colour, is tights or a shadow painted on the skin


def _far(p, q):
    return math.sqrt((0.5 * (p[0] - q[0])) ** 2 + (p[1] - q[1]) ** 2 + (p[2] - q[2]) ** 2)


def on_skin(width, height, rgba, lab):
    """(2335) A byte for each pixel, 1 where the picture is tights or a shadow on the skin (a wide see-through part; a garment's soft edge is
    narrow), which stay as the game has them, or None without any. (Looked at on 27 of the game's outfits: none had see-through cloth there, but
    one pair of red nylons, which their colour tells apart.)"""
    alpha = bytes(rgba[3::4])
    band = alpha.translate(bytes(1 if 0 < a <= SHEER else 0 for a in range(256)))
    show = len(alpha) - alpha.count(0)
    if band.count(1) < 0.03 * show or sum(alpha.count(a) for a in range(200, 256)) < 0.2 * show:   # (nearly all see-through: that's the garment)
        return None
    reach, b = 2 + width // 256, int.from_bytes(band, "little")
    core = b & b << 8 * reach & b >> 8 * reach & b << 8 * reach * width & b >> 8 * reach * width
    for step in (8, 8 * width):
        grown = core
        for n in range(1, reach + 1):
            grown |= core << step * n | core >> step * n
        core = grown & b
    out = bytearray(core.to_bytes(len(band) + 1, "little")[:len(band)])
    memo, k = {}, out.find(1)
    while k >= 0:
        c = bytes(rgba[4 * k:4 * k + 3])
        if c not in memo:
            _, p, q = lab(c)
            memo[c] = p * p + q * q < PALE * PALE
        if not memo[c]:
            out[k] = 0
        k = out.find(1, k + 1)
    return bytes(out) if any(out) else None


def _height(hs, side, x, y, w, h):
    return hs[min(side - 1, y * side // h) * side + min(side - 1, x * side // w)]


def _points(width, height, rgba, hs, side, lab):
    """[(L*a*b*, height)] of a steady sample of the pixels that show."""
    step = max(1, int(math.sqrt(width * height / SAMPLE)))
    out, memo, skin = [], {}, on_skin(width, height, rgba, lab)
    for y in range(step // 2, height, step):
        for x in range(step // 2, width, step):
            k = 4 * (y * width + x)
            if rgba[k + 3] >= 128 and not (skin and skin[k // 4]):
                c = rgba[k:k + 3]
                if c not in memo:
                    memo[c] = lab(c)
                out.append((memo[c], _height(hs, side, x, y, width, height)))
    return out


def _mean(ps):
    return tuple(sum(p[0][j] for p in ps) / len(ps) for j in range(3))


def areas_of(width, height, rgba, hs, lab, piece=8):
    """The areas of a garment's picture, most of it first: [{"lab", "from", "to", "share", "worn"}]; [] when it's all one. "worn" is the
    heights the middle half of it lies between and "above" how much of the picture it is above the waist, for where(). piece: 4 a top, 8 a whole outfit,
    16 a bottom."""
    side = int(math.sqrt(len(hs)))
    ps = _points(width, height, rgba, hs, side, lab)
    if len(ps) < 50:
        return []
    # the colours: seeds as far apart as they come, moved to the middle of their own pixels a few times
    seeds = [_mean(ps)]
    near = [_far(p[0], seeds[0]) for p in ps]
    while len(seeds) < SEEDS:
        # (the farthest twentieth's nearest: a handful of odd pixels isn't a colour)
        order = sorted(range(len(ps)), key=lambda i: near[i])
        i = order[int(len(order) * 0.97)]
        if near[i] < ALIKE:
            break
        seeds.append(ps[i][0])
        near = [min(n, _far(p[0], seeds[-1])) for n, p in zip(near, ps)]
    groups = []
    for _ in range(8):
        groups = [[] for _ in seeds]
        for p in ps:
            groups[min(range(len(seeds)), key=lambda j: _far(p[0], seeds[j]))].append(p)
        groups = [g for g in groups if g]
        seeds = [_mean(g) for g in groups]
    while len(groups) > 1:   # (like ones together, nearest first)
        d, a, b = min((_far(seeds[a], seeds[b]), a, b) for a in range(len(groups)) for b in range(a))
        if d >= ALIKE:
            break
        groups[b] += groups.pop(a)
        seeds.pop(a)
        seeds[b] = _mean(groups[b])
    # each colour divided where none of it is worn for GAP of the height
    parts = []
    for g in [h for g in groups for h in (_at_waist(g, BOTH * len(ps)) if piece == 8 else [g])]:
        g.sort(key=lambda p: p[1])
        cut = [0] + [i for i in range(1, len(g)) if g[i][1] - g[i - 1][1] > GAP] + [len(g)]
        parts += [g[a:b] for a, b in zip(cut, cut[1:])]
    def far(g, o):
        a, b = _span(g), _span(o)
        return _far(_mean(g), _mean(o)) + AWAY * max(0.0, a[0] - b[1], b[0] - a[1])
    while len(parts) > 1:
        small = min(parts, key=len)
        if len(small) >= LEAST * len(ps) and len(parts) <= MOST:
            break
        parts.remove(small)
        min(parts, key=lambda o: far(small, o)).extend(small)
    if len(parts) == 1 and piece == 16:
        parts = _at_boots(parts[0], 2 * LEAST * len(ps))
    if len(parts) < 2:
        return []
    return [{"lab": [round(v, 1) for v in _mean(g)], "from": round(_span(g)[0], 3), "to": round(_span(g)[1], 3), "share": round(len(g) / len(ps), 3), "worn": _middle(g),
             "above": round(sum(p[1] < WAIST[0] for p in g) / len(ps), 3)}
            for g in sorted(parts, key=len, reverse=True)]


def _at_waist(g, least):
    """(1575) A colour as the one or two garments it is: a top and a bottom near enough in colour to be taken for one."""
    up, down = [p for p in g if p[1] < WAIST[0]], [p for p in g if p[1] > WAIST[1]]
    if len(up) < least or len(down) < least:
        return [g]
    top, bottom, (a, b) = _mean(up), _mean(down), WAIST
    if _far(top, bottom) < APART:
        return [g]
    first = [_far(p[0], top) + AWAY * max(0.0, p[1] - a) <= _far(p[0], bottom) + AWAY * max(0.0, b - p[1]) for p in g]
    return [[p for p, t in zip(g, first) if t], [p for p, t in zip(g, first) if not t]]


def _at_boots(g, least):
    """(2339) A bottom all of one colour as the one or two garments it is: black trousers and dark brown boots are near enough to be taken for one."""
    g = sorted(g, key=lambda p: p[1])
    total, up, best, i = [sum(p[0][j] for p in g) for j in range(3)], [0.0] * 3, (0.0, None), 0
    for step in range(int(BOOTS[0] * 64), int(BOOTS[1] * 64) + 1):
        while i < len(g) and g[i][1] < step / 64:
            up = [u + v for u, v in zip(up, g[i][0])]
            i += 1
        if min(i, len(g) - i) < max(least, 20):
            continue
        d = _far([u / i for u in up], [(t - u) / (len(g) - i) for t, u in zip(total, up)])
        if d >= BOOT and i * (len(g) - i) * d * d > best[0]:
            near = [[p for p in part if abs(p[1] - step / 64) < EDGE] for part in (g[:i], g[i:])]
            if all(near) and _far(_mean(near[0]), _mean(near[1])) > 0.6 * d:   # (a join, not a leg getting darker as it goes down)
                best = (i * (len(g) - i) * d * d, i)
    return [g[:best[1]], g[best[1]:]] if best[1] else [g]


def _span(g):
    """The heights nearly all of an area lies between."""
    hs = sorted(p[1] for p in g)
    return hs[int(0.02 * len(hs))], hs[min(len(hs) - 1, int(0.98 * len(hs)))]


def waist_of(width, height, rgba, hs, lab):
    """(P1) How far down a full outfit its top meets its bottom, 0 to 1, for giving each a colour of its own: where the body and the hips are
    furthest apart in colour, each taken as a whole (a belt or a pocket isn't the waist), or a belt's height when they're all one."""
    ps = sorted((p for p in _points(width, height, rgba, hs, int(math.sqrt(len(hs))), lab) if MEET[0] < p[1] < MEET[3]), key=lambda p: p[1])
    total, up, best, i = [sum(p[0][j] for p in ps) for j in range(3)], [0.0] * 3, (0.0, BELT), 0
    for step in range(int(MEET[1] * 64), int(MEET[2] * 64) + 1):
        while i < len(ps) and ps[i][1] < step / 64:
            up = [u + v for u, v in zip(up, ps[i][0])]
            i += 1
        if min(i, len(ps) - i) < 30:
            continue
        d = _far([u / i for u in up], [(t - u) / (len(ps) - i) for t, u in zip(total, up)])
        if d >= CHANGE and i * (len(ps) - i) * d * d > best[0]:
            best = (i * (len(ps) - i) * d * d, round(step / 64, 3))
    return best[1]


def _middle(g):
    """The heights the middle half of an area lies between."""
    hs = sorted(p[1] for p in g)
    return round(hs[len(hs) // 4], 3), round(hs[len(hs) * 3 // 4], 3)


def where(area, piece=8):
    """Which part of the outfit an area is, in a word or two, by where the middle half of it is worn (1285: shorts whose dark blue is in the
    shirt's stripes too aren't the top half, nor are shoes with a buckle's colour higher up the bottom). The waist is a third of the way down.
    A top or a bottom on its own (piece 4 or 16; 1582) has an upper and a lower part instead, and only a bottom has shoes in its picture."""
    a, b = area["worn"]
    if a >= 0.85 and piece != 4:
        return "Feet"
    if piece != 8:
        return "Upper part" if b <= 0.5 else "Lower part" if a >= 0.35 else "All over"
    if a >= 0.3:
        return "Bottom half" if area.get("above", 0) < BOTH else "Top and bottom"
    return "All over" if b >= 0.6 else "Top and bottom" if b > 0.42 else "Top half"


def checked(v):
    """A recipe's areas as recipe_from takes them, or None when they aren't ones the tracker reads."""
    if not isinstance(v, list) or not 2 <= len(v) <= MOST:
        return None
    out = []
    for a in v:
        if not isinstance(a, dict) or set(a) != {"lab", "from", "to", "colour"}:
            return None
        nums = a["lab"] if isinstance(a["lab"], list) else []
        if len(nums) != 3 or any(type(x) not in (int, float) or not -200 <= x <= 200 for x in nums + [a["from"], a["to"]]):
            return None
        c = a["colour"]
        if c is not None and not (isinstance(c, (list, tuple)) and len(c) == 3 and all(type(x) is int and 0 <= x <= 255 for x in c)):
            return None
        out.append({"lab": tuple(float(x) for x in nums), "from": float(a["from"]), "to": float(a["to"]), "colour": tuple(c) if c is not None else None})
    return out


def paint_areas(width, height, rgba, areas, hs, lab, recolour_pixels):
    """The picture with each area in its own colour: the area's own light and dark kept (recolour.recolour_pixels, on its pixels alone),
    and the ones without a colour as they are."""
    side = int(math.sqrt(len(hs)))
    memo, labs = {}, {}
    mine = [bytearray() for _ in areas]
    at = [[] for _ in areas]
    # (a pixel's height in 64 steps: enough to tell a cuff from a shoe, and each colour is looked up once at each)
    for y in range(height):
        row = min(side - 1, y * side // height) * side
        for x in range(width):
            k = 4 * (y * width + x)
            if not rgba[k + 3]:
                continue
            c = rgba[k:k + 3]
            hb = int(hs[row + min(side - 1, x * side // width)] * 64)
            n = memo.get((c, hb))
            if n is None:
                p = labs.get(c)
                if p is None:
                    p = labs[c] = lab(c)
                f = hb / 64
                n = memo[(c, hb)] = min(range(len(areas)), key=lambda j: _far(p, areas[j]["lab"]) + AWAY * max(0.0, areas[j]["from"] - f, f - areas[j]["to"]))
            if areas[n]["colour"] is not None:
                mine[n] += rgba[k:k + 4]
                at[n].append(k)
    out = bytearray(rgba)
    for a, px, ks in zip(areas, mine, at):
        if ks:
            new, _ = recolour_pixels(len(ks), 1, bytes(px), a["colour"])
            for i, k in enumerate(ks):
                out[k:k + 3] = new[4 * i:4 * i + 3]
    return bytes(out)
