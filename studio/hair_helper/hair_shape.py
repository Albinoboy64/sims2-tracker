"""A whole head's shape from a photo of its front: TripoSG (VAST AI, MIT licence; its picture reader is Meta's DINOv2, Apache 2.0), run by ONNX Runtime
through DirectML on the graphics card, or on the processor, without PyTorch. Its parts are half-precision copies; one is loaded at a time, as together
they can be more than a card holds. Tried on one card so far, an RTX 4070.

Runs in a small Python of its own, with its own packages, never in the tracker's."""
import os
import time

import cv2
import numpy as np
import onnxruntime as ort
from skimage.measure import marching_cubes

STEPS, PULL, TOKENS = 30, 7.0, 2048   # (steps of the drawing-out, how strongly it follows the photo, points it thinks in: the makers' own)
EDGE = 1.005                          # the box the shape is made in, each way
MEAN, SPREAD = np.array([.485, .456, .406], np.float32), np.array([.229, .224, .225], np.float32)


class ShapeError(RuntimeError):
    pass


def number(cpu):
    """Half precision on a card. A processor works the same weights in ordinary precision (the *32.onnx files read them), which it's quicker at."""
    return np.float32 if cpu else np.float16


def session(folder, name, cpu=False):
    so = ort.SessionOptions()
    so.log_severity_level = 3
    if not cpu:
        so.enable_mem_pattern = False   # (DirectML wants it off)
        so.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
    s = ort.InferenceSession(os.path.join(folder, name + ("32" if cpu else "") + ".onnx"), so, providers=["CPUExecutionProvider" if cpu else "DmlExecutionProvider"])
    if not cpu and s.get_providers()[0] != "DmlExecutionProvider":
        raise ShapeError("no_card")
    return s


class Quarters:
    """The big part, in four pieces run one after another (one long piece of work can make Windows think the card has hung and reset it). What one hands
    the next stays on the card."""
    def __init__(self, folder, cpu=False):
        self.at, self.parts = "cpu" if cpu else "dml", [session(folder, "dit%d" % k, cpu) for k in range(4)]

    def _run(self, k, feed):
        s, b = self.parts[k], self.parts[k].io_binding()
        for name, v in feed.items():
            b.bind_ortvalue_input(name, v)
        for o in s.get_outputs():
            b.bind_output(o.name, self.at if k < 3 else "cpu")
        s.run_with_iobinding(b)
        return dict(zip([o.name for o in s.get_outputs()], b.get_outputs()))

    def run(self, x, t, ctx):
        on = lambda a: ort.OrtValue.ortvalue_from_numpy(a, self.at, 0)   # noqa: E731
        c = on(ctx)
        a = self._run(0, {"x": on(x), "t": on(t), "ctx": c})
        b = self._run(1, {"h": a["h"], "ctx": c})
        d = self._run(2, {"h": b.pop("o"), "ctx": c, **b})
        a["h"] = d["o"]
        return self._run(3, {"ctx": c, **a})["v"].numpy().astype(np.float32)


def picture(rgb, cpu=False):
    """The cut-out head, on white, as the picture reader wants it: 256 across, its middle 224."""
    q = cv2.resize(rgb, (256, 256), interpolation=cv2.INTER_AREA if rgb.shape[0] > 256 else cv2.INTER_CUBIC)[16:240, 16:240]
    return ((q.astype(np.float32) / 255 - MEAN) / SPREAD).transpose(2, 0, 1)[None].astype(number(cpu))


