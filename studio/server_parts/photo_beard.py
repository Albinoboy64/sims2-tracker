# Sims 2 Tracker Studio's server: a photo Sim's facial hair in the photo's own outline (P2, 30 Dec 2026).
# One part of studio_server.py, run in its namespace (see SERVER_PARTS there).
#
# The page reads which parts of the face have hair, how thickly and in what colour (web/scene/beard_match.js) and keeps only that with the photo
# Sim ("fhair"), beside the nearest of the game's own ("beard", as before). Painted here, hair by hair, where the game's own facial hair lies on
# the head's texture; none of the game's artwork is used. Flat on the face, as most of the game's is.

FHAIR_PARTS = ("m", "c", "l", "h", "j", "k", "u")   # moustache, sides of the mouth, under the lip, chin, jaw and sideburns, lower and upper cheek
FHAIR_SIZE = 512   # (the side of the game's own facial hair pictures)
# Where each part lies on one side of the face: x from the middle, y down, in texture widths (the game's beards end at about 0.40 and 0.91)
FHAIR_AT = {
    "m": ((0, .603), (.05, .597), (.10, .614), (.145, .652), (.172, .70), (.137, .705), (.11, .667), (.06, .647), (0, .643)),
    "c": ((.134, .685), (.172, .69), (.174, .80), (.155, .835), (.12, .83), (.136, .79)),
    "l": ((0, .768), (.026, .77), (.034, .79), (.06, .816), (0, .82)),
    "h": ((0, .808), (.06, .805), (.13, .81), (.17, .79), (.19, .865), (.12, .897), (0, .904)),
    "j": ((.15, .80), (.20, .775), (.285, .725), (.33, .675), (.36, .61), (.374, .50), (.383, .33), (.400, .33), (.397, .50), (.39, .62), (.378, .70), (.33, .785), (.25, .845), (.17, .882), (.12, .895)),
    "k": ((.16, .73), (.22, .705), (.31, .665), (.37, .62), (.37, .70), (.30, .76), (.20, .805), (.16, .82)),
    "u": ((.175, .715), (.24, .655), (.32, .60), (.372, .55), (.375, .64), (.32, .675), (.22, .715))}
# Into the game as a new facial hair item, a copy of one the game sells with this picture in place of its own (studio/makeup.py), worn by the
# saved Sim. Seen listed and worn on the Legacy copy, 31 Dec 2026; off until the owner's yes. Until then they go in with the game's nearest.
FHAIR_IN_GAME = False


def _photo_fhair(v):
    """A photo Sim's own facial hair, checked: {"rgb": "#rrggbb", part: how thick (0 to 1), ...}, only the parts that have some."""
    if not isinstance(v, dict) or set(v) - {"rgb", *FHAIR_PARTS} or not isinstance(v.get("rgb"), str) or not re.fullmatch(r"#[0-9a-f]{6}", v["rgb"]):
        raise Bad("that photo Sim is damaged")
    parts = {k: n for k in FHAIR_PARTS if k in v and (n := round(_num(v[k], 0, 1), 2)) >= 0.05}
    return {"rgb": v["rgb"], **parts} if parts else None


def _fhair_grid(part, n, d=1.0):
    """[d inside a part's shape, 0 outside] over one side of the face, as _fhair_thick's."""
    shape, grid = FHAIR_AT[part], [0.0] * (n * n)
    for y in range(n):
        fy = (y + 0.5) / n
        cross = sorted(xa + (fy - ya) * (xb - xa) / (yb - ya) for (xa, ya), (xb, yb) in zip(shape, shape[1:] + shape[:1]) if (ya > fy) != (yb > fy))
        for a, b in zip(cross[::2], cross[1::2]):
            for x in range(max(0, math.ceil(a * 2 * n - 0.5)), min(n, math.ceil(b * 2 * n - 0.5))):
                grid[y * n + x] = d
    return grid


