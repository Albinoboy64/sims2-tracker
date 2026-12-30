"""Hair from a photo, from start to finish: hair_make.py <job folder> <models' folder> [--processor]. studio/madehair.py starts it, in a Python of its own.

In the job's folder: job.json {"sex": 1 or 2, "kind", "up", "share", "marks" (five points), "ages" [codes], "seed"}, photo.png, hair.png (how surely each pixel is
hair), what.png (hair_fit's FACE, HAIR...; 9 where there's no photo) and game.json (the heads and solid hair of the player's own game).
It writes hair.json (the groups of each age, with each point's bones), a picture file a texture, and view.png. What it prints: "progress <0 to 100> <what>",
"note <something done another way>" and, when it can't, "error <a code madehair.py has words for>"."""
import json
import os
import sys
import time

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hair_finish  # noqa: E402
import hair_fit  # noqa: E402
import hair_head  # noqa: E402
import hair_math as hm  # noqa: E402
import hair_mend  # noqa: E402

HEAD, NECK, SPINE, RIGHT, LEFT = 7, 6, 5, 9, 24       # the Sims' bones (each shoulder the Sim's own), numbered the same at every age
# how the game's own long hair is shared between them, by how high it is on a grown Sim (read from its 119 women's styles): head, neck, spine, shoulder
SHARES = [(1.35, 0, 0, 1, 0), (1.40, 0, 0, .94, .06), (1.45, .05, 0, .82, .12), (1.50, .05, .04, .68, .23), (1.55, .10, .15, .54, .21), (1.60, .23, .30, .38, .09),
          (1.65, .49, .36, .13, .02), (1.70, .87, .11, .02, 0), (1.75, .97, .03, 0, 0), (1.80, 1, 0, 0, 0)]
SHARE = {"read": (4, 8), "load": (8, 20), "shape": (20, 60), "surface": (60, 70)}


def say(share, what):
    print("progress %d %s" % (share, what), flush=True)


def bones(v):
    """[(bones), (shares)] a point of the game's space, three at most: hair that hangs on the shoulders moves with them, as the game's does."""
    t = np.array(SHARES)
    w = np.stack([np.interp(v[:, 2], t[:, 0], t[:, k]) for k in range(1, 5)], 1)
    side = np.clip(np.abs(v[:, 0])/.06, 0, 1)                                  # (in the middle of the back it's the spine's alone)
    w[:, 2] += w[:, 3]*(1 - side)
    w[:, 3] *= side
    w[np.arange(len(w)), w.argmin(1)] = 0
    w[w < .02] = 0
    w /= w.sum(1, keepdims=True)
    which = np.stack([np.full(len(v), HEAD), np.full(len(v), NECK), np.full(len(v), SPINE), np.where(v[:, 0] > 0, RIGHT, LEFT)], 1)
    order = np.argsort(-w, 1, kind="stable")[:, :3]
    w, which = np.take_along_axis(w, order, 1), np.take_along_axis(which, order, 1)
    return [[[int(b), round(float(x), 4)] for b, x in zip(bs, xs) if x > 0] for bs, xs in zip(which, w)]


def mesh_of(entry):
    v, f = np.asarray(entry["v"], float), np.asarray(entry["f"], np.int64).reshape(-1, 3)
    return v, f


def shape_of(models, cut, seed, processor):
    import hair_shape

    def told(part, share):
        a, b = SHARE[part]
        say(a + (b - a)*share, part)
    if not processor:
        try:
            return hair_shape.shape(models, cut, seed, told)
        except Exception as e:   # noqa: BLE001 - whatever stops the card, the processor can still do it
            print("note the graphics card couldn't do it (%s: %s)" % (type(e).__name__, " ".join(str(e).split())[:160]), flush=True)
            say(4, "processor")
    return hair_shape.shape(models, cut, seed, told, cpu=True)


