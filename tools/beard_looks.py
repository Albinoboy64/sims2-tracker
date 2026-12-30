"""Makes studio/web/beard_looks.json: how the photo window reads a photo's facial hair in its own outline (P2, 30 Dec 2026).

    python -B tools/beard_looks.py --page                        prints the script to run in a scratch tracker's page for the face points
    python -B tools/beard_looks.py <points.json> <photos.json> [out.json]

The page script finds the face points on the game's plain adult man's head and the place of each on the head's own face texture, where the game
paints its beards: window.__done = {"at": {point: [u, v]}, "L": [[x, y], ...]}. photos.json: {name: {"x": [50 numbers], "y": "121"}, ...}, x from
web/scene/beard_match.js's beardFeatures for photos that may be used for setting a rule (STAGE_LEDGER says which), y looked at one by one: the
moustache, the chin and the jaw, each 0 none, 1 stubble or thin, 2 full, "." where it can't be seen. Run both again whenever beardFeatures or its
places change.

One rule each (a ridge logistic rule, bare and bearded counting the same) for any facial hair at all, and for some and for full at the three
places. The chin's and the jaw's, and all
those for full, are set on the men with some. "least": how sure "any" must be, set so 5 in 100 bare faces left out of the fit are given some."""
import json
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [HERE, os.path.join(HERE, "tools")]
from glasses_looks import solve   # noqa: E402

RIDGE, WRONG, FOLDS = 6.0, 0.05, 8
APART = 0.027   # (points closer than this on the texture say the same thing twice)
RULES = {"any": lambda y: any(c in "12" for c in y), **{p + n: (lambda y, i=i, n=n: y[i] != "." and y[i] >= n) for i, p in enumerate("mhj") for n in "12"}}
PAGE = r"""(async () => {
  Studio.here = true; await Studio.scene({}); for (let k = 0; k < 200 && !(window.StudioScene?.state?.open && StudioScene.state.scene); k++) await new Promise(r => setTimeout(r, 300));
  const SS = StudioScene, map = await SS.headMap("m", "Adult"), spec = {name: "", sex: "m", fit: {}, tone: 2, eye: "dkbrown", brow: "combed", hair: "brown"}, S = 1024, at = {};
  const got = await (await fetch(`/api/studio/photo/face.json?view=face&hood=${encodeURIComponent(SS.state.scene.hood)}&age=Adult&spec=${encodeURIComponent(JSON.stringify(spec))}`)).json();
  const h = await SS.drawHead(got.face, S, map.opts), L = (await (await SS.faceModel()).detect(h.cv)).faceLandmarks[0], f = got.face.face;
  const b64 = (s, T) => new T(Uint8Array.from(atob(s), c => c.charCodeAt(0)).buffer), U = b64(f.uv, Float32Array), T = b64(f.tri, f.tri32 ? Uint32Array : Uint16Array);
  for (let k = 0; k < 468; k++) { const px = L[k].x * S, py = L[k].y * S; let best = null;
    for (let t = 0; t < T.length; t += 3) { const [a, b, c] = [T[t], T[t + 1], T[t + 2]], [ax, ay, bx, by, qx, qy] = [h.sx[a], h.sy[a], h.sx[b], h.sy[b], h.sx[c], h.sy[c]], ar = (bx - ax) * (qy - ay) - (by - ay) * (qx - ax);
      if (Math.abs(ar) < 1e-6) continue;
      const w0 = ((bx - px) * (qy - py) - (by - py) * (qx - px)) / ar, w1 = ((qx - px) * (ay - py) - (qy - py) * (ax - px)) / ar, w2 = 1 - w0 - w1;
      if (w0 < 0 || w1 < 0 || w2 < 0) continue;
      const z = w0 * h.sz[a] + w1 * h.sz[b] + w2 * h.sz[c];
      if (!best || z > best[0]) best = [z, w0 * U[2 * a] + w1 * U[2 * b] + w2 * U[2 * c], w0 * U[2 * a + 1] + w1 * U[2 * b + 1] + w2 * U[2 * c + 1]]; }
    if (best) at[k] = best.slice(1); }
  return {at, L: L.map(p => [p.x, p.y, p.z])};
})().then(v => window.__done = JSON.stringify(v), e => window.__done = "ERR " + (e && e.stack || e)); "going"
"""