def _fhair_thick(fhair, n):
    """[thickness] over one side of the face, n by n over x 0-0.5 and y 0-1 of the texture: each part's shape with a soft edge."""
    out = [0.0] * (n * n)
    for part in FHAIR_PARTS:
        d = fhair.get(part)
        if not d:
            continue
        grid = _fhair_grid(part, n, d)
        if part in "ku" and not fhair.get("j"):   # (2338: the cheeks' hair reaches down over the jaw line, which is bare here)
            grid = [0.0 if e else g for g, e in zip(grid, _fhair_grid("j", n))]
        for i, g in enumerate(grid):
            if g > out[i]:
                out[i] = g
    for _ in range(2):   # (the edges, where hair thins out; the middle of the face is its own mirror)
        for sx, sy in ((1, 0), (0, 1)):
            was = out[:]
            for y in range(n):
                for x in range(n):
                    a, b = was[max(0, y - sy) * n + max(0, x - sx)], was[min(n - 1, y + sy) * n + min(n - 1, x + sx)]
                    out[y * n + x] = (a + 2 * was[y * n + x] + b) / 4
    return out


def fhair_picture(fhair, size=FHAIR_SIZE):
    """(size, size, RGBA) of a photo Sim's own facial hair. The same facial hair always gives the same picture."""
    import random
    n, rnd = 128, random.Random(json.dumps(fhair, sort_keys=True))
    thick, base = _fhair_thick(fhair, n), [int(fhair["rgb"][i:i + 2], 16) for i in (1, 3, 5)]
    px, al = [0.0] * (3 * size * size), [0.0] * (size * size)

    def at(x, y):   # (between the grid's places, x from the middle)
        fx, fy = min(n - 1.001, max(0, abs(x) * 2 * n - 0.5)), min(n - 1.001, max(0, y * n - 0.5))
        i, j = int(fx), int(fy)
        a, b, o = fx - i, fy - j, j * n + i
        return (thick[o] * (1 - a) + thick[o + 1] * a) * (1 - b) + (thick[o + n] * (1 - a) + thick[o + n + 1] * a) * b

    def lay(x, y, rgb, a):
        if 0 <= x < size and 0 <= y < size and a > 0:
            o = y * size + x
            keep = 1 - a
            for k in range(3):
                px[3 * o + k] = rgb[k] * a + px[3 * o + k] * keep
            al[o] = a + al[o] * keep
    grow = (size / FHAIR_SIZE) ** 2
    for y in range(int(0.32 * size), int(0.92 * size)):   # (the skin showing through less where it's thick)
        for x in range(int(0.08 * size), int(0.92 * size)):
            d = at((x + 0.5) / size - 0.5, (y + 0.5) / size)
            if d > 0.05:
                lay(x, y, [v * 0.72 for v in base], 0.30 * d + 0.62 * max(0.0, d - 0.5) / 0.5)
    for _ in range(int(26000 * grow)):
        x, y = rnd.uniform(-0.42, 0.42), rnd.uniform(0.32, 0.92)
        d = at(x, y)
        if d < 0.06 or rnd.random() > 0.35 + 0.65 * d:
            continue
        side, far = (1 if x > 0 else -1), abs(x)
        if y < 0.71 and far < 0.18:   # (the moustache is combed out and down from the middle, the rest down)
            dx, dy = side * (0.55 + 2.2 * far), 1.0
        else:
            dx, dy = -side * min(0.45, 1.3 * far), 1.0
        dx += rnd.uniform(-0.3, 0.3)
        long, step = (0.8 + 9.5 * d * d) * size / FHAIR_SIZE * rnd.uniform(0.6, 1.2), math.hypot(dx, dy)
        light, a = rnd.uniform(0.62, 1.3), (0.34 + 0.4 * d) * rnd.uniform(0.7, 1.0)
        rgb, X, Y = [min(255.0, v * light) for v in base], (x + 0.5) * size, y * size
        for i in range(max(1, round(long))):   # (thinner to its tip)
            t = i / max(1.0, long)
            fx, fy = X + dx / step * i - 0.5, Y + dy / step * i - 0.5
            ix, iy = math.floor(fx), math.floor(fy)
            for ox, oy, s in ((0, 0, (1 - fx + ix) * (1 - fy + iy)), (1, 0, (fx - ix) * (1 - fy + iy)), (0, 1, (1 - fx + ix) * (fy - iy)), (1, 1, (fx - ix) * (fy - iy))):
                lay(ix + ox, iy + oy, rgb, a * s * (1 - 0.6 * t))
    out = bytearray(4 * size * size)
    for o, a in enumerate(al):
        if a > 0.004:
            out[4 * o:4 * o + 4] = bytes([min(255, int(px[3 * o + k] / a + 0.5)) for k in range(3)] + [min(255, int(255 * a + 0.5))])
    return size, size, bytes(out)