def marks_of(rgb, find, told):
    """The eyes, nose and mouth corners in the photo, as the finder that reads the shape's own face sees them, so both are measured alike; `told` (the page's)
    says which face, and stands where the finder sees none there."""
    wide, seen = np.ptp(told, 0).max(), []
    for side in (320, 384, 448, 512, 576, 640):   # (one look is out by a few pixels either way: the middle of several isn't)
        k = side/max(rgb.shape[:2])
        small = cv2.resize(rgb, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
        find.setInputSize((small.shape[1], small.shape[0]))
        got = find.detect(np.ascontiguousarray(small[..., ::-1]))[1]
        near = [q[4:14].reshape(5, 2)/k for q in (got if got is not None else []) if q[14] > .5]
        near = [q for q in near if np.linalg.norm(q - told, axis=1).max() < .4*wide]
        if near:
            seen.append(min(near, key=lambda q: np.linalg.norm(q - told)))
    return np.median(seen, 0) if len(seen) > 2 else told


def cut_out(photo, hair, what):
    """The head and its hair on white: only what's joined to the face."""
    keep = ((what == hair_fit.FACE) | (what == hair_fit.HAIR) | (hair > .45)).astype(np.uint8)
    many, lb, st, _ = cv2.connectedComponentsWithStats(keep)
    if many < 2:
        raise hair_fit.FitError("no_face")
    face = np.bincount(lb[what == hair_fit.FACE], minlength=many)
    face[0] = 0
    a = cv2.GaussianBlur((lb == int(face.argmax())).astype(np.float32), (0, 0), 1.5)[..., None]
    return (photo*a + 255*(1 - a)).round().astype(np.uint8)


def view(parts, head, size=300):
    """Four looks at it on the Sim's own head, two above two: the front, turned, the side and the back. parts and head in the game's space, as they're written for it: hm.draw's
    camera has x running the other way, so what it draws is turned over, as a mirror is, to show what the game will."""
    face = dict(V=head["V"], N=head["N"], F=head["F"], UV=np.zeros((len(head["V"]), 2)), head=True)
    low = min(float(p["V"][:, 2].min()) for p in parts)
    high = max(float(p["V"][:, 2].max()) for p in parts)
    at = lambda y, k: np.array([y, .10, 0, k, size/2, size/2 + k*((high + min(low, 1.60))/2 - hm.MIDDLE[2])])
    turns = (0, -.7, -1.57, 3.14)
    wide = max(float(np.abs(hm.project(p["V"], at(y, 1.))[:, 0] - size/2).max()) for p in parts for y in turns)
    k = size/max(.36, high - min(low, 1.60) + .04, 2*wide + .02)               # (all of it in, however tall or wide)
    look = [hm.draw([face] + parts, at(y, k), size, layers=10, ss=2)[0][:, ::-1] for y in turns]
    return np.vstack([np.hstack(look[:2]), np.hstack(look[2:])])


def kept_shape(path):
    """A shape made before, or None."""
    try:
        with np.load(path) as z:
            return z["v"], z["f"]
    except (OSError, ValueError, KeyError):
        return None


def make(folder, models, processor=False, made_shape=None):
    with open(os.path.join(folder, "job.json"), encoding="utf-8") as f:
        job = json.load(f)
    with open(os.path.join(folder, "game.json"), encoding="utf-8") as f:
        game = json.load(f)

    def picture(name, how=cv2.IMREAD_GRAYSCALE):
        im = cv2.imdecode(np.fromfile(os.path.join(folder, name), np.uint8), how)
        if im is None:
            raise hair_fit.FitError("no_photo")
        return im
    rgb = np.ascontiguousarray(picture("photo.png", cv2.IMREAD_COLOR)[..., ::-1])
    hair, what = picture("hair.png").astype(np.float32)/255, picture("what.png")
    if hair.shape != rgb.shape[:2] or what.shape != hair.shape:
        raise hair_fit.FitError("no_photo")
    k, piece, size, _ = cv2.connectedComponentsWithStats((hair > .3).astype(np.uint8), connectivity=8)
    if k > 2:                                                                  # (a small patch away from the rest is something else that looked like hair)
        stray = np.isin(piece, 1 + np.nonzero(size[1:, cv2.CC_STAT_AREA] < .04*size[1:, cv2.CC_STAT_AREA].max())[0])
        hair, what = np.where(stray, 0, hair).astype(np.float32), np.where(stray & (what == hair_fit.HAIR), hair_fit.NOTHING, what)
    photo = dict(rgb=rgb, hair=hair, inside=what != 9, what=np.where(what == 9, 0, what), marks=np.asarray(job["marks"], float))
    if (hair > .5).sum() < 400:
        raise hair_fit.FitError("no_hair")
    find = cv2.FaceDetectorYN.create(os.path.join(models, "face_detection_yunet_2023mar.onnx"), "", (512, 512), .3)
    photo["marks"] = marks_of(rgb, find, photo["marks"])
    say(1, "head")
    code = {1: "af", 2: "am"}[job["sex"]]
    own = game["heads"][code]
    v, f = mesh_of(own)
    head = hair_head.head(job["sex"], v, f, own["n"], own["uv"], [mesh_of(x) for x in game["hair"][code]], os.path.join(folder, "..", "head-%s.npz" % code))
    kept = os.path.join(folder, "shape.npz")                                   # (the same photo's, when only the finish is done over)
    made_shape = made_shape or kept_shape(kept)
    if made_shape is None:
        made_shape = shape_of(models, cut_out(rgb, hair, photo["what"]), int(job.get("seed", 42)), processor)[:2]
        np.savez_compressed(kept, v=made_shape[0].astype(np.float32), f=made_shape[1])
    say(71, "fit")
    fit = hair_fit.fit(made_shape, head, photo, find, bool(job["up"]))
    if fit["off"] > 25:
        raise hair_fit.FitError("no_face")
    say(80, "strands")
    low = hair_mend.reach(photo, fit["cam"], hm.MIDDLE)
    finish = hair_finish.Finish(fit, head, photo, dict(kind=job["kind"], up=job["up"], share=job.get("share"), low=low), int(job.get("seed", 42)))
    parts = finish.make()
    near = finish.nearest(parts)
    if near < -.002:
        raise hair_fit.FitError("inside")
    say(93, "ages")
    pictures, groups, held = [], [], []
    for p in parts:
        k = next((i for i, x in enumerate(pictures) if x is p["tex"]), None)
        if k is None:
            k = len(pictures)
            pictures.append(p["tex"])
        used, back = np.unique(p["F"], return_inverse=True)                    # (only the points this layer uses)
        q = dict(p, V=p["V"][used], N=p["N"][used], UV=p["UV"][used], F=back.reshape(-1, 3))
        held.append(q)
        groups.append({"name": p["name"], "tex": k, "solid": bool(p["solid"]), "uv": np.round(q["UV"], 5).tolist(), "f": q["F"][:, ::-1].ravel().tolist(),
                       "bones": bones(hair_head.seen(q["V"]))})                # (back in the game's space, as the places below are)
    ages = {}
    for age in job["ages"]:
        new = game["heads"].get(age)
        if new is None:
            continue
        go = None if np.array_equal(np.asarray(new["v"], float), v) else hair_head.Carried(head["V"], own["uv"], hair_head.seen(new["v"]), new["uv"])
        ages[age] = [{"v": np.round(hair_head.seen(go(q["V"]) if go else q["V"]), 5).tolist(),
                      "n": np.round(hair_head.seen(go.turned(q["V"], q["N"]) if go else q["N"]), 4).tolist()} for q in held]
    out = []
    for k, tex in enumerate(pictures):
        name = "picture%d.rgba" % k
        tex.tofile(os.path.join(folder, name))
        out.append({"file": name, "w": tex.shape[1], "h": tex.shape[0]})
    mine = ages.get(code) or [{"v": hair_head.seen(q["V"]), "n": hair_head.seen(q["N"])} for q in held]
    drawn = [dict(q, F=q["F"][:, ::-1], V=np.asarray(p["v"], float), N=np.asarray(p["n"], float)) for q, p in zip(held, mine)]
    cv2.imencode(".png", view(drawn, dict(V=v, N=np.asarray(own["n"], float), F=f))[..., ::-1])[1].tofile(os.path.join(folder, "view.png"))
    with open(os.path.join(folder, "hair.json"), "w", encoding="utf-8") as f:
        json.dump({"v": 1, "groups": groups, "ages": ages, "pictures": out, "off": round(fit["off"], 1), "nearest": round(near*1000, 2), "lowest": round(min(float(q["V"][:, 2].min()) for q in held), 3),
                   "triangles": sum(len(g["f"]) for g in groups)//3}, f)
    say(100, "done")


if __name__ == "__main__":
    t0 = time.time()
    try:
        cv2.setNumThreads(4)
        shape = None
        for a in sys.argv[3:]:                                                 # (--shape=<file>: a shape made before, for tests)
            if a.startswith("--shape="):
                shape = kept_shape(a[8:])
        make(sys.argv[1], sys.argv[2], "--processor" in sys.argv, shape)
    except (hair_fit.FitError, RuntimeError) as e:
        print("error %s" % (str(e).split("\n")[0][:200] or type(e).__name__), flush=True)
        sys.exit(1)
    print("note %.0f seconds" % (time.time() - t0), flush=True)