def points(got):
    """{point: [u, v]}: the lower face's points on the head's texture, both sides made alike, none too near another."""
    at, face = {int(k): v for k, v in got["at"].items()}, got["L"][:468]
    middle = (face[33][0] + face[263][0]) / 2
    other = [min(range(468), key=lambda j: (2 * middle - face[k][0] - face[j][0]) ** 2 + (face[k][1] - face[j][1]) ** 2 + (face[k][2] - face[j][2]) ** 2) for k in range(468)]
    alike = {k: [(at[k][0] + 1 - at[other[k]][0]) / 2, (at[k][1] + at[other[k]][1]) / 2] for k in at if other[other[k]] == k and other[k] in at}
    kept = []
    for k in sorted((k for k in alike if alike[k][1] > 0.3), key=lambda k: -alike[k][1]):
        if all(math.hypot(alike[k][0] - alike[j][0], alike[k][1] - alike[j][1]) > APART for j in kept):
            kept.append(k)
    return {str(k): [round(x, 4) for x in alike[k]] for k in kept if other[k] in kept}


def fit(xs, ys):
    """The rule's weights, the constant last."""
    n, share = len(xs[0]) + 1, sum(ys) / len(ys)
    rows, w = [list(x) + [1.0] for x in xs], [0.0] * n
    for _ in range(12):
        g, h = [RIDGE * v for v in w[:-1]] + [0.0], [[(RIDGE if i == j else 0.0) for j in range(n)] for i in range(n)]
        for x, y in zip(rows, ys):
            p = 1 / (1 + math.exp(-max(-30.0, min(30.0, sum(a * b for a, b in zip(w, x))))))
            c = 0.5 / share if y else 0.5 / (1 - share)
            q = c * p * (1 - p) + 1e-6
            for i, a in enumerate(x):
                g[i] += c * (p - y) * a
                r = h[i]
                for j in range(i, n):
                    r[j] += q * a * x[j]
        for i in range(n):
            for j in range(i):
                h[i][j] = h[j][i]
        step = [r[0] for r in solve(h, [[v] for v in g])]
        w = [a - b for a, b in zip(w, step)]
        if max(map(abs, step)) < 1e-4:
            break
    return w


def says(w, x):
    return sum(a * b for a, b in zip(w, x)) + w[-1]


def main():
    if "--page" in sys.argv:
        return print(PAGE)
    with open(sys.argv[1], encoding="utf-8") as f:
        got = json.load(f)
    with open(sys.argv[2], encoding="utf-8") as f:
        photos = sorted(json.load(f).items())
    out = {"about": "tools/beard_looks.py", "points": points(got), "rules": {}}
    for name, rule in RULES.items():
        some = name not in ("any", "m1")   # (asked only once there's some, so set on the men who have it; too few of them have no moustache for m1)
        use = [(p["x"], int(rule(p["y"]))) for _, p in photos if name == "any" or p["y"]["mhj".index(name[0])] != "." and (not some or RULES["any"](p["y"]))]
        out["rules"][name] = [round(v, 3) for v in fit([x for x, _ in use], [y for _, y in use])]
        if name in ("any", "m1", "h1", "j1"):   # (left out one eighth at a time)
            part, held = [i % FOLDS for i in range(len(use))], [0.0] * len(use)
            random.Random(1).shuffle(part)
            for k in range(FOLDS):
                w = fit([x for (x, _), p in zip(use, part) if p != k], [y for (_, y), p in zip(use, part) if p != k])
                for i, (x, _) in enumerate(use):
                    if part[i] == k:
                        held[i] = says(w, x)
            bare = sorted((v for v, (_, y) in zip(held, use) if not y), reverse=True)
            least = round(bare[int(WRONG * len(bare))], 2) if name == "any" else 0
            hair = [v for v, (_, y) in zip(held, use) if y]
            print("%s: %d photos, %d with some; at %.2f, %d%% of them found and %d%% of bare ones wrong" % (
                name, len(use), len(hair), least, round(100 * sum(v > least for v in hair) / len(hair)), round(100 * sum(v > least for v in bare) / len(bare))))
            if name == "any":
                out["least"] = least
    with open(sys.argv[3] if len(sys.argv) > 3 else os.path.join(HERE, "studio", "web", "beard_looks.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, separators=(",", ":"))
        f.write("\n")


if __name__ == "__main__":
    main()