def framed(rgb):
    """The cut-out (anything not white) in the middle of a white square, an eighth of it spare. The square and its place (x, y, side) in the photo."""
    y, x = np.nonzero((rgb < 250).any(2))
    if not len(y):
        raise ShapeError("empty")
    side = int(max(np.ptp(y), np.ptp(x)) * 1.12) + 2
    cx, cy = (int(x.min()) + int(x.max())) // 2, (int(y.min()) + int(y.max())) // 2
    big = cv2.copyMakeBorder(rgb, side, side, side, side, cv2.BORDER_CONSTANT, value=(255,) * 3)
    x0, y0 = cx + side - side // 2, cy + side - side // 2
    return big[y0:y0 + side, x0:x0 + side], (cx - side // 2, cy - side // 2, side)


def solid(ask, kv, size=256, chunk=8192, say=None):
    """How solid each point of the box is (more than 0 is inside): every eighth point first, then only where the surface can be."""
    def values(ix, n):
        p = (ix.astype(np.float32) + .5) / n * 2 * EDGE - EDGE
        out = np.empty(len(p), np.float32)
        for k in range(0, len(p), chunk):
            q = p[k:k + chunk]
            pad = np.concatenate([q, np.repeat(q[-1:], chunk - len(q), 0)]) if len(q) < chunk else q   # (one size of piece: the card sets itself up once)
            out[k:k + chunk] = ask.run(None, {"p": pad[None], "kv": kv})[0][0, :len(q)]
        return out
    n = size // 4
    grid = values(np.argwhere(np.ones((n,) * 3, bool)), n).reshape((n,) * 3)
    while n < size:
        near = cv_band(grid)
        fine = np.repeat(np.repeat(np.repeat(grid, 2, 0), 2, 1), 2, 2)
        ix = np.argwhere(near)
        ix = (ix[:, None] * 2 + np.argwhere(np.ones((2, 2, 2), bool))[None]).reshape(-1, 3)
        n *= 2
        fine[tuple(ix.T)] = values(ix, n)
        grid = fine
        if say:
            say(n / size)
    return grid


def cv_band(grid):
    """The cells within two of a change from inside to outside."""
    from scipy.ndimage import maximum_filter, minimum_filter
    return (maximum_filter(grid, 5) > 0) & (minimum_filter(grid, 5) < 0)


def shape(folder, rgb, seed=42, say=lambda part, share: None, cpu=False):
    """(points, triangles, place) of the head in the cut-out photo `rgb` (its background white). say(part, share of it done) tells how it's going."""
    square, place = framed(rgb)
    say("read", 0)
    enc = session(folder, "enc", cpu)
    seen = enc.run(None, {"px": picture(square, cpu)})[0]
    del enc
    say("load", 0)
    dit = Quarters(folder, cpu)
    x = np.random.default_rng(seed).standard_normal((1, TOKENS, 64)).astype(np.float32)
    none = np.zeros_like(seen)
    for k in range(STEPS):
        t = np.array([(1 - k / STEPS) * 1000], np.float32)
        now = x.astype(number(cpu))
        a = dit.run(now, t, seen)
        b = dit.run(now, t, none)
        x = x + (b + PULL * (a - b)) / STEPS
        if not np.isfinite(x).all():
            raise ShapeError("numbers")
        say("shape", (k + 1) / STEPS)
    del dit
    lat = session(folder, "lat", cpu)
    kv = lat.run(None, {"z": x.astype(number(cpu))})[0]
    del lat
    ask = session(folder, "ask", cpu)
    grid = solid(ask, kv, say=lambda s: say("surface", s))
    del ask
    if not (grid.max() > 0 > grid.min()):
        raise ShapeError("empty")
    v, f, _, _ = marching_cubes(grid, 0)
    return ((v + .5) / grid.shape[0] * 2 * EDGE - EDGE).astype(np.float32), f.astype(np.int32), place


if __name__ == "__main__":
    import sys
    t0 = time.time()
    im = cv2.imread(sys.argv[2])[..., ::-1]
    v_, f_, p_ = shape(sys.argv[1], np.ascontiguousarray(im), cpu="cpu" in sys.argv, say=lambda a, b: print(a, round(b, 2), round(time.time() - t0, 1), flush=True) if b in (0, 1) else None)
    np.savez_compressed(sys.argv[3], v=v_, f=f_, box=np.array(p_))
    print(len(v_), "points", len(f_), "triangles", v_.min(0).round(2), v_.max(0).round(2), round(time.time() - t0, 1), "s")