def _fhair_worn(spec, age):
    """Their own facial hair as drawn at a life stage (men, adults and elders only), or None: grey on an elder, as the game does, unless they
    were an elder in the photo."""
    f = spec.get("fhair")
    if not f or spec.get("sex") != "m" or age not in (3, 4):
        return None
    if age == 4 and spec.get("age") != "Elder":
        old = [int(f["rgb"][i:i + 2], 16) for i in (1, 3, 5)]
        grey = min(190.0, 96 + 0.45 * (0.2126 * old[0] + 0.7152 * old[1] + 0.0722 * old[2]))
        f = dict(f, rgb="#%02x%02x%02x" % tuple(round(0.15 * v * grey / max(1, max(old)) + 0.85 * grey) for v in old))
    return f


def fhair_name(planner, spec, age):
    """The face layer name for their own facial hair at a life stage, painted by Studio (face3d's made_layers), or None."""
    f = _fhair_worn(spec, age)
    if not f:
        return None
    import zlib
    name = "s2t-fhair-%08x" % zlib.crc32(json.dumps(f, sort_keys=True).encode())
    kept = planner.__dict__.setdefault("_s2t_fhair", {})

    def paint(size, f=f):
        if name not in kept:
            while len(kept) > 7:   # (1 MB each)
                kept.pop(next(iter(kept)))
            kept[name] = fhair_picture(f)
        w, h, px = kept[name]
        return w, h, 0, px
    planner.__dict__.setdefault("made_layers", {})[name] = paint
    return name


def _fhair_base(src, hair):
    """(key, texture side) of the game's facial hair a photo Sim's own is copied from: its goatee in their hair colour (sold in Create-a-Sim, so it can be made)."""
    from studio import makeup
    for key, got in sorted(src.items().items()):
        if str(got[1].get("name", "")).lower() == "uuface_goatee_%s" % hair:
            try:
                tex = src.texture(makeup.plan(src, key)["texture"])
            except makeup.MakeupError:
                return None
            return (key, tex[0]) if tex and tex[0] == tex[1] else None
    return None


# The hair colours their facial hair is made in besides their own, as the game's own facial hair is (2353): the game links them by one family ID, and
# puts on the one for a Sim's new hair colour, grey at the birthday that makes them an elder. With none to put on, it takes the beard off.
FHAIR_TONES = {"black": "#241f1d", "brown": "#4f3524", "blond": "#a98850", "red": "#8a4420"}


def _fhair_set(spec):
    """{hair colour: facial hair} of a photo Sim's own in each of the game's five, theirs as in the photo and grey as they'd wear it as an elder."""
    f = _fhair_worn(spec, 3)
    if not f:
        return {}
    return {**{tone: dict(f, rgb=rgb) for tone, rgb in FHAIR_TONES.items()}, "grey": _fhair_worn(spec, 4), **({spec["hair"]: f} if spec.get("hair") in FHAIR_TONES else {})}


def _fhair_into_game(planner, install, made, spec, stage):
    """Put in the game's own step for their facial hair: made (or the same file found already made). (family, the file's name if it was made just
    now, else None), or (None, None) when they have none. Raises makeup.MakeupError or dbpf_write.Refused."""
    import uuid
    from studio import makeup
    if not _fhair_worn(spec, stage):
        return None, None
    src, looks = _makeup_source(planner, install), _fhair_set(spec)
    title = re.sub(r" {2,}", " ", re.sub(r"[^A-Za-z0-9 _-]+", " ", "Facial hair %s" % (spec.get("name") or ""))).strip()[:40].strip()
    family = str(uuid.uuid5(makeup.FAMILY_NS, "fhair " + title + json.dumps(looks, sort_keys=True)))
    res = []
    for tone, f in looks.items():
        base = _fhair_base(src, tone)
        if base is None:
            raise makeup.MakeupError("the game's goatee couldn't be read")
        pic = fhair_picture(f, base[1])
        if any(pic[2][4 * (y * pic[0] + x) + 3] for y in range(pic[1]) for x in range(pic[0]) if not (0.05 < x / pic[0] < 0.95 and 0.3 < y / pic[1] < 0.94)):
            raise makeup.MakeupError("its picture went past the face")
        res += makeup.make(src, base[0], None, title, small=True, pixels=pic, family=family)["resources"]
    return _keep_face_item(made, install, title, {"resources": res, "family": family}, "the facial hair “%s”" % title, ("FHAIR_IN_GAME",))
