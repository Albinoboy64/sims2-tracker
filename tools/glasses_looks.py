"""Makes studio/web/glasses_looks.json: how the photo window tells which of the game's glasses are nearest a photo's (P3, 30 Dec 2026).

    python -B tools/glasses_looks.py --page                      prints the script to run in a scratch tracker's page for the sunglasses' drawings
    python -B tools/glasses_looks.py <drawings.json> <photos.json> [out.json]

The page script draws one colour of each of the game's sunglasses on the plain head of each sex, cut as web/scene/glasses_match.js cuts a photo
(StudioScene.glassesCut), and gives {"f|shape": [768 numbers], ...}: window.__done, once it's there. photos.json: {"glasses": [[shape, who, [768
numbers]], ...], "sun": [[768 numbers], ...]}, the same model's numbers for photos that may be used for setting a rule (STAGE_LEDGER says which),
the clear ones with the game's shape that suits them, looked at one by one; who: a number for each person, so many photos of one count once.
Run it again whenever the model (studio/server_parts/into_the_game.py's MODEL), the cut or how glasses are drawn changes.

Clear glasses: a ridge rule on the photos' numbers less their mean, each kind of frame counting the same. Sunglasses: each drawing's numbers less the
drawings' mean, set against a photo's less the photos' mean."""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [HERE, os.path.join(HERE, "tools")]
RIDGE = 2.0   # (held out by person, 85% right at 2; 83 to 84 at 0.1 and 0.5, 80 at 8)
PAGE = r"""(async () => {
  Studio.here = true; await Studio.scene({}); for (let k = 0; k < 200 && !(window.StudioScene?.state?.open && StudioScene.state.scene); k++) await new Promise(r => setTimeout(r, 300));
  const SS = StudioScene, hood = SS.state.scene.hood, all = (await SS.accTable()).glasses, out = {};
  for (const sex of "fm") { const map = await SS.headMap(sex, "Adult"); for (const [key, x] of Object.entries(all)) {
    const name = `${sex}|${key.split("_")[0].slice(10)}`; if (!key.startsWith("sun") || !x.at["3" + sex] || out[name]) continue;
    const spec = {name: "", sex, fit: {}, tone: 2, eye: "dkbrown", brow: "combed", hair: "brown", acc: {glasses: key}};
    const got = await (await fetch(`/api/studio/photo/face.json?view=face&hood=${hood}&age=Adult&spec=${encodeURIComponent(JSON.stringify(spec))}`)).json();
    const cv = (await SS.drawHead(got.face, 512, {...map.opts, hair: true, asSeen: true, bg: [235, 235, 235]})).cv;
    out[name] = await SS.sigEmbedRaw(SS.glassesCut(cv, map.L.map(p => ({x: p[0] / 512, y: p[1] / 512})), cv.width, cv.height)); } }
  return out;
})().then(v => window.__done = JSON.stringify(v), e => window.__done = "ERR " + (e && e.stack || e)); "going"
"""


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def unit(v):
    n = math.sqrt(dot(v, v)) or 1
    return [x / n for x in v]


def mean(vs, ws=None):
    ws = ws or [1] * len(vs)
    return [dot(col, ws) / sum(ws) for col in zip(*vs)]


def less(v, m):
    return [x - y for x, y in zip(v, m)]


def solve(a, b):
    """x of a x = b, a square and b a list of rows, by elimination."""
    n = len(a)
    m = [list(r) + list(s) for r, s in zip(a, b)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(m[r][c]))
        m[c], m[p] = m[p], m[c]
        top = [x / m[c][c] for x in m[c]]
        m[c] = top
        for r in range(n):
            f = m[r][c]
            if r != c and f:
                m[r] = m[r][:c] + [x - f * y for x, y in zip(m[r][c:], top[c:])]
    return [r[n:] for r in m]


def rule(photos):
    """(mean, {shape: weights}) of the clear glasses' rule."""
    kinds = sorted({p[0] for p in photos})
    each = [1 / sum(q[1] == p[1] for q in photos) for p in photos]
    share = {k: sum(w for p, w in zip(photos, each) if p[0] == k) for k in kinds}
    mid = mean([mean([p[2] for p in photos if p[0] == k], [w for p, w in zip(photos, each) if p[0] == k]) for k in kinds])
    rows = [unit(less(p[2], mid)) for p in photos]
    n = len(photos)
    gram = [[dot(a, b) for b in rows] for a in rows]
    for i, (p, w) in enumerate(zip(photos, each)):
        gram[i][i] += RIDGE * share[p[0]] / w * 4 / n
    fit = solve(gram, [[1.0 if p[0] == k else -1 / 3 for k in kinds] for p in photos])
    return mid, {k: [sum(fit[i][j] * rows[i][d] for i in range(n)) for d in range(len(mid))] for j, k in enumerate(kinds)}


def main():
    if sys.argv[1:] == ["--page"]:
        return print(PAGE)
    if not 3 <= len(sys.argv) <= 4:
        return print(__doc__)
    from hair_looks import pack
    from studio.studio_server import MODEL
    drawings, photos = (json.load(open(p, encoding="utf-8")) for p in sys.argv[1:3])
    out = sys.argv[3] if len(sys.argv) > 3 else os.path.join(HERE, "studio", "web", "glasses_looks.json")
    kept = lambda v: [pack([v], 1), round(math.sqrt(dot(v, v)), 5)]   # noqa: E731
    mid, clear = rule(photos["glasses"])
    usual, looks = mean([unit(v) for v in photos["sun"]]), {}
    for sex in "fm":
        mine = {k: unit(v) for k, v in drawings.items() if k.startswith(sex)}
        shared = mean(list(mine.values()))
        looks.update({k: unit(less(v, shared)) for k, v in mine.items()})
    body = {"model": MODEL["sha256"][:16], "glasses": {"mean": kept(mid), "looks": {k: kept(v) for k, v in clear.items()}},
            "sun": {"mean": kept(usual), "looks": {k: kept(v) for k, v in sorted(looks.items())}}}
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        json.dump(body, f, separators=(",", ":"))
    print(len(clear), "clear and", len(looks), "sunglasses,", os.path.getsize(out) // 1024, "KB")


if __name__ == "__main__":
    main()
