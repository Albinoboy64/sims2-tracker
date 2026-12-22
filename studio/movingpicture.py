"""(8.47, OUTSTANDING 32) A short video of the player's own in one of the game's paintings.

The game has moving paintings of its own (Country Rapids): their material holds a sheet of pictures and shows them one after another, by four
settings (stdMatTextureCoordAnimMode "tile", the number of pictures across and down, and how many a second). So a new colour of a flat
painting can carry a sheet of a video's frames and those settings, with no code: silent, looping, and at most 64 pictures. A television's
channel is chosen by the game's own code, which the tracker never touches.

The page draws the sheet (each frame where the painting's picture is, see-through round it); here each cell gets the game's own painting under it."""
import re

SIDE = 1024               # the sheet's sides
FPS = (2, 15)
KEYS = ("stdMatTextureCoordAnimMode", "stdMatTextureCoordAnimNumTiles", "stdMatTextureCoordTileAnimSpeed")


class MovingError(ValueError):
    """Why it can't be made, as a plain phrase."""


def grids(tw, th):
    """[(across, down)] of the sheets a painting whose picture is tw by th can have: cells of its shape, 4 to 64 of them, no side under 64."""
    out = []
    for across in (1, 2, 4, 8, 16):
        for down in (1, 2, 4, 8, 16):
            if 4 <= across * down <= 64 and across * tw == down * th and min(SIDE // across, SIDE // down) >= 64:
                out.append((across, down))
    return sorted(out, key=lambda g: g[0] * g[1])


def checked(v, tw, th, read):
    """{"across", "down", "fps", "pixels"} from a request's {"across", "down", "fps", "sheet" (PNG bytes)}; read: paint.png_read."""
    if not isinstance(v, dict) or set(v) != {"across", "down", "fps", "sheet"} or type(v["fps"]) not in (int, float) or not FPS[0] <= v["fps"] <= FPS[1]:
        raise MovingError("the video's pictures aren't ones the tracker can use")
    if (v["across"], v["down"]) not in grids(tw, th):
        raise MovingError("that many pictures don't fit this painting")
    w, h, px = read(v["sheet"])
    if (w, h) != (SIDE, SIDE):
        raise MovingError("the video's pictures aren't the size the tracker expects")
    return {"across": v["across"], "down": v["down"], "fps": round(float(v["fps"]), 2), "pixels": bytes(px)}


def sheet(tw, th, base, moving):
    """The whole sheet's pixels (RGBA, SIDE by SIDE): the game's own picture (tw by th) shrunk into every cell, the video's frame laid over it."""
    cw, ch = SIDE // moving["across"], SIDE // moving["down"]
    small = [b"".join(base[4 * ((y * th // ch) * tw + x * tw // cw):][:4] for x in range(cw)) * moving["across"] for y in range(ch)]
    out, over = bytearray(b"".join(small) * moving["down"]), moving["pixels"]
    for k in range(0, len(out), 4):
        a = over[k + 3]
        if a == 255:
            out[k:k + 3] = over[k:k + 3]
        elif a:
            out[k:k + 3] = bytes((over[k + c] * a + out[k + c] * (255 - a) + 127) // 255 for c in range(3))
    return bytes(out)


def moving_props(props, moving):
    """A painting material's settings, set to play the sheet."""
    values = dict(zip(KEYS, ("tile", "%.6f,%.6f" % (moving["across"], moving["down"]), "%.6f" % moving["fps"])))
    out = [(k, values.pop(k, v)) for k, v in props]
    return out + list(values.items())


def reads(props):
    """(across, down, pictures a second) of a material that plays a sheet, or None: for the checker's look at one the tracker made."""
    if props.get(KEYS[0]) != "tile":
        return None
    m = re.fullmatch(r"(\d+)\.0+,(\d+)\.0+", str(props.get(KEYS[1])))
    s = re.fullmatch(r"\d+(?:\.\d+)?", str(props.get(KEYS[2])))
    return (int(m.group(1)), int(m.group(2)), float(s.group(0))) if m and s else None
